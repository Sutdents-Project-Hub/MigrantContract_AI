import pytest

from app.example import example_scenarios
from app.ingest import ingest_pair
from app.local_extract import extract_local
from app.main import ReplayBundle
from app.models import Topic
from app.providers import (
    JudgmentResult,
    ProviderMetadata,
    ProviderResult,
    ResearchJudgment,
)
from eval import capture
from eval.cli import main


@pytest.mark.parametrize(
    ("authorize", "provider", "model", "key", "example", "existing", "message"),
    [
        (False, "openai", "fake", "fake-key", "standard", False, "--authorize-live"),
        (True, "disabled", "fake", "fake-key", "standard", False, "configured OpenAI"),
        (True, "openai", "", "fake-key", "standard", False, "configured OpenAI"),
        (True, "openai", "fake", "", "standard", False, "configured OpenAI"),
        (True, "openai", "fake", "fake-key", "standard", True, "output already exists"),
        (True, "openai", "fake", "fake-key", "inputs.txt", False, "built-in example"),
    ],
)
def test_capture_guards_before_model_calls(
    monkeypatch,
    tmp_path,
    capsys,
    authorize,
    provider,
    model,
    key,
    example,
    existing,
    message,
):
    monkeypatch.setenv("MIGRANT_PROVIDER", provider)
    monkeypatch.setenv("OPENAI_MODEL", model)
    monkeypatch.setenv("OPENAI_API_KEY", key)
    monkeypatch.setenv("MIGRANT_FORMAT_RETRIES", "0")

    def unexpected_provider(*args, **kwargs):
        pytest.fail("Provider must not be constructed when capture is refused")

    monkeypatch.setattr(capture, "OpenAIProvider", unexpected_provider)
    output = tmp_path / "replay.json"
    if existing:
        output.write_text("preserve this file", encoding="utf-8")
    args = ["capture-replay", "--example", example, "--output", str(output)]
    if authorize:
        args.append("--authorize-live")
    assert main(args) == 2
    assert message in capsys.readouterr().err
    if existing:
        assert output.read_text(encoding="utf-8") == "preserve this file"
    else:
        assert not output.exists()


@pytest.mark.parametrize("topics", [None, [Topic.ACCOMMODATION]])
def test_capture_writes_bound_replay_from_fake_provider(
    monkeypatch, tmp_path, capsys, topics
):
    monkeypatch.setenv("MIGRANT_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_MODEL", "fake")
    monkeypatch.setenv("OPENAI_API_KEY", "fake-key")
    monkeypatch.setenv("MIGRANT_FORMAT_RETRIES", "1")
    example = next(
        item["request"] for item in example_scenarios() if item["id"] == "phased"
    )
    calls = []

    class FakeProvider:
        def __init__(self, config, *, api_key):
            assert config.model == "fake" and api_key == "fake-key"
            assert config.format_retries == 0

        async def extract(self, request, documents):
            calls.append("extract")
            assert request.cloud_consent and request.mode == "live"
            assert request.documents == example.documents
            assert request.topics == (topics or example.topics)
            return ProviderResult(
                extract_local(request, documents),
                ProviderMetadata(
                    provider="openai",
                    mode="live",
                    model_id="fake",
                    actual_model="fake-snapshot",
                    prompt_version="fake-extract",
                    response_id="fake-extract-id",
                ),
            )

        async def direct_compare(self, request, documents):
            calls.append("direct_compare")
            assert documents == ingest_pair(request)
            assert request.topics == (topics or example.topics)
            return JudgmentResult(
                ResearchJudgment(units=[]),
                ProviderMetadata(
                    provider="openai",
                    mode="live",
                    model_id="fake",
                    actual_model="fake-snapshot",
                    prompt_version="fake-direct",
                    response_id="fake-direct-id",
                    latency_ms=25,
                ),
            )

    monkeypatch.setattr(capture, "OpenAIProvider", FakeProvider)
    output = tmp_path / "replay.json"
    args = [
        "capture-replay",
        "--example",
        "phased",
        "--output",
        str(output),
        "--authorize-live",
    ]
    if topics:
        args.extend(["--topics", *topics])
    assert main(args) == 0
    assert calls == ["extract", "direct_compare"]
    bundle = ReplayBundle.model_validate_json(output.read_bytes())
    assert bundle.scenario_id == "phased"
    assert bundle.documents == example.documents
    assert bundle.topics == (topics or example.topics)
    assert bundle.document_hashes == [doc.sha256 for doc in ingest_pair(example)]
    assert bundle.provenance is not None
    assert bundle.provenance.provider == "openai" and bundle.provenance.publishable_demo
    assert bundle.provenance.source_kind == "live_run"
    assert bundle.provenance.source_id == "openai-response:fake-extract-id"
    assert bundle.provenance.prompt_version == "fake-extract"
    assert bundle.direct_baseline is not None
    assert bundle.direct_baseline.model_id == bundle.provenance.model_id == "fake"
    assert (
        bundle.direct_baseline.actual_model
        == bundle.provenance.actual_model
        == "fake-snapshot"
    )
    assert bundle.direct_baseline.prompt_version == "fake-direct"
    assert bundle.direct_baseline.latency_ms == 25
    assert (
        capsys.readouterr().out.strip()
        == f"Captured phased with {len(bundle.topics)} topics and 0 V0 rows."
    )
