"use client";

import { DesktopControls, desktopModels, type DesktopSession } from "./desktop-controls";
import { useEffect, useMemo, useRef, useState } from "react";
import type { ChangeEvent, FormEvent } from "react";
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
  STATUSES,
  TOPICS,
  Topic,
  Unit,
  UnclearRange,
  statusLabel,
  topicLabel,
} from "@/lib/contracts";
import { DecisionDetails } from "./decision-details";
import { formatCalculation, formatResult, enumLabel, subtypeLabel, baselineSubtypeLabel } from "@/lib/compare-labels";
import { BrandMark, Icon, type IconName } from "./icons";
import { TextParagraph, TextPhrases, WrappedText } from "./wrapped-text";

const copy = {
  en: {
    hero: "Check the promises before you sign",
    intro:
      "Paste your recruitment message and contract, or choose an example. See what changed and what to ask.",
    start: "Compare documents",
    example: "Try an example",
    scope:
      "For readable English and Chinese documents used for Taiwan manufacturing jobs. This is a document comparison aid, not legal advice.",
    localText:
      "Your text stays on this device and goes to the local comparison service only.",
    workspace: "Compare documents",
    settings: "Document settings",
    advanced: "Advanced settings",
    filters: "Filters",
    replayMode: "Saved AI replay (offline)",
    consentRequired: "To run Cloud AI, agree to send the documents to OpenAI or switch to local rules.",
    hostedNotice: "Use fictional or de-identified text only. Vercel processes previews and all comparisons. Only Cloud AI sends text to OpenAI.",
    hostedLocal: "Rules run on the server without calling OpenAI.",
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
    cloud: "I agree to send these documents to OpenAI for this comparison",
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
      live: "Live",
      replay: "Saved replay",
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
      differs: "Conclusions differ",
      differsCount: "Topics with a different conclusion",
      unavailable: "The direct-model answer is unavailable for this comparison.",
    },
    continue: "Review documents",
    clear: "Clear all",
    back: "Back",
    preview: "Review your text",
    previewIntro:
      "Check the text and scope. Choose Edit documents to make changes.",
    run: "Run comparison",
    edit: "Edit documents",
    working: "Reading, checking evidence and comparing…",
    cancel: "Cancel and clear",
    results: "Your comparison",
    synthetic: "Example documents",
    live: "Cloud AI + rules",
    localResult: "Local rules",
    resultNote:
      "Findings describe only the text you provided. They do not determine whether a contract is lawful or safe.",
    allFindings: "All findings",
    filter: "Filter by topic",
    source: "View source",
    hideSource: "Hide source",
    adSource: "Recruitment wording",
    contractSource: "Contract wording",
    noEvidence: "No verified source span was returned for this side.",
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
    readyUnknown: "Checking comparison service…",
    serviceUnavailable: "Service unavailable",
    connectionError: "Cannot connect to the comparison service. Check your connection and try again.",
    wordsLimit: "Up to 12,000 characters per document and 256 KB total.",
    emptyError: "Add text to both documents to continue.",
    topicError: "Choose at least one topic.",
    fileError: "Could not read this file as valid UTF-8 text.",
    sizeError: "The text exceeds the supported size. Nothing was cut off.",
  },
  "zh-TW": {
    start: "開始比對",
    example: "看範例",
    scope: ["適用於臺灣製造業工作的", "中英文字文件。", "這是文件比對工具，", "不提供法律意見。"],
    localText: ["文字留在此裝置，", "僅傳送至本機比對服務。"],
    workspace: "比對文件",
    settings: "文件設定",
    advanced: "進階設定",
    filters: "篩選",
    replayMode: "已封存 AI 回放（離線）",
    consentRequired: "請勾選同意傳送至 OpenAI，或在進階設定改用本機規則。",
    hostedNotice: "只貼虛構或去識別文字。預覽和所有比對都會將文字送到 Vercel，只有雲端 AI 模式會再傳至 OpenAI。",
    hostedLocal: "由伺服器執行規則，不呼叫 OpenAI。",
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
    cloud: "我同意將文件傳送至 OpenAI 進行比對",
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
    previewIntro: ["確認原文與範圍。", "需要改字或貼上自己的內容，請選「修改文件」。"],
    run: "開始比對",
    edit: "修改文件",
    working: "正在讀取文字、檢查證據並比對…",
    cancel: "取消並清除",
    results: "比對結果",
    synthetic: "範例文件",
    live: "雲端 AI + 規則",
    localResult: "本機規則",
    resultNote: ["結果僅描述本次提供的文字，", "不判定契約是否合法", "或是否安全。"],
    allFindings: "全部結果",
    filter: "依主題篩選",
    source: "查看來源",
    hideSource: "收起來源",
    adSource: "招募原文",
    contractSource: "契約原文",
    noEvidence: "此側沒有可驗證的原文位置。",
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
    readyUnknown: "正在檢查比對服務…",
    serviceUnavailable: "服務暫不可用",
    connectionError: "無法連線至比對服務，請檢查網路後重試。",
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
const statusIcons: Record<Status, IconName> = {
  CONSISTENT: "circleCheck",
  COMPARABLE_DIFFERENCE: "arrowLeftRight",
  NOT_DIRECTLY_COMPARABLE: "scale",
  ONE_SIDED: "fileMinus",
  INSUFFICIENT_OR_UNCERTAIN: "circleHelp",
};

const topicIcons: Record<Topic, IconName> = {
  income: "wallet",
  accommodation: "house",
  food: "utensils",
  regular_rest: "clock",
  annual_leave: "calendar",
};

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
function documentSettings(doc: DraftDoc, locale: Locale) {
  const t = copy[locale];
  const count = doc.unclear.length;
  return [
    t.settings,
    doc.language === "mixed" ? "English + 中文" : doc.language === "zh-TW" && "繁體中文",
    doc.scope !== "full" && t.selectedOnly,
    doc.date,
    count > 0 && (locale === "en" ? `Marked passages: ${count}` : `已標記 ${count} 處`),
    doc.missing && (locale === "en" ? "Missing attachment or page" : "附件或頁面缺漏"),
  ].filter(Boolean).join(" · ");
}

const codepoints = (text: string) => Array.from(text);
const utf8Bytes = (text: string) => new TextEncoder().encode(text).length;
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
const LOCALE_KEY = "migrant-locale";

type LoadedCase = { kind: "fictional"; id: string } | { kind: "replay"; id: string | null };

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
  const [preferredMode, setPreferredMode] = useState<"local" | "live" | null>(null);
  const [hosted, setHosted] = useState(false);
  const [cloudConsent, setCloudConsent] = useState(false);
  const [directBaseline, setDirectBaseline] = useState(false);
  const [examples, setExamples] = useState<ExampleScenario[]>([]);
  const [replayWarning, setReplayWarning] = useState(false);
  const [replays, setReplays] = useState<ReplayChoice[]>([]);
  const [selectedReplay, setSelectedReplay] = useState<ReplayChoice | null>(null);
  const [evaluation, setEvaluation] = useState<EvaluationSummary | null>(null);
  const [filterStatus, setFilterStatus] = useState<Status | "all">("all");
  const [serverModelAvailable, setServerModelAvailable] = useState(false);
  const [desktop, setDesktop] = useState(false);
  const [session, setSession] = useState<DesktopSession | null>(null);
  const [closed, setClosed] = useState(false);
  const modelAvailable = desktop ? Boolean(session) : serverModelAvailable;
  const [optionsChecked, setOptionsChecked] = useState(false);
  const [serviceReady, setServiceReady] = useState(false);
  const [message, setMessage] = useState("");
  const [fileErrorIndex, setFileErrorIndex] = useState<0 | 1 | null>(null);
  const defaultMode = modelAvailable ? "live" : "local";
  const mode = selectedReplay ? "fixture_replay" : preferredMode ?? defaultMode;
  const [cloudFailure, setCloudFailure] = useState(false);
  const [result, setResult] = useState<CompareResponse | null>(null);
  const [previewDocuments, setPreviewDocuments] = useState<Document[] | null>(
    null,
  );
  const [filterTopic, setFilterTopic] = useState<Topic | "all">("all");
  const [expandedSources, setExpandedSources] = useState<string[]>([]);
  const [loadedCase, setLoadedCase] = useState<LoadedCase | null>(null);
  const isSample = loadedCase?.kind === "fictional";
  const [busy, setBusy] = useState(false);
  const filterSummary = useRef<HTMLElement>(null);
  const controller = useRef<AbortController | null>(null);
  const generation = useRef(0);
  const selectionRefs = [
    useRef<HTMLTextAreaElement>(null),
    useRef<HTMLTextAreaElement>(null),
  ];

  useEffect(() => {
    // Follow a saved choice first, then the browser language; the server render stays English.
    let saved: string | null = null;
    try { saved = localStorage.getItem(LOCALE_KEY); } catch {}
    const next = saved === "en" || saved === "zh-TW"
      ? saved
      : navigator.language.toLowerCase().startsWith("zh") ? "zh-TW" : null;
    // eslint-disable-next-line react-hooks/set-state-in-effect -- one-time client-only preference
    if (next) setLocale(next);
  }, []);
  useEffect(() => {
    document.documentElement.lang = locale;
  }, [locale]);
  useEffect(() => {
    fetch("/api/options")
      .then((r) => {
        if (!r.ok) throw new Error("unavailable");
        return r.json();
      })
      .then((v: CompareOptions & { desktop_models?: string[] }) => {
        setReplayWarning(Boolean(v?.replay_warning));
        setReplays(v?.replays ?? (v?.replay_available
          ? [{ id: null, has_baseline: Boolean(v.replay_has_baseline) }]
          : []));
        const isDesktop = Array.isArray(v?.desktop_models) && desktopModels.every((model) => v.desktop_models?.includes(model));
        setDesktop(isDesktop);
        setServerModelAvailable(Boolean(v?.model_available));
        setHosted(v?.hosted === true);
        setServiceReady(true);
      })
      .catch(() => {
        setServerModelAvailable(false);
        setServiceReady(false);
      })
      .finally(() => setOptionsChecked(true));
    fetch("/api/examples").then((r) => r.ok ? r.json() : []).then(setExamples).catch(() => {});
    fetch("/api/evaluation-summary").then((r) => r.ok ? r.json() : null).then(setEvaluation).catch(() => {});
  }, []);
  useEffect(() => {
    if (screen !== "landing") {
      const heading = screen === "processing" ? ".processing-card h2" : ".workspace-heading h1";
      document.querySelector<HTMLElement>(heading)?.focus({ preventScroll: true });
      window.scrollTo({ top: 0, behavior: "instant" });
    }
  }, [screen]);

  const replayHasBaseline = selectedReplay?.has_baseline ?? false;
  const byteCount = utf8Bytes(docs[0].text) + utf8Bytes(docs[1].text);
  const maxExceeded =
    byteCount > 256 * 1024 ||
    docs.some((doc) => codepoints(doc.text).length > 12000);
  const reviewBlocker = !sameJob ? t.sameJobRequired
    : docs.some((doc) => !doc.text.trim()) ? t.emptyError
    : topics.length === 0 ? t.topicError
    : maxExceeded ? t.sizeError
    : busy ? t.working
    : null;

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
    if (selectedReplay) selectMode(null);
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
    setLoadedCase(null);
    setFileErrorIndex(null);
    setMessage("");
  }
  function editTopics(next: Topic[]) {
    invalidatePending();
    if (selectedReplay) selectMode(null);
    setTopics(next);
  }
  function toggleTopic(topic: Topic) {
    editTopics(
      topics.includes(topic)
        ? topics.filter((item) => item !== topic)
        : TOPICS.filter((item) => item === topic || topics.includes(item)),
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
      setFileErrorIndex(index);
      setMessage(t.sizeError);
      return;
    }
    try {
      const content = new TextDecoder("utf-8", { fatal: true }).decode(
        await file.arrayBuffer(),
      );
      if (requestGeneration !== generation.current) return;
      if (codepoints(content).length > 12000) {
        setFileErrorIndex(index);
        setMessage(t.sizeError);
        return;
      }
      updateDoc(index, { text: content });
    } catch {
      setFileErrorIndex(index);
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
  function selectMode(nextMode: "local" | "live" | null) {
    setPreferredMode(nextMode);
    setSelectedReplay(null);
    setLoadedCase(current => current?.kind === "replay" ? null : current);
    setCloudConsent(false);
    setDirectBaseline(false);
  }
  async function checkExampleResponse(response: Response) {
    if (response.ok) return;
    const data = await response.json().catch(() => null);
    if (data?.code === "backend_unavailable") throw new TypeError(t.connectionError);
    throw new Error(t.errorTitle);
  }
  async function loadExample(scenario?: ExampleScenario, saved?: ReplayChoice) {
    const operation = beginOperation();
    setFileErrorIndex(null);
    setMessage("");
    setBusy(true);
    try {
      const path = saved?.id
        ? `/api/replay-example?id=${encodeURIComponent(saved.id)}`
        : saved ? "/api/replay-example" : "/api/example";
      const response = scenario ? null : await fetch(path, {
        signal: operation.active.signal,
      });
      if (response) await checkExampleResponse(response);
      const example = scenario?.request ?? (await response!.json()) as CompareRequest;
      const previewResponse = await fetch("/api/preview", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(example),
        signal: operation.active.signal,
      });
      await checkExampleResponse(previewResponse);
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
      setCloudConsent(false);
      setDirectBaseline(saved?.has_baseline ?? false);
      setLoadedCase(saved
        ? { kind: "replay", id: saved.id }
        : { kind: "fictional", id: scenario?.id ?? "standard" });
      setScreen("preview");
    } catch (error) {
      if (
        operation.current() &&
        !(error instanceof DOMException && error.name === "AbortError")
      )
        setMessage(
          error instanceof TypeError ? t.connectionError : locale === "en"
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
    setFileErrorIndex(null);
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
        throw new Error(data?.code === "backend_unavailable" ? t.connectionError : data?.message || t.errorTitle);
      }
      const previewResult = (await response.json()) as {
        documents: Document[];
      };
      if (!operation.current()) return;
      setPreviewDocuments(previewResult.documents);
      setCloudConsent(false);
      setScreen("preview");
    } catch (error) {
      if (
        operation.current() &&
        !(error instanceof DOMException && error.name === "AbortError")
      )
        setMessage(error instanceof TypeError ? t.connectionError : error instanceof Error ? error.message : t.errorTitle);
    } finally {
      if (operation.current()) {
        setBusy(false);
        controller.current = null;
      }
    }
  }
  async function runComparison() {
    if (busy) return;
    if (mode === "live" && (!cloudConsent || !modelAvailable)) {
      setMessage(!modelAvailable ? t.liveUnavailable : t.cloudHint);
      return;
    }
    setMessage("");
    setResult(null);
    setExpandedSources([]);
    setCloudFailure(false);
    setScreen("processing");
    setBusy(true);
    const operation = beginOperation();
    const payload = requestBody(mode);
    setCloudConsent(false);
    try {
      const response = await fetch("/api/compare", {
        ...(desktop ? { mode: "same-origin", redirect: "error" } as const : {}),
        method: "POST",
        headers: {
          "content-type": "application/json",
          ...(mode === "live" && session ? { "X-Migrant-Session": session.token } : {}),
        },
        body: JSON.stringify(payload),
        signal: operation.active.signal,
      });
      const data = await response.json();
      if (!operation.current()) return;
      if (!response.ok) {
        // The proxy can also time out. Only model errors warrant an engine switch.
        setCloudFailure(mode === "live" && (
          ["provider_invalid", "provider_incomplete", "provider_refused", "provider_unavailable", "rate_limited"].includes(data?.code)
          || (data?.code === "timeout" && Boolean(data.trace_id))
        ));
        throw new Error(data?.code === "backend_unavailable" ? t.connectionError : data?.message || t.errorTitle);
      }
      setResult(data as CompareResponse);
      setFilterTopic("all");
      setFilterStatus("all");
      setScreen("results");
    } catch (error) {
      if (
        operation.current() &&
        !(error instanceof DOMException && error.name === "AbortError")
      ) {
        setMessage(error instanceof TypeError ? t.connectionError : error instanceof Error ? error.message : t.errorTitle);
        setScreen("error");
      }
    } finally {
      if (operation.current()) {
        setBusy(false);
        controller.current = null;
      }
    }
  }
  function returnHome(event: React.MouseEvent<HTMLAnchorElement>) {
    if (busy) {
      event.preventDefault();
      return;
    }
    setCloudConsent(false);
    setMessage("");
    setScreen("landing");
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
    selectMode(null);
    setResult(null);
    setFileErrorIndex(null);
    setMessage("");
    setLoadedCase(null);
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
  const firstFinding = visibleUnits.find((unit) => unit.status === "COMPARABLE_DIFFERENCE")
    ?? visibleUnits.find((unit) => unit.status !== "CONSISTENT")
    ?? visibleUnits[0];
  const activeCase = loadedCase?.kind === "fictional"
    ? examples.find((item) => item.id === loadedCase.id)
    : selectedReplay?.id ? selectedReplay : null;
  const caseName = locale === "en" ? activeCase?.name_en : activeCase?.name_zh;
  const selector = <ExampleSelector examples={examples} locale={locale} busy={busy || !optionsChecked} replays={[]} selected={loadedCase} onLoad={loadExample} />;

  function toggleStatus(status: Status) {
    setFilterStatus((current) => current === status ? "all" : status);
  }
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
      <span className="check-ui"><Icon name="check" /></span>
      <span><WrappedText>{mode === "live" ? t.baseline.liveOption : t.baseline.replayOption}</WrappedText></span>
    </label>
  );

  const savedCases = <ExampleSelector examples={[]} locale={locale} busy={busy} replays={replays} selected={loadedCase} onLoad={loadExample} />;
  const modeSettings = (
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
            <TextParagraph>{hosted ? t.hostedLocal : t.localText}</TextParagraph>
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
            <TextParagraph>{!modelAvailable ? t.liveUnavailable : t.cloudHint}</TextParagraph>
          </div>
        </label>
      </div>
      {savedCases}
    </section>
  );

  if (closed) return (
    <main className="desktop-closed">
      <h1>{locale === "en" ? "Quit request accepted" : "已收到結束程式的要求"}</h1>
      <p role="status">{locale === "en" ? "You can close this tab." : "可以關閉這個分頁了。"}</p>
    </main>
  );

  return (
    <main>
      <header className="topbar">
        <a className="brand" href="#top" onClick={returnHome}>
          <BrandMark />
          <span>
            Migrant<span className="brand-light">Contract</span>
          </span>
        </a>
        {desktop && (
          <DesktopControls en={locale === "en"} session={session} busy={busy}
            onChange={(next) => {
              setSession(next);
              selectMode(next ? preferredMode : null);
            }}
            onReset={reset}
            onQuit={() => {
              setSession(null);
              setClosed(true);
            }}
          />
        )}
        <div className="top-actions">
          <span className="connection">
            <span className="service-dot" aria-hidden="true" />
            {serviceReady
              ? hosted || modelAvailable ? (locale === "en" ? "Service ready" : "服務可用") : t.ready
              : optionsChecked
                ? t.serviceUnavailable
                : t.readyUnknown}
          </span>
          <button
            className="locale-switch"
            onClick={() => {
              const next = locale === "en" ? "zh-TW" : "en";
              setLocale(next);
              try { localStorage.setItem(LOCALE_KEY, next); } catch {}
            }}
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
          {optionsChecked && !serviceReady && (
            <div className="form-error" role="alert">
              {locale === "en" ? "Comparison service unavailable. Check the connection and reload." : "比對服務暫時無法連線，請確認連線後重新整理。"}
              <button className="text-button" onClick={() => window.location.reload()}>{locale === "en" ? "Reload" : "重新整理"}</button>
            </div>
          )}
          <section className="hero" id="top">
            <div className="hero-copy">
              {locale === "zh-TW" ? (
                <>
                  <h1><TextPhrases phrases={["簽約前，", "核對承諾"]} /></h1>
                  <TextParagraph className="hero-intro">
                    {["貼上自己的招募訊息與合約，", "或選一組範例，", "找出差異與簽約前要問的問題。"]}
                  </TextParagraph>
                </>
              ) : (
                <>
                  <h1><WrappedText>{copy.en.hero}</WrappedText></h1>
                  <TextParagraph className="hero-intro">{copy.en.intro}</TextParagraph>
                </>
              )}
              <div className="hero-actions">
                <button
                  className="button button-primary"
                  onClick={() => { selectMode(preferredMode); setScreen("compose"); }}
                  disabled={busy || !optionsChecked}
                >
                  {t.start}
                  <Icon name="arrowUpRight" />
                </button>
                <button
                  className="button button-quiet"
                  onClick={() => loadExample()}
                  disabled={busy || !optionsChecked}
                >
                  {t.example}
                  <Icon name="arrowRight" />
                </button>
              </div>
            </div>
            <HeroPreview locale={locale} />
          </section>
          <ExampleSelector examples={examples} locale={locale} busy={busy || !optionsChecked} replays={[]} onLoad={loadExample} landing />
          {replays.length > 0 && (
            <details className="advanced-settings home-backup">
              <summary>{t.advanced} · {t.replayMode}</summary>
              {savedCases}
            </details>
          )}
          {message && <TextParagraph className="form-error" role="alert">{message}</TextParagraph>}
          <section className="trust-section">
            <p className="scope-note">
              <Icon name="shield" />
              <span>{locale === "en" ? <WrappedText>{copy.en.scope}</WrappedText> : <TextPhrases phrases={copy["zh-TW"].scope} />}</span>
            </p>
          </section>
        </>
      )}

      {screen !== "landing" && (
        <section className="workspace" id="workspace">
          <div className="workspace-heading">
            <div>
              <h1 tabIndex={-1}>
                {screen === "results"
                  ? t.results
                  : screen === "preview"
                    ? t.preview
                    : t.workspace}
              </h1>
              {screen === "compose" && <TextParagraph>{locale === "en" ? "Paste your own recruitment message and contract, or open a UTF-8 text file for each." : "貼上自己的招募訊息與合約，或分別選取 UTF-8 文字檔。"}</TextParagraph>}
              {hosted && screen === "compose" && <TextParagraph>{t.hostedNotice}</TextParagraph>}
              {screen === "results" && result ? (
                <div className="result-scope">
                  {result.documents.map((doc) => (
                    <span key={doc.id}>
                      {doc.role === "advertisement" ? t.ad : t.contract} · {doc.scope === "full" ? t.full : t.selectedOnly}
                      {doc.document_date ? ` · ${doc.document_date}` : ""}
                    </span>
                  ))}
                </div>
              ) : screen === "preview" && <TextParagraph>{t.previewIntro}</TextParagraph>}
            </div>
          </div>

          {screen === "results" ? (
            <div className="result-tools">
              {examples.length > 0 && (
                <details>
                  <summary>
                    {locale === "en" ? "Switch example" : "切換案例"}
                    {loadedCase && caseName && <span> · {caseName}</span>}
                  </summary>
                  {selector}
                </details>
              )}
              <button type="button" disabled={busy} className="text-button" onClick={() => setScreen("compose")}>
                {t.edit}
              </button>
            </div>
          ) : screen !== "processing" && selector}
          {screen === "compose" && (
            <form onSubmit={preview}>
              <div className="document-grid">
                {([0, 1] as const).map((index) => (
                  <article className="doc-panel" key={index}>
                    <div className="doc-head">
                      <div>
                        <Icon name="fileText" size={18} />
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
                        <Icon name="upload" />
                        <span>{t.choose}</span>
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
                      aria-describedby={message && fileErrorIndex === index ? `file-error-${index}` : undefined}
                    />
                    {message && fileErrorIndex === index && (
                      <TextParagraph className="form-error field-error" id={`file-error-${index}`} role="alert">{message}</TextParagraph>
                    )}
                    <div className="field-meta">
                      <span>
                        {codepoints(docs[index].text).length.toLocaleString()}{" "}
                        {t.chars}
                      </span>
                      <span>{index === 0 ? "A" : "C"} · UTF-8</span>
                    </div>
                    <details className="doc-settings" onInvalidCapture={(event) => { event.currentTarget.open = true; }}>
                      <summary>{documentSettings(docs[index], locale)}</summary>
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
                          <span className="check-ui"><Icon name="check" /></span>
                          {t.attachments}
                        </label>
                        <div className="unclear-row">
                          <span><WrappedText>{t.unclearHelp}</WrappedText></span>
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
                    </details>
                  </article>
                ))}
              </div>
              <details className="advanced-settings">
                <summary>
                  {t.advanced}
                  {topics.length !== TOPICS.length && ` · ${locale === "en" ? "Topics" : "主題"} ${topics.length}/${TOPICS.length}`}
                  {mode !== "local" && (
                    <span className="current-mode"> · {t.mode} · {mode === "live" ? t.liveMode : t.replayMode}</span>
                  )}
                </summary>
                <section className="topics-section">
                  <div className="section-title-row">
                    <div>
                      <h2>{t.topics}</h2>
                    </div>
                    <button
                      type="button"
                      className="text-button"
                      onClick={() =>
                        editTopics(topics.length === TOPICS.length ? [] : TOPICS)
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
                        <span className="check-ui"><Icon name="check" /></span>
                        {copy[locale][topicLabelKey[topic]]}
                      </label>
                    ))}
                  </div>
                </section>
                {modeSettings}
                {baselineOption}
                <div className="limit-note">
                  <WrappedText>{t.wordsLimit}</WrappedText>
                  <span className="byte-count">{byteCount.toLocaleString()} / 262,144 bytes</span>
                </div>
              </details>
              {message && fileErrorIndex === null && (
                <TextParagraph className="form-error" role="alert">
                  {message}
                </TextParagraph>
              )}
              {maxExceeded && <span className="form-error" role="alert">{t.sizeError}</span>}
              <div className="form-footer">
                <div className="same-job-row">
                  <label className="checkline">
                    <input
                      type="checkbox"
                      checked={sameJob}
                      onChange={(e) => setSameJob(e.target.checked)}
                    />
                    <span className="check-ui"><Icon name="check" /></span>
                    <span><WrappedText>{t.sameJob}</WrappedText></span>
                  </label>
                </div>
                <div className="review-controls">
                  <div className="form-actions">
                    <button type="button" className="button button-quiet" onClick={reset}>
                      {t.clear}
                    </button>
                    <button
                      type="submit"
                      className="button button-primary"
                      disabled={reviewBlocker !== null}
                      aria-describedby={reviewBlocker ? "review-blocker" : undefined}
                    >
                      {t.continue}
                      <Icon name="arrowRight" />
                    </button>
                  </div>
                  {reviewBlocker && <TextParagraph className="review-blocker" id="review-blocker">{reviewBlocker}</TextParagraph>}
                </div>
              </div>
            </form>
          )}

          {screen === "preview" && (
            <>
              {isSample && (
                <div className="preview-note">
                  <Icon name="fileText" />
                  <span>{t.sampleLabel}{caseName && ` · ${caseName}`}</span>
                </div>
              )}
              {message && <TextParagraph className="form-error" role="alert">{message}</TextParagraph>}
              <div className="preview-docs">
                {docs.map((doc, index) => {
                  const docId = index === 0 ? "A" : "C";
                  const docLabel = index === 0 ? t.ad : t.contract;
                  const previewRegionLabel = locale === "en" ? `${docLabel} preview` : `${docLabel}預覽`;
                  const previewDoc = previewDocuments?.find(
                    (item) => item.id === docId,
                  );
                  return (
                    <article className="preview-document" key={index}>
                      <header>
                        <div>
                          <b className="preview-title">
                            <Icon name="fileText" size={18} />
                            <span>{docLabel}</span>
                          </b>
                          <small>
                            {docId} · {doc.scope === "full" ? t.full : t.selectedOnly}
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
                        <div className="preview-lines" tabIndex={0} role="region" aria-label={previewRegionLabel}>
                          {previewDoc.paragraphs.map((paragraph) => (
                            <PreviewParagraph
                              key={paragraph.id}
                              paragraph={paragraph}
                              document={previewDoc}
                            />
                          ))}
                        </div>
                      ) : (
                        <pre className="document-text" lang={doc.language === "mixed" ? undefined : doc.language} tabIndex={0} role="region" aria-label={previewRegionLabel}><WrappedText>{doc.text}</WrappedText></pre>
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
              <details className="advanced-settings">
                <summary>{t.advanced} · {t.mode}</summary>
                {modeSettings}
              </details>
              {baselineOption}
              <div className="preview-runbar">
                <div className="run-options">
                  <div className="mode-mini">
                    <span className="footer-dot" />
                    {mode === "local" ? t.localMode : mode === "live" ? t.liveMode : t.replayMode}
                  </div>
                  {mode === "live" && (
                    <label className="cloud-consent">
                      <input type="checkbox" checked={cloudConsent} onChange={(e) => setCloudConsent(e.target.checked)} />
                      <span className="check-ui"><Icon name="check" /></span>
                      <span><WrappedText>{t.cloud}</WrappedText></span>
                    </label>
                  )}
                  {mode === "live" && !cloudConsent && <TextParagraph className="review-blocker" id="review-blocker">{t.consentRequired}</TextParagraph>}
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
                    disabled={busy || (mode === "live" && (!cloudConsent || !modelAvailable))}
                    aria-describedby={mode === "live" && !cloudConsent ? "review-blocker" : undefined}
                    onClick={runComparison}
                  >
                    {t.run}
                    <Icon name="arrowRight" />
                  </button>
                </div>
              </div>
            </>
          )}

          {screen === "processing" && (
            <div className="processing-card" role="status">
              <Icon name="arrowLeftRight" size={18} />
              <h2 tabIndex={-1} aria-describedby={mode === "live" ? "processing-time" : undefined}>
                {mode === "live" ? (locale === "en" ? "AI is reading your documents…" : "AI 正在讀取文件…") : t.working}
              </h2>
              {mode === "live" && <TextParagraph id="processing-time">{locale === "en" ? "This usually takes 30 seconds to 2 minutes. Adding V0 may take longer." : "通常需要 30 秒到 2 分鐘。勾選 V0 對照時可能需要更久。"}</TextParagraph>}
              <button className="button button-quiet" onClick={cancelAndClear}>
                {t.cancel}
              </button>
            </div>
          )}

          {screen === "error" && (
            <div className="error-panel" role="alert">
              <Icon name="circleAlert" size={18} />
              <h2>{t.errorTitle}</h2>
              <TextParagraph>{message}</TextParagraph>
              {cloudFailure && replays.length > 0 && <TextParagraph>{locale === "en" ? "Try local rules, or go back and open Advanced settings for a saved replay." : "可改用本機規則，或返回後從進階設定載入已封存 AI 回放。"}</TextParagraph>}
              <div className="form-actions">
                <button
                  className="button button-quiet"
                  onClick={() => { setMessage(""); setScreen("preview"); }}
                >
                  {t.backToText}
                </button>
                {cloudFailure && (
                  <button
                    className="button button-primary"
                    onClick={useLocalFallback}
                  >
                    {t.useLocal}
                  </button>
                )}
                {mode !== "live" && (
                  <button className="button button-primary" onClick={runComparison}>
                    {t.retry}
                  </button>
                )}
              </div>
            </div>
          )}

          {screen === "results" && result && (
            <section className="results">
              {firstFinding && <NextQuestion unit={firstFinding} locale={locale} onJump={() => {
                setExpandedSources((ids) => ids.includes(firstFinding.unit_id) ? ids : [...ids, firstFinding.unit_id]);
                const card = document.getElementById(`finding-${firstFinding.unit_id}`);
                card?.focus({ preventScroll: true });
                card?.scrollIntoView({ block: "start" });
              }} />}
              <ResultsSummary result={result} locale={locale} filterStatus={filterStatus} onToggleStatus={toggleStatus} />
              {result.subtotal && (
                <div className="subtotal-card">
                  <Icon name="calculator" size={18} />
                  <div>
                    <h2>{locale === "en" ? "Subtotal after listed payroll deductions" : "明列扣款後小計"}</h2>
                    <TextParagraph className="calculation-expression">{formatCalculation(result.subtotal, locale)}</TextParagraph>
                    <TextParagraph>
                      {locale === "en"
                        ? "Only listed payroll deductions are included. This is not take-home pay."
                        : "僅扣除已列明的薪資扣款，不代表實領金額。"}
                    </TextParagraph>
                  </div>
                </div>
              )}
              {result.direct_baseline && (
                <details className="baseline-details">
                  <summary>{t.baseline.title}</summary>
                  <DirectBaselinePanel baseline={result.direct_baseline} result={result} locale={locale} />
                </details>
              )}
              <div className="results-toolbar">
                <h2>{t.allFindings} <span>{result.units.length} {t.count}</span></h2>
                {filterStatus !== "all" && (
                  <button className="text-button clear-status" onClick={() => {
                    setFilterStatus("all");
                    filterSummary.current?.focus();
                  }}>
                    {statusLabel(filterStatus, locale)} · {locale === "en" ? "Clear status" : "清除狀態篩選"}
                  </button>
                )}
                <details className="filter-settings">
                  <summary ref={filterSummary}>{t.filters}{filterTopic !== "all" && ` · ${t[topicLabelKey[filterTopic]]}`}</summary>
                  <div className="results-filters">
                    <label>
                      <span>{t.filter}</span>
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
                    <button className="text-button" onClick={() => { setFilterStatus("all"); setFilterTopic("all"); }}>
                      {locale === "en" ? "Show all statuses and topics" : "顯示所有狀態與主題"}
                    </button>
                  </div>
                </details>
              </div>
              {visibleUnits.length === 0 ? (
                <div className="empty-results"><WrappedText>{t.noFindings}</WrappedText></div>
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
                      <li key={i}><WrappedText>{warningLabel(warning, locale)}</WrappedText></li>
                    ))}
                  </ul>
                </div>
              )}
              <div className="results-actions">
                <button
                  className="button button-primary"
                  onClick={downloadQuestions}
                >
                  <Icon name="download" />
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
                <button className="button button-quiet" aria-label={t.clearResult} onClick={reset}>
                  {locale === "en" ? (
                    <>
                      <span className="result-reset-full">{t.clearResult}</span>
                      <span className="result-reset-compact">Start over</span>
                    </>
                  ) : t.clearResult}
                </button>
              </div>
            </section>
          )}
        </section>
      )}

      {replayWarning && <TextParagraph className="evaluation-panel" role="status">{locale === "en" ? "One or more saved replays could not be loaded. Check the backend replay configuration. Local comparison remains available." : "有封存回放無法載入。請檢查後端回放設定，仍可進行本機比對。"}</TextParagraph>}
      <details className="evaluation-panel">
        <summary><span><WrappedText>{locale === "en" ? "Why not ask a general AI? Architecture and evidence" : "為什麼不直接問一般 AI？架構與實證"}</WrappedText></span><Icon name="chevronDown" /></summary>
        <TextParagraph>{locale === "en"
          ? "A possible total with overtime and a guaranteed base salary are different promises. Asking AI directly (V0) gives its judgment. Our system (V2) checks the original lines, then compares amounts only when the terms match. Local mode uses rules to read the text. A replay uses a saved AI reading."
          : "「加班後最高可領」和「固定底薪」是兩種承諾。直接問 AI（V0）會得到模型的判斷。本系統（V2）會先核對原文，條件相同才算差額。本機模式用規則讀文字，離線回放則使用先前存下的 AI 讀取結果。"}</TextParagraph>
        {!evaluation?.available ? <TextParagraph>{locale === "en" ? "Formal human-adjudicated test results are unavailable. Exploratory runs are not formal research scores." : "尚無正式人核測試成績。探索性試跑不代表正式研究分數。"}</TextParagraph> : <>
          <TextParagraph>{locale === "en" ? "Formal human-adjudicated frozen test" : "正式人核凍結測試"}</TextParagraph>
          {Object.entries(evaluation.variants).map(([variant, metrics]) => <div key={variant}><b>{variant}</b><ul>
            {Object.entries(metrics).map(([name, metric]) => <li key={name}>{evaluationMetricLabel(name, locale)}: {metric.numerator}/{metric.denominator} · {metric.value === null ? (locale === "en" ? "N/A" : "無資料") : `${(metric.value * 100).toFixed(1)}%`}</li>)}
          </ul></div>)}
        </>}
      </details>
      <footer className="site-footer">
        <a className="brand" href="#top" onClick={returnHome}>
          <BrandMark />
          <span>
            Migrant<span className="brand-light">Contract</span>
          </span>
        </a>
        <span><WrappedText>{locale === "en"
          ? "A document comparison aid. Not legal advice."
          : "文件比對輔助，不是法律意見。"}</WrappedText></span>
        <a
          href="https://fw.wda.gov.tw/wda-employer/home/file/2c95efb3a0fa9fe101a0fb88a4780619"
          target="_blank"
          rel="noreferrer"
        >
          <span>{locale === "en" ? "Official information" : "勞動部勞動力發展署資訊"}</span>
          <Icon name="arrowUpRight" />
        </a>
      </footer>
    </main>
  );
}

