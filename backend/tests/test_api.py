import asyncio
import json
import os

import httpx
import pytest
from pydantic import ValidationError

from app.baseline import build_direct_baseline
from app.example import example_request, example_scenarios
from app.ingest import ingest_pair
from app.local_extract import extract_local
from app.main import ReplayBundle, ReplayDirectBaseline, ReplayProvenance, create_app
from app.models import MAX_PAYLOAD_BYTES, Document, Evidence, Status, Topic
from app.providers import (
    JudgmentResult,
    OpenAIProvider,
    ProviderConfig,
    ProviderError,
    ProviderMetadata,
    ProviderResult,
    ResearchJudgment,
)
from app.providers.base import JudgmentUnit

pytestmark = pytest.mark.asyncio
COMPARE = "/api/v1/compare"


def client(app):
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://local"
    )


async def test_example_preview_compare_and_openapi(monkeypatch):
    monkeypatch.setenv("MIGRANT_PROVIDER", "disabled")
    async with client(create_app()) as http:
        assert (await http.get("/healthz")).json() == {"status": "ok"}
        assert (await http.get("/api/v1/options")).json()["model_available"] is False
        example = (await http.get("/api/v1/example")).json()
        preview = await http.post("/api/v1/preview", json=example)
        assert preview.status_code == 200
        before = preview.json()
        result = await http.post(COMPARE, json=example)
        assert result.status_code == 200
        assert result.headers["cache-control"] == "no-store"
        assert result.headers["x-content-type-options"] == "nosniff"
        assert result.json()["documents"] == before["documents"]
        assert result.json()["mode"] == "local"
        assert len(result.json()["units"]) == 6
        again = await http.post(COMPARE, json=example)
        assert again.json()["run_id"] != result.json()["run_id"]
        schema = (await http.get("/openapi.json")).json()
        assert "CompareRequest" in schema["components"]["schemas"]
        assert "CompareResponse" in schema["components"]["schemas"]


@pytest.mark.parametrize(
    ("modify", "status", "code"),
    [
        (lambda body: body.update(same_job=False), 422, "scope_not_confirmed"),
        (lambda body: body.update(direct_baseline=True), 422, "invalid_input"),
        (lambda body: body.update(direct_baseline="true"), 422, "invalid_input"),
        (lambda body: body.update(mode="live"), 422, "cloud_consent_required"),
        (
            lambda body: body.update(mode="live", direct_baseline=True),
            422,
            "cloud_consent_required",
        ),
        (
            lambda body: body.update(
                mode="live", cloud_consent=True, direct_baseline=True
            ),
            503,
            "provider_unavailable",
        ),
        (
            lambda body: body.update(mode="live", cloud_consent=True),
            503,
            "provider_unavailable",
        ),
        (lambda body: body.update(mode="fixture_replay"), 503, "fixture_unavailable"),
        (lambda body: body["documents"][0].update(text=" "), 422, "invalid_input"),
        (lambda body: body["documents"][0].update(text="🧾" * 12001), 413, "too_large"),
        (
            lambda body: body["documents"][0].update(text="\x00TOP_SECRET"),
            422,
            "invalid_input",
        ),
        (
            lambda body: body["documents"][0].update(text="\ud800TOP_SECRET"),
            422,
            "invalid_input",
        ),
        (
            lambda body: body["documents"][0].update(unknown="TOP_SECRET"),
            422,
            "invalid_input",
        ),
        (
            lambda body: body["documents"][0].update(
                unclear_ranges=[{"start_char": 10000, "end_char": 10001}]
            ),
            422,
            "invalid_input",
        ),
    ],
)
async def test_invalid_requests_are_safe(monkeypatch, modify, status, code):
    monkeypatch.setenv("MIGRANT_PROVIDER", "disabled")
    body = example_request().model_dump(mode="json")
    modify(body)
    async with client(create_app()) as http:
        response = await http.post(
            COMPARE,
            content=json.dumps(body),
            headers={"Content-Type": "application/json"},
        )
    assert response.status_code == status
    assert response.json()["code"] == code
    assert "TOP_SECRET" not in response.text
    assert response.json()["trace_id"]


