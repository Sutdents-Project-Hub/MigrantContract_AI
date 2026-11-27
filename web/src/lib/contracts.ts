export type Locale = "en" | "zh-TW";
export type Topic =
  | "income"
  | "accommodation"
  | "food"
  | "regular_rest"
  | "annual_leave";
export type Status =
  | "CONSISTENT"
  | "COMPARABLE_DIFFERENCE"
  | "NOT_DIRECTLY_COMPARABLE"
  | "ONE_SIDED"
  | "INSUFFICIENT_OR_UNCERTAIN";

export type UnclearRange = { start_char: number; end_char: number };
export type InputDocument = {
  role: "advertisement" | "contract";
  text: string;
  language: "en" | "zh-TW" | "mixed";
  scope: "full" | "selected_clauses";
  document_date: string | null;
  missing_attachment: boolean;
  unclear_ranges: UnclearRange[];
};
export type CompareRequest = {
  locale: Locale;
  same_job: true;
  topics: Topic[];
  documents: [InputDocument, InputDocument];
  mode: "local" | "live" | "fixture_replay";
  cloud_consent: boolean;
};
export type Paragraph = {
  id: string;
  start_char: number;
  end_char: number;
  text: string;
  reading_status: string;
  source_page: number | null;
};
export type Document = InputDocument & {
  id: "A" | "C";
  sha256: string;
  paragraphs: Paragraph[];
};
export type EvidenceSpan = {
  document_id: string;
  paragraph_id: string;
  start_char: number;
  end_char: number;
  quote: string;
  supports: string[];
};
export type Calculation = {
  operation: string;
  operands: string[];
  result: string;
  label: string;
  unit: string;
  currency: string | null;
  assumptions: string[];
};
export type Segment = {
  start_month: number | null;
  end_month: number | null;
  status: Status;
  reason_codes: string[];
  evidence_spans: EvidenceSpan[];
  calculation: Calculation | null;
};
export type Unit = {
  unit_id: string;
  topic: Topic;
  subtype: string;
  anchor_claim_id: string | null;
  contract_claim_ids: string[];
  other_ad_claim_ids: string[];
  status: Status;
  reason_codes: string[];
  evidence_spans: EvidenceSpan[];
  basis: Record<string, unknown>;
  segments: Segment[];
  calculation: Calculation | null;
  uncertainties: string[];
  explanation_en: string;
  explanation_zh: string;
  questions_en: string[];
  questions_zh: string[];
};
export type Claim = {
  claim_id: string;
  document_id: string;
  topic: Topic;
  subtype: string;
  text?: string;
  evidence_spans: EvidenceSpan[];
};
export type CompareResponse = {
  schema_version: string;
  run_id: string;
  mode: "local" | "live" | "fixture_replay";
  model_id: string | null;
  prompt_version: string | null;
  rules_version: string;
  documents: Document[];
  claims: Claim[];
  units: Unit[];
  summary_counts: Record<Status, number>;
  warnings: string[];
  timing_ms: number;
  subtotal: Calculation | null;
};
export type ApiError = {
  code: string;
  message: string;
  retryable: boolean;
  trace_id: string | null;
};

export const TOPICS: Topic[] = [
  "income",
  "accommodation",
  "food",
  "regular_rest",
  "annual_leave",
];
export const STATUSES: Status[] = [
  "CONSISTENT",
  "COMPARABLE_DIFFERENCE",
  "NOT_DIRECTLY_COMPARABLE",
  "ONE_SIDED",
  "INSUFFICIENT_OR_UNCERTAIN",
];

export function isApiError(value: unknown): value is ApiError {
  return Boolean(
    value && typeof value === "object" && "code" in value && "message" in value,
  );
}

export function topicLabel(topic: Topic, locale: Locale) {
  const labels: Record<Topic, [string, string]> = {
    income: ["Pay", "薪資"],
    accommodation: ["Accommodation", "住宿"],
    food: ["Food", "伙食"],
    regular_rest: ["Regular rest", "例假休息"],
    annual_leave: ["Annual leave", "特別休假"],
  };
  return labels[topic][locale === "en" ? 0 : 1];
}

export function statusLabel(status: Status, locale: Locale) {
  const labels: Record<Status, [string, string]> = {
    CONSISTENT: ["Matches", "一致"],
    COMPARABLE_DIFFERENCE: ["Comparable difference", "可比差異"],
    NOT_DIRECTLY_COMPARABLE: ["Not directly comparable", "不可直接比較"],
    ONE_SIDED: ["Stated on one side only", "僅單邊載明"],
    INSUFFICIENT_OR_UNCERTAIN: [
      "Not enough information / Unclear text",
      "資訊不足／文字不清",
    ],
  };
  return labels[status][locale === "en" ? 0 : 1];
}
