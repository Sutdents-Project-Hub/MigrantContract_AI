"""Capture both model responses for a built-in fictional replay."""

import os
from dataclasses import replace
from typing import Any

from pydantic import ValidationError

from app.example import example_scenarios
from app.ingest import ingest_pair
from app.models import CompareRequest, Topic
from app.providers import OpenAIProvider, ProviderConfig, ProviderError
from app.replay import ReplayBundle


async def capture_replay(
    example: str, topics: list[Topic] | None, authorize_live: bool
) -> dict[str, Any]:
    if not authorize_live:
        raise PermissionError("capture-replay requires --authorize-live")
    scenarios = {item["id"]: item["request"] for item in example_scenarios()}
    scenario: CompareRequest | None = scenarios.get(example)
    if scenario is None:
        raise ValueError(f"Select a built-in example: {', '.join(scenarios)}")
    api_key = os.getenv("OPENAI_API_KEY", "")
    try:
        config = ProviderConfig.from_env()
    except ValueError:
        raise ValueError("Invalid OpenAI provider configuration") from None
    if config.provider != "openai" or not config.model.strip() or not api_key.strip():
        raise PermissionError(
            "Capture requires configured OpenAI provider, model, and API key"
        )

    try:
        request = CompareRequest(
            same_job=True,
            topics=scenario.topics if topics is None else topics,
            documents=scenario.documents,
            mode="live",
            cloud_consent=True,
        )
    except ValidationError:
        raise ValueError("Invalid capture topics") from None
    documents = ingest_pair(request)
    provider = OpenAIProvider(replace(config, format_retries=0), api_key=api_key)
    try:
        extracted = await provider.extract(request, documents)
        direct = await provider.direct_compare(request, documents)
        if (
            not isinstance(extracted.metadata.response_id, str)
            or not extracted.metadata.response_id.strip()
        ):
            raise ValueError("OpenAI extraction response ID is missing")
        bundle = ReplayBundle.model_validate(
            {
                "scenario_id": example,
                "documents": [doc.model_dump(mode="json") for doc in request.documents],
                "document_hashes": [doc.sha256 for doc in documents],
                "topics": [topic.value for topic in request.topics],
                "extraction": extracted.extraction.model_dump(mode="json"),
                "provenance": {
                    "provider": "openai",
                    "source_kind": "live_run",
                    "model_id": extracted.metadata.model_id,
                    "actual_model": extracted.metadata.actual_model,
                    "prompt_version": extracted.metadata.prompt_version,
                    "source_id": f"openai-response:{extracted.metadata.response_id}",
                    "publishable_demo": True,
                },
                "direct_baseline": {
                    "judgment": direct.judgment.model_dump(mode="json"),
                    "provider": direct.metadata.provider,
                    "model_id": direct.metadata.model_id,
                    "actual_model": direct.metadata.actual_model,
                    "prompt_version": direct.metadata.prompt_version,
                    "latency_ms": direct.metadata.latency_ms,
                },
            }
        )
        return bundle.model_dump(mode="json")
    except ProviderError as exc:
        raise ValueError(f"OpenAI replay capture failed ({exc.code})") from None
    except ValidationError:
        raise ValueError("OpenAI replay capture failed validation") from None