async def test_json_only_and_limit_without_content_length():
    async def stream():
        yield b"x" * (MAX_PAYLOAD_BYTES - 1)
        yield b"xx"

    async with client(create_app()) as http:
        response = await http.post(COMPARE, content=b"x")
        assert response.status_code == 415
        response = await http.post(
            COMPARE, content=stream(), headers={"Content-Type": "application/json"}
        )
        assert response.status_code == 413
        response = await http.post(
            COMPARE, content=b"{bad-json", headers={"Content-Type": "application/json"}
        )
        assert response.status_code == 422


async def test_replay_only_for_matching_document_hashes():
    request = example_request()
    docs = ingest_pair(request)
    replay = ReplayBundle(
        topics=request.topics,
        document_hashes=[doc.sha256 for doc in docs],
        extraction=extract_local(request, docs),
    )
    body = request.model_copy(update={"mode": "fixture_replay"}).model_dump(mode="json")
    async with client(create_app(replay=replay)) as http:
        result = await http.post(COMPARE, json=body)
        assert result.status_code == 200 and result.json()["mode"] == "fixture_replay"
        body["documents"][0]["text"] += " Changed."
        result = await http.post(COMPARE, json=body)
        assert result.status_code == 503


async def test_live_consent_quota_and_no_retry(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "unit-test-only")
    entered = asyncio.Event()
    release = asyncio.Event()
    request = example_request()
    docs = ingest_pair(request)
    raw = extract_local(request, docs).model_dump_json()
    calls = []

    async def handle(req):
        calls.append(req)
        entered.set()
        await release.wait()
        return httpx.Response(
            200,
            json={
                "status": "completed",
                "model": "test-model-1",
                "output": [
                    {
                        "type": "message",
                        "content": [{"type": "output_text", "text": raw}],
                    },
                ],
            },
        )

    provider = OpenAIProvider(
        ProviderConfig(provider="openai", model="test-model-1"),
        transport=httpx.MockTransport(handle),
    )
    app = create_app(provider=provider, daily_requests=1)
    body = request.model_copy(
        update={"mode": "live", "cloud_consent": True}
    ).model_dump(mode="json")
    async with client(app) as http:
        assert (await http.get("/api/v1/options")).json()["model_available"] is True
        assert (
            await http.post(COMPARE, json={**body, "cloud_consent": False})
        ).status_code == 422
        assert not calls
        first = asyncio.create_task(http.post(COMPARE, json=body))
        await asyncio.wait_for(entered.wait(), 3)
        try:
            assert (await http.post(COMPARE, json=body)).status_code == 429
        finally:
            release.set()
        response = await first
        assert response.status_code == 200 and response.json()["mode"] == "live"
        assert response.json()["model_id"] == "test-model-1"
        assert len(response.json()["units"]) == 6
        assert len(calls) == 1
        assert (await http.post(COMPARE, json=body)).status_code == 429


async def test_three_fictional_scenarios_have_independent_defenses(monkeypatch):
    monkeypatch.setenv("MIGRANT_PROVIDER", "disabled")
    async with client(create_app()) as http:
        scenarios = (await http.get("/api/v1/examples")).json()
        assert [item["id"] for item in scenarios] == ["standard", "phased", "defensive"]
        phased = (await http.post(COMPARE, json=scenarios[1]["request"])).json()
        accommodation = next(
            u for u in phased["units"] if u["subtype"] == "accommodation_fee"
        )
        assert [
            (s["start_month"], s["end_month"], s["status"])
            for s in accommodation["segments"]
        ] == [(1, 4, "CONSISTENT"), (4, None, "COMPARABLE_DIFFERENCE")]
        defensive = (await http.post(COMPARE, json=scenarios[2]["request"])).json()
        statuses = {u["topic"]: u for u in defensive["units"]}
        assert statuses["accommodation"]["status"] == "COMPARABLE_DIFFERENCE"
        assert statuses["food"]["status"] == "NOT_DIRECTLY_COMPARABLE"
        assert statuses["food"]["calculation"] is None
        assert statuses["annual_leave"]["status"] == "INSUFFICIENT_OR_UNCERTAIN"


