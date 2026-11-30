# 模型整合與研究執行

## 部署選項

- 工作台預設使用本機規則，即時讀取提供的中英文字。只啟動本機 Web 及 FastAPI 即可操作。
- 選用由 OpenAI 官方 Responses API 提供的結構化擷取。2026-11-28 核對官方文件列出 `gpt-6.2-sol` 且支援結構化輸出，該模型頁只列此 ID，未列日期快照。開發題可從 medium effort 開始。正式實驗須先由團隊確認帳號實際可用的 model ID、回傳的 `actual_model`、版本策略、費用及競賽條件。可確認的固定版本或別名與實際回傳值須如實登錄。[OpenAI GPT-6.2 Sol](https://developers.openai.com/api/docs/models/gpt-6.2-sol)
- MIGRANT_PROVIDER=openai、OPENAI_MODEL 與 OPENAI_API_KEY 由本機後端設定，瀏覽器取得布林可用性。介面需再選擇雲端並確認同意。操作見[後端 README](../backend/README.md)。

## 協議與限額

app/providers/ 透過 httpx 呼叫固定 Responses endpoint，使用 strict JSON Schema、tools=[]、store=false。文件序列化為資料，現行提示版本 migrant-extract-v4。模型可提供中文引文的英文參考譯文，統一標為機器翻譯未經人核。引文驗證與五態由引擎基於原文決定。預設無重試，允許設定一次 JSON 格式重試，網路不自動重送。總時間、輸出 token、單程序併發與 UTC 每日請求數有設定。團隊在處理真實文件前查核實際帳號與地區條款，store=false 是應用層的儲存參數。[OpenAI 資料使用說明](https://developers.openai.com/api/docs/guides/your-data)

實作傳輸及失敗映射已透過 HTTP transport 測試。正式 API live 需要由團隊設定 API 金鑰、允許的測試資料、預算及資料保護條款。實際計費以供應商帳單為準。P0 採用既有模型推論。

## 工程實測與重現

- 研究 runner 以同一 provider 執行 V0 與 V1，V1、V2 共用一次抽取。保留原始輸出、規則及提示雜湊、失敗及延遲。
- Codex CLI adapter 使用已授權帳號與獨立暫存工作目錄，明確指定 model/effort、唯讀、ephemeral，停用 web search、shell 等已知工具，僅限公開虛構開發題。CLI 執行與正式 Responses API 的模型、計費及執行條件須各自記錄。
- `fixture_replay` 以已封存的擷取搭配目前規則運算。可公開展示的資料由營運者明確選取，後端比對兩份原文雜湊、文件範圍等完整資料及主題。工作台標明離線回放、封存模型標籤或已知實際模型、封存提示版本，以及當前規則版本。一般工作台案例使用即時本機規則。
- 工作台的選用 V0 對照（`direct_baseline`）使用研究 runner 同一個 `direct_compare` 提示，metadata 提示版本記為 `migrant-direct-v1`。live 模式下抽取與 V0 同時送出，一次預留兩次呼叫額度；V0 的輸出只做顯示，不參與五態或金額。V0 約需 30–40 秒，`.env.example` 建議把 `MIGRANT_PROVIDER_TIMEOUT_SECONDS` 設為 100，Next.js 代理逾時為 120 秒。
- `eval.cli capture-replay --example <standard|phased|defensive> --output <path> --authorize-live` 只接受內建虛構範例，各送一次抽取與一次 V0，寫成含 provenance（`source_kind=live_run`、實際回應模型、回應 ID）與 `direct_baseline` 的封存，拒絕覆寫既有檔案。2026-11-30 已用此指令把三個內建案例各封存一次（`private/eval/saved-ai-replay-{standard-v2,phased-v1,defensive-v1}-20261130.json`，`gpt-6.2-sol`，實際回應模型 `gpt-6.2-sol`），未重跑挑選結果。標準案例的封存早於 `scenario_id` 欄位，事後只補上 `"scenario_id": "standard"`，模型輸出未改。
- 啟用 `MIGRANT_EVAL_SUMMARY_FILE` 可讓介面載入正式計分的摘要。後端驗證格式後提供聚合結果，探索分數與原始 Gold／模型回覆保留在私有檔案，不提供給前端。

[Responses 結構化輸出](https://developers.openai.com/api/docs/guides/structured-outputs) · [GPT-6.2 Sol](https://developers.openai.com/api/docs/models/gpt-6.2-sol)