function HeroPreview({ locale }: { locale: Locale }) {
  const en = locale === "en";
  return (
    <figure className="hero-visual">
      <figcaption>
        <span>{en ? "Phases · fictional example" : "分期條件・虛構住宿案例"}</span>
        <span>EN / 中文</span>
      </figcaption>
      <div className="hero-papers">
        <div className="hero-paper">
          <h2><Icon name="fileText" /><span>{en ? "Recruitment" : "招募訊息"}</span></h2>
          <ClauseQuote id="A02" lang="en">Free accommodation throughout the contract.</ClauseQuote>
        </div>
        <div className="hero-paper">
          <h2><Icon name="fileText" /><span>{copy[locale].contract}</span></h2>
          <ClauseQuote id="C02" lang="zh-TW">前三個月住宿免費。</ClauseQuote>
          <ClauseQuote id="C03" lang="zh-TW">第四個月起住宿費每月自薪資扣除新臺幣2,000元。</ClauseQuote>
        </div>
      </div>
      <div className="hero-phases">
        <div className="hero-phase consistent">
          <span>{en ? "Month 1–3" : "第 1–3 月"}</span>
          <StatusPill status="CONSISTENT" locale={locale} label={en ? "Match" : undefined} />
        </div>
        <div className="hero-phase comparable_difference">
          <span>{en ? "Month 4 onward" : "第 4 月起"}</span>
          <div className="hero-phase-result">
            <StatusPill status="COMPARABLE_DIFFERENCE" locale={locale} />
            <span className="hero-phase-amount">
              <strong>{en ? "2,000 TWD" : "2,000 元"}</strong>
              <small>{en ? "Monthly deduction" : "每月扣款"}</small>
            </span>
          </div>
        </div>
      </div>
    </figure>
  );
}