async def test_trusted_replay_binds_scope_and_exposes_no_private_paths(monkeypatch):
    request = example_request()
    docs = ingest_pair(request)
    replay = ReplayBundle(
        topics=request.topics,
        document_hashes=[d.sha256 for d in docs],
        documents=request.documents,
        extraction=extract_local(request, docs),
        provenance=ReplayProvenance(
            provider="codex",
            model_id="recorded-label",
            actual_model=None,
            prompt_version="saved-prompt",
            source_kind="codex_extraction",
            source_id="/private/secret",
            publishable_demo=True,
        ),
    )
    async with client(create_app(replay=replay)) as http:
        options = (await http.get("/api/v1/options")).json()
        assert options["replay_available"] is True
        assert "secret" not in json.dumps(options) and "text" not in json.dumps(options)
        body = (await http.get("/api/v1/replay-example")).json()
        result = (await http.post(COMPARE, json=body)).json()
        assert result["actual_model"] is None
        assert result["model_id"] == "recorded-label"
        assert result["prompt_version"] == "saved-prompt"
        for name, value in [
            ("scope", "full"),
            ("missing_attachment", True),
            ("language", "mixed"),
            ("document_date", "2026-01-01"),
        ]:
            changed = json.loads(json.dumps(body))
            changed["documents"][0][name] = value
            assert (await http.post(COMPARE, json=changed)).status_code == 503
        body["topics"] = ["income"]
        assert (await http.post(COMPARE, json=body)).status_code == 503


def baseline_judgment(documents: list[Document]) -> ResearchJudgment:
    doc = documents[0]
    p = doc.paragraphs[0]
    span = Evidence(
        document_id=doc.id,
        paragraph_id=p.id,
        start_char=0,
        end_char=len(p.text),
        quote=p.text,
        supports=["topic"],
    )
    return ResearchJudgment(
        units=[
            JudgmentUnit(
                topic=Topic.INCOME, status=Status.CONSISTENT, evidence_spans=[span]
            ),
            JudgmentUnit(
                topic=Topic.ACCOMMODATION,
                status=Status.ONE_SIDED,
                reason_codes=["MODEL_REASON"],
                evidence_spans=[span, span.model_copy(update={"start_char": 1})],
            ),
            JudgmentUnit(topic=Topic.INCOME, status=Status.INSUFFICIENT_OR_UNCERTAIN),
        ]
    )


async def test_baseline_builder_preserves_rows_and_checks_exact_spans():
    documents = ingest_pair(example_request())
    result = build_direct_baseline(
        baseline_judgment(documents),
        documents,
        [Topic.INCOME],
        source="live",
        provider="openai",
        model_id="fake",
        actual_model="fake-snapshot",
        prompt_version="fake-v0",
        latency_ms=12,
    )
    assert result.out_of_scope_count == 1
    assert result.unverified_evidence_count == 2
    verified, partial, empty = result.units
    assert verified.in_scope and verified.evidence_verified
    assert not partial.in_scope and not partial.evidence_verified
    assert partial.status == Status.ONE_SIDED
    assert partial.reason_codes == ["MODEL_REASON"]
    assert [span.verified for span in partial.evidence] == [True, False]
    assert partial.evidence[1].start_char == 1
    assert partial.evidence[1].quote == partial.evidence[0].quote
    assert empty.in_scope and not empty.evidence_verified


async def test_baseline_quotes_citing_claim_ids_are_checked_by_location_only():
    # V0 cites its own claim IDs in supports; only the exact location matters.
    documents = ingest_pair(example_request())
    judgment = baseline_judgment(documents)
    unit = judgment.units[0]
    unit.evidence_spans = [
        span.model_copy(update={"supports": ["A01.base_pay"]})
        for span in unit.evidence_spans
    ]
    judgment.units = [unit]
    result = build_direct_baseline(
        judgment,
        documents,
        [Topic.INCOME],
        source="live",
        provider="openai",
        model_id="fake",
        actual_model=None,
        prompt_version="fake-v0",
        latency_ms=1,
    )
    assert result.units[0].evidence_verified
    unit.evidence_spans[0] = unit.evidence_spans[0].model_copy(
        update={"quote": "Invented quote"}
    )
    result = build_direct_baseline(
        judgment,
        documents,
        [Topic.INCOME],
        source="live",
        provider="openai",
        model_id="fake",
        actual_model=None,
        prompt_version="fake-v0",
        latency_ms=1,
    )
    assert not result.units[0].evidence_verified


