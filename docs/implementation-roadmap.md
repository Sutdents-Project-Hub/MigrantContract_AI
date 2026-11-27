# Codex / Claude Code 接手實作計畫（唯一工作入口）

初始化：2026-11-27。原始工作入口自 scaffold 建立。現有本機 P0、實際驗證與待人工處理事項見本檔 evidence ledger。完整原始計畫在 private/original-research-plan.md（不提交）；先讀 README、AGENTS、project-profile，再依下列規格執行。

## 1. 自主執行原則
AI Agent 可自行完成 P0 工程、依賴選型確認、測試、合成草稿、研究工具、文件及展示文案，不需每個普通技術步驟再詢問。但成本/實際 API key、真實個資、第三方授權、外部部署、正式報名/簽名、競賽誠信與架構變更須依 AGENTS 明確關卡。不得替學生冒名產出研究紀錄或假人工審閱。遇到人工 gate：記錄缺口，繼續其他可離線任務；合成 draft 不能代替 gold。不得以趕截止為理由捏造證據。實作、資料、評測、介面可並行，但先凍結 schema/五態才開始。

## 2. 任務依賴、產物、驗收
| ID | 工作包 | 前置 | 交付與完成定義 |
|---|---|---|---|
| T01 | 環境/官方 framework bootstrap | 本規格 | 查官方 Next.js/Node 24/pnpm、FastAPI/Python 3.12/uv 相容性；直接 web/、backend/，manifest+lockfile、保留原 README、單一 Git、命令實跑；未驗證不記成功 |
| T02 | Schema/段落/資料契約 | T01 | Pydantic model、enum、Unicode span、Decimal、JSON/OpenAPI contract、資料夾/CLI 基礎；無 provider 也能 unit test |
| T03 | 五態/可比性/分期/運算 | T02 | 純函式 validate/align/compare，按 engine 決策表寫參數化 tests；金額與範圍不猜；重要例全通過 |
| T04 | LLM adapter 與 prompt | T02 | provider 抽象/mock、structured output、無 tools、安全/錯誤分支；先用虛構資料確認模型資格、key/cost 才 live；凍結 prompts |
| T05 | API V2 編排/輸出 | T03,T04 | compare route、response schema、reason/question templates、fixture replay、error/status/health；integration test |
| T06 | UI/UX | T02,T05（可先 mock） | 中英輸入、來源 preview、結果 5 態、原文展開、核對單、移動版、錯誤與清除；Playwright E2E，不能自行算狀態 |
| T07 | 資料與 gold | T02 | AI 生成合成 draft，來源/授權、家族 manifest、標註手冊、兩人獨立人核、adjudicated gold、freeze；未人核標 draft |
| T08 | V0/V1/V2 評測工具 | T03,T04,T07 | shared extraction、同 model、逐題輸出、matching、metrics/confusion、成本、錯誤分類；以 tiny fixtures 測 scorer 分母 |
| T09 | 凍結與實驗 | T05,T07,T08 | dev 調參後凍結版本，test 僅跑一次主成績，保留全部 logs（非敏感）、重要漏報；不許改 test 灌水 |
| T10 | 系統與安全驗收 | T06,T09 | lint/typecheck/unit/integration/e2e/build 實跑，手機/注入/隱私與來源；只記實際驗證 |
| T11 | 作品與展示交付 | T10 | 官方模板、2–3 分鐘影片、demo、真實圖表與限制、AI 與學生貢獻揭露、來源/授權及凍結提交清單；由人確認/送件 |
| T12 | 學生交接 | T03–T11 | 每位能解釋輸入/抽取/五態、親自查一組原文、執行一個測試、修改並驗證一個具體問題；記實際貢獻 |

T01 原始建議：使用官方 initializer 建立 Next.js，若工具拒絕既有 README/.env.example，先在安全臨時位置官方生成並只移入新檔、保留既有文件，不建立 wrapper 或複製其他專案。Python 依官方 uv init/依賴流程；不要在初始化階段安裝。實作後驗證並記錄真實 pnpm lint/typecheck/test/build、uv run ruff/mypy/pytest、Playwright、啟動命令。不要把建議指令當成已測。

