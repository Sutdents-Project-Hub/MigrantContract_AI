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
  direct_baseline: boolean;
};
export type ReplayOption = {
  id: string;
  scenario_id: string | null;
  name_en: string;
  name_zh: string;
  has_baseline: boolean;
  provider: "openai" | "codex";
  model_id: string | null;
  actual_model: string | null;
  prompt_version: string;
  source_kind: "live_run" | "codex_extraction";
};
export type CompareOptions = {
  model_available: boolean;
  hosted?: boolean;
  replay_available: boolean;
  replay_has_baseline: boolean;
  replay_warning: string | null;
  replays?: ReplayOption[];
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
  translation?: { en: string; status: "machine_unreviewed" | "human_reviewed" } | null;
  evidence_spans: EvidenceSpan[];
};
export type BaselineEvidence = Omit<EvidenceSpan, "supports" | "document_id"> & {
  document_id: "A" | "C";
  verified: boolean;
};
export type BaselineUnit = {
  topic: Topic;
  subtype: string | null;
  status: Status;
  reason_codes: string[];
  evidence: BaselineEvidence[];
  in_scope: boolean;
  evidence_verified: boolean;
};
export type DirectBaseline = {
  source: "live" | "saved_replay";
  provider: string;
  model_id: string | null;
  actual_model: string | null;
  prompt_version: string;
  latency_ms: number;
  units: BaselineUnit[];
  out_of_scope_count: number;
  unverified_evidence_count: number;
  error_code: string | null;
};
export type CompareResponse = {
  schema_version: string;
  run_id: string;
  mode: "local" | "live" | "fixture_replay";
  model_id: string | null;
  prompt_version: string | null;
  actual_model?: string | null;
  replay_source_kind?: string | null;
  rules_version: string;
  documents: Document[];
  claims: Claim[];
  units: Unit[];
  summary_counts: Record<Status, number>;
  warnings: string[];
  timing_ms: number;
  subtotal: Calculation | null;
  direct_baseline: DirectBaseline | null;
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

export type ExampleScenario = { id: string; name_en: string; name_zh: string; request: CompareRequest };
export type EvaluationSummary = { available: boolean; scoring_status: string; variants: Record<string, Record<string, {numerator: number; denominator: number; value: number | null}>> };
export function warningLabel(code: string, locale: Locale) {
  const labels: Record<string, [string, string]> = {
    DOCUMENT_DATES_DIFFER: ["The document dates differ. Confirm which terms apply.", "文件日期不同，請確認適用的條件版本。"],
    SOURCE_INCOMPLETE: ["Part of the source or an attachment is missing.", "部分原文或附件缺漏。"],
    READING_UNCERTAIN: ["Some source text could not be read reliably.", "部分原文無法可靠辨讀。"],
    CONTEXT_UNVERIFIED: ["The surrounding conditions have not been verified.", "周邊適用條件尚未完成核實。"],
  };
  return labels[code]?.[locale === "en" ? 0 : 1] ?? (locale === "en" ? "Additional source information needs confirmation." : "尚有原文資訊需要確認。");
}

export function evaluationMetricLabel(name: string, locale: Locale) {
  const labels: Record<string, [string, string]> = {
    accuracy: ["Five-state accuracy", "五態正確率"],
    comparable_difference_precision: ["Comparable difference precision", "可比差異精確率"],
    comparable_difference_recall: ["Comparable difference recall", "可比差異召回率"],
    important_difference_miss_rate: ["Important difference miss rate", "重大差異漏報率"],
    important_difference_false_reassurance_rate: ["False reassurance rate", "錯誤安心率"],
    citation_location_presence: ["Citation location presence", "引文位置存在率"],
  };
  return labels[name]?.[locale === "en" ? 0 : 1] ?? (locale === "en" ? "Other metric" : "其他指標");
}