class BaselineTestProvider(OpenAIProvider):
    def __init__(self):
        super().__init__(
            ProviderConfig(provider="openai", model="fake", format_retries=1)
        )
        self.calls: list[str] = []
        self.direct_started = asyncio.Event()
        self.release_direct = asyncio.Event()
        self.hold_both = False
        self.direct_error: Exception | None = None
        self.extract_error: ProviderError | None = None

    async def extract(self, request, documents):
        self.calls.append("extract")
        if self.hold_both:
            await self.direct_started.wait()
        if self.extract_error:
            raise self.extract_error
        meta = ProviderMetadata(
            provider="openai",
            mode="live",
            model_id="fake",
            actual_model="fake-snapshot",
        )
        return ProviderResult(extract_local(request, documents), meta)

    async def direct_compare(self, request, documents):
        self.calls.append("direct")
        self.direct_started.set()
        if self.hold_both:
            await self.release_direct.wait()
        if self.direct_error:
            raise self.direct_error
        meta = ProviderMetadata(
            provider="openai",
            mode="live",
            model_id="fake",
            actual_model="fake-snapshot",
            prompt_version="fake-v0",
            latency_ms=24,
        )
        return JudgmentResult(baseline_judgment(documents), meta)


@pytest.mark.parametrize("selection", [None, "teaching"])
async def test_hosted_teaching_replays_and_original_live_flow(monkeypatch, selection):
    if selection is None:
        monkeypatch.delenv("MIGRANT_REPLAY_FILES", raising=False)
    else:
        monkeypatch.setenv("MIGRANT_REPLAY_FILES", selection)
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-only")
    provider = BaselineTestProvider()
    async with client(create_app(provider, hosted=True)) as http:
        options = (await http.get("/api/v1/options")).json()
        assert options["hosted"] and options["model_available"]
        assert len(options["replays"]) == 3 and not options["replay_warning"]
        local = example_request().model_dump(mode="json")
        assert (await http.post(COMPARE, json=local)).status_code == 200
        for replay in options["replays"]:
            saved = await http.get(
                "/api/v1/replay-example", params={"id": replay["id"]}
            )
            result = await http.post(
                COMPARE, json={**saved.json(), "direct_baseline": True}
            )
            assert result.json()["direct_baseline"]["source"] == "saved_replay"
        local.update(mode="live", cloud_consent=True)
        assert not provider.calls
        assert (await http.post(COMPARE, json=local)).status_code == 200
        assert provider.calls == ["extract"]


async def test_live_baseline_runs_concurrently_and_preserves_engine_and_quota(
    monkeypatch,
):
    monkeypatch.setenv("OPENAI_API_KEY", "unit-test-only")
    provider = BaselineTestProvider()
    body = example_request().model_dump(mode="json")
    body.update(mode="live", cloud_consent=True)
    async with client(create_app(provider, daily_requests=8)) as http:
        before = (await http.post(COMPARE, json=body)).json()
        assert before["direct_baseline"] is None
        provider.hold_both = True
        pending = asyncio.create_task(
            http.post(COMPARE, json={**body, "direct_baseline": True})
        )
        try:
            await asyncio.wait_for(provider.direct_started.wait(), timeout=2)
            concurrent = await http.post(COMPARE, json=body)
            assert concurrent.status_code == 429
        finally:
            provider.release_direct.set()
            response = await asyncio.wait_for(pending, timeout=2)
        assert response.status_code == 200
        after = response.json()
        for field in ["units", "summary_counts", "subtotal", "claims"]:
            assert after[field] == before[field]
        baseline = after["direct_baseline"]
        assert baseline["source"] == "live" and baseline["error_code"] is None
        assert baseline["actual_model"] == after["actual_model"] == "fake-snapshot"
        assert baseline["prompt_version"] == "fake-v0" and baseline["latency_ms"] == 24
        assert (
            await http.post(COMPARE, json={**body, "direct_baseline": True})
        ).status_code == 429
        assert (await http.post(COMPARE, json=body)).status_code == 200
        assert provider.calls == ["extract", "extract", "direct", "extract"]