const exampleDescriptions: Record<string, [string, string]> = {
  standard: ["Base pay and possible total earnings", "基本薪資與可能的總收入"],
  phased: ["Accommodation fees by month and pay after probation", "分期住宿費與試用期後的薪資"],
  defensive: ["Unclear text and instructions inside a document", "文字缺漏與文件中的干擾指示"],
};

function ExampleSelector({ examples, locale, busy, replays, selected, onLoad, landing = false }: {
  examples: ExampleScenario[]; locale: Locale; busy: boolean; replays: ReplayChoice[];
  onLoad: (example?: ExampleScenario, saved?: ReplayChoice) => Promise<void>;
  landing?: boolean;
  selected?: LoadedCase | null;
}) {
  const en = locale === "en";
  const heading = en ? "Fictional cases" : "虛構案例";
  if (examples.length === 0 && replays.length === 0) return null;
  const cases = examples.map((example) => {
    const title = en ? example.name_en : example.name_zh;
    const description = exampleDescriptions[example.id]?.[en ? 0 : 1];
    if (landing) {
      // The whole card is clickable through the button's overlay; the description stays outside
      // the button so its accessible name equals the visible title (WCAG 2.5.3).
      return (
        <div className="case-card" key={example.id}>
          <button className="case-card-button" type="button"
            aria-describedby={description ? `case-description-${example.id}` : undefined}
            disabled={busy} onClick={() => onLoad(example)}>
            <span className="case-title">
              <span>{title}</span>
              <Icon name="arrowUpRight" />
            </span>
          </button>
          {description && <span className="case-description" id={`case-description-${example.id}`}><WrappedText>{description}</WrappedText></span>}
        </div>
      );
    }
    return (
      <button className="example-chip" type="button" key={example.id}
        aria-pressed={selected?.kind === "fictional" && selected.id === example.id}
        disabled={busy} onClick={() => onLoad(example)}>
        <span>{title}</span>
      </button>
    );
  });
  const replayButtons = replays.map((replay) => {
    const title = replay.id === null ? null : en ? replay.name_en : replay.name_zh;
    const label = title && replays.length > 1
      ? (en ? `Saved AI replay · ${title}` : `已封存 AI 回放・${title}`)
      : (en ? "Load saved AI replay (offline)" : "載入已封存 AI 回放（離線）");
    return (
      <button className="example-chip replay-chip" type="button" key={`replay-${replay.id ?? "default"}`}
        aria-label={label}
        aria-pressed={landing ? undefined : selected?.kind === "replay" && selected.id === replay.id}
        disabled={busy} onClick={() => onLoad(undefined, replay)}>
        <Icon name="clock" />
        <span>{title && replays.length > 1 ? title : label}</span>
      </button>
    );
  });
  if (!landing) {
    const replayHeading = copy[locale].replayMode;
    return (
      <div className="example-selector workspace-examples">
        {cases.length > 0 && (
          <div className="example-group" role="group" aria-label={heading}>
            <span className="example-group-label">{heading}</span>
            <div className="example-group-chips">{cases}</div>
          </div>
        )}
        {replayButtons.length > 0 && (
          <div className="example-group" role="group" aria-label={replayHeading}>
            <span className="example-group-label">{replayHeading}</span>
            <div className="example-group-chips">{replayButtons}</div>
          </div>
        )}
      </div>
    );
  }
  return (
    <section className="example-selector home-examples" aria-labelledby="examples-title">
      <h2 id="examples-title">{heading}</h2>
      <div className="case-grid">{cases}</div>
    </section>
  );
}

