"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import type { ChangeEvent, FormEvent, ReactNode } from "react";
import {
  ExampleScenario,
  EvaluationSummary,
  warningLabel,
  evaluationMetricLabel,
  CompareOptions,
  CompareRequest,
  CompareResponse,
  DirectBaseline,
  Document,
  InputDocument,
  Locale,
  Paragraph,
  ReplayOption,
  Status,
  TOPICS,
  Topic,
  Unit,
  UnclearRange,
  statusLabel,
  topicLabel,
} from "@/lib/contracts";

const copy = {
  en: {
    eyebrow: "A clearer way to check what was promised",
    hero: "Check the promises\nbefore you sign.",
    intro:
      "Compare recruitment messages with your contract, keep the original wording in view, and leave with clear questions to ask.",
    start: "Compare documents",
    example: "Try an example",
    scope:
      "For readable English and Chinese documents used for Taiwan manufacturing jobs. This is a document comparison aid, not legal advice.",
    local: "Private by default",
    localText:
      "Your text stays on this device and goes to the local comparison service only.",
    noLogin: "No account",
    noLoginText:
      "Paste text or add a plain UTF-8 .txt file. Scans and photos are not supported.",
    grounded: "Evidence first",
    groundedText: "Each finding links back to the wording it came from.",
    workspace: "Compare documents",
    step: "01 / INPUT",
    sameJob: "These documents refer to the same job",
    ad: "Recruitment message",
    contract: "Contract",
    adHint: "Paste the offer, message or recruitment notice…",
    contractHint: "Paste the contract text or selected clauses…",
    language: "Text language",
    scopeLabel: "Scope",
    full: "Full document",
    excerpt: "Selected clauses",
    date: "Document date (optional)",
    attachments: "An attachment or page is missing",
    choose: "Choose a .txt file",
    chars: "characters",
    unclear: "Mark unclear text",
    unclearHelp: "Select text inside the field, then mark it unclear.",
    mark: "Mark selection",
    clearMark: "Clear marks",
    topics: "Topics to compare",
    all: "Select all",
    pay: "Pay",
    accommodation: "Accommodation",
    food: "Food",
    rest: "Regular rest",
    leave: "Annual leave",
    sameJobRequired: "Confirm the same job before continuing.",
    cloud: "I agree to send these documents to OpenAI for this comparison.",
    cloudHint:
      "Cloud processing is optional. The local rules path is always available.",
    mode: "Comparison mode",
    localMode: "Local rules (recommended)",
    liveMode: "Cloud AI + rules",
    liveUnavailable: "Cloud model is not available",
    baseline: {
      liveOption: "Also ask the same model directly (V0 comparison · one extra cloud request)",
      replayOption: "Show the saved direct-model answer (V0)",
      title: "Same model, asked directly (V0) vs this system",
      note: "V0 is shown for comparison only. Five states, amounts and the download come only from this system's verified rules.",
      live: "LIVE",
      replay: "SAVED REPLAY",
      directModel: "V0 requested model",
      actualModel: "V0 response model",
      systemModel: "V2 model",
      unknownModel: "Unknown / not recorded",
      latency: "V0 latency",
      directRows: "V0 rows",
      outsideRows: "Out-of-scope rows",
      unverifiedRows: "Rows with unverifiable quotes",
      systemRows: "This system's rows",
      direct: "Direct model (V0)",
      system: "This system (V2)",
      outside: "Outside selected topics",
      unverified: "Quote not found at stated position",
      verified: "Quotes verified",
      unknownType: "Unknown",
      noRows: "No rows for this topic.",
      differs: "Different conclusion",
      differsCount: "Topics with a different conclusion",
      unavailable: "The direct-model answer is unavailable for this comparison.",
    },
    continue: "Review documents",
    clear: "Clear all",
    back: "Back",
    preview: "Review your text",
    previewIntro:
      "Check that the selected scope and source text are right. Nothing is sent to a cloud provider unless you choose cloud mode and consent.",
    run: "Run comparison",
    edit: "Edit documents",
    working: "Reading, checking evidence and comparing…",
    cancel: "Cancel and clear",
    results: "Your comparison",
    synthetic: "Example documents",
    live: "CLOUD AI + RULES",
    localResult: "LOCAL RULES",
    resultNote:
      "Findings describe only the text you provided. They do not determine whether a contract is lawful or safe.",
    allFindings: "All findings",
    filter: "Filter by topic",
    source: "View source",
    hideSource: "Hide source",
    adSource: "Recruitment wording",
    contractSource: "Contract wording",
    noEvidence: "No verified source span was returned for this side.",
    basis: "Comparison basis",
    period: "Applicable period",
    questions: "Questions to ask",
    calculation: "Calculation",
    uncertainties: "Still unclear",
    download: "Download questions",
    print: "Print results",
    newRun: "Edit documents",
    clearResult: "Clear and start over",
    warnings: "Notes",
    model: "Model",
    ruleVersion: "Rules",
    duration: "Processing time",
    count: "items",
    noFindings: "No items for this topic.",
    noQuestions: "No additional questions were generated.",
    sampleLabel: "Fictional example",
    selectedOnly: "Selected clauses only",
    missing: "Missing attachment/page noted",
    unclearFlag: "Unclear text marked",
    notLegal:
      "A matching statement does not mean the terms are lawful or recommended.",
    errorTitle: "We could not complete the comparison",
    retry: "Retry",
    useLocal: "Use local rules",
    backToText: "Return to documents",
    sourcePosition: "Source location",
    toTop: "Back to top",
    ready: "Local comparison ready",
    readyUnknown: "Checking local comparison service…",
    serviceUnavailable: "Local comparison unavailable",
    wordsLimit: "Up to 12,000 characters per document and 256 KB total.",
    emptyError: "Add text to both documents to continue.",
    topicError: "Choose at least one topic.",
    fileError: "Could not read this file as valid UTF-8 text.",
    sizeError: "The text exceeds the supported size. Nothing was cut off.",
  },
  "zh-TW": {
    eyebrow: "簽約前，把重要承諾看清楚",
    hero: "簽約前，\n核對承諾。",
    intro: "比對招募訊息與契約，保留原文依據，整理出可以進一步確認的問題。",
    start: "開始比對",
    example: "看範例",
    scope:
      "適用於臺灣製造業工作的中英文字文件。這是文件比對工具，不提供法律意見。",
    local: "預設本機處理",
    localText: "文字留在此裝置，僅傳送至本機比對服務。",
    noLogin: "不需帳號",
    noLoginText: "可貼上文字或選擇 UTF-8 純文字檔；不支援掃描檔與照片。",
    grounded: "每項結果有來源",
    groundedText: "比對結果可回看對應原文。",
    workspace: "比對文件",
    step: "01 / 輸入",
    sameJob: "兩份文件是同一份工作的招募與契約內容",
    ad: "招募訊息",
    contract: "契約",
    adHint: "貼上招募承諾、訊息或招募公告…",
    contractHint: "貼上契約全文或選定條文…",
    language: "文字語言",
    scopeLabel: "文件範圍",
    full: "完整文件",
    excerpt: "選定條文",
    date: "文件日期（選填）",
    attachments: "有附件或頁面缺漏",
    choose: "選擇 .txt 檔",
    chars: "字元",
    unclear: "標記不清楚的文字",
    unclearHelp: "先在文字欄選取內容，再標記不清楚。",
    mark: "標記選取文字",
    clearMark: "清除標記",
    topics: "比對主題",
    all: "全選",
    pay: "薪資",
    accommodation: "住宿",
    food: "伙食",
    rest: "例假休息",
    leave: "特別休假",
    sameJobRequired: "請先確認兩份文件是同一份工作。",
    cloud: "我同意將文件傳送至 OpenAI 進行比對。",
    cloudHint: "可選擇雲端處理；本機規則比對隨時可用。",
    mode: "比對方式",
    localMode: "本機規則（建議）",
    liveMode: "雲端 AI + 規則",
    liveUnavailable: "雲端模型目前不可用",
    baseline: {
      liveOption: "同時請同一模型直接判讀（V0 對照・多一次雲端請求）",
      replayOption: "顯示封存的模型直接判讀（V0）",
      title: "同一模型直接判讀（V0）vs 本系統",
      note: "V0 僅供對照，五態、金額與下載內容只來自本系統的驗證規則。",
      live: "即時",
      replay: "封存回放",
      directModel: "V0 指定模型",
      actualModel: "V0 實際回應模型",
      systemModel: "V2 模型",
      unknownModel: "未知／未記錄",
      latency: "V0 回應耗時",
      directRows: "V0 列數",
      outsideRows: "超出指定主題的列數",
      unverifiedRows: "引文無法驗證的列數",
      systemRows: "本系統列數",
      direct: "模型直接判讀（V0）",
      system: "本系統（V2）",
      outside: "超出指定主題",
      unverified: "引文位置無法驗證",
      verified: "引文已驗證",
      unknownType: "未知",
      noRows: "此主題沒有結果。",
      differs: "結論不同",
      differsCount: "結論不同的主題",
      unavailable: "目前無法顯示這次比對的模型直接判讀結果。",
    },
    continue: "檢查文件",
    clear: "全部清除",
    back: "返回",
    preview: "確認文件內容",
    previewIntro:
      "確認文件範圍和原文無誤。除非選擇雲端模式並同意，系統不會將文字送至雲端服務。",
    run: "開始比對",
    edit: "修改文件",
    working: "正在讀取文字、檢查證據並比對…",
    cancel: "取消並清除",
    results: "比對結果",
    synthetic: "範例文件",
    live: "雲端 AI + 規則",
    localResult: "本機規則",
    resultNote: "結果僅描述本次提供的文字，不判定契約是否合法或是否安全。",
    allFindings: "全部結果",
    filter: "依主題篩選",
    source: "查看來源",
    hideSource: "收起來源",
    adSource: "招募原文",
    contractSource: "契約原文",
    noEvidence: "此側沒有可驗證的原文位置。",
    basis: "比較基礎",
    period: "適用期間",
    questions: "可以確認的問題",
    calculation: "計算結果",
    uncertainties: "仍待釐清",
    download: "下載核對問題",
    print: "列印結果",
    newRun: "修改文件",
    clearResult: "清除並重新開始",
    warnings: "補充說明",
    model: "模型",
    ruleVersion: "規則版本",
    duration: "處理時間",
    count: "項",
    noFindings: "這個主題沒有比對結果。",
    noQuestions: "沒有其他建議問題。",
    sampleLabel: "虛構案例文件",
    selectedOnly: "僅比對選定條文",
    missing: "已註記附件或頁面缺漏",
    unclearFlag: "已標記文字不清楚",
    notLegal: "文字一致不代表條件合法或建議接受。",
    errorTitle: "目前無法完成比對",
    retry: "重試",
    useLocal: "改用本機規則",
    backToText: "返回文件",
    sourcePosition: "原文位置",
    toTop: "回到頂端",
    ready: "本機比對服務可用",
    readyUnknown: "正在檢查本機比對服務…",
    serviceUnavailable: "本機比對暫不可用",
    wordsLimit: "每份文件最多 12,000 字元，總計 256 KB。",
    emptyError: "請先填入兩份文件內容。",
    topicError: "請至少選擇一個主題。",
    fileError: "無法以有效 UTF-8 文字讀取此檔案。",
    sizeError: "文字超過支援大小，系統沒有截斷內容。",
  },
} as const;