@pytest.mark.parametrize(
    "code", ["timeout", "provider_invalid", "unknown_provider_code"]
)
async def test_live_direct_failure_is_isolated(monkeypatch, code):
    monkeypatch.setenv("OPENAI_API_KEY", "unit-test-only")
    provider = BaselineTestProvider()
    if code == "provider_invalid":
        with pytest.raises(ValidationError) as failure:
            ResearchJudgment.model_validate({"raw": "PRIVATE TEXT"})
        provider.direct_error = failure.value
    else:
        provider.direct_error = ProviderError(code)
    body = example_request().model_dump(mode="json")
    body.update(mode="live", cloud_consent=True, direct_baseline=True)
    async with client(create_app(provider)) as http:
        response = await http.post(COMPARE, json=body)
        assert response.status_code == 200
        assert len(response.json()["units"]) == 6
        baseline = response.json()["direct_baseline"]
        assert baseline["error_code"] == (
            "timeout" if code == "timeout" else "provider_invalid"
        )
        assert baseline["units"] == []
        assert "PRIVATE TEXT" not in response.text
        provider.extract_error = ProviderError("provider_incomplete")
        failed = await http.post(COMPARE, json=body)
        assert failed.status_code == 502
        assert failed.json()["code"] == "provider_incomplete"


@pytest.mark.parametrize("has_baseline", [False, True])
async def test_saved_direct_baseline_respects_opt_in_and_replay_binding(has_baseline):
    request = example_request()
    documents = ingest_pair(request)
    saved = (
        ReplayDirectBaseline(
            judgment=baseline_judgment(documents),
            provider="openai",
            model_id="fake",
            actual_model="fake-snapshot",
            prompt_version="saved-v0",
            latency_ms=43,
        )
        if has_baseline
        else None
    )
    replay = ReplayBundle(
        topics=request.topics,
        document_hashes=[doc.sha256 for doc in documents],
        documents=request.documents,
        extraction=extract_local(request, documents),
        provenance=ReplayProvenance(
            provider="openai",
            prompt_version="saved-extract",
            source_kind="live_run",
            source_id="openai-response:fake",
            publishable_demo=True,
        ),
        direct_baseline=saved,
    )
    if has_baseline:
        with pytest.raises(ValidationError, match="exact source metadata"):
            ReplayBundle.model_validate(
                {**replay.model_dump(), "provenance": None, "documents": None}
            )
    async with client(create_app(replay=replay)) as http:
        options = (await http.get("/api/v1/options")).json()
        assert options["replay_has_baseline"] is has_baseline
        body = (await http.get("/api/v1/replay-example")).json()
        before = (await http.post(COMPARE, json=body)).json()
        assert before["direct_baseline"] is None
        body["direct_baseline"] = True
        after = (await http.post(COMPARE, json=body)).json()
        assert after["units"] == before["units"]
        result = after["direct_baseline"]
        if has_baseline:
            assert result["source"] == "saved_replay"
            assert result["prompt_version"] == "saved-v0" and result["latency_ms"] == 43
        else:
            assert result is None
        body["documents"][0]["language"] = "mixed"
        mismatch = await http.post(COMPARE, json=body)
        assert mismatch.status_code == 503
        assert mismatch.json()["code"] == "fixture_unavailable"


async def test_eval_summary_requires_formal_well_formed_counters(monkeypatch, tmp_path):
    path = tmp_path / "score.json"
    monkeypatch.setenv("MIGRANT_EVAL_SUMMARY_FILE", str(path))
    from eval.scoring import score

    metrics = score([], [])
    report = {
        "scoring_status": "human_adjudicated_primary",
        "gold_sha256": "a" * 64,
        "run_id": "test",
        "variants": {v: metrics for v in ["v0", "v1", "v2"]},
    }
    async with client(create_app()) as http:
        for status in ["exploratory", "human_adjudicated_primary"]:
            report["scoring_status"] = status
            path.write_text(json.dumps(report))
            result = (await http.get("/api/v1/evaluation-summary")).json()
            assert result["available"] is (status == "human_adjudicated_primary")
        path.write_text("[]")
        assert (await http.get("/api/v1/evaluation-summary")).json()[
            "available"
        ] is False
        report["variants"]["v0"]["metrics"]["accuracy"]["value"] = 0.99
        path.write_text(json.dumps(report))
        assert (await http.get("/api/v1/evaluation-summary")).json()[
            "available"
        ] is False


@pytest.mark.parametrize("contents", [None, "{invalid", "[]", "{}"])
async def test_optional_invalid_replay_preserves_local_comparison(
    monkeypatch, tmp_path, contents
):
    path = tmp_path / "private-replay.json"
    if contents is not None:
        path.write_text(contents)
    monkeypatch.setenv("MIGRANT_REPLAY_FILE", str(path))
    async with client(create_app()) as http:
        options = (await http.get("/api/v1/options")).json()
        assert options["replay_available"] is False
        assert options["replay_warning"] == "replay_configuration_unavailable"
        assert str(path) not in json.dumps(options)
        assert (
            await http.post(COMPARE, json=example_request().model_dump(mode="json"))
        ).status_code == 200


