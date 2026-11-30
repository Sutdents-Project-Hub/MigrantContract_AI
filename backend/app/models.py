from datetime import date
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

MAX_DOCUMENT_CHARS = 12_000
MAX_PAYLOAD_BYTES = 256 * 1024
DecimalText = Annotated[str, Field(pattern=r"^-?(?:0|[1-9]\d{0,13})(?:\.\d{1,6})?$")]
Language = Literal["en", "zh-TW", "mixed"]
Scope = Literal["full", "selected_clauses"]
Role = Literal["advertisement", "contract"]
Mode = Literal["local", "live", "fixture_replay"]
BaselineSource = Literal["live", "saved_replay"]
Reading = Literal["readable", "uncertain", "incomplete", "abstained"]
Month = Annotated[int, Field(ge=1, le=1201)]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Topic(StrEnum):
    INCOME = "income"
    ACCOMMODATION = "accommodation"
    FOOD = "food"
    REGULAR_REST = "regular_rest"
    ANNUAL_LEAVE = "annual_leave"


class Status(StrEnum):
    CONSISTENT = "CONSISTENT"
    COMPARABLE_DIFFERENCE = "COMPARABLE_DIFFERENCE"
    NOT_DIRECTLY_COMPARABLE = "NOT_DIRECTLY_COMPARABLE"
    ONE_SIDED = "ONE_SIDED"
    INSUFFICIENT_OR_UNCERTAIN = "INSUFFICIENT_OR_UNCERTAIN"


class Subtype(StrEnum):
    BASE_SALARY = "base_salary"
    TOTAL_EARNINGS = "total_earnings"
    OVERTIME = "overtime"
    BONUS = "bonus"
    ACCOMMODATION = "accommodation_fee"
    FOOD = "food_fee"
    COMBINED = "combined_food_lodging"
    REST = "regular_day_off"
    LEAVE = "paid_annual_leave"
    UNKNOWN = "unknown"


class CharRange(StrictModel):
    start_char: Annotated[int, Field(ge=0, strict=True)]
    end_char: Annotated[int, Field(ge=1, strict=True)]

    @model_validator(mode="after")
    def ordered(self) -> "CharRange":
        if self.start_char >= self.end_char:
            raise ValueError("Invalid character range")
        return self


class DocumentInput(StrictModel):
    role: Role
    text: Annotated[str, Field(min_length=1, max_length=MAX_DOCUMENT_CHARS)]
    language: Language
    scope: Scope
    document_date: date | None = None
    missing_attachment: Annotated[bool, Field(strict=True)] = False
    unclear_ranges: Annotated[list[CharRange], Field(max_length=64)] = Field(
        default_factory=list
    )

    @model_validator(mode="after")
    def validate_text(self) -> "DocumentInput":
        if not self.text.strip() or "\x00" in self.text:
            raise ValueError("A non-empty plain text document is required")
        self.text.encode("utf-8")
        if any(span.end_char > len(self.text) for span in self.unclear_ranges):
            raise ValueError("Unclear range is outside the source document")
        return self


class CompareRequest(StrictModel):
    locale: Literal["en", "zh-TW"] = "en"
    same_job: Annotated[bool, Field(strict=True)]
    topics: Annotated[list[Topic], Field(min_length=1, max_length=5)] = Field(
        default_factory=lambda: list(Topic)
    )
    documents: Annotated[list[DocumentInput], Field(min_length=2, max_length=2)]
    mode: Mode = "local"
    cloud_consent: Annotated[bool, Field(strict=True)] = False
    direct_baseline: Annotated[bool, Field(strict=True)] = False

    @model_validator(mode="after")
    def validate_pair(self) -> "CompareRequest":
        if {document.role for document in self.documents} != {
            "advertisement",
            "contract",
        }:
            raise ValueError("Provide one advertisement and one contract")
        if len(set(self.topics)) != len(self.topics):
            raise ValueError("Duplicate topics")
        return self


class Paragraph(StrictModel):
    id: str
    start_char: int
    end_char: int
    text: str
    reading_status: Reading
    source_page: None = None


class Document(DocumentInput):
    id: Literal["A", "C"]
    sha256: str
    paragraphs: list[Paragraph]


class PreviewResponse(StrictModel):
    documents: list[Document]


class Quantity(StrictModel):
    kind: Literal["exact", "min", "max", "range", "text", "unknown"] = "unknown"
    value: DecimalText | None = None
    lower: DecimalText | None = None
    upper: DecimalText | None = None
    lower_inclusive: bool | None = None
    upper_inclusive: bool | None = None
    text: str | None = None


class Period(StrictModel):
    unit: Literal["day", "week", "month", "year", "contract"] | None = None
    count: DecimalText | None = None


class Condition(StrictModel):
    kind: Literal[
        "service_month_start",
        "service_month_end",
        "contract_duration",
        "throughout_contract",
        "probation",
        "attendance",
        "overtime_guarantee",
        "full_month",
        "service_threshold",
        "other",
    ]
    value: str


class Evidence(StrictModel):
    document_id: Literal["A", "C"]
    paragraph_id: Annotated[str, Field(min_length=3, max_length=8)]
    start_char: Annotated[int, Field(ge=0, strict=True)]
    end_char: Annotated[int, Field(ge=1, strict=True)]
    quote: Annotated[str, Field(min_length=1, max_length=MAX_DOCUMENT_CHARS)]
    supports: Annotated[list[str], Field(min_length=1, max_length=24)]