const topicLabelKey: Record<
  Topic,
  "pay" | "accommodation" | "food" | "rest" | "leave"
> = {
  income: "pay",
  accommodation: "accommodation",
  food: "food",
  regular_rest: "rest",
  annual_leave: "leave",
};
const subtypeLabels = new Map<string, [string, string]>([
  ["base_salary", ["base pay", "基本薪資"]],
  ["total_earnings", ["total earnings", "總收入"]],
  ["overtime", ["overtime pay", "加班費"]],
  ["bonus", ["bonus", "獎金"]],
  ["accommodation_fee", ["accommodation fee", "住宿費"]],
  ["food_fee", ["food fee", "伙食費"]],
  ["combined_food_lodging", ["combined food and lodging", "餐宿合計"]],
  ["regular_day_off", ["regular rest day", "例假休息"]],
  ["paid_annual_leave", ["paid annual leave", "特別休假"]],
]);
type DraftDoc = {
  text: string;
  language: InputDocument["language"];
  scope: InputDocument["scope"];
  date: string;
  missing: boolean;
  unclear: InputDocument["unclear_ranges"];
};
const blankDoc = (): DraftDoc => ({
  text: "",
  language: "en",
  scope: "full",
  date: "",
  missing: false,
  unclear: [],
});
const codepoints = (text: string) => Array.from(text);
const utf8Bytes = (text: string) => new TextEncoder().encode(text).length;
const formatNumber = (value: string) =>
  value.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
function formatCalculation(
  calculation: NonNullable<CompareResponse["subtotal"]>,
) {
  const isSubtraction =
    ["subtract", "specified_deductions", "minimum_shortfall"].includes(
      calculation.operation,
    ) || calculation.label === "minimum_shortfall";
  const operator = isSubtraction
    ? "−"
    : calculation.operation === "add"
      ? "+"
      : calculation.operation;
  return `${calculation.operands.map(formatNumber).join(` ${operator} `)}${calculation.currency ? ` ${calculation.currency}` : ""}`;
}
function textareaOffsetToCodepoint(original: string, targetUtf16: number) {
  const chars = codepoints(original);
  let normalizedOffset = 0;
  let originalOffset = 0;
  for (let i = 0; i < chars.length; i++) {
    if (targetUtf16 === normalizedOffset) return originalOffset;
    let normalizedChar = chars[i];
    let consumed = 1;
    if (normalizedChar === "\r" && chars[i + 1] === "\n") {
      normalizedChar = "\n";
      consumed = 2;
      i++;
    } else if (normalizedChar === "\r") normalizedChar = "\n";
    const nextOffset = normalizedOffset + normalizedChar.length;
    if (targetUtf16 < nextOffset) return originalOffset;
    if (targetUtf16 === nextOffset) return originalOffset + consumed;
    normalizedOffset = nextOffset;
    originalOffset += consumed;
  }
  return originalOffset;
}

type ReplayChoice = ReplayOption | { id: null; has_baseline: boolean };

