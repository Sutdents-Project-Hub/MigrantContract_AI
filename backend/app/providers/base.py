"""Provider boundary. No raw inputs/errors are logged or persisted by adapters."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from pydantic import BaseModel, ConfigDict, Field

from app.models import CompareRequest, Document, Extraction, Status, Topic
from app.models import Evidence as EvidenceSpan

PROMPT_VERSION = "migrant-extract-v4"
DIRECT_PROMPT_VERSION = "migrant-direct-v1"


@dataclass
class ProviderMetadata:
    provider: str
    mode: str
    model_id: str | None = None
    actual_model: str | None = None
    prompt_version: str = PROMPT_VERSION
    prompt_hash: str = ""
    schema_hash: str = ""
    sdk_version: str = "httpx-responses-v1"
    response_id: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    latency_ms: int = 0
    retries: int = 0
    error_type: str | None = None
    cost: None = None  # Never invent prices or infer account charges.
    parameters: dict[str, Any] = field(default_factory=dict)


@dataclass
class ProviderResult:
    extraction: Extraction
    metadata: ProviderMetadata
    raw_output: dict[str, Any] = field(default_factory=dict)


class JudgmentUnit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    unit_id: str | None = None
    topic: Topic
    subtype: str | None = None
    condition_key: str | None = None
    anchor_claim_id: str | None = None
    contract_claim_ids: list[str] = Field(default_factory=list)
    status: Status
    reason_codes: list[str] = Field(default_factory=list)
    evidence_spans: list[EvidenceSpan] = Field(default_factory=list)


class ResearchJudgment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    units: list[JudgmentUnit]


@dataclass
class JudgmentResult:
    judgment: ResearchJudgment
    metadata: ProviderMetadata
    raw_output: dict[str, Any] = field(default_factory=dict)


class ProviderError(Exception):
    """Only a stable public code; never includes vendor text or input."""

    def __init__(self, code: str, metadata: ProviderMetadata | None = None):
        self.code = code
        self.metadata = metadata
        if metadata:
            metadata.error_type = code
        super().__init__(code)


class Provider(Protocol):
    async def extract(
        self, request: CompareRequest, documents: list[Document]
    ) -> ProviderResult: ...
    async def direct_compare(
        self, request: CompareRequest, documents: list[Document]
    ) -> JudgmentResult: ...
    async def judge_structured(
        self, request: CompareRequest, documents: list[Document], extraction: Extraction
    ) -> JudgmentResult: ...
