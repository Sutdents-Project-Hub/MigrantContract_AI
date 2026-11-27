"""Explicit caller-supplied replay; no expected answers or frozen tests are read."""

from __future__ import annotations

from app.models import CompareRequest, Document, Extraction
from app.providers.base import (
    JudgmentResult,
    ProviderError,
    ProviderMetadata,
    ProviderResult,
    ResearchJudgment,
)
from app.providers.prompts import canonical_json, digest


class FixtureProvider:
    def __init__(
        self,
        extraction: Extraction,
        *,
        direct: ResearchJudgment | None = None,
        structured: ResearchJudgment | None = None,
    ):
        self._extraction = extraction.model_copy(deep=True)
        self._direct = direct
        self._structured = structured

    def metadata(self) -> ProviderMetadata:
        return ProviderMetadata(
            provider="fixture",
            mode="fixture_replay",
            model_id=None,
            sdk_version="fixture-v1",
            prompt_hash=digest("explicit-fixture-replay"),
        )

    async def extract(
        self, request: CompareRequest, documents: list[Document]
    ) -> ProviderResult:
        extraction = self._extraction.model_copy(deep=True)
        return ProviderResult(
            extraction, self.metadata(), extraction.model_dump(mode="json")
        )

    async def direct_compare(
        self, request: CompareRequest, documents: list[Document]
    ) -> JudgmentResult:
        return self._judgment(self._direct)

    async def judge_structured(
        self, request: CompareRequest, documents: list[Document], extraction: Extraction
    ) -> JudgmentResult:
        if digest(canonical_json(extraction.model_dump(mode="json"))) != digest(
            canonical_json(self._extraction.model_dump(mode="json"))
        ):
            raise ProviderError("fixture_extraction_mismatch", self.metadata())
        return self._judgment(self._structured)

    def _judgment(self, judgment: ResearchJudgment | None) -> JudgmentResult:
        if judgment is None:
            raise ProviderError("fixture_unavailable", self.metadata())
        clone = judgment.model_copy(deep=True)
        return JudgmentResult(clone, self.metadata(), clone.model_dump(mode="json"))
