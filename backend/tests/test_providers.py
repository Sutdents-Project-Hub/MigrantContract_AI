"""Synthetic mock transport/replay tests. Never contacts an AI provider."""

import asyncio
import json
from pathlib import Path

import httpx
import pytest

from app.ingest import ingest_pair
from app.models import CompareRequest, Extraction
from app.providers import FixtureProvider, OpenAIProvider, ProviderConfig, ProviderError
from app.providers.codex_cli import CodexCLIProvider
from app.providers.prompts import DIRECT, EXTRACT, STRUCTURED, strict_schema


def request():
    return CompareRequest(
        same_job=True,
        documents=[
            {
                "role": "advertisement",
                "text": "Fictional: NT$34,000 monthly base pay.",
                "language": "en",
                "scope": "full",
            },
            {
                "role": "contract",
                "text": "虛構：每月基本薪資新臺幣33,000元。",
                "language": "zh-TW",
                "scope": "full",
            },
        ],
    )


def envelope(output=None, **kwargs):
    return {
        "status": "completed",
        "model": "fixed-response-model",
        "id": "response-mock",
        "usage": {"input_tokens": 12, "output_tokens": 6},
        "output": [
            {
                "type": "message",
                "content": [
                    {
                        "type": "output_text",
                        "text": json.dumps(
                            output
                            if output is not None
                            else {"claims": [], "reviews": []}
                        ),
                    }
                ],
            }
        ],
        **kwargs,
    }


def provider(handler, retries=0):
    return OpenAIProvider(
        ProviderConfig(
            provider="openai", model="explicit-test-model", format_retries=retries
        ),
        api_key="synthetic-placeholder",
        transport=httpx.MockTransport(handler),
    )


def test_default_is_disabled_without_request():
    def fail(_):
        pytest.fail("Disabled provider made a request")

    p = OpenAIProvider(
        ProviderConfig(),
        api_key="synthetic-placeholder",
        transport=httpx.MockTransport(fail),
    )
    with pytest.raises(ProviderError, match="provider_unavailable"):
        asyncio.run(p.extract(request(), ingest_pair(request())))


def test_responses_request_strict_no_tools_storage_or_redirect():
    def handler(req):
        body = json.loads(req.content)
        assert str(req.url) == "https://api.openai.com/v1/responses"
        assert body["store"] is False and body["tools"] == []
        assert body["text"]["format"]["strict"] is True
        assert body["text"]["format"]["schema"]["additionalProperties"] is False
        assert "Fictional" in body["input"] and "虛構" in body["input"]
        assert "temperature" not in body and "seed" not in body
        return httpx.Response(200, json=envelope())

    result = asyncio.run(provider(handler).extract(request(), ingest_pair(request())))
    assert result.metadata.actual_model == "fixed-response-model"
    assert result.metadata.input_tokens == 12 and result.metadata.cost is None
    assert result.metadata.prompt_hash and result.metadata.schema_hash


@pytest.mark.parametrize(
    "status,code",
    [
        (429, "rate_limited"),
        (401, "provider_unavailable"),
        (500, "provider_unavailable"),
    ],
)
def test_transport_failure_no_retry_or_vendor_text(status, code):
    calls = []

    def handler(req):
        calls.append(req)
        return httpx.Response(status, json={"error": "SECRET document content"})

    with pytest.raises(ProviderError) as error:
        asyncio.run(
            provider(handler, retries=1).extract(request(), ingest_pair(request()))
        )
    assert str(error.value) == code and "SECRET" not in str(error.value)
    assert len(calls) == 1


def test_format_retry_opt_in_is_bounded_and_accounts_usage():
    calls = []

    def handler(req):
        calls.append(req)
        return httpx.Response(
            200, json=envelope({"unexpected": True} if len(calls) == 1 else None)
        )

    result = asyncio.run(
        provider(handler, retries=1).extract(request(), ingest_pair(request()))
    )
    assert len(calls) == 2 and result.metadata.retries == 1
    assert result.metadata.input_tokens == 24


@pytest.mark.parametrize(
    "response,code",
    [
        (envelope(status="incomplete"), "provider_incomplete"),
        (
            {
                **envelope(),
                "output": [
                    {
                        "type": "message",
                        "content": [{"type": "refusal", "refusal": "secret"}],
                    }
                ],
            },
            "provider_refused",
        ),
    ],
)
def test_incomplete_or_refusal_is_not_repaired(response, code):
    calls = []

    def handler(req):
        calls.append(req)
        return httpx.Response(200, json=response)

    with pytest.raises(ProviderError, match=code):
        asyncio.run(
            provider(handler, retries=1).extract(request(), ingest_pair(request()))
        )
    assert len(calls) == 1


def test_v0_v1_both_receive_full_documents_and_shared_raw_extraction():
    bodies = []

    def handler(req):
        bodies.append(json.loads(req.content))
        return httpx.Response(200, json=envelope({"units": []}))

    p = provider(handler)
    req = request()
    docs = ingest_pair(req)
    extraction = Extraction(claims=[], reviews=[])
    asyncio.run(p.direct_compare(req, docs))
    asyncio.run(p.judge_structured(req, docs, extraction))
    a, b = (json.loads(body["input"]) for body in bodies)
    assert a["documents"] == b["documents"]
    assert a["topics"] == b["topics"]
    assert b["shared_raw_extraction"] == extraction.model_dump(mode="json")
    for status in (
        "CONSISTENT",
        "COMPARABLE_DIFFERENCE",
        "NOT_DIRECTLY_COMPARABLE",
        "ONE_SIDED",
        "INSUFFICIENT_OR_UNCERTAIN",
    ):
        assert status in DIRECT and status in STRUCTURED and status in EXTRACT


