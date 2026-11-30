import os
from collections import Counter
from pathlib import Path

from pydantic import Field, model_validator

from .ingest import ingest_pair
from .models import CompareRequest, DocumentInput, Extraction, StrictModel, Topic
from .providers import ResearchJudgment

REPLAY_ID_PATTERN = r"^[a-z][a-z0-9_-]{0,39}$"
MAX_REPLAY_BYTES = 5_000_000
REPLAY_WARNING = "replay_configuration_unavailable"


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
    scenario_id: str | None = Field(default=None, pattern=REPLAY_ID_PATTERN)
    document_hashes: list[str] = Field(min_length=2, max_length=2)
    topics: list[Topic]
    extraction: Extraction
    documents: list[DocumentInput] | None = Field(
        default=None, min_length=2, max_length=2
    )
    provenance: ReplayProvenance | None = None
    direct_baseline: ReplayDirectBaseline | None = None

    def binding(self) -> tuple[list[str], list[Topic], list[DocumentInput] | None]:
        return self.document_hashes, self.topics, self.documents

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


def load_replays() -> tuple[list[ReplayBundle], str | None]:
    single = os.getenv("MIGRANT_REPLAY_FILE")
    paths = [(single, False)] if single else []
    paths.extend(
        (path, True)
        for path in os.getenv("MIGRANT_REPLAY_FILES", "").split(os.pathsep)
        if path
    )
    bundles: list[ReplayBundle] = []
    warning = None
    for path, require_absolute in paths:
        try:
            replay_path = Path(path)
            if require_absolute and not replay_path.is_absolute():
                raise ValueError("Replay path must be absolute")
            with replay_path.open("rb") as file:
                raw = file.read(MAX_REPLAY_BYTES + 1)
            if len(raw) > MAX_REPLAY_BYTES:
                raise ValueError("Replay exceeds configured input limit")
            bundle = ReplayBundle.model_validate_json(raw)
            if any(bundle.binding() == existing.binding() for existing in bundles):
                raise ValueError("Duplicate replay document binding")
            bundles.append(bundle)
        except (OSError, ValueError):
            warning = REPLAY_WARNING
    return bundles, warning


def public_replays(bundles: list[ReplayBundle]) -> dict[str, ReplayBundle]:
    offered = [
        bundle
        for bundle in bundles
        if bundle.documents and bundle.provenance and bundle.provenance.publishable_demo
    ]
    scenario_counts = Counter(bundle.scenario_id for bundle in offered)
    ids = {index: f"replay-{index}" for index in range(1, len(offered) + 1)}
    scenario_owners = {
        bundle.scenario_id: index
        for index, bundle in enumerate(offered, start=1)
        if bundle.scenario_id is not None and scenario_counts[bundle.scenario_id] == 1
    }
    fallback_indices = list(ids.keys() - scenario_owners.values())
    while fallback_indices:
        fallback_id = ids[fallback_indices.pop()]
        # Keep the load-order ID when a scenario ID would shadow it.
        if (owner := scenario_owners.pop(fallback_id, None)) is not None:
            fallback_indices.append(owner)
    ids.update({index: scenario_id for scenario_id, index in scenario_owners.items()})
    return {
        replay_id: bundle
        for replay_id, bundle in zip(ids.values(), offered, strict=True)
    }
