"""Official Responses API transport using httpx; no SDK retries, tools or fallback."""

from __future__ import annotations

import asyncio
import json
import os
import time
from dataclasses import dataclass
from typing import Any

import httpx
from pydantic import BaseModel, ValidationError

from app.models import CompareRequest, Document, Extraction
from app.providers.base import (
    DIRECT_PROMPT_VERSION,
    PROMPT_VERSION,
    JudgmentResult,
    ProviderError,
    ProviderMetadata,
    ProviderResult,
    ResearchJudgment,
)
from app.providers.prompts import (
    DIRECT,
    EXTRACT,
    STRUCTURED,
    canonical_json,
    digest,
    payload,
    strict_schema,
)


@dataclass(frozen=True)
class ProviderConfig:
    provider: str = "disabled"
    model: str = ""
    timeout_seconds: float = 45
    max_output_tokens: int = 12000
    format_retries: int = 0
    reasoning_effort: str | None = None

    def __post_init__(self) -> None:
        if (
            self.timeout_seconds <= 0
            or self.max_output_tokens <= 0
            or self.format_retries not in (0, 1)
        ):
            raise ValueError("Invalid provider limits")

    @classmethod
    def from_env(cls) -> ProviderConfig:
        return cls(
            provider=os.getenv("MIGRANT_PROVIDER", "disabled"),
            model=os.getenv("OPENAI_MODEL", ""),
            timeout_seconds=float(os.getenv("MIGRANT_PROVIDER_TIMEOUT_SECONDS", "45")),
            max_output_tokens=int(os.getenv("MIGRANT_MAX_OUTPUT_TOKENS", "12000")),
            format_retries=int(os.getenv("MIGRANT_FORMAT_RETRIES", "0")),
            reasoning_effort=os.getenv("OPENAI_REASONING_EFFORT") or None,
        )


def resolve_quotes(raw: dict[str, Any], documents: list[Document]) -> dict[str, Any]:
    """Anchor verbatim quotes only in their declared paragraph.

    A correct offset can identify one of several occurrences. A wrong offset can
    be reconstructed only for a unique literal quote. Raw output stays intact.
    """
    data = json.loads(canonical_json(raw))
    paragraphs = {(d.id, p.id): p.text for d in documents for p in d.paragraphs}
    for claim in data.get("claims", []):
        for evidence in claim.get("evidence_spans", []):
            text = paragraphs.get(
                (evidence.get("document_id"), evidence.get("paragraph_id")), ""
            )
            quote = evidence.get("quote")
            if not isinstance(quote, str) or not quote:
                continue
            start, end = evidence.get("start_char"), evidence.get("end_char")
            if (
                isinstance(start, int)
                and isinstance(end, int)
                and 0 <= start < end <= len(text)
            ):
                if text[start:end] == quote:
                    continue
            first = text.find(quote)
            if first >= 0 and text.find(quote, first + 1) < 0:
                evidence.update(start_char=first, end_char=first + len(quote))
    return data