def demo_replay(scenario_id, *, has_baseline=False):
    request = next(
        item["request"] for item in example_scenarios() if item["id"] == scenario_id
    )
    documents = ingest_pair(request)
    return ReplayBundle(
        scenario_id=scenario_id,
        topics=request.topics,
        document_hashes=[doc.sha256 for doc in documents],
        documents=request.documents,
        extraction=extract_local(request, documents),
        provenance=ReplayProvenance(
            provider="openai",
            model_id=f"fake-{scenario_id}",
            actual_model=f"fake-{scenario_id}-snapshot",
            prompt_version="saved-extract",
            source_kind="live_run",
            source_id="private-source-id",
            publishable_demo=True,
        ),
        direct_baseline=ReplayDirectBaseline(
            judgment=baseline_judgment(documents),
            provider="openai",
            model_id=f"fake-{scenario_id}",
            actual_model=f"fake-{scenario_id}-snapshot",
            prompt_version=f"saved-v0-{scenario_id}",
            latency_ms=42,
        )
        if has_baseline
        else None,
    )


def write_demo_replay(path, bundle):
    exclude = {"scenario_id"} if bundle.scenario_id is None else None
    path.write_text(bundle.model_dump_json(exclude=exclude), encoding="utf-8")
    return str(path)


async def test_multiple_saved_replays_keep_legacy_first_and_match_each_request(
    monkeypatch, tmp_path
):
    standard = demo_replay("standard", has_baseline=True)
    phased = demo_replay("phased")
    defensive = demo_replay("defensive", has_baseline=True)
    defensive.scenario_id = None  # A captured bundle from before scenario IDs existed.
    monkeypatch.setenv(
        "MIGRANT_REPLAY_FILE", write_demo_replay(tmp_path / "standard.json", standard)
    )
    monkeypatch.setenv(
        "MIGRANT_REPLAY_FILES",
        os.pathsep.join(
            [
                write_demo_replay(tmp_path / "phased.json", phased),
                write_demo_replay(tmp_path / "defensive.json", defensive),
            ]
        ),
    )
    async with client(create_app()) as http:
        options_response = await http.get("/api/v1/options")
        options = options_response.json()
        assert options["replay_available"] and options["replay_has_baseline"]
        assert options["replay_warning"] is None
        assert options["replays"] == [
            {
                "id": replay_id,
                "scenario_id": bundle.scenario_id,
                "name_en": name_en,
                "name_zh": name_zh,
                "has_baseline": bundle.direct_baseline is not None,
                **bundle.provenance.model_dump(
                    exclude={"source_id", "publishable_demo"}
                ),
            }
            for replay_id, bundle, name_en, name_zh in [
                ("standard", standard, "Standard comparison", "標準綜合案例"),
                ("phased", phased, "Phases and probation", "分期條件與試用期"),
                ("replay-3", defensive, "Saved AI replay 3", "已封存 AI 回放 3"),
            ]
        ]
        assert options["replay_metadata"] == standard.provenance.model_dump(
            exclude={"source_id", "publishable_demo"}
        )
        for private in (str(tmp_path), "documents", "extraction", "private-source-id"):
            assert private not in options_response.text

        endpoint = "/api/v1/replay-example"
        default = await http.get(endpoint)
        assert (
            default.json()
            == (await http.get(endpoint, params={"id": "standard"})).json()
        )
        unknown = await http.get(endpoint, params={"id": "unknown"})
        assert (
            unknown.status_code == 503
            and unknown.json()["code"] == "fixture_unavailable"
        )
        invalid = await http.get(endpoint, params={"id": "../standard.json"})
        assert invalid.status_code == 422 and invalid.json()["code"] == "invalid_input"

        for replay_id, bundle in [
            ("standard", standard),
            ("phased", phased),
            ("replay-3", defensive),
        ]:
            example = await http.get(endpoint, params={"id": replay_id})
            assert example.status_code == 200
            body = example.json()
            assert body["documents"] == [
                document.model_dump(mode="json") for document in bundle.documents
            ]
            assert body["topics"] == bundle.topics
            assert body["mode"] == "fixture_replay" and body["direct_baseline"] is False
            body["direct_baseline"] = True
            comparison = await http.post(COMPARE, json=body)
            assert comparison.status_code == 200
            result = comparison.json()
            assert result["actual_model"] == bundle.provenance.actual_model
            baseline = result["direct_baseline"]
            if bundle.direct_baseline:
                assert (
                    baseline["prompt_version"] == bundle.direct_baseline.prompt_version
                )
            else:
                assert baseline is None
            body["documents"][0]["text"] += " Edited."
            edited = await http.post(COMPARE, json=body)
            assert (
                edited.status_code == 503
                and edited.json()["code"] == "fixture_unavailable"
            )