## 3. 截止日與優先順序（臺灣時間）
2026-11-27：T01/T02，固定範圍與兩組 dev 題；11/28：T03–T06 最小 flow、T07 標註手冊；11/29：T07–T09 凍結資料並實跑；11/30：T10/T11、保留已測版本、錄影；12/1：提前完成人工送件，23:59:59 截止。12/11 初賽、12/19 決賽；截止後只有主辦同意才更新提交。
若時間不足：依序取消 OCR、其他語言、帳號、法規、P1、過度動畫與部署；保留原文、五態、最小可操作 demo 與公平評測。不能建立 gold 或沒有 API：清楚交付 fixture/探索結果而不虛構 live 或真實分數。原計畫總預算 NT$4,000 僅規劃（API 800、主機 300、雙語審閱 1,500、探索 1,000、預備 400）；實際費用未授權。

## 4. Definition of Done
- 主要 demo 6 列可重現，兩側原文、適用期間、計算/拒答正確；英文能走完整操作。測試缺失、錯誤、注入、資料保護；未過列明風險。
- 三版同模型、同 frozen test、完整分母；證據、錯誤、成本與未完成項能追溯；不宣稱未驗證效益。
- README/AGENTS/相關 docs/環境範例與實際版本同步；不存真實 key、合約及 private 資料；單根 Git，後續 commit/push 需另授權。
- 競賽資料確認符合 official rules，學生/指導者/AI 真實分工與第三方來源明示。沒有主辦書面確認的規則不當作確定。

## 5. Evidence ledger
每階段在本檔末尾追加日期、task ID、狀態 planned/implemented/verified/blocked、實際命令與輸出摘要、hash/版本、失敗/限制、證據路徑、文件同步與人工 gate。初始化狀態：T01–T12 尚未執行；不把初始化文件當成產品成果。

## 6. 可直接交給 Agent 的任務指令
「讀取 AGENTS.md、README.md、docs/implementation-roadmap.md 以及所有權威規格和 private/original-research-plan.md（若存在）。在目前 scaffold 依 T01–T12 順序實作 P0，先查核環境與依賴，建立 schema、純規則、可測 provider、API、介面與研究 runner；在 dev 資料上驗證，禁止讀取保留 test 以調參；將草稿與經人核 gold、live 與 replay 清楚區分。可自主完成安全且已授權的開發，但真實資料、付費 API、個人同意、gold、報名與部署關卡請列明，不自行假造或繞過。每階段實跑測試、保留證據、同步文件，若無法執行則報告。不要擅自擴張 P1 或提交/推送 Git。」

## 7. 2026-11-27 本機工程證據

### Codex CLI 開發試跑

以 Codex CLI 0.172.0 及設定 gpt-6.2-sol / medium，對兩個選定主題（薪資、住宿）的同一展示案例執行實際推論。案例含其他主題作為文件上下文。實際服務 snapshot、token 和成本未由此次工具取得。

| 步驟 | 實際觀察 |
|---|---|
| 初次結構化抽取 | 83.700 秒，7 個候選主張、4 個閱讀紀錄。證據偏移及條件值不符使引擎退回不確定，促成來源定位與條件提示修正。 |
| V0 直接判讀 | 70.979 秒，8 列，其中 3 列超出指定主題。逐字位置有效 14/14。 |
| 共用結構抽取 | 75.277 秒。V1 與 V2 以這次相同抽取為來源。 |
| V1 由同一模型判讀 | 72.251 秒，6 列，其中 3 列超出指定主題。逐字位置有效 14/14。 |
| 當時的 V2 | 3 列，完成基本薪差額，總收入及住宿分別因抽取值表達和期間證據退回資訊不足。 |
| 修正後重新驗證 V2 | 以同份已存輸出重新運算，3 列依序為基本薪可比差異（-1000）、總收入不可直接比、住宿收費差異。逐字位置有效 9/9。 |

原始檔保存在 Git 忽略的 private/eval/codex-dev-comparison.json（SHA-256 bfbd93ffaa3cdaf53a81ae01e4b3b679c88af477b277edd862d0a024c7fd24d2）。修正後的離線重新運算保存在 private/eval/codex-dev-v2-recheck.json。三版試跑用來指出超出範圍與拒答的工程問題。其後收緊選定主題提示至 v3。引文存在的比率描述位置校驗，語意支持與三版主成績仍待人核及正式固定模型運行。

