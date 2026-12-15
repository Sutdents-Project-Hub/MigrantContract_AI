"""Local ASGI tests with fictional inputs and intercepted OpenAI HTTP requests."""

import asyncio
import json
import logging

import httpx
import pytest

from app.example import example_request
from app.ingest import ingest_pair
from app.local_extract import extract_local
from app.main import create_app
from app.replay import ReplayBundle, ReplayProvenance

pytestmark = pytest.mark.asyncio
ORIGIN = "http://127.0.0.1:49152"
SESSION = "/api/v1/desktop-session"
OPTIONS = "/api/v1/options"
COMPARE = "/api/v1/compare"
HEADER = "X-Migrant-Session"
MODELS = ["gpt-5.4-mini", "gpt-5.4", "gpt-6.2-sol"]
KEY = "sk-" + "TEST_only-0" * 3
SETTINGS = {"api_key": KEY, "model": MODELS[0]}
LOCAL = example_request().model_dump(mode="json")
LIVE = {**LOCAL, "mode": "live", "cloud_consent": True}


def client(**kwargs):
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=create_app(**kwargs)),
        base_url=ORIGIN,
    )


def unavailable(response):
    assert response.status_code == 503
    assert response.json()["code"] == "provider_unavailable"
    assert response.headers["cache-control"] == "no-store"
    assert KEY not in response.text


async def configure(http, **updates):
    settings = {**SETTINGS, **updates}
    response = await http.post(SESSION, json=settings, headers={"Origin": ORIGIN})
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert settings["api_key"] not in response.text
    token = response.json()["token"]
    assert token and response.json() == {"token": token, "model": settings["model"]}
    return {"Origin": ORIGIN, HEADER: token}


@pytest.fixture(autouse=True)
def calls(monkeypatch):
    requests = []

    async def intercept(self, request):
        requests.append(request)
        body = json.loads(request.content)
        if body["text"]["format"]["name"] == "Extraction":
            example = example_request()
            output = extract_local(example, ingest_pair(example)).model_dump_json()
        else:
            output = '{"units":[]}'
        return httpx.Response(
            200,
            json={
                "status": "completed",
                "model": body["model"],
                "output": [
                    {
                        "type": "message",
                        "content": [{"type": "output_text", "text": output}],
                    }
                ],
            },
        )

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", intercept)
    return requests


async def test_desktop_only_and_environment_isolation(monkeypatch, calls):
    monkeypatch.setenv("MIGRANT_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_MODEL", "env-model")
    monkeypatch.setenv("OPENAI_API_KEY", "env-placeholder")
    async with client() as http:
        options = (await http.get(OPTIONS)).json()
        assert "desktop_models" not in options and options["model_available"]
        assert (await http.post(SESSION, json=SETTINGS)).status_code == 404
        assert (await http.delete(SESSION)).status_code == 404

    monkeypatch.setenv("MIGRANT_OPENAI_DAILY_REQUESTS", "invalid")
    monkeypatch.setenv("MIGRANT_PROVIDER_TIMEOUT_SECONDS", "invalid")
    monkeypatch.setattr("app.main.load_replays", lambda: pytest.fail("read env replay"))
    async with client(desktop=True) as http:
        options = (await http.get(OPTIONS)).json()
        assert options["desktop_models"] == MODELS
        assert not options["model_available"] and not options["replays"]
        assert options["replay_warning"] is None
        unavailable(await http.post(COMPARE, json=LIVE, headers={"Origin": ORIGIN}))
        headers = await configure(http)
        assert (await http.get(OPTIONS)).json() == options
        schema = await http.get("/openapi.json")
        for secret in (SESSION, "api_key", KEY, headers[HEADER], "env-placeholder"):
            assert secret not in schema.text
        assert (await http.post(COMPARE, json=LOCAL)).status_code == 200
        assert not calls
        response = await http.post(COMPARE, json=LIVE, headers=headers)
        assert response.status_code == 200 and response.json()["mode"] == "live"
        assert response.json()["actual_model"] == MODELS[0]
        assert len(calls) == 1
        assert calls[0].headers["authorization"] == f"Bearer {KEY}"
        assert KEY not in response.text and KEY.encode() not in calls[0].content
        assert HEADER not in calls[0].headers