class OpenAIProvider:
    def __init__(
        self,
        config: ProviderConfig | None = None,
        *,
        api_key: str | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self.config = config or ProviderConfig.from_env()
        self._api_key = (
            api_key if api_key is not None else os.getenv("OPENAI_API_KEY", "")
        )
        self._transport = transport

    async def extract(
        self, request: CompareRequest, documents: list[Document]
    ) -> ProviderResult:
        raw, meta = await self._call(EXTRACT, payload(request, documents), Extraction)
        try:
            extraction = Extraction.model_validate(resolve_quotes(raw, documents))
        except (ValidationError, ValueError, TypeError):
            raise ProviderError("provider_invalid", meta) from None
        return ProviderResult(extraction, meta, raw)

    async def direct_compare(
        self, request: CompareRequest, documents: list[Document]
    ) -> JudgmentResult:
        raw, meta = await self._call(
            DIRECT, payload(request, documents), ResearchJudgment
        )
        return JudgmentResult(ResearchJudgment.model_validate(raw), meta, raw)

    async def judge_structured(
        self, request: CompareRequest, documents: list[Document], extraction: Extraction
    ) -> JudgmentResult:
        raw, meta = await self._call(
            STRUCTURED, payload(request, documents, extraction), ResearchJudgment
        )
        return JudgmentResult(ResearchJudgment.model_validate(raw), meta, raw)

    async def _call(
        self, prompt: str, data: str, model: type[BaseModel]
    ) -> tuple[dict[str, Any], ProviderMetadata]:
        schema = strict_schema(model)
        meta = ProviderMetadata(
            provider="openai",
            mode="live",
            model_id=self.config.model,
            prompt_version=DIRECT_PROMPT_VERSION
            if prompt == DIRECT
            else PROMPT_VERSION,
            prompt_hash=digest(prompt),
            schema_hash=digest(canonical_json(schema)),
            sdk_version=f"httpx/{httpx.__version__}",
            parameters={
                "max_output_tokens": self.config.max_output_tokens,
                "reasoning_effort": self.config.reasoning_effort,
                "store": False,
            },
        )
        if (
            self.config.provider != "openai"
            or not self.config.model
            or not self._api_key
        ):
            raise ProviderError("provider_unavailable", meta)
        body: dict[str, Any] = {
            "model": self.config.model,
            "instructions": prompt,
            "input": data,
            "store": False,
            "tools": [],
            "max_output_tokens": self.config.max_output_tokens,
            "text": {
                "format": {
                    "type": "json_schema",
                    "name": model.__name__,
                    "strict": True,
                    "schema": schema,
                }
            },
        }
        if self.config.reasoning_effort:
            body["reasoning"] = {"effort": self.config.reasoning_effort}
        started = time.monotonic()
        try:
            async with asyncio.timeout(self.config.timeout_seconds):
                async with httpx.AsyncClient(
                    transport=self._transport,
                    timeout=self.config.timeout_seconds,
                    follow_redirects=False,
                    trust_env=False,
                ) as client:
                    for attempt in range(self.config.format_retries + 1):
                        meta.retries = attempt
                        response = await client.post(
                            "https://api.openai.com/v1/responses",
                            json=body,
                            headers={"Authorization": f"Bearer {self._api_key}"},
                        )
                        if response.status_code == 429:
                            raise ProviderError("rate_limited", meta)
                        if response.is_error:
                            raise ProviderError("provider_unavailable", meta)
                        try:
                            envelope = response.json()
                            if not isinstance(envelope, dict):
                                raise TypeError("Expected response object")
                            self._record_metadata(envelope, meta)
                            raw = self._read_output(envelope, meta)
                            model.model_validate(raw)
                            return raw, meta
                        except (ValidationError, ValueError, KeyError, TypeError):
                            if attempt == self.config.format_retries:
                                raise ProviderError("provider_invalid", meta) from None
                            # Schema format only. Do not send the failed output back or repair meaning.
                            body["instructions"] = (
                                prompt
                                + "\nPrevious response failed JSON/schema validation; follow the exact schema."
                            )
        except (TimeoutError, httpx.TimeoutException):
            raise ProviderError("timeout", meta) from None
        except httpx.HTTPError:
            raise ProviderError("provider_unavailable", meta) from None
        finally:
            meta.latency_ms = round((time.monotonic() - started) * 1000)
        raise ProviderError("provider_invalid", meta)

    @staticmethod
    def _record_metadata(envelope: dict[str, Any], meta: ProviderMetadata) -> None:
        meta.actual_model = envelope.get("model")
        meta.response_id = envelope.get("id")
        usage = envelope.get("usage") or {}
        if not isinstance(usage, dict):
            raise TypeError("Expected usage object")
        for field in ("input_tokens", "output_tokens"):
            value = usage.get(field)
            if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
                setattr(meta, field, (getattr(meta, field) or 0) + value)

    @staticmethod
    def _read_output(
        envelope: dict[str, Any], meta: ProviderMetadata
    ) -> dict[str, Any]:
        if envelope.get("status") != "completed":
            raise ProviderError("provider_incomplete", meta)
        texts = []
        for item in envelope.get("output", []):
            if not isinstance(item, dict):
                raise TypeError("Expected message object")
            if item.get("type") != "message":
                continue
            for content in item.get("content", []):
                if not isinstance(content, dict):
                    raise TypeError("Expected content object")
                if content.get("type") == "refusal":
                    raise ProviderError("provider_refused", meta)
                if content.get("type") == "output_text":
                    texts.append(content["text"])
        if len(texts) != 1:
            raise ValueError("Expected one structured output")
        result = json.loads(texts[0])
        if not isinstance(result, dict):
            raise TypeError("Expected object")
        return result
