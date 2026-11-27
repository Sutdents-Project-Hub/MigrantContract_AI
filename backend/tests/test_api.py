import asyncio
import json

import httpx
import pytest

from app.example import example_request
from app.ingest import ingest_pair
from app.local_extract import extract_local
from app.main import ReplayBundle, create_app
from app.models import MAX_PAYLOAD_BYTES
from app.providers import OpenAIProvider, ProviderConfig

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
        assert (await http.get("/api/v1/options")).json() == {"model_available": False}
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
        (lambda body: body.update(mode="live"), 422, "cloud_consent_required"),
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
        assert (await http.get("/api/v1/options")).json() == {"model_available": True}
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