async def test_desktop_uses_injected_replay_with_exact_binding(calls):
    request = example_request()
    docs = ingest_pair(request)
    bundle = ReplayBundle(
        scenario_id="standard",
        topics=request.topics,
        document_hashes=[d.sha256 for d in docs],
        documents=request.documents,
        extraction=extract_local(request, docs),
        provenance=ReplayProvenance(
            provider="openai",
            prompt_version="mock",
            source_kind="live_run",
            source_id="mock-source",
            publishable_demo=True,
        ),
    )
    async with client(desktop=True, desktop_replays=[bundle]) as http:
        options = (await http.get(OPTIONS)).json()
        assert [item["id"] for item in options["replays"]] == ["standard"]
        assert options["replay_warning"] is None
        body = (await http.get("/api/v1/replay-example?id=standard")).json()
        response = await http.post(COMPARE, json=body)
        assert (
            response.status_code == 200 and response.json()["mode"] == "fixture_replay"
        )
        body["documents"][0]["text"] += " changed"
        response = await http.post(COMPARE, json=body)
        assert response.json()["code"] == "fixture_unavailable"
    async with client(desktop_replays=[bundle]) as http:
        assert not (await http.get(OPTIONS)).json()["replays"]
    assert not calls


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Origin": "null"},
        {"Origin": "https://127.0.0.1:49152"},
        {"Origin": ORIGIN + "/"},
        {"Origin": "http://127.0.0.1:49153"},
        {"Origin": "http://localhost:49152", "Host": "localhost:49152"},
        {"Origin": "http://127.0.0.1.evil:123", "Host": "127.0.0.1.evil:123"},
        {"Origin": "http://127.0.0.1", "Host": "127.0.0.1"},
        {"Origin": "http://127.0.0.1:65536", "Host": "127.0.0.1:65536"},
        [("Origin", ORIGIN), ("Origin", ORIGIN)],
        [("Origin", ORIGIN), ("Host", ORIGIN[7:]), ("Host", "other")],
    ],
)
async def test_origin_and_host_required_for_session_and_live(headers, calls):
    async with client(desktop=True) as http:
        good = await configure(http)
        unavailable(await http.post(SESSION, json=SETTINGS, headers=headers))
        bad = httpx.Headers(headers)
        bad[HEADER] = good[HEADER]
        unavailable(await http.post(COMPARE, json=LIVE, headers=bad))
        unavailable(await http.delete(SESSION, headers=bad))
        assert (await http.delete(SESSION, headers=good)).status_code == 204
    assert not calls


@pytest.mark.parametrize(
    "changes",
    [
        {"api_key": "sk-" + "x" * 16},
        {"api_key": "sk-" + "x" * 510},
        {"api_key": KEY + "\n"},
        {"api_key": KEY + "é"},
        {"api_key": " " + KEY},
        {"api_key": "x" * 30},
        {"api_key": None},
        {"model": ["gpt-5.4"]},
        {"model": "gpt-5.4 "},
        {"model": "other"},
        {"base_url": "https://example.invalid"},
    ],
)
async def test_invalid_settings_preserve_previous_session(changes, calls, caplog):
    caplog.set_level(logging.DEBUG)
    async with client(desktop=True) as http:
        good = await configure(http)
        response = await http.post(
            SESSION, json={**SETTINGS, **changes}, headers={"Origin": ORIGIN}
        )
        unavailable(response)
        assert (await http.delete(SESSION, headers=good)).status_code == 204
    assert not calls and KEY not in caplog.text and good[HEADER] not in caplog.text