function StatusPill({ status, locale, label }: { status: Status; locale: Locale; label?: string }) {
  return (
    <span className={`status-pill ${status.toLowerCase()}`}>
      <Icon name={statusIcons[status]} />
      <span>{label ?? statusLabel(status, locale)}</span>
    </span>
  );
}

function NextQuestion({ unit, locale, onJump }: { unit: Unit; locale: Locale; onJump: () => void }) {
  const en = locale === "en";
  const match = unit.status === "CONSISTENT";
  const action: Record<Status, [string, string]> = {
    COMPARABLE_DIFFERENCE: ["Ask which terms will apply before you sign.", "簽名前，先問清楚會採用哪個條件。"],
    ONE_SIDED: ["Ask where the other document confirms this term.", "請對方指出另一份文件哪裡也寫了這個條件。"],
    INSUFFICIENT_OR_UNCERTAIN: ["Ask for the missing page or a clearer copy.", "請對方補上缺頁，或提供清楚的原文。"],
    NOT_DIRECTLY_COMPARABLE: ["Ask both sides to describe the term on the same basis.", "請對方用相同條件說明兩份文件的寫法。"],
    CONSISTENT: ["The terms match for this item. Check the original lines before signing.", "這項的條件相符。簽名前，請再核對兩份原文。"],
  };
  const question = (en ? unit.questions_en : unit.questions_zh)[0];
  return (
    <section className="next-question" aria-labelledby="next-question-title">
      {unit.calculation?.operation === "subtract" && (
        <div className="priority-delta">
          <span>{subtypeLabel(unit.subtype, locale)} · {en ? "Contract − recruitment" : "契約減招募"}{unit.calculation.assumptions.includes("per_meal") && (en ? " · per meal" : " · 每餐")}</span>
          <strong>{formatResult(unit.calculation, locale)}</strong>
        </div>
      )}
      <h2 id="next-question-title"><WrappedText>{(match
        ? (en ? "Check the wording" : "核對原文")
        : (en ? "Ask first" : "先問這一項")) + " · " + topicLabel(unit.topic, locale)}</WrappedText></h2>
      <TextParagraph>{(!match && question) || action[unit.status][en ? 0 : 1]}</TextParagraph>
      <button type="button" className="text-button" onClick={onJump}>
        {question ? (en ? "See wording and questions" : "查看原文與問題") : (en ? "See wording" : "查看雙方原文")}
        <Icon name="arrowUpRight" />
      </button>
    </section>
  );
}

