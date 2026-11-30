from pydantic import Field, model_validator

from .ingest import ingest_pair
from .models import CompareRequest, DocumentInput, Extraction, StrictModel, Topic
from .providers import ResearchJudgment


class ReplayProvenance(StrictModel):
    provider: str = Field(pattern=r"^(openai|codex)$")
    model_id: str | None = Field(default=None, max_length=120)
    actual_model: str | None = Field(default=None, max_length=120)
    prompt_version: str = Field(min_length=1, max_length=120)
    source_kind: str = Field(pattern=r"^(live_run|codex_extraction)$")
    source_id: str = Field(min_length=1, max_length=240)
    publishable_demo: bool = False

    @model_validator(mode="after")
    def coherent_source(self) -> "ReplayProvenance":
        if (self.provider == "codex") != (self.source_kind == "codex_extraction"):
            raise ValueError("Replay provider and source kind disagree")
        return self


class ReplayDirectBaseline(StrictModel):
    judgment: ResearchJudgment
    provider: str = Field(min_length=1, max_length=120)
    model_id: str | None = Field(max_length=120)
    actual_model: str | None = Field(max_length=120)
    prompt_version: str = Field(min_length=1, max_length=120)
    latency_ms: int = Field(ge=0, strict=True)


class ReplayBundle(StrictModel):
    document_hashes: list[str] = Field(min_length=2, max_length=2)
    topics: list[Topic]
    extraction: Extraction
    documents: list[DocumentInput] | None = Field(
        default=None, min_length=2, max_length=2
    )
    provenance: ReplayProvenance | None = None
    direct_baseline: ReplayDirectBaseline | None = None

    @model_validator(mode="after")
    def bound_documents(self) -> "ReplayBundle":
        if (self.provenance or self.direct_baseline) and self.documents is None:
            raise ValueError("AI replay requires exact source metadata")
        if self.documents:
            request = CompareRequest(
                same_job=True, topics=self.topics, documents=self.documents
            )
            if self.document_hashes != [doc.sha256 for doc in ingest_pair(request)]:
                raise ValueError("Replay document binding mismatch")
        return self