async def test_malformed_or_oversize_settings_and_delete_body(calls, caplog):
    caplog.set_level(logging.DEBUG)
    async with client(desktop=True) as http:
        valid = json.dumps(SETTINGS).encode()
        for content in (
            valid[:-1],
            valid + b"\xff",
            valid[:-1] + b',"model":"gpt-5.4"}',
            b"[" * 1500 + valid + b"]" * 1500,
            b" " * 4096 + valid,
            b"[]",
            b"{}",
        ):
            unavailable(
                await http.post(
                    SESSION,
                    content=content,
                    headers={"Origin": ORIGIN, "Content-Type": "application/json"},
                )
            )
        unavailable(
            await http.post(
                SESSION,
                content=valid,
                headers={"Origin": ORIGIN, "Content-Type": "text/plain"},
            )
        )
        headers = await configure(http)
        unavailable(await http.request("DELETE", SESSION, json={}, headers=headers))
        unavailable(await http.delete(SESSION, headers={"Origin": ORIGIN}))
        duplicate = [*headers.items(), (HEADER, headers[HEADER])]
        unavailable(await http.delete(SESSION, headers=duplicate))
        unavailable(await http.post(COMPARE, json=LIVE, headers=duplicate))
        response = await http.delete(SESSION, headers=headers)
        assert response.status_code == 204 and not response.content
        unavailable(await http.delete(SESSION, headers=headers))
        unavailable(await http.post(COMPARE, json=LIVE, headers=headers))
    assert not calls and KEY not in caplog.text and headers[HEADER] not in caplog.text


async def test_replacement_consent_and_v0_quota(calls):
    async with client(desktop=True, daily_requests=2) as http:
        old = await configure(http, api_key="sk-" + "A" * 17, model=MODELS[1])
        key = "sk-" + "B" * 509
        new = await configure(http, api_key=key, model=MODELS[2])
        assert old != new
        unavailable(await http.delete(SESSION, headers=old))
        unavailable(await http.post(COMPARE, headers=old, json=LIVE))
        unavailable(await http.post(COMPARE, headers={"Origin": ORIGIN}, json=LIVE))
        body = {**LIVE, "direct_baseline": True}
        for field, code in (
            ("cloud_consent", "cloud_consent_required"),
            ("same_job", "scope_not_confirmed"),
        ):
            response = await http.post(
                COMPARE, headers=new, json={**body, field: False}
            )
            assert response.status_code == 422 and response.json()["code"] == code
        assert not calls
        response = await http.post(COMPARE, headers=new, json=body)
        assert response.status_code == 200
        assert response.json()["direct_baseline"]["actual_model"] == MODELS[2]
        assert len(calls) == 2
        for request in calls:
            assert request.headers["authorization"] == f"Bearer {key}"
            assert json.loads(request.content)["model"] == MODELS[2]
        fresh = await configure(http)
        assert (await http.post(COMPARE, headers=fresh, json=LIVE)).status_code == 429
        assert len(calls) == 2


async def test_provider_error_does_not_expose_key(monkeypatch, caplog):
    caplog.set_level(logging.DEBUG)

    async def reject(self, request):
        return httpx.Response(401, json={"error": request.headers["authorization"]})

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", reject)
    async with client(desktop=True) as http:
        headers = await configure(http)
        response = await http.post(COMPARE, json=LIVE, headers=headers)
        unavailable(response)
        assert headers[HEADER] not in response.text
    assert KEY not in caplog.text and headers[HEADER] not in caplog.text


async def test_in_flight_comparison_keeps_its_provider_and_blocks_overlap(monkeypatch):
    entered = asyncio.Event()
    release = asyncio.Event()
    intercept = httpx.AsyncHTTPTransport.handle_async_request

    async def delay(self, request):
        entered.set()
        await release.wait()
        return await intercept(self, request)

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", delay)
    async with client(desktop=True) as http:
        first = await configure(http)
        pending = asyncio.create_task(http.post(COMPARE, headers=first, json=LIVE))
        try:
            await asyncio.wait_for(entered.wait(), 3)
            second = await configure(http, model=MODELS[1])
            unavailable(await http.post(COMPARE, headers=first, json=LIVE))
            assert (
                await http.post(COMPARE, headers=second, json=LIVE)
            ).status_code == 429
        finally:
            release.set()
        assert (await pending).json()["actual_model"] == MODELS[0]
        response = await http.post(COMPARE, headers=second, json=LIVE)
        assert response.json()["actual_model"] == MODELS[1]
