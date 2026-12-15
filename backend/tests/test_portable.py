from pathlib import Path

import httpx
import pytest

from portable import Workbench
from portable_replays import teaching_replays

BASE = "http://127.0.0.1:3177"


def test_teaching_data_contains_no_original_documents_or_request_ids() -> None:
    for bundle in teaching_replays():
        data = (
            Path(__file__).parents[1]
            / "teaching_replays"
            / f"{bundle.scenario_id}.json"
        ).read_text()
        assert bundle.provenance and bundle.provenance.publishable_demo
        assert bundle.direct_baseline and bundle.documents
        assert all(
            x not in data
            for x in (
                '"documents"',
                '"quote"',
                '"source_id"',
                "resp_",
                "sk-",
                "/Users/",
                "translation",
            )
        )
        assert all(d.text not in data for d in bundle.documents)


@pytest.mark.asyncio
async def test_local_boundary_and_replay_binding(tmp_path: Path):
    (tmp_path / "index.html").write_text("Classroom")
    app = Workbench(3177, tmp_path)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url=BASE
    ) as client:
        home = await client.get("/")
        assert home.status_code == 200 and home.text == "Classroom"
        assert "frame-ancestors 'none'" in home.headers["content-security-policy"]
        assert (
            await client.get("/api/options", headers={"Host": "untrusted.invalid"})
        ).status_code == 403
        assert (await client.get("/api/v1/options")).status_code == 404
        assert (await client.post("/api/desktop-quit", json={})).status_code == 403
        assert (
            await client.post(
                "/api/desktop-quit",
                headers={"origin": "https://other.invalid"},
                json={},
            )
        ).status_code == 403
        assert not app.stopping
        client.headers["Origin"] = BASE
        assert (
            await client.get("/heartbeat", headers={"Origin": "https://other.invalid"})
        ).status_code == 403
        assert app.expired(app.last_seen + 301)
        app.tabs = 1
        assert not app.expired(app.last_seen + 301)
        app.tabs = 0
        app.close_at = app.last_seen + 6
        assert not app.expired(app.close_at - 1) and app.expired(app.close_at)
        await client.get("/")
        assert app.close_at is None
        opts = (await client.get("/api/options")).json()
        assert not opts["model_available"] and len(opts["desktop_models"]) == 3
        assert [item["scenario_id"] for item in opts["replays"]] == [
            "standard",
            "phased",
            "defensive",
        ]
        for item in opts["replays"]:
            req = (
                await client.get("/api/replay-example", params={"id": item["id"]})
            ).json()
            result = (
                await client.post("/api/compare", json={**req, "direct_baseline": True})
            ).json()
            assert result["mode"] == "fixture_replay"
            assert result["direct_baseline"]["source"] == "saved_replay"
            req["documents"][0]["text"] += " Changed."
            assert (await client.post("/api/compare", json=req)).json()[
                "code"
            ] == "fixture_unavailable"
        assert (
            await client.post("/api/desktop-quit", json={})
        ).is_success and app.stopping