function ResultsSummary({ result, locale, filterStatus, onToggleStatus }: {
  result: CompareResponse;
  locale: Locale;
  filterStatus: Status | "all";
  onToggleStatus: (status: Status) => void;
}) {
  const t = copy[locale];
  const en = locale === "en";
  const mode = result.mode === "fixture_replay"
    ? result.replay_source_kind
      ? (en ? "Saved AI replay · offline" : "已封存 AI 回放 · 離線")
      : (en ? "Saved fixture replay · test" : "封存測試資料回放")
    : result.mode === "live" ? t.live : t.localResult;
  return (
    <div className="result-summary">
      <div className="summary-bar" aria-hidden="true">
        {STATUSES.map((status) => (
          result.summary_counts[status] > 0 &&
          <span key={status} className={status.toLowerCase()} style={{ flexGrow: result.summary_counts[status] }} />
        ))}
      </div>
      <div className="summary-totals">
        {STATUSES.map((status) => (
          <button type="button" key={status} aria-pressed={filterStatus === status}
            onClick={() => onToggleStatus(status)}>
            <StatusPill status={status} locale={locale} />
            <b>{result.summary_counts[status]}</b>
          </button>
        ))}
      </div>
      <div className="method-row">
        <span className="mode-label">{mode}</span>
        <details>
          <summary>{en ? "How this check was run" : "查看這次比對的方法"}</summary>
          <div className="run-meta">
            {result.mode === "fixture_replay" && result.replay_source_kind && (
              <span>{en ? "Actual response model" : "實際回應模型"}: <b>{result.actual_model || t.baseline.unknownModel}</b></span>
            )}
            {result.prompt_version && <span>{en ? "Prompt" : "提示版本"}: <b>{result.prompt_version}</b></span>}
            {result.model_id && (
              <span>{result.mode === "fixture_replay" ? (en ? "Recorded model label" : "封存模型標籤") : t.model}: <b>{result.model_id}</b></span>
            )}
            <span>{t.ruleVersion}: <b>{result.rules_version}</b></span>
            <span>{t.duration}: <b>{result.timing_ms} ms</b></span>
          </div>
        </details>
      </div>
      <TextParagraph>{en
        ? `${copy.en.resultNote} ${copy.en.scope}`
        : [...copy["zh-TW"].resultNote, ...copy["zh-TW"].scope]}</TextParagraph>
    </div>
  );
}

