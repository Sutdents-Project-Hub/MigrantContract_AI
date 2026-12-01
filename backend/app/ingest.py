import hashlib
import re
from typing import Literal

from .models import CompareRequest, Document, DocumentInput, Paragraph
from .text_rules import without_directives

TEXT_LINES = re.compile(r"[^\r\n]+")
UNREADABLE = re.compile(r"[□�▯]|\d(?:[oO?？]|[\d,]*[?？])[\d,oO?？]*")
OMITTED_ATTACHMENT = re.compile(
    r"(?:詳見|依據?|另見|參見|請見|以)\s*(?:本契約之)?(?:附件|附表|附錄)"
    r"|(?:附件|附表|附錄).{0,12}(?:未附|缺漏|未提供|為準)"
    r"|(?:see|per|refer to|subject to|as set out in) (?:the )?(?:attachment|appendix|annex|schedule)\b"
    r"|(?:missing|omitted) (?:page|attachment|appendix|annex)",
    re.IGNORECASE,
)
ATTACHMENT_PRESENT = re.compile(
    r"^\s*(?:附件|附表|附錄|attachment|appendix|annex)\s*[一二三\dA-Z]*\s*[:：]", re.I
)


def ingest(document: DocumentInput) -> Document:
    doc_id: Literal["A", "C"] = "A" if document.role == "advertisement" else "C"
    paragraphs: list[Paragraph] = []
    for line in TEXT_LINES.finditer(document.text):
        text = line.group()
        if not text.strip():
            continue
        unreadable = UNREADABLE.search(text) or any(
            span.start_char < line.end() and span.end_char > line.start()
            for span in document.unclear_ranges
        )
        paragraphs.append(
            Paragraph(
                id=f"{doc_id}{len(paragraphs) + 1:02d}",
                start_char=line.start(),
                end_char=line.end(),
                text=text,
                reading_status="uncertain" if unreadable else "readable",
            )
        )
    return Document(
        **document.model_dump(),
        id=doc_id,
        sha256=hashlib.sha256(document.text.encode("utf-8")).hexdigest(),
        paragraphs=paragraphs,
    )


def ingest_pair(request: CompareRequest) -> list[Document]:
    return [
        ingest(document)
        for document in sorted(request.documents, key=lambda item: item.role)
    ]


def incomplete_document(document: Document) -> bool:
    if document.missing_attachment:
        return True
    sources = [without_directives(p.text) for p in document.paragraphs]
    has_reference = OMITTED_ATTACHMENT.search("\n".join(sources))
    has_attachment = any(ATTACHMENT_PRESENT.match(text) for text in sources)
    return bool(has_reference and not has_attachment)