另以 v3 提示實際送出開發題 P01，抽取耗時 30.215 秒，聚焦指定薪資主題。比較引擎將本題列為資訊不足。招募有整月條件，契約使用「扣除前金額」，擷取將後者標為稅前而未通過原文驗證。此題保留為標註與縮小適用範圍的案例。原始輸出在 private/eval/codex-v3-dev-P01.json。

### P0 驗收記錄

本次變更分類為核准範圍內的新能力，從初始 scaffold 實作本機 MVP。正式研究、送件和個人貢獻依實際人員作業繼續完成。

| 工作包 | 實際結果 |
|---|---|
| T01 環境 | Node.js 24.16.0、pnpm 11.16.0、Next.js 16.4.6；Python 3.12.16、uv 0.13.10、FastAPI 0.165.0、Pydantic 2.14.4。元件各有 lockfile。已啟動 HTTP loopback FastAPI 8000 與正式 Web 3176，確認單一 Git root。 |
| T02–T03 資料與演算法 | FastAPI OpenAPI 可讀取。五態、跨段證據、整月與試用期分段、Decimal、幣別、費用方向及缺漏均有測試。六列示例摘要為 2 差異、1 不可比、1 單邊、1 一致、1 資訊不足。基本月薪 -NT$1,000，明列扣款小計 NT$31,500。 |
| T04–T05 模型與 API | OpenAI Responses adapter、strict schema、服務錯誤、同意和併發限額通過 HTTP 測試。Codex CLI 另以虛構資料真實執行。正式 OpenAI 金鑰待團隊設定。 |
| T06 工作台 | 正式建置以 Playwright 執行桌面與手機尺寸共 20 項。驗證雙語切換、預覽、案例六列、雙邊原文、UTF-8、CRLF、CJK 位置、輸出下載、清除競態、代理限制與雲端錯誤退回本機。手機使用 Chromium 尺寸模擬。 |
| T07 資料 | 12 組自製控制草稿，4 dev、8 candidate test，12 家族。資料完整性與可重現檢查通過。標註手冊與樣板已交付，正式雙語 adjudicated gold 及使用者資料由真人核對。 |
| T08–T09 評測與結果 | 本機 V2 實際跑 4/4 dev，回放 4/4。最終工作檔在 private/eval/dev-freeze-v2.json、local-dev-v2.json、local-dev-score-v2.json、local-dev-report-v2.md、local-dev-metrics-v2.csv、replay-dev-v2.json。P01/P02 因稅基差異拒絕直接比較，P03 單邊伙食費，P04 收入基礎不可比。試跑結果留作工程觀察，尚無正式主成績。正式模式在未核准 provider 時退出且未產生執行紀錄。 |
| T10 品質 | 後端 `uv run --frozen ruff check app eval tests`、`mypy app eval` 與 `pytest -q` 通過（84 tests）。前端 `pnpm lint`、`pnpm typecheck`、`pnpm build` 與 `PLAYWRIGHT_BASE_URL=http://127.0.0.1:3176 pnpm test` 通過（20 tests）。正式建置確認下載 UTF-8 內容含中英問題，360px 檢查無水平溢出。 |
| T11–T12 競賽交付 | 官方範本作品說明書工作稿、150 秒實際介面排練影片、繁中字幕、講稿及交接記錄位於 private/competition/。初版影片在介面文案收尾前錄製，功能與主要數值相同。DOCX 檢查結構和首頁，影片檢查抽幀與解碼。正式組員資訊、學生操作與貢獻、簽署及送件由參賽團隊確認。 |

同步根 README、AGENTS、Profile，以及架構、比較引擎、資料、研究、來源、隱私、介面、競賽、兩元件 README 和環境變數範例。本次驗收於本機完成，未涉及部署。

正式 Web build ID Bge2_EIFWe7GUqhGchYM8。開發封存 SHA-256 5e2daec7f892173fb53bd6ebee07ac2ba73665cd9875858cfba398e6296dbadb。另目視檢查桌面與 360px 結果，實際 Chromium A4 輸出含明列扣款小計與核對問題，列印檔留在記憶體。已移除專案暫存截圖、重複的生成資料及測試快取，保留本機運作依賴與交接證據。