function InlineFacts({ items }: { items: string[] }) {
  return (
    <span className="inline-facts" role="list">
      {items.map((item, index) => <span role="listitem" key={index}><WrappedText>{item}</WrappedText></span>)}
    </span>
  );
}

function ClauseQuote({ id, lang, children }: { id: string; lang?: string; children: string }) {
  return (
    <blockquote className="clause-quote">
      <span className="paragraph-id">{id}</span>
      <p className="document-text" lang={lang}><mark><WrappedText>{children}</WrappedText></mark></p>
    </blockquote>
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
  return (
    <section className="baseline-panel" aria-labelledby="baseline-title">
      <header>
        <span className="baseline-source">{baseline.source === "live" ? t.live : t.replay}</span>
        <h2 id="baseline-title">{t.title}</h2>
        <TextParagraph>{t.note}</TextParagraph>
      </header>
      <div className="baseline-meta">
        <span>{t.directModel} · <b>{baseline.model_id || t.unknownModel}</b></span>
        <span>{t.actualModel} · <b>{baseline.actual_model || t.unknownModel}</b></span>
        <span>{t.systemModel} · <b>{result.actual_model || result.model_id || t.unknownModel}</b></span>
        {!baseline.error_code && <span>{t.latency} · <b>{baseline.latency_ms} ms</b></span>}
      </div>
      {baseline.error_code ? (
        <TextParagraph role="status">{t.unavailable}</TextParagraph>
      ) : (
        <>
          <dl className="baseline-counts">
            {counts.map(([label, count]) => (
              <div key={label}><dt><WrappedText>{label}</WrappedText></dt><dd>{count}</dd></div>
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
                            {unit.subtype && <span className="baseline-model-label"><WrappedText>{baselineSubtypeLabel(unit.subtype, locale)}</WrappedText></span>}
                            <div className="baseline-flags">
                              {!unit.in_scope && <span>{t.outside}</span>}
                              <span>{unit.evidence_verified ? t.verified : t.unverified}</span>
                            </div>
                          </li>
                        ))}
                      </ul>
                    ) : <TextParagraph>{t.noRows}</TextParagraph>}
                  </div>
                  <div>
                    <h4>{t.system}</h4>
                    {systemRows.length ? (
                      <ul>
                        {systemRows.map((unit) => (
                          <li key={unit.unit_id}>
                            <StatusPill status={unit.status} locale={locale} />
                            <span>{subtypeLabel(unit.subtype, locale)}</span>
                          </li>
                        ))}
                      </ul>
                    ) : <TextParagraph>{t.noRows}</TextParagraph>}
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
  const assumptions = unit.calculation?.assumptions
    .filter((item) => !["unknown", "unspecified"].includes(item))
    .map((item) => enumLabel(item, locale)) ?? [];
  const docs = result.documents;
  return (
    <article id={`finding-${unit.unit_id}`} tabIndex={-1} aria-labelledby={`title-${unit.unit_id}`} className={`finding-card status-${statusClass}`}>
      <header className="finding-head">
        <div className="finding-topic">
          <Icon name={topicIcons[unit.topic]} size={18} />
          <span>{topicLabel(unit.topic, locale)}</span>
        </div>
        <StatusPill status={unit.status} locale={locale} />
      </header>
      <h3 id={`title-${unit.unit_id}`}><WrappedText>{explanation ? explanation.replace(/[.。]$/u, "") : subtypeLabel(unit.subtype, locale)}</WrappedText></h3>
      <div className="evidence-grid">
        {["A", "C"].map((docId) => {
          const evidence = spans.filter((span) => span.document_id === docId);
          const language = docs.find((doc) => doc.id === docId)?.language;
          return (
            <div className="evidence-quote" key={docId}>
              <span className="evidence-label">
                {docId === "A"
                  ? locale === "en"
                    ? "Recruitment"
                    : "招募文字"
                  : locale === "en"
                    ? "Contract"
                    : "契約"}
              </span>
              {evidence.length ? (
                evidence.map((span, i) => (
                  <ClauseQuote key={`${span.paragraph_id}-${i}`} id={span.paragraph_id}
                    lang={language === "mixed" ? undefined : language}>{span.quote}</ClauseQuote>
                ))
              ) : (
                <TextParagraph className="missing-evidence">
                  {unit.status === "INSUFFICIENT_OR_UNCERTAIN"
                    ? locale === "en"
                      ? "No verified quote is available for this side."
                      : "這份文件目前找不到可核對的原文。"
                    : locale === "en"
                      ? "No matching statement found in the text provided."
                      : "提供的文字裡找不到這項說明。"}
                </TextParagraph>
              )}
              {docId === "C" && result.claims.filter((claim) =>
                unit.contract_claim_ids.includes(claim.claim_id) && claim.translation?.status === "machine_unreviewed"
              ).map((claim) => <div className="reference-translation" key={claim.claim_id}>
                <small>{locale === "en" ? "Machine translation · unreviewed" : "機器翻譯（未經人核）"}</small>
                <TextParagraph>{claim.translation!.en}</TextParagraph>
              </div>)}
              <button className="source-toggle" aria-expanded={expanded} onClick={toggle}>
                {expanded
                  ? locale === "en"
                    ? "Hide source"
                    : "收起來源"
                  : locale === "en"
                    ? `View source${evidence.length ? ` · ${evidence.length}` : ""}`
                    : `查看原文${evidence.length ? ` · ${evidence.length}` : ""}`}
                <Icon name={expanded ? "chevronUp" : "arrowUpRight"} />
              </button>
            </div>
          );
        })}
      </div>
      {unit.segments?.length > 0 && (
        <div className="segment-list">
          <h4>{locale === "en" ? "Applicable periods" : "適用期間"}</h4>
          <ol>
            {unit.segments.map((segment, i) => (
              <li className="segment-item" key={`${segment.start_month}-${i}`}>
                <span className="segment-range">
                  {segment.start_month == null
                    ? "—"
                    : locale === "en" ? `Month ${segment.start_month}` : `第 ${segment.start_month} 月`}{" "}
                  –{" "}
                  {segment.end_month == null
                    ? locale === "en" ? "ongoing" : "持續"
                    : locale === "en" ? `Month ${segment.end_month - 1}` : `第 ${segment.end_month - 1} 月`}
                </span>
                <StatusPill status={segment.status} locale={locale} />
                {segment.calculation && (
                  <span className="calculation-expression">{formatCalculation(segment.calculation, locale)}</span>
                )}
              </li>
            ))}
          </ol>
        </div>
      )}
      {unit.calculation && (
        <div className="calculation-box">
          <Icon name="calculator" size={18} />
          <div>
            <h4>
              {unit.calculation.operation === "minimum_shortfall"
                ? locale === "en" ? "Shortfall against the stated minimum" : "低於明示下限"
                : unit.calculation.unit === "days"
                  ? locale === "en" ? "Contract days minus recruitment days" : "契約天數減招募天數"
                  : locale === "en" ? "Contract amount minus recruitment amount" : "契約金額減招募金額"}
            </h4>
            <TextParagraph className="calculation-expression">{formatCalculation(unit.calculation, locale)}</TextParagraph>
            {assumptions.length > 0 && (
              <p className="calculation-meta">
                <InlineFacts items={assumptions} />
              </p>
            )}
          </div>
        </div>
      )}
      {questions.length > 0 && (
        <div className="questions-box">
          <h4><Icon name="message" /><span>{locale === "en" ? "Questions to ask" : "可以進一步確認"}</span></h4>
          <ul>
            {questions.map((question, i) => (
              <li key={i}><WrappedText>{question}</WrappedText></li>
            ))}
          </ul>
        </div>
      )}
      <DecisionDetails unit={unit} mode={result.mode} replaySource={result.replay_source_kind} locale={locale} />
      {expanded && (
        <div className="source-viewer">
          <div className="source-view-title">
            <span className="section-kicker">
              {locale === "en"
                ? "Original text · Exact source location"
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
      <h4><Icon name="fileText" /><span>{label}</span></h4>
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
        <TextParagraph className="source-empty">
          {locale === "en"
            ? "No verified citation was returned for this document."
            : "此文件沒有可驗證的引用位置。"}
        </TextParagraph>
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
  const length = codepoints(paragraph.text).length;
  const ranges = document.unclear_ranges
    .filter(
      (range) =>
        range.start_char < paragraph.end_char &&
        range.end_char > paragraph.start_char,
    )
    .map((range) => ({
      start_char: Math.max(0, range.start_char - paragraph.start_char),
      end_char: Math.min(length, range.end_char - paragraph.start_char),
    }))
    .sort((a, b) => a.start_char - b.start_char);
  return (
    <div className="preview-line">
      <span className="paragraph-id">{paragraph.id}</span>
      <p className="document-text" lang={document.language === "mixed" ? undefined : document.language}>
        <WrappedText ranges={ranges}>{paragraph.text}</WrappedText>
      </p>
    </div>
  );
}

function HighlightedParagraph({
  paragraph,
  spans,
  lang,
}: {
  paragraph: Paragraph;
  lang?: string;
  spans: Unit["evidence_spans"];
}) {
  const length = codepoints(paragraph.text).length;
  const marks = spans
    .filter(
      (span) =>
        span.start_char >= 0 &&
        span.end_char <= length &&
        span.end_char > span.start_char,
    )
    .sort((a, b) => a.start_char - b.start_char);
  return (
    <div className={`source-paragraph ${marks.length ? "is-cited" : ""}`}>
      <span className="paragraph-id">{paragraph.id}</span>
      <p className="document-text" lang={lang}><WrappedText ranges={marks}>{paragraph.text}</WrappedText></p>
    </div>
  );
}
