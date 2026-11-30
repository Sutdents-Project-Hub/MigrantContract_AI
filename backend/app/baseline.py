from .models import (
    BaselineEvidence,
    BaselineSource,
    BaselineUnit,
    DirectBaseline,
    Document,
    Evidence,
    Topic,
)
from .providers import ResearchJudgment


def location_valid(span: Evidence, document: Document) -> bool:
    """Same location rule as the research scorer: exact paragraph slice only.

    V0 cites claim IDs in ``supports`` rather than V2 field names, so the V2
    field-support check does not apply; the quote must still match verbatim.
    """
    return span.document_id == document.id and any(
        paragraph.id == span.paragraph_id
        and 0 <= span.start_char < span.end_char <= len(paragraph.text)
        and paragraph.text[span.start_char : span.end_char] == span.quote
        for paragraph in document.paragraphs
    )


def build_direct_baseline(
    judgment: ResearchJudgment,
    documents: list[Document],
    topics: list[Topic],
    *,
    source: BaselineSource,
    provider: str,
    model_id: str | None,
    actual_model: str | None,
    prompt_version: str,
    latency_ms: int,
) -> DirectBaseline:
    by_id = {doc.id: doc for doc in documents}
    units = []
    for unit in judgment.units:
        evidence = []
        for span in unit.evidence_spans:
            doc = by_id.get(span.document_id)
            evidence.append(
                BaselineEvidence(
                    document_id=span.document_id,
                    paragraph_id=span.paragraph_id,
                    start_char=span.start_char,
                    end_char=span.end_char,
                    quote=span.quote,
                    verified=doc is not None and location_valid(span, doc),
                )
            )
        units.append(
            BaselineUnit(
                topic=unit.topic,
                subtype=unit.subtype,
                status=unit.status,
                reason_codes=unit.reason_codes,
                evidence=evidence,
                in_scope=unit.topic in topics,
                evidence_verified=bool(evidence)
                and all(span.verified for span in evidence),
            )
        )
    return DirectBaseline(
        source=source,
        provider=provider,
        model_id=model_id,
        actual_model=actual_model,
        prompt_version=prompt_version,
        latency_ms=latency_ms,
        units=units,
        out_of_scope_count=sum(not unit.in_scope for unit in units),
        unverified_evidence_count=sum(not unit.evidence_verified for unit in units),
    )


def failed_baseline(
    source: BaselineSource,
    provider: str,
    model_id: str | None,
    prompt_version: str,
    code: str,
) -> DirectBaseline:
    return DirectBaseline(
        source=source,
        provider=provider,
        model_id=model_id,
        actual_model=None,
        prompt_version=prompt_version,
        latency_ms=0,
        units=[],
        out_of_scope_count=0,
        unverified_evidence_count=0,
        error_code=code,
    )