export default function Home() {
  const [locale, setLocale] = useState<Locale>("en");
  const t = copy[locale];
  const [screen, setScreen] = useState<
    "landing" | "compose" | "preview" | "processing" | "results" | "error"
  >("landing");
  const [docs, setDocs] = useState<[DraftDoc, DraftDoc]>([
    blankDoc(),
    blankDoc(),
  ]);
  const [topics, setTopics] = useState<Topic[]>(TOPICS);
  const [sameJob, setSameJob] = useState(false);
  const [mode, setMode] = useState<CompareRequest["mode"]>("local");
  const [cloudConsent, setCloudConsent] = useState(false);
  const [directBaseline, setDirectBaseline] = useState(false);
  const [examples, setExamples] = useState<ExampleScenario[]>([]);
  const [replayWarning, setReplayWarning] = useState(false);
  const [replays, setReplays] = useState<ReplayChoice[]>([]);
  const [selectedReplay, setSelectedReplay] = useState<ReplayChoice | null>(null);
  const [evaluation, setEvaluation] = useState<EvaluationSummary | null>(null);
  const [filterStatus, setFilterStatus] = useState<Status | "all">("all");
  const [modelAvailable, setModelAvailable] = useState(false);
  const [optionsChecked, setOptionsChecked] = useState(false);
  const [serviceReady, setServiceReady] = useState(false);
  const [message, setMessage] = useState("");
  const [busyStage, setBusyStage] = useState("");
  const [result, setResult] = useState<CompareResponse | null>(null);
  const [previewDocuments, setPreviewDocuments] = useState<Document[] | null>(
    null,
  );
  const [filterTopic, setFilterTopic] = useState<Topic | "all">("all");
  const [expandedSources, setExpandedSources] = useState<string[]>([]);
  const [isSample, setIsSample] = useState(false);
  const [busy, setBusy] = useState(false);
  const controller = useRef<AbortController | null>(null);
  const generation = useRef(0);
  const selectionRefs = [
    useRef<HTMLTextAreaElement>(null),
    useRef<HTMLTextAreaElement>(null),
  ];

  useEffect(() => {
    document.documentElement.lang = locale;
  }, [locale]);
  useEffect(() => {
    fetch("/api/options")
      .then((r) => {
        if (!r.ok) throw new Error("unavailable");
        return r.json();
      })
      .then((v: CompareOptions) => {
        setReplayWarning(Boolean(v?.replay_warning));
        setReplays(v?.replays ?? (v?.replay_available
          ? [{ id: null, has_baseline: Boolean(v.replay_has_baseline) }]
          : []));
        setModelAvailable(Boolean(v?.model_available));
        setServiceReady(true);
      })
      .catch(() => {
        setModelAvailable(false);
        setServiceReady(false);
      })
      .finally(() => setOptionsChecked(true));
    fetch("/api/examples").then((r) => r.ok ? r.json() : []).then(setExamples).catch(() => {});
    fetch("/api/evaluation-summary").then((r) => r.ok ? r.json() : null).then(setEvaluation).catch(() => {});
  }, []);
  useEffect(() => {
    if (screen !== "landing")
      document
        .getElementById("workspace")
        ?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [screen]);

  const replayHasBaseline = (selectedReplay ?? replays[0])?.has_baseline ?? false;
  const byteCount = utf8Bytes(docs[0].text) + utf8Bytes(docs[1].text);
  const maxExceeded =
    byteCount > 256 * 1024 ||
    docs.some((doc) => codepoints(doc.text).length > 12000);
  const canContinue =
    sameJob &&
    docs.every((doc) => doc.text.trim().length > 0) &&
    topics.length > 0 &&
    !maxExceeded;

  function beginOperation() {
    controller.current?.abort();
    const active = new AbortController();
    controller.current = active;
    const id = ++generation.current;
    return {
      active,
      id,
      current: () => generation.current === id && !active.signal.aborted,
    };
  }
  function invalidatePending() {
    generation.current++;
    if (controller.current) {
      controller.current.abort();
      controller.current = null;
      setBusy(false);
    }
  }

  function updateDoc(index: 0 | 1, update: Partial<DraftDoc>) {
    invalidatePending();
    setDocs(
      (current) =>
        current.map((doc, i) => {
          if (i !== index) return doc;
          const next = { ...doc, ...update };
          if (update.text !== undefined) next.unclear = [];
          return next;
        }) as [DraftDoc, DraftDoc],
    );
    setPreviewDocuments(null);
    setIsSample(false);
    setMessage("");
  }
  function toggleTopic(topic: Topic) {
    invalidatePending();
    setTopics((current) =>
      current.includes(topic)
        ? current.filter((item) => item !== topic)
        : TOPICS.filter((item) => item === topic || current.includes(item)),
    );
  }
  function markSelected(index: 0 | 1) {
    const field = selectionRefs[index].current;
    if (!field || field.selectionStart === field.selectionEnd) return;
    const doc = docs[index];
    const start = textareaOffsetToCodepoint(doc.text, field.selectionStart);
    const end = textareaOffsetToCodepoint(doc.text, field.selectionEnd);
    const ranges = [...doc.unclear, { start_char: start, end_char: end }].sort(
      (a, b) => a.start_char - b.start_char,
    );
    const merged = ranges.reduce<UnclearRange[]>((all, range) => {
      const last = all.at(-1);
      if (last && range.start_char <= last.end_char)
        last.end_char = Math.max(last.end_char, range.end_char);
      else all.push({ ...range });
      return all;
    }, []);
    updateDoc(index, { unclear: merged });
  }
  async function loadFile(index: 0 | 1, event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    const requestGeneration = generation.current;
    if (file.size > 128 * 1024) {
      setMessage(t.sizeError);
      return;
    }
    try {
      const content = new TextDecoder("utf-8", { fatal: true }).decode(
        await file.arrayBuffer(),
      );
      if (requestGeneration !== generation.current) return;
      if (codepoints(content).length > 12000) {
        setMessage(t.sizeError);
        return;
      }
      updateDoc(index, { text: content });
    } catch {
      setMessage(t.fileError);
    }
  }
  function requestBody(useMode: CompareRequest["mode"]): CompareRequest {
    return {
      locale,
      same_job: true,
      topics,
      documents: docs.map((doc, index) => ({
        role: index === 0 ? ("advertisement" as const) : ("contract" as const),
        text: doc.text,
        language: doc.language,
        scope: doc.scope,
        document_date: doc.date || null,
        missing_attachment: doc.missing,
        unclear_ranges: doc.unclear,
      })) as [InputDocument, InputDocument],
      mode: useMode,
      cloud_consent: useMode === "live" && cloudConsent,
      direct_baseline: directBaseline && (useMode === "live" || (useMode === "fixture_replay" && replayHasBaseline)),
    };
  }
  function selectMode(nextMode: CompareRequest["mode"], hasBaseline = replayHasBaseline) {
    setMode(nextMode);
    setCloudConsent(false);
    setDirectBaseline(nextMode === "fixture_replay" && hasBaseline);
  }
  async function loadExample(scenario?: ExampleScenario, saved?: ReplayChoice) {
    const operation = beginOperation();
    setMessage("");
    setBusy(true);
    try {
      const path = saved?.id
        ? `/api/replay-example?id=${encodeURIComponent(saved.id)}`
        : saved ? "/api/replay-example" : "/api/example";
      const response = scenario ? null : await fetch(path, {
        signal: operation.active.signal,
      });
      if (response && !response.ok) throw new Error(t.errorTitle);
      const example = scenario?.request ?? (await response!.json()) as CompareRequest;
      const previewResponse = await fetch("/api/preview", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(example),
        signal: operation.active.signal,
      });
      if (!previewResponse.ok) throw new Error(t.errorTitle);
      const previewResult = (await previewResponse.json()) as {
        documents: Document[];
      };
      if (!operation.current()) return;
      setDocs(
        example.documents.map((doc) => ({
          text: doc.text,
          language: doc.language,
          scope: doc.scope,
          date: doc.document_date || "",
          missing: doc.missing_attachment,
          unclear: doc.unclear_ranges,
        })) as [DraftDoc, DraftDoc],
      );
      setPreviewDocuments(previewResult.documents);
      setTopics(example.topics);
      setSameJob(true);
      setSelectedReplay(saved ?? null);
      selectMode(saved ? "fixture_replay" : "local", saved?.has_baseline);
      setIsSample(!saved);
      setScreen("preview");
    } catch (error) {
      if (
        operation.current() &&
        !(error instanceof DOMException && error.name === "AbortError")
      )
        setMessage(
          locale === "en"
            ? "The fictional example is not available right now."
            : "目前無法載入虛構案例。",
        );
    } finally {
      if (operation.current()) {
        setBusy(false);
        controller.current = null;
      }
    }
  }
  async function preview(e: FormEvent) {
    e.preventDefault();
    setMessage("");
    if (!docs.every((doc) => doc.text.trim())) {
      setMessage(t.emptyError);
      return;
    }
    if (!topics.length) {
      setMessage(t.topicError);
      return;
    }
    if (!sameJob) {
      setMessage(t.sameJobRequired);
      return;
    }
    if (maxExceeded) {
      setMessage(t.sizeError);
      return;
    }
    const operation = beginOperation();
    setBusy(true);
    try {
      const response = await fetch("/api/preview", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(requestBody("local")),
        signal: operation.active.signal,
      });
      if (!response.ok) {
        const data = await response.json().catch(() => null);
        throw new Error(data?.message || t.errorTitle);
      }
      const previewResult = (await response.json()) as {
        documents: Document[];
      };
      if (!operation.current()) return;
      setPreviewDocuments(previewResult.documents);
      setScreen("preview");
    } catch (error) {
      if (
        operation.current() &&
        !(error instanceof DOMException && error.name === "AbortError")
      )
        setMessage(error instanceof Error ? error.message : t.errorTitle);
    } finally {
      if (operation.current()) {
        setBusy(false);
        controller.current = null;
      }
    }
  }
  async function runComparison() {
    if (mode === "live" && (!cloudConsent || !modelAvailable)) {
      setMessage(!modelAvailable ? t.liveUnavailable : t.cloudHint);
      return;
    }
    setMessage("");
    setResult(null);
    setExpandedSources([]);
    setScreen("processing");
    setBusy(true);
    const operation = beginOperation();
    setBusyStage(
      locale === "en" ? "Comparing the selected documents" : "正在比對選定文件",
    );
    try {
      const response = await fetch("/api/compare", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(requestBody(mode)),
        signal: operation.active.signal,
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data?.message || t.errorTitle);
      if (!operation.current()) return;
      setResult(data as CompareResponse);
      setFilterTopic("all");
      setFilterStatus("all");
      setScreen("results");
    } catch (error) {
      if (
        operation.current() &&
        !(error instanceof DOMException && error.name === "AbortError")
      ) {
        setMessage(error instanceof Error ? error.message : t.errorTitle);
        setScreen("error");
      }
    } finally {
      if (operation.current()) {
        setBusy(false);
        controller.current = null;
      }
    }
  }
  function useLocalFallback() {
    selectMode("local");
    setMessage("");
    setScreen("preview");
  }
  function cancelAndClear() {
    controller.current?.abort();
    reset();
  }
  function reset() {
    invalidatePending();
    setDocs([blankDoc(), blankDoc()]);
    setPreviewDocuments(null);
    setTopics(TOPICS);
    setSameJob(false);
    setSelectedReplay(null);
    selectMode("local");
    setResult(null);
    setMessage("");
    setIsSample(false);
    setExpandedSources([]);
    setScreen("compose");
  }
  const visibleUnits = useMemo(
    () =>
      (result?.units || []).filter(
        (unit) => (filterTopic === "all" || unit.topic === filterTopic) && (filterStatus === "all" || unit.status === filterStatus),
      ),
    [result, filterTopic, filterStatus],
  );
  function downloadQuestions() {
    if (!result) return;
    const scope = result.documents.map(
      (doc) =>
        doc.id +
        " · " +
        (doc.scope === "full"
          ? "Full document / 完整文件"
          : "Selected clauses / 選定條文") +
        (doc.document_date ? " · " + doc.document_date : ""),
    );
    const lines = [
      "MigrantContract · Questions to check｜簽約前核對問題",
      "Run / 比對編號 " + result.run_id,
      ...scope,
      "",
      ...result.units.flatMap((unit) => {
        if (!unit.questions_en.length && !unit.questions_zh.length) return [];
        const paragraphs = [
          ...new Set(unit.evidence_spans.map((span) => span.paragraph_id)),
        ];
        return [
          topicLabel(unit.topic, "en") + "｜" + topicLabel(unit.topic, "zh-TW"),
          statusLabel(unit.status, "en") +
            "｜" +
            statusLabel(unit.status, "zh-TW"),
          ...unit.questions_en.map((question) => "• " + question),
          ...unit.questions_zh.map((question) => "• " + question),
          ...(paragraphs.length
            ? ["Source / 原文段落 " + paragraphs.join(", ")]
            : []),
          "",
        ];
      }),
      "Findings cover only the documents provided. For labour information in Taiwan, call 1955.",
      "結果限於本次提供的文字。若需臺灣勞動權益資訊，可撥打 1955。",
    ];
    const blob = new Blob(["\uFEFF", lines.join("\n")], {
      type: "text/plain;charset=utf-8",
    });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = "migrantcontract-questions.txt";
    link.click();
    URL.revokeObjectURL(link.href);
  }

  const baselineOption = (mode === "live" || (mode === "fixture_replay" && replayHasBaseline)) && (
    <label className="checkline baseline-option">
      <input
        type="checkbox"
        checked={directBaseline}
        onChange={(event) => setDirectBaseline(event.target.checked)}
      />
      <span className="check-ui" />
      <span>{mode === "live" ? t.baseline.liveOption : t.baseline.replayOption}</span>
    </label>
  );

  return (
    <main>
      <header className="topbar">
        <a className="brand" href="#top" onClick={() => setScreen("landing")}>
          <span className="brand-mark" aria-hidden="true">
            m
          </span>
          <span>
            Migrant<span className="brand-light">Contract</span>
          </span>
        </a>
        <div className="top-actions">
          <span className="connection">
            <i />
            {serviceReady
              ? t.ready
              : optionsChecked
                ? t.serviceUnavailable
                : t.readyUnknown}
          </span>
          <button
            className="locale-switch"
            onClick={() => setLocale(locale === "en" ? "zh-TW" : "en")}
            aria-label={
              // Accessible name starts with the visible label (WCAG 2.5.3).
              locale === "en" ? "繁中：切換為繁體中文" : "EN: Switch to English"
            }
          >
            {locale === "en" ? "繁中" : "EN"}
          </button>
        </div>
      </header>

      {screen === "landing" && (
        <>
          <section className="hero" id="top">
            <div className="hero-copy">
              <h1>{t.hero}</h1>
              <p className="hero-intro">{t.intro}</p>
              <div className="hero-actions">
                <button
                  className="button button-primary"
                  onClick={() => setScreen("compose")}
                >
                  {t.start}
                  <span aria-hidden="true">↗</span>
                </button>
                <button
                  className="button button-quiet"
                  onClick={() => loadExample()}
                  disabled={busy}
                >
                  {t.example}
                  <span aria-hidden="true">→</span>
                </button>
              </div>
              <ExampleSelector examples={examples} locale={locale} busy={busy} replays={replays} onLoad={loadExample} />
              <p className="scope-note">
                <span className="shield-icon" aria-hidden="true">
                  ◈
                </span>
                {t.scope}
              </p>
            </div>
            <div
              className="hero-visual"
              aria-label="Illustration of two documents being compared"
            >
              <div className="visual-topline">
                <span>{locale === "en" ? "DOCUMENT CHECK" : "文件核對"}</span>
                <span>EN / 中文</span>
              </div>
              <div className="paper-stack">
                <div className="paper paper-back">
                  <span className="paper-kicker">{t.contract}</span>
                  <span className="paper-line wide" />
                  <span className="paper-line" />
                  <span className="paper-line shorter" />
                  <span className="paper-highlight">NTD 33,000</span>
                  <span className="paper-line wide" />
                </div>
                <div className="paper paper-front">
                  <span className="paper-kicker">{t.ad}</span>
                  <span className="paper-line wide" />
                  <span className="paper-highlight muted-highlight">
                    NTD 34,000
                  </span>
                  <span className="paper-line shorter" />
                  <span className="paper-line wide" />
                  <span className="paper-line" />
                </div>
                <div className="compare-stamp">
                  <span>↔</span>
                  <small>{locale === "en" ? "Compare" : "比對"}</small>
                </div>
              </div>
            </div>
          </section>
          <section className="trust-row">
            <article className="trust-card">
              <div>
                <h3>{t.local}</h3>
                <p>{t.localText}</p>
              </div>
            </article>
            <article className="trust-card">
              <div>
                <h3>{t.noLogin}</h3>
                <p>{t.noLoginText}</p>
              </div>
            </article>
            <article className="trust-card">
              <div>
                <h3>{t.grounded}</h3>
                <p>{t.groundedText}</p>
              </div>
            </article>
          </section>
          <section className="how-row">
            <div>
              <h2>{locale === "en" ? "How it works" : "操作方式"}</h2>
            </div>
            <div className="how-step">
              <span>1</span>
              <div>
                <b>{locale === "en" ? "Add both documents" : "加入兩份文件"}</b>
                <p>
                  {locale === "en"
                    ? "Paste the full text or selected clauses."
                    : "貼上全文或要核對的條文。"}
                </p>
              </div>
            </div>
            <div className="how-step">
              <span>2</span>
              <div>
                <b>
                  {locale === "en" ? "Review the findings" : "查看比對結果"}
                </b>
                <p>
                  {locale === "en"
                    ? "Open the original passages from both sides."
                    : "逐項查看招募與契約的原文。"}
                </p>
              </div>
            </div>
            <div className="how-step">
              <span>3</span>
              <div>
                <b>
                  {locale === "en" ? "Download your questions" : "下載核對問題"}
                </b>
                <p>
                  {locale === "en"
                    ? "Take the checklist to your next conversation."
                    : "帶著具體問題向文件提供者確認。"}
                </p>
              </div>
            </div>
          </section>
        </>
      )}

      {screen !== "landing" && (
        <section className="workspace" id="workspace">
          <div className="workspace-heading">
            <div>
              <h1>
                {screen === "results"
                  ? t.results
                  : screen === "preview"
                    ? t.preview
                    : t.workspace}
              </h1>
              <p>{screen === "preview" ? t.previewIntro : t.scope}</p>
            </div>
            <span className="scope-chip">
              <span />{" "}
              {locale === "en"
                ? "Taiwan manufacturing · EN / 中文"
                : "臺灣製造業 · 中英文件"}
            </span>
          </div>

          {screen !== "processing" && <ExampleSelector examples={examples} locale={locale} busy={busy} replays={replays} onLoad={loadExample} />}
          {screen === "compose" && (
            <form onSubmit={preview}>
              <div className="same-job-row">
                <label className="checkline">
                  <input
                    type="checkbox"
                    checked={sameJob}
                    onChange={(e) => setSameJob(e.target.checked)}
                  />
                  <span className="check-ui" />
                  <span>{t.sameJob}</span>
                </label>
                <span className="same-job-note">
                  {locale === "en"
                    ? "Required to compare fairly"
                    : "比對前請確認"}
                </span>
              </div>
              <div className="document-grid">
                {([0, 1] as const).map((index) => (
                  <article className="doc-panel" key={index}>
                    <div className="doc-head">
                      <div>
                        <span
                          className={`doc-icon ${index === 0 ? "doc-icon-ad" : "doc-icon-contract"}`}
                        >
                          {index === 0 ? "A" : "C"}
                        </span>
                        <div>
                          <h2>{index === 0 ? t.ad : t.contract}</h2>
                        </div>
                      </div>
                      <label className="file-button">
                        <input
                          type="file"
                          accept=".txt,text/plain"
                          onChange={(e) => loadFile(index, e)}
                        />
                        ＋ {t.choose}
                      </label>
                    </div>
                    <textarea
                      ref={selectionRefs[index]}
                      aria-label={index === 0 ? t.ad : t.contract}
                      value={docs[index].text}
                      onChange={(e) =>
                        updateDoc(index, { text: e.target.value })
                      }
                      placeholder={index === 0 ? t.adHint : t.contractHint}
                      spellCheck={false}
                    />
                    <div className="field-meta">
                      <span>
                        {codepoints(docs[index].text).length.toLocaleString()}{" "}
                        {t.chars}
                      </span>
                      <span>{index === 0 ? "A" : "C"} · UTF-8</span>
                    </div>
                    <div className="doc-controls">
                      <label>
                        {t.language}
                        <select
                          value={docs[index].language}
                          onChange={(e) =>
                            updateDoc(index, {
                              language: e.target.value as DraftDoc["language"],
                            })
                          }
                        >
                          <option value="en">English</option>
                          <option value="zh-TW">繁體中文</option>
                          <option value="mixed">English + 中文</option>
                        </select>
                      </label>
                      <label>
                        {t.scopeLabel}
                        <select
                          value={docs[index].scope}
                          onChange={(e) =>
                            updateDoc(index, {
                              scope: e.target.value as DraftDoc["scope"],
                            })
                          }
                        >
                          <option value="full">{t.full}</option>
                          <option value="selected_clauses">{t.excerpt}</option>
                        </select>
                      </label>
                      <label className="date-field">
                        {t.date}
                        <input
                          type="date"
                          value={docs[index].date}
                          onChange={(e) =>
                            updateDoc(index, { date: e.target.value })
                          }
                        />
                      </label>
                    </div>
                    <div className="doc-bottom">
                      <label className="mini-check">
                        <input
                          type="checkbox"
                          checked={docs[index].missing}
                          onChange={(e) =>
                            updateDoc(index, { missing: e.target.checked })
                          }
                        />
                        <span className="check-ui" />
                        {t.attachments}
                      </label>
                      <div className="unclear-row">
                        <span>{t.unclearHelp}</span>
                        <button
                          type="button"
                          className="text-button"
                          onClick={() => markSelected(index)}
                        >
                          {t.mark}
                        </button>
                        {docs[index].unclear.length > 0 && (
                          <button
                            type="button"
                            className="text-button"
                            onClick={() => updateDoc(index, { unclear: [] })}
                          >
                            {t.clearMark} ({docs[index].unclear.length})
                          </button>
                        )}
                      </div>
                    </div>
                  </article>
                ))}
              </div>
              <section className="topics-section">
                <div className="section-title-row">
                  <div>
                    <h2>{t.topics}</h2>
                  </div>
                  <button
                    type="button"
                    className="text-button"
                    onClick={() =>
                      setTopics(topics.length === TOPICS.length ? [] : TOPICS)
                    }
                  >
                    {topics.length === TOPICS.length
                      ? locale === "en"
                        ? "Clear selection"
                        : "取消全選"
                      : t.all}
                  </button>
                </div>
                <div className="topic-chips">
                  {TOPICS.map((topic) => (
                    <label
                      className={`topic-chip ${topics.includes(topic) ? "selected" : ""}`}
                      key={topic}
                    >
                      <input
                        type="checkbox"
                        checked={topics.includes(topic)}
                        onChange={() => toggleTopic(topic)}
                      />
                      <span className="topic-check">
                        {topics.includes(topic) ? "✓" : ""}
                      </span>
                      {copy[locale][topicLabelKey[topic]]}
                    </label>
                  ))}
                </div>
              </section>
              <section className="mode-section">
                <div className="mode-title">
                  <div>
                    <h2>{t.mode}</h2>
                  </div>
                </div>
                <div className="mode-options">
                  <label
                    className={`mode-card ${mode === "local" ? "active" : ""}`}
                  >
                    <input
                      type="radio"
                      name="mode"
                      value="local"
                      checked={mode === "local"}
                      onChange={() => selectMode("local")}
                    />
                    <span className="radio-ui" />
                    <div>
                      <b>{t.localMode}</b>
                      <p>{t.localText}</p>
                    </div>
                  </label>
                  <label
                    className={`mode-card ${mode === "live" ? "active" : ""} ${!modelAvailable ? "disabled" : ""}`}
                  >
                    <input
                      type="radio"
                      name="mode"
                      value="live"
                      checked={mode === "live"}
                      disabled={!modelAvailable}
                      onChange={() => selectMode("live")}
                    />
                    <span className="radio-ui" />
                    <div>
                      <b>{t.liveMode}</b>
                      <p>{!modelAvailable ? t.liveUnavailable : t.cloudHint}</p>
                    </div>
                  </label>
                  {replays.length > 0 && <label className={`mode-card ${mode === "fixture_replay" ? "active" : ""}`}>
                    <input type="radio" name="mode" value="fixture_replay" checked={mode === "fixture_replay"}
                      onChange={() => selectMode("fixture_replay")} />
                    <span className="radio-ui" /><div><b>{locale === "en" ? "Saved AI replay (offline)" : "已封存 AI 回放（離線）"}</b>
                    <p>{locale === "en" ? "Only the exact saved text, topics and scope can be replayed. Load the saved case above." : "僅能回放完全相同的封存文字、主題與範圍，請先載入上方封存案例。"}</p></div>
                  </label>}
                </div>
                {mode === "live" && (
                  <label className="cloud-consent">
                    <input
                      type="checkbox"
                      checked={cloudConsent}
                      onChange={(e) => setCloudConsent(e.target.checked)}
                    />
                    <span className="check-ui" />
                    <span>
                      {t.cloud}
                      <small>{t.cloudHint}</small>
                    </span>
                  </label>
                )}
                {baselineOption}
              </section>
              {message && (
                <p className="form-error" role="alert">
                  {message}
                </p>
              )}
              <div className="form-footer">
                <div className="limit-note">
                  {maxExceeded ? (
                    <span className="form-error">{t.sizeError}</span>
                  ) : (
                    <>
                      {t.wordsLimit}
                      <span>{byteCount.toLocaleString()} / 262,144 bytes</span>
                    </>
                  )}
                </div>
                <div className="form-actions">
                  <button
                    type="button"
                    className="button button-quiet"
                    onClick={reset}
                  >
                    {t.clear}
                  </button>
                  <button
                    type="submit"
                    className="button button-primary"
                    disabled={!canContinue || busy}
                  >
                    {t.continue}
                    <span aria-hidden="true">→</span>
                  </button>
                </div>
              </div>
            </form>
          )}

          {screen === "preview" && (
            <>
              <div className="preview-note">
                <span className="preview-lock">◈</span>
                <div>
                  <b>
                    {isSample
                      ? t.sampleLabel
                      : locale === "en"
                        ? "Review before comparing"
                        : "比對前請確認"}
                  </b>
                  <p>{t.previewIntro}</p>
                </div>
              </div>
              <div className="preview-docs">
                {docs.map((doc, index) => {
                  const docId = index === 0 ? "A" : "C";
                  const previewDoc = previewDocuments?.find(
                    (item) => item.id === docId,
                  );
                  return (
                    <article className="preview-document" key={index}>
                      <header>
                        <span className="doc-icon">{docId}</span>
                        <div>
                          <b>{index === 0 ? t.ad : t.contract}</b>
                          <small>
                            {doc.scope === "full" ? t.full : t.selectedOnly}
                            {doc.date ? ` · ${doc.date}` : ""}
                          </small>
                        </div>
                        <button
                          className="text-button"
                          onClick={() => setScreen("compose")}
                        >
                          {t.edit}
                        </button>
                      </header>
                      {previewDoc ? (
                        <div className="preview-lines">
                          {previewDoc.paragraphs.map((paragraph) => (
                            <PreviewParagraph
                              key={paragraph.id}
                              paragraph={paragraph}
                              document={previewDoc}
                            />
                          ))}
                        </div>
                      ) : (
                        <pre>{doc.text}</pre>
                      )}
                      <footer>
                        {doc.missing && (
                          <span className="notice-tag">{t.missing}</span>
                        )}
                        {doc.unclear.length > 0 && (
                          <span className="notice-tag">{t.unclearFlag}</span>
                        )}
                        <span>
                          {codepoints(doc.text).length.toLocaleString()}{" "}
                          {t.chars}
                        </span>
                      </footer>
                    </article>
                  );
                })}
              </div>
              {baselineOption}
              <div className="preview-runbar">
                <div className="mode-mini">
                  <span className="footer-dot" />
                  {mode === "local" ? t.localMode : mode === "live" ? t.liveMode : (locale === "en" ? "Saved AI replay (offline)" : "已封存 AI 回放（離線）")}
                  {mode === "live" && cloudConsent ? (
                    <span className="notice-tag">
                      {locale === "en" ? "Consent given" : "已同意"}
                    </span>
                  ) : null}
                </div>
                <div className="form-actions">
                  <button
                    className="button button-quiet"
                    onClick={() => setScreen("compose")}
                  >
                    {t.back}
                  </button>
                  <button
                    className="button button-primary"
                    disabled={
                      mode === "live" && (!cloudConsent || !modelAvailable)
                    }
                    onClick={runComparison}
                  >
                    {t.run}
                    <span aria-hidden="true">→</span>
                  </button>
                </div>
              </div>
            </>
          )}

          {screen === "processing" && (
            <div className="processing-card" role="status">
              <div className="processing-orbit">
                <span />
                <span />
                <span />
              </div>
              <h2>{busyStage}</h2>
              <p>
                {locale === "en"
                  ? "No percentage estimate. The comparison uses the selected text and topics."
                  : "不顯示估算進度；比對僅使用你選定的文字與主題。"}
              </p>
              <button className="button button-quiet" onClick={cancelAndClear}>
                {t.cancel}
              </button>
            </div>
          )}

          {screen === "error" && (
            <div className="error-panel" role="alert">
              <span className="error-icon">!</span>
              <h2>{t.errorTitle}</h2>
              <p>{message}</p>
              <div className="form-actions">
                <button
                  className="button button-quiet"
                  onClick={() => setScreen("preview")}
                >
                  {t.backToText}
                </button>
                {mode !== "local" && (
                  <button
                    className="button button-quiet"
                    onClick={useLocalFallback}
                  >
                    {t.useLocal}
                  </button>
                )}
                <button
                  className="button button-primary"
                  onClick={runComparison}
                >
                  {t.retry}
                </button>
              </div>
            </div>
          )}

          {screen === "results" && result && (
            <section className="results">
              <div className="result-summary">
                <div>
                  <span className="mode-label">
                    <i className="footer-dot" />
                    {result.mode === "fixture_replay"
                      ? (result.replay_source_kind ? (locale === "en" ? "SAVED AI REPLAY · OFFLINE" : "已封存 AI 回放 · 離線") : (locale === "en" ? "SAVED FIXTURE REPLAY · TEST" : "封存測試資料回放"))
                      : result.mode === "live"
                        ? t.live
                        : t.localResult}
                  </span>
                  <p>{t.resultNote}</p>
                  <p>
                    {result.documents
                      .map((doc) => {
                        const label =
                          doc.role === "advertisement" ? t.ad : t.contract;
                        const scope =
                          doc.scope === "full" ? t.full : t.selectedOnly;
                        return [label, scope, doc.document_date]
                          .filter(Boolean)
                          .join(" · ");
                      })
                      .join(" / ")}
                  </p>
                </div>
                <div className="summary-totals">
                  {Object.entries(result.summary_counts).map(
                    ([status, count]) => (
                      <button type="button" key={status} aria-pressed={filterStatus === status}
                        onClick={() => setFilterStatus(filterStatus === status ? "all" : status as Status)}>
                        <b>{count}</b>
                        <span>{statusLabel(status as Status, locale)}</span>
                      </button>
                    ),
                  )}
                </div>
              </div>
              {result.subtotal && (
                <div className="subtotal-card">
                  <span className="calc-icon">∑</span>
                  <div>
                    <b>
                      {locale === "en"
                        ? "Subtotal after listed payroll deductions"
                        : "明列扣款後小計"}
                    </b>
                    <span>
                      {formatCalculation(result.subtotal)} ={" "}
                      <strong>
                        {formatNumber(result.subtotal.result)}{" "}
                        {result.subtotal.currency || result.subtotal.unit}
                      </strong>
                    </span>
                    <small>
                      {locale === "en"
                        ? "Only listed payroll deductions are included. This is not take-home pay."
                        : "僅扣除已列明的薪資扣款，不代表實領金額。"}
                    </small>
                  </div>
                </div>
              )}
              <div className="run-meta">
                {result.mode === "fixture_replay" && result.replay_source_kind && <span>{locale === "en" ? "Actual response model" : "實際回應模型"}: <b>{result.actual_model || (locale === "en" ? "Unknown / not recorded" : "未知／未記錄")}</b></span>}
                {result.prompt_version && <span>Prompt: <b>{result.prompt_version}</b></span>}
                {result.model_id && (
                  <span>
                    {result.mode === "fixture_replay" ? (locale === "en" ? "Recorded model label" : "封存模型標籤") : t.model}: <b>{result.model_id}</b>
                  </span>
                )}
                <span>
                  {t.ruleVersion}: <b>{result.rules_version}</b>
                </span>
                <span>
                  {t.duration}: <b>{result.timing_ms} ms</b>
                </span>
              </div>
              {result.direct_baseline && (
                <DirectBaselinePanel baseline={result.direct_baseline} result={result} locale={locale} />
              )}
              <div className="results-toolbar">
                <button className="text-button" onClick={() => { setFilterStatus("all"); setFilterTopic("all"); }}>
                  {locale === "en" ? "Show all statuses and topics" : "顯示所有狀態與主題"}
                </button>
                <div>
                  <span className="section-kicker">
                    {result.units.length} {t.count}
                  </span>
                  <h2>{t.allFindings}</h2>
                </div>
                <label>
                  {t.filter}
                  <select
                    value={filterTopic}
                    onChange={(e) =>
                      setFilterTopic(e.target.value as Topic | "all")
                    }
                  >
                    <option value="all">{t.allFindings}</option>
                    {TOPICS.map((topic) => (
                      <option key={topic} value={topic}>
                        {copy[locale][topicLabelKey[topic]]}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              {visibleUnits.length === 0 ? (
                <div className="empty-results">{t.noFindings}</div>
              ) : (
                <div className="finding-list">
                  {visibleUnits.map((unit) => (
                    <FindingCard
                      key={unit.unit_id}
                      unit={unit}
                      result={result}
                      locale={locale}
                      expanded={expandedSources.includes(unit.unit_id)}
                      toggle={() =>
                        setExpandedSources((ids) =>
                          ids.includes(unit.unit_id)
                            ? ids.filter((id) => id !== unit.unit_id)
                            : [...ids, unit.unit_id],
                        )
                      }
                    />
                  ))}
                </div>
              )}
              {result.warnings.length > 0 && (
                <div className="warnings-box">
                  <b>{t.warnings}</b>
                  <ul>
                    {result.warnings.map((warning, i) => (
                      <li key={i}>{warningLabel(warning, locale)}</li>
                    ))}
                  </ul>
                </div>
              )}
              <div className="results-actions">
                <button
                  className="button button-primary"
                  onClick={downloadQuestions}
                >
                  <span aria-hidden="true">↓</span>
                  {t.download}
                </button>
                <button
                  className="button button-quiet"
                  onClick={() => window.print()}
                >
                  {t.print}
                </button>
                <button
                  className="button button-quiet"
                  onClick={() => setScreen("compose")}
                >
                  {t.newRun}
                </button>
                <button className="button button-quiet" onClick={reset}>
                  {t.clearResult}
                </button>
              </div>
            </section>
          )}
        </section>
      )}

      {replayWarning && <p className="evaluation-panel" role="status">{locale === "en" ? "One or more saved replays could not be loaded. Check the backend replay configuration. Local comparison remains available." : "有封存回放無法載入。請檢查後端回放設定，仍可進行本機比對。"}</p>}
      <details className="evaluation-panel">
        <summary>{locale === "en" ? "Why not ask a general AI? Architecture and evidence" : "為什麼不直接問一般 AI？架構與實證"}</summary>
        <p>{locale === "en" ? "V0 asks the model directly. V2 extracts claims, verifies exact source quotes, then applies deterministic five-state rules and Decimal arithmetic." : "V0 直接請模型判斷。V2 先抽取主張、驗證逐字原文，再以確定性五態規則及 Decimal 運算核對。"}</p>
        {!evaluation?.available ? <p>{locale === "en" ? "Formal human-adjudicated test results are unavailable. Exploratory runs are not formal research scores." : "尚無正式人核測試成績。探索性試跑不代表正式研究分數。"}</p> : <>
          <p>{locale === "en" ? "Formal human-adjudicated frozen test" : "正式人核凍結測試"}</p>
          {Object.entries(evaluation.variants).map(([variant, metrics]) => <div key={variant}><b>{variant}</b><ul>
            {Object.entries(metrics).map(([name, metric]) => <li key={name}>{evaluationMetricLabel(name, locale)}: {metric.numerator}/{metric.denominator} · {metric.value === null ? "N/A" : `${(metric.value * 100).toFixed(1)}%`}</li>)}
          </ul></div>)}
        </>}
      </details>
      <footer className="site-footer">
        <a className="brand" href="#top">
          <span className="brand-mark">m</span>
          <span>
            Migrant<span className="brand-light">Contract</span>
          </span>
        </a>
        <span>
          {locale === "en"
            ? "A document comparison aid. Not legal advice."
            : "文件比對工具，不提供法律意見。"}
        </span>
        <a
          href="https://fw.wda.gov.tw/wda-employer/home/file/2c95efb3a0fa9fe101a0fb88a4780619"
          target="_blank"
          rel="noreferrer"
        >
          {locale === "en"
            ? "Official information ↗"
            : "勞動部勞動力發展署資訊 ↗"}
        </a>
      </footer>
    </main>
  );
}

function ExampleSelector({examples, locale, busy, replays, onLoad}: {
  examples: ExampleScenario[]; locale: Locale; busy: boolean; replays: ReplayChoice[];
  onLoad: (example?: ExampleScenario, saved?: ReplayChoice) => Promise<void>;
}) {
  return <div className="example-selector" aria-label={copy[locale].sampleLabel}>
    <span>{copy[locale].sampleLabel}</span>
    {examples.map((example) => <button className="button button-quiet" type="button" key={example.id}
      disabled={busy} onClick={() => onLoad(example)}>{locale === "en" ? example.name_en : example.name_zh}</button>)}
    {replays.map((replay) => {
      const label = replay.id === null || replays.length === 1
        ? (locale === "en" ? "Load saved AI replay (offline)" : "載入已封存 AI 回放（離線）")
        : (locale === "en" ? `Saved AI replay · ${replay.name_en}` : `已封存 AI 回放・${replay.name_zh}`);
      return <button className="button button-quiet" type="button" key={`replay-${replay.id ?? "default"}`}
        disabled={busy} onClick={() => onLoad(undefined, replay)}>{label}</button>;
    })}
  </div>;
}

function StatusPill({ status, locale }: { status: Status; locale: Locale }) {
  return (
    <span className={`status-pill ${status.toLowerCase()}`}>
      <i aria-hidden="true" />
      {statusLabel(status, locale)}
    </span>
  );
}

function DirectBaselinePanel({ baseline, result, locale }: {
  baseline: DirectBaseline;
  result: Pick<CompareResponse, "units" | "model_id" | "actual_model">;
  locale: Locale;
}) {
  const t = copy[locale].baseline;
  const statusKey = (units: { status: Status }[]) =>
    [...new Set(units.map((unit) => unit.status))].sort().join("|");
  const differing = new Set(
    TOPICS.filter((topic) => {
      const direct = baseline.units.filter((unit) => unit.topic === topic && unit.in_scope);
      const system = result.units.filter((unit) => unit.topic === topic);
      return (direct.length || system.length) && statusKey(direct) !== statusKey(system);
    }),
  );
  const counts = [
    [t.differsCount, differing.size],
    [t.directRows, baseline.units.length],
    [t.outsideRows, baseline.out_of_scope_count],
    [t.unverifiedRows, baseline.unverified_evidence_count],
    [t.systemRows, result.units.length],
  ] as const;
  function subtypeText(subtype: string) {
    return subtypeLabels.get(subtype)?.[locale === "en" ? 0 : 1]
      ?? (subtype === "unknown" ? t.unknownType : subtype.replaceAll("_", " "));
  }
  return (
    <section className="baseline-panel" aria-labelledby="baseline-title">
      <header>
        <span className="baseline-source">{baseline.source === "live" ? t.live : t.replay}</span>
        <h2 id="baseline-title">{t.title}</h2>
        <p>{t.note}</p>
      </header>
      <div className="baseline-meta">
        <span>{t.directModel} · <b>{baseline.model_id || t.unknownModel}</b></span>
        <span>{t.actualModel} · <b>{baseline.actual_model || t.unknownModel}</b></span>
        <span>{t.systemModel} · <b>{result.actual_model || result.model_id || t.unknownModel}</b></span>
        {!baseline.error_code && <span>{t.latency} · <b>{baseline.latency_ms} ms</b></span>}
      </div>
      {baseline.error_code ? (
        <p role="status">{t.unavailable}</p>
      ) : (
        <>
          <dl className="baseline-counts">
            {counts.map(([label, count]) => (
              <div key={label}><dt>{label}</dt><dd>{count}</dd></div>
            ))}
          </dl>
          {TOPICS.map((topic) => {
            const directRows = baseline.units.filter((unit) => unit.topic === topic);
            const systemRows = result.units.filter((unit) => unit.topic === topic);
            if (!directRows.length && !systemRows.length) return null;
            return (
              <div className={`baseline-topic ${differing.has(topic) ? "differs" : ""}`} key={topic}>
                <h3>
                  {topicLabel(topic, locale)}
                  {differing.has(topic) && <span className="baseline-differs">{t.differs}</span>}
                </h3>
                <div className="baseline-columns">
                  <div>
                    <h4>{t.direct}</h4>
                    {directRows.length ? (
                      <ul>
                        {directRows.map((unit, index) => (
                          <li key={index}>
                            <StatusPill status={unit.status} locale={locale} />
                            {unit.subtype && <span>{subtypeText(unit.subtype)}</span>}
                            <div className="baseline-flags">
                              {!unit.in_scope && <span>{t.outside}</span>}
                              <span>{unit.evidence_verified ? t.verified : t.unverified}</span>
                            </div>
                          </li>
                        ))}
                      </ul>
                    ) : <p>{t.noRows}</p>}
                  </div>
                  <div>
                    <h4>{t.system}</h4>
                    {systemRows.length ? (
                      <ul>
                        {systemRows.map((unit) => (
                          <li key={unit.unit_id}>
                            <StatusPill status={unit.status} locale={locale} />
                            <span>{subtypeText(unit.subtype)}</span>
                          </li>
                        ))}
                      </ul>
                    ) : <p>{t.noRows}</p>}
                  </div>
                </div>
              </div>
            );
          })}
        </>
      )}
    </section>
  );
}

function FindingCard({
  unit,
  result,
  locale,
  expanded,
  toggle,
}: {
  unit: Unit;
  result: CompareResponse;
  locale: Locale;
  expanded: boolean;
  toggle: () => void;
}) {
  const explanation =
    locale === "en" ? unit.explanation_en : unit.explanation_zh;
  const questions = locale === "en" ? unit.questions_en : unit.questions_zh;
  const statusClass = unit.status.toLowerCase();
  const spans = unit.evidence_spans || [];
  const docs = result.documents;
  const basisEntries = formatBasis(unit.basis || {}, locale);
  return (
    <article className={`finding-card status-${statusClass}`}>
      <header className="finding-head">
        <div className="finding-topic">
          <span className="topic-symbol">
            {unit.topic === "income"
              ? "¤"
              : unit.topic === "accommodation"
                ? "⌂"
                : unit.topic === "food"
                  ? "◒"
                  : unit.topic === "regular_rest"
                    ? "◷"
                    : "▦"}
          </span>
          <span>{topicLabel(unit.topic, locale)}</span>
        </div>
        <StatusPill status={unit.status} locale={locale} />
      </header>
      <h3>{explanation || unit.subtype.replaceAll("_", " ")}</h3>
      <div className="evidence-grid">
        {["A", "C"].map((docId) => {
          const evidence = spans.filter((span) => span.document_id === docId);
          return (
            <div className="evidence-quote" key={docId}>
              <span className="evidence-label">
                {docId === "A"
                  ? locale === "en"
                    ? "RECRUITMENT"
                    : "招募文字"
                  : locale === "en"
                    ? "CONTRACT"
                    : "契約"}
              </span>
              {evidence.length ? (
                evidence.map((span, i) => (
                  <blockquote key={`${span.paragraph_id}-${i}`}>
                    “{span.quote}”<small>{span.paragraph_id}</small>
                  </blockquote>
                ))
              ) : (
                <p className="missing-evidence">
                  {unit.status === "INSUFFICIENT_OR_UNCERTAIN"
                    ? locale === "en"
                      ? "No verified quote is available for this side."
                      : "此側目前沒有可驗證的原文引用。"
                    : locale === "en"
                      ? "No matching statement found in the text provided."
                      : "本次提供文字中未找到對應主張。"}
                </p>
              )}
              {docId === "C" && result.claims.filter((claim) =>
                unit.contract_claim_ids.includes(claim.claim_id) && claim.translation?.status === "machine_unreviewed"
              ).map((claim) => <div className="reference-translation" key={claim.claim_id}>
                <small>{locale === "en" ? "Machine translation · unreviewed" : "機器翻譯（未經人核）"}</small>
                <p>{claim.translation!.en}</p>
              </div>)}
              <button className="source-toggle" onClick={toggle}>
                {expanded
                  ? locale === "en"
                    ? "Hide source"
                    : "收起來源"
                  : locale === "en"
                    ? `View source${evidence.length ? ` · ${evidence.length}` : ""}`
                    : `查看原文${evidence.length ? ` · ${evidence.length}` : ""}`}
                <span>↗</span>
              </button>
            </div>
          );
        })}
      </div>
      {basisEntries.length > 0 && (
        <div className="basis-row">
          <b>{locale === "en" ? "Comparison basis" : "比較基礎"}</b>
          {basisEntries.map((entry, i) => (
            <span key={`${entry.label}-${i}`}>
              <b>{entry.label}:</b> {entry.value}
            </span>
          ))}
        </div>
      )}
      {unit.segments?.length > 0 && (
        <div className="segment-list">
          <b>{locale === "en" ? "Applicable periods" : "適用期間"}</b>
          {unit.segments.map((segment, i) => (
            <div className="segment-item" key={`${segment.start_month}-${i}`}>
              <span>
                {segment.start_month == null
                  ? "—"
                  : `${locale === "en" ? "Month " : "第"}${segment.start_month}${locale === "en" ? "" : "月"}`}{" "}
                –{" "}
                {segment.end_month == null
                  ? locale === "en"
                    ? "ongoing"
                    : "持續"
                  : `${locale === "en" ? "Month " : "第"}${segment.end_month - 1}${locale === "en" ? "" : "月"}`}
              </span>
              <em className={`status-dot ${segment.status.toLowerCase()}`}>
                {statusLabel(segment.status, locale)}
              </em>
              {segment.calculation && (
                <span>
                  {formatCalculation(segment.calculation)} ={" "}
                  {formatNumber(segment.calculation.result)}{" "}
                  {segment.calculation.currency || segment.calculation.unit}
                </span>
              )}
            </div>
          ))}
        </div>
      )}
      {unit.calculation && (
        <div className="calculation-box">
          <span className="calc-icon">∑</span>
          <div>
            <b>
              {unit.calculation.operation === "minimum_shortfall"
                ? locale === "en"
                  ? "Shortfall against the stated minimum"
                  : "低於明示下限"
                : locale === "en"
                  ? "Contract minus recruitment"
                  : "契約金額減招募金額"}
            </b>
            <span>
              {formatCalculation(unit.calculation)} ={" "}
              {formatNumber(unit.calculation.result)}{" "}
              {unit.calculation.currency || unit.calculation.unit}
            </span>
            {unit.calculation.assumptions.length > 0 && (
              <small>
                {unit.calculation.assumptions
                  .map((item) =>
                    item === "gross"
                      ? locale === "en"
                        ? "before tax"
                        : "稅前"
                      : item === "base"
                        ? locale === "en"
                          ? "base pay"
                          : "基本薪資"
                        : item,
                  )
                  .join(" · ")}
              </small>
            )}
          </div>
        </div>
      )}
      {questions.length > 0 && (
        <div className="questions-box">
          <b>{locale === "en" ? "Questions to ask" : "可以進一步確認"}</b>
          <ul>
            {questions.map((question, i) => (
              <li key={i}>{question}</li>
            ))}
          </ul>
        </div>
      )}
      {expanded && (
        <div className="source-viewer">
          <div className="source-view-title">
            <span className="section-kicker">
              {locale === "en"
                ? "ORIGINAL TEXT · EXACT SOURCE LOCATION"
                : "文件原文 · 精確來源位置"}
            </span>
            <span>
              {locale === "en" ? "Original text is preserved" : "保留原始文字"}
            </span>
          </div>
          <div className="source-doc-grid">
            {docs.map((doc) => (
              <SourceDocument
                key={doc.id}
                doc={doc}
                evidence={spans.filter((span) => span.document_id === doc.id)}
                locale={locale}
              />
            ))}
          </div>
        </div>
      )}
    </article>
  );
}

function formatBasis(basis: Record<string, unknown>, locale: Locale) {
  const out: { label: string; value: string }[] = [];
  const sideNames: [string, string][] = [
    ["advertisement", locale === "en" ? "Recruitment" : "招募"],
    ["contract", locale === "en" ? "Contract" : "契約"],
  ];
  const sideLabels: Record<string, string> = {
    gross: locale === "en" ? "before tax" : "稅前",
    net: locale === "en" ? "after tax" : "稅後",
    base: locale === "en" ? "base pay" : "基本薪資",
    total: locale === "en" ? "total earnings" : "總收入",
    fixed: locale === "en" ? "fixed" : "固定",
    guaranteed_min: locale === "en" ? "guaranteed minimum" : "保證下限",
    possible_max: locale === "en" ? "possible maximum" : "可能上限",
    estimate: locale === "en" ? "estimate" : "估算",
  };
  for (const [key, label] of sideNames) {
    const claims = basis[key];
    if (!Array.isArray(claims)) continue;
    for (const item of claims) {
      if (!item || typeof item !== "object") continue;
      const claim = item as Record<string, unknown>;
      const quantity =
        claim.quantity && typeof claim.quantity === "object"
          ? (claim.quantity as Record<string, unknown>)
          : {};
      const value = typeof quantity.value === "string" ? quantity.value : null;
      const currency =
        typeof claim.currency === "string" && claim.currency !== ""
          ? claim.currency
          : null;
      const parts: string[] = [];
      if (value !== null)
        parts.push(`${formatNumber(value)}${currency ? ` ${currency}` : ""}`);
      else if (typeof quantity.text === "string" && quantity.text)
        parts.push(quantity.text);
      const period =
        claim.period && typeof claim.period === "object"
          ? (claim.period as Record<string, unknown>)
          : {};
      if (typeof period.unit === "string" && period.unit !== "contract") {
        const periodNames: Record<string, string> = {
          month: locale === "en" ? "month" : "月",
          year: locale === "en" ? "year" : "年",
          week: locale === "en" ? "week" : "週",
          day: locale === "en" ? "day" : "日",
        };
        const pName = periodNames[period.unit] || period.unit;
        const count = typeof period.count === "string" ? period.count : "1";
        parts.push(
          locale === "en"
            ? count === "1"
              ? `per ${pName}`
              : `every ${count} ${pName}s`
            : `每${count === "1" ? "" : count}${pName}`,
        );
      }
      if (typeof claim.tax_basis === "string" && sideLabels[claim.tax_basis])
        parts.push(sideLabels[claim.tax_basis]);
      const subtype =
        typeof claim.subtype === "string" ? subtypeLabels.get(claim.subtype)?.[locale === "en" ? 0 : 1] : null;
      if (subtype) parts.push(subtype);
      if (claim.includes_overtime === false)
        parts.push(locale === "en" ? "excluding overtime" : "不含加班");
      if (parts.length) out.push({ label, value: parts.join(" · ") });
    }
  }
  if (out.length) return out;
  const labels: Record<string, string> = {
    currency: locale === "en" ? "Currency" : "幣別",
    period: locale === "en" ? "Period" : "期間",
    modality: locale === "en" ? "Pay type" : "金額性質",
    tax_basis: locale === "en" ? "Tax basis" : "稅基",
    conditions: locale === "en" ? "Conditions" : "條件",
  };
  for (const [key, value] of Object.entries(basis)) {
    if (!labels[key] || value === null || value === undefined || value === "")
      continue;
    const display =
      typeof value === "string" && sideLabels[value]
        ? sideLabels[value]
        : typeof value === "string"
          ? value
          : null;
    if (display) out.push({ label: labels[key], value: display });
  }
  return out;
}

function SourceDocument({
  doc,
  evidence,
  locale,
}: {
  doc: Document;
  evidence: Unit["evidence_spans"];
  locale: Locale;
}) {
  const [fullText, setFullText] = useState(false);
  const selected = new Set(evidence.map((span) => span.paragraph_id));
  const contextIds = new Set<string>();
  doc.paragraphs.forEach((paragraph, index) => {
    if (selected.has(paragraph.id)) doc.paragraphs.slice(Math.max(0, index - 1), index + 2).forEach((p) => contextIds.add(p.id));
  });
  const label =
    doc.id === "A"
      ? locale === "en"
        ? "Recruitment message"
        : "招募訊息"
      : locale === "en"
        ? "Contract"
        : "契約";
  return (
    <div className="source-document">
      <h4>
        <span className="doc-icon">{doc.id}</span>
        {label}
      </h4>
      <div className="source-scope">
        {doc.scope === "full"
          ? locale === "en"
            ? "Full text"
            : "全文"
          : locale === "en"
            ? "Selected clauses"
            : "選定條文"}
        {doc.document_date ? ` · ${doc.document_date}` : ""}
        {doc.missing_attachment
          ? ` · ${locale === "en" ? "Missing attachment noted" : "有缺漏附件"}`
          : ""}
      </div>
      <button className="text-button" aria-pressed={fullText} onClick={() => setFullText(!fullText)}>{fullText ? (locale === "en" ? "Show quote and context" : "顯示引文與前後段落") : (locale === "en" ? "Show full document" : "顯示完整文件")}</button>
      {doc.paragraphs
        .filter(
          (paragraph) => fullText || selected.size === 0 || contextIds.has(paragraph.id),
        )
        .map((paragraph) => (
          <HighlightedParagraph
            key={paragraph.id}
            paragraph={paragraph}
            spans={evidence.filter(
              (span) => span.paragraph_id === paragraph.id,
            )}
          />
        ))}
      {selected.size === 0 && (
        <p className="source-empty">
          {locale === "en"
            ? "No verified citation was returned for this document."
            : "此文件沒有可驗證的引用位置。"}
        </p>
      )}
    </div>
  );
}

function PreviewParagraph({
  paragraph,
  document,
}: {
  paragraph: Paragraph;
  document: Document;
}) {
  const chars = codepoints(paragraph.text);
  const ranges = document.unclear_ranges
    .filter(
      (range) =>
        range.start_char < paragraph.end_char &&
        range.end_char > paragraph.start_char,
    )
    .map((range) => ({
      start_char: Math.max(0, range.start_char - paragraph.start_char),
      end_char: Math.min(chars.length, range.end_char - paragraph.start_char),
    }))
    .sort((a, b) => a.start_char - b.start_char);
  const pieces: ReactNode[] = [];
  let cursor = 0;
  for (const range of ranges) {
    if (range.start_char < cursor) continue;
    if (cursor < range.start_char)
      pieces.push(
        <span key={`text-${cursor}`}>
          {chars.slice(cursor, range.start_char).join("")}
        </span>,
      );
    pieces.push(
      <mark key={`unclear-${range.start_char}`}>
        {chars.slice(range.start_char, range.end_char).join("")}
      </mark>,
    );
    cursor = range.end_char;
  }
  if (cursor < chars.length)
    pieces.push(
      <span key={`text-${cursor}`}>{chars.slice(cursor).join("")}</span>,
    );
  return (
    <div className="preview-line">
      <span className="paragraph-id">{paragraph.id}</span>
      <p>{pieces}</p>
    </div>
  );
}

function HighlightedParagraph({
  paragraph,
  spans,
}: {
  paragraph: Paragraph;
  spans: Unit["evidence_spans"];
}) {
  const chars = codepoints(paragraph.text);
  const marks = spans
    .filter(
      (span) =>
        span.start_char >= 0 &&
        span.end_char <= chars.length &&
        span.end_char > span.start_char,
    )
    .sort((a, b) => a.start_char - b.start_char);
  const pieces: ReactNode[] = [];
  let cursor = 0;
  for (const mark of marks) {
    if (mark.start_char < cursor) continue;
    if (cursor < mark.start_char)
      pieces.push(
        <span key={`t${cursor}`}>
          {chars.slice(cursor, mark.start_char).join("")}
        </span>,
      );
    pieces.push(
      <mark key={`m${mark.start_char}`}>
        {chars.slice(mark.start_char, mark.end_char).join("")}
      </mark>,
    );
    cursor = mark.end_char;
  }
  if (cursor < chars.length)
    pieces.push(<span key={`t${cursor}`}>{chars.slice(cursor).join("")}</span>);
  return (
    <p className={`source-paragraph ${marks.length ? "is-cited" : ""}`}>
      <span className="paragraph-id">{paragraph.id}</span>
      <span>{pieces}</span>
    </p>
  );
}