async def test_replay_config_isolates_invalid_files_and_keeps_first_duplicate(
    monkeypatch, tmp_path
):
    first = demo_replay("standard")
    duplicate = demo_replay("standard", has_baseline=True)
    duplicate.scenario_id = "duplicate"
    private = demo_replay("phased")
    private.provenance.publishable_demo = False
    defensive = demo_replay("defensive")
    incoherent = demo_replay("phased")
    incoherent.topics = [Topic.ACCOMMODATION]
    incoherent.provenance.source_kind = "codex_extraction"
    oversized = tmp_path / "oversized.json"
    oversized.write_bytes(b" " * 5_000_001)
    monkeypatch.setenv("MIGRANT_REPLAY_FILE", str(tmp_path / "missing.json"))
    monkeypatch.setenv(
        "MIGRANT_REPLAY_FILES",
        os.pathsep.join(
            [
                write_demo_replay(tmp_path / "private.json", private),
                write_demo_replay(tmp_path / "first.json", first),
                write_demo_replay(tmp_path / "duplicate.json", duplicate),
                write_demo_replay(tmp_path / "incoherent.json", incoherent),
                str(oversized),
                "relative.json",
                write_demo_replay(tmp_path / "defensive.json", defensive),
            ]
        ),
    )
    async with client(create_app()) as http:
        options = (await http.get("/api/v1/options")).json()
        assert options["replay_warning"] == "replay_configuration_unavailable"
        assert [replay["id"] for replay in options["replays"]] == [
            "standard",
            "defensive",
        ]
        assert options["replay_has_baseline"] is False
        default = (await http.get("/api/v1/replay-example")).json()
        assert default["documents"][0]["text"] == first.documents[0].text
        for private_id in ("phased", "duplicate"):
            result = await http.get("/api/v1/replay-example", params={"id": private_id})
            assert result.json()["code"] == "fixture_unavailable"
        result = await http.post(COMPARE, json={**default, "direct_baseline": True})
        assert result.status_code == 200 and result.json()["direct_baseline"] is None


async def test_replay_binding_distinguishes_scope_and_topics_for_identical_text(
    monkeypatch, tmp_path
):
    standard = demo_replay("standard")
    scoped = standard.model_copy(deep=True)
    scoped.scenario_id = "other-scope"
    scoped.documents[0].scope = "full"
    scoped.provenance.model_id = "fake-other-scope"
    scoped.provenance.actual_model = None
    focused = scoped.model_copy(deep=True)
    focused.scenario_id = "other-topics"
    focused.topics = [Topic.INCOME]
    focused.provenance.model_id = "fake-other-topics"
    monkeypatch.delenv("MIGRANT_REPLAY_FILE", raising=False)
    monkeypatch.setenv(
        "MIGRANT_REPLAY_FILES",
        os.pathsep.join(
            write_demo_replay(tmp_path / f"{bundle.scenario_id}.json", bundle)
            for bundle in (standard, scoped, focused)
        ),
    )
    async with client(create_app()) as http:
        options = (await http.get("/api/v1/options")).json()
        assert options["replay_warning"] is None
        for bundle in (scoped, focused):
            example = await http.get(
                "/api/v1/replay-example", params={"id": bundle.scenario_id}
            )
            result = await http.post(COMPARE, json=example.json())
            assert result.status_code == 200
            assert result.json()["model_id"] == bundle.provenance.model_id