def test_fixture_is_explicit_replay_and_copied():
    extraction = Extraction(claims=[], reviews=[])
    p = FixtureProvider(extraction)
    result = asyncio.run(p.extract(request(), ingest_pair(request())))
    assert result.metadata.mode == "fixture_replay" and result.metadata.model_id is None
    assert result.extraction is not extraction
    with pytest.raises(ProviderError, match="fixture_unavailable"):
        asyncio.run(p.direct_compare(request(), ingest_pair(request())))


def test_strict_schema_all_object_properties_required_without_defaults():
    def walk(value):
        if isinstance(value, dict):
            assert "default" not in value
            if value.get("type") == "object":
                assert value["additionalProperties"] is False
                assert set(value["required"]) == set(value["properties"])
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)

    walk(strict_schema(Extraction))


def test_codex_requires_synthetic_and_hardened_supported_command():
    with pytest.raises(ProviderError, match="synthetic_only_required"):
        CodexCLIProvider()
    p = CodexCLIProvider(
        synthetic_only=True,
        config=ProviderConfig(provider="codex_cli", model="gpt-6.2-sol"),
        effort="medium",
    )
    args = p.command(
        Path("/tmp/example"), Path("/tmp/schema.json"), Path("/tmp/output.json")
    )
    assert args[-1] == "-"
    for flag in (
        "--ignore-user-config",
        "--ignore-rules",
        "--ephemeral",
        "--skip-git-repo-check",
    ):
        assert flag in args
    assert args[args.index("--model") + 1] == "gpt-6.2-sol"
    assert args[args.index("--sandbox") + 1] == "read-only"
    assert 'model_reasoning_effort="medium"' in args
    assert "project_doc_max_bytes=0" in args


def test_bad_json_default_does_not_retry_and_retains_error_metadata():
    calls = []

    def handler(req):
        calls.append(req)
        return httpx.Response(
            200,
            json={
                **envelope(),
                "output": [
                    {
                        "type": "message",
                        "content": [
                            {
                                "type": "output_text",
                                "text": "raw invalid private-looking text",
                            }
                        ],
                    }
                ],
            },
        )

    with pytest.raises(ProviderError, match="provider_invalid") as error:
        asyncio.run(provider(handler).extract(request(), ingest_pair(request())))
    assert len(calls) == 1
    assert error.value.metadata.input_tokens == 12
    assert error.value.metadata.error_type == "provider_invalid"


def test_timeout_is_safe_and_no_retry():
    calls = []

    def handler(req):
        calls.append(req)
        raise httpx.ReadTimeout("secret vendor diagnostic", request=req)

    with pytest.raises(ProviderError, match="timeout") as error:
        asyncio.run(
            provider(handler, retries=1).extract(request(), ingest_pair(request()))
        )
    assert str(error.value) == "timeout"
    assert len(calls) == 1


def test_exact_quote_resolution_rebuilds_unique_offset_and_preserves_raw():
    from app.providers.openai import resolve_quotes

    req = request()
    docs = ingest_pair(req)
    quote = docs[0].paragraphs[0].text
    evidence = {"document_id": "A", "paragraph_id": "A01", "quote": quote}
    raw = {"claims": [{"evidence_spans": [evidence]}]}
    resolved = resolve_quotes(raw, docs)
    assert resolved["claims"][0]["evidence_spans"][0]["start_char"] == 0
    evidence.update(start_char=999, end_char=1000)
    resolved = resolve_quotes(raw, docs)
    assert resolved["claims"][0]["evidence_spans"][0]["start_char"] == 0
    assert evidence["start_char"] == 999


def test_codex_mock_subprocess_uses_stdin_and_removes_temp_files(monkeypatch):
    captured = {}

    class FakeProcess:
        returncode = 0

        async def communicate(self, data):
            captured["input"] = data.decode("utf-8")
            captured["output"].write_text(
                json.dumps({"claims": [], "reviews": []}), encoding="utf-8"
            )
            return None, None

    async def fake_spawn(*args, **kwargs):
        captured["args"] = args
        captured["cwd"] = Path(kwargs["cwd"])
        captured["output"] = Path(args[args.index("--output-last-message") + 1])
        assert "Fictional" not in str(args)
        assert captured["cwd"].name.startswith("migrant-synthetic-")
        return FakeProcess()

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_spawn)
    result = asyncio.run(
        CodexCLIProvider(
            synthetic_only=True,
            config=ProviderConfig(provider="codex_cli", model="gpt-6.2-sol"),
            effort="medium",
        ).extract(request(), ingest_pair(request()))
    )
    assert result.metadata.provider == "codex_cli"
    assert "Fictional" in captured["input"]
    assert not captured["cwd"].exists()