Party = Literal["worker", "employer", "other", "unspecified"]


class Translation(StrictModel):
    en: str
    status: Literal["machine_unreviewed", "human_reviewed"]


class Claim(StrictModel):
    claim_id: Annotated[str, Field(min_length=1, max_length=80, pattern=r"^[\w.-]+$")]
    document_id: Literal["A", "C"]
    topic: Topic
    subtype: Subtype = Subtype.UNKNOWN
    quantity: Quantity = Field(default_factory=Quantity)
    currency: Annotated[str, Field(pattern=r"^[A-Z]{3}$")] | None = None
    unit: Literal["money", "days", "hours"] | None = None
    period: Period = Field(default_factory=Period)
    pay_basis: Literal["base", "total", "overtime", "bonus", "fee", "unknown"] = (
        "unknown"
    )
    tax_basis: Literal["gross", "net", "unspecified"] = "unspecified"
    modality: Literal[
        "fixed", "guaranteed_min", "possible_max", "estimate", "unknown"
    ] = "unknown"
    includes_overtime: bool | None = None
    payer: Party = "unspecified"
    recipient: Party = "unspecified"
    collection_method: Literal[
        "salary_deduction", "separate_payment", "unspecified"
    ] = "unspecified"
    conditions: Annotated[list[Condition], Field(max_length=16)] = Field(
        default_factory=list
    )
    condition_review_status: Literal[
        "reviewed_document_context", "pending_document_context"
    ] = "pending_document_context"
    evidence_spans: Annotated[list[Evidence], Field(max_length=16)] = Field(
        default_factory=list
    )
    reading_status: Reading = "readable"
    translation: Translation | None = None


class TopicReview(StrictModel):
    document_id: Literal["A", "C"]
    topic: Topic
    inspected_paragraph_ids: list[str]
    reading_status: Reading = "readable"


class Extraction(StrictModel):
    claims: Annotated[list[Claim], Field(max_length=100)]
    reviews: Annotated[list[TopicReview], Field(max_length=10)]


class Calculation(StrictModel):
    operation: Literal["subtract", "minimum_shortfall", "specified_deductions"]
    operands: list[str]
    result: str
    label: str
    unit: str
    currency: str | None
    assumptions: list[str] = Field(default_factory=list)


class Segment(StrictModel):
    start_month: Month
    end_month: Month | None
    status: Status
    reason_codes: list[str]
    evidence_spans: list[Evidence]
    calculation: Calculation | None = None


class Basis(StrictModel):
    claim_id: str
    document_id: Literal["A", "C"]
    subtype: Subtype
    quantity: Quantity
    currency: str | None
    unit: str | None
    period: Period
    pay_basis: str
    tax_basis: str
    modality: str
    includes_overtime: bool | None
    payer: str
    recipient: str
    collection_method: str
    conditions: list[Condition]


class ComparisonUnit(StrictModel):
    unit_id: str
    topic: Topic
    subtype: Subtype
    anchor_claim_id: str | None
    contract_claim_ids: list[str]
    other_ad_claim_ids: list[str] = Field(default_factory=list)
    status: Status
    reason_codes: list[str]
    evidence_spans: list[Evidence]
    basis: dict[str, list[Basis]]
    segments: list[Segment] = Field(default_factory=list)
    calculation: Calculation | None = None
    uncertainties: list[str] = Field(default_factory=list)
    explanation_en: str
    explanation_zh: str
    questions_en: list[str]
    questions_zh: list[str]


class BaselineEvidence(StrictModel):
    document_id: Literal["A", "C"]
    paragraph_id: str
    start_char: Annotated[int, Field(ge=0, strict=True)]
    end_char: Annotated[int, Field(ge=1, strict=True)]
    quote: str
    verified: Annotated[bool, Field(strict=True)]


class BaselineUnit(StrictModel):
    topic: Topic
    subtype: str | None
    status: Status
    reason_codes: list[str]
    evidence: list[BaselineEvidence]
    in_scope: Annotated[bool, Field(strict=True)]
    evidence_verified: Annotated[bool, Field(strict=True)]


class DirectBaseline(StrictModel):
    source: BaselineSource
    provider: str
    model_id: str | None
    actual_model: str | None
    prompt_version: str
    latency_ms: Annotated[int, Field(ge=0, strict=True)]
    units: list[BaselineUnit]
    out_of_scope_count: Annotated[int, Field(ge=0, strict=True)]
    unverified_evidence_count: Annotated[int, Field(ge=0, strict=True)]
    error_code: str | None = None


class CompareResponse(StrictModel):
    schema_version: str = "1.0"
    run_id: str
    mode: Mode
    model_id: str | None = None
    prompt_version: str | None = None
    actual_model: str | None = None
    replay_source_kind: str | None = None
    rules_version: str
    documents: list[Document]
    claims: list[Claim]
    units: list[ComparisonUnit]
    summary_counts: dict[Status, int]
    warnings: list[str] = Field(default_factory=list)
    subtotal: Calculation | None = None
    timing_ms: int = 0
    direct_baseline: DirectBaseline | None = None


class ErrorResponse(StrictModel):
    code: str
    message: str
    retryable: bool = False
    trace_id: str