@pytest.mark.parametrize(
    "scenario_ids",
    [("standard", "standard", "custom"), ("replay-2", None, "custom")],
)
async def test_replay_public_ids_stay_unique(monkeypatch, tmp_path, scenario_ids):
    paths = []
    for name, scenario_id in zip(
        ("standard", "phased", "defensive"), scenario_ids, strict=True
    ):
        bundle = demo_replay(name)
        bundle.scenario_id = scenario_id
        paths.append(write_demo_replay(tmp_path / f"{name}.json", bundle))
    monkeypatch.delenv("MIGRANT_REPLAY_FILE", raising=False)
    monkeypatch.setenv("MIGRANT_REPLAY_FILES", os.pathsep.join(paths))
    async with client(create_app()) as http:
        options = (await http.get("/api/v1/options")).json()
        assert options["replay_warning"] is None
        assert [replay["id"] for replay in options["replays"]] == [
            "replay-1",
            "replay-2",
            "custom",
        ]


@pytest.mark.parametrize(
    ("key", "switch", "enabled"),
    [
        (None, None, False),
        ("   ", None, False),
        ("test-key-only", None, True),
        ("test-key-only", "openai", True),
        ("test-key-only", "disabled", False),
        ("test-key-only", " Disabled ", False),
    ],
)
async def test_hosted_entry_fixes_model_and_follows_key(monkeypatch, key, switch, enabled):
    import vercel_app

    for name, value in (("OPENAI_API_KEY", key), ("MIGRANT_PROVIDER", switch)):
        if value is None:
            monkeypatch.delenv(name, raising=False)
        else:
            monkeypatch.setenv(name, value)
    monkeypatch.setenv("OPENAI_MODEL", "ignored-model")
    monkeypatch.setenv("OPENAI_REASONING_EFFORT", "ignored")
    config = vercel_app.hosted_config()
    assert config.model == "gpt-6.2-sol"
    assert config.reasoning_effort == "medium"
    assert config.timeout_seconds == 100
    assert config.provider == ("openai" if enabled else "disabled")
    app = create_app(vercel_app.OpenAIProvider(config), hosted=True)
    async with client(app) as http:
        options = (await http.get("/api/v1/options")).json()
    assert options["hosted"] and options["model_available"] is enabled


async def test_hosted_cloud_runs_concurrently_without_daily_cap(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "unit-test-only")
    request = example_request()
    raw = extract_local(request, ingest_pair(request)).model_dump_json()
    started = 0
    both_started = asyncio.Event()
    release = asyncio.Event()

    async def handle(req):
        nonlocal started
        started += 1
        if started >= 2:
            both_started.set()
        if started <= 2:
            await release.wait()
        return httpx.Response(
            200,
            json={
                "status": "completed",
                "model": "test-model-1",
                "output": [
                    {
                        "type": "message",
                        "content": [{"type": "output_text", "text": raw}],
                    },
                ],
            },
        )

    provider = OpenAIProvider(
        ProviderConfig(provider="openai", model="test-model-1"),
        transport=httpx.MockTransport(handle),
    )
    app = create_app(provider, daily_requests=1, hosted=True, cloud_limits=False)
    body = request.model_copy(
        update={"mode": "live", "cloud_consent": True}
    ).model_dump(mode="json")
    async with client(app) as http:
        assert (
            await http.post(COMPARE, json={**body, "cloud_consent": False})
        ).status_code == 422
        first = asyncio.create_task(http.post(COMPARE, json=body))
        second = asyncio.create_task(http.post(COMPARE, json=body))
        await asyncio.wait_for(both_started.wait(), 3)
        release.set()
        assert (await first).status_code == 200
        assert (await second).status_code == 200
        for _ in range(3):
            assert (await http.post(COMPARE, json=body)).status_code == 200
    assert started == 5


@pytest.mark.parametrize(("installed", "hosted", "available"), [
    (True, False, True),
    (False, False, False),
    (True, True, False),
])
async def test_local_codex_cli_provider_is_opt_in_and_local_only(
    monkeypatch, installed, hosted, available
):
    import shutil

    monkeypatch.setenv("MIGRANT_PROVIDER", "codex_cli")
    monkeypatch.setenv("CODEX_MODEL", "codex-test-model")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr(
        shutil, "which", lambda name: "/usr/bin/codex" if installed else None
    )
    async with client(create_app(hosted=hosted)) as http:
        options = (await http.get("/api/v1/options")).json()
    assert options["model_available"] is available
