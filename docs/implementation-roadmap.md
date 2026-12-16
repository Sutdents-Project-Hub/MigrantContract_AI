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

## 8. 2026-11-28 競賽優化與驗收證據

依[競賽優化工作包](competition-optimization-plan.md)完成 P0 缺陷修正、研究流程與展示強化。本節記錄實際結果。優化工作包中的入選機率、名次及費用預測屬前期估計，未用作成果。

| 工作包 | 實際驗證與成果 |
|---|---|
| A1 引文與條件 | 規則版本 `p0.2`。對先前 Codex P01 原始抽取重新驗證，契約引文「為扣除前金額」正確支持稅前。原結果 `EVIDENCE_INVALID` 改為可追溯的 `CONDITION_MISMATCH`，因只有招募文字明示按整月，仍屬不可直接比較。已測後置幣別、數字錯置、付款方向、反向證據與按主題處理缺附件。 |
| A2 計分與題組 | 舊資料位元內容保持可重現，修復 P03 被誤計漏列及多報。舊版四題本機 V2 為 2／4 符合草稿，P03 正確配對契約單側。新版 12 對獨立情境家族、52 草稿核對項（開發 19，候選 33）。四組開發題全部完成，符合草稿 8／19、配對 19、漏列 0、多報 1，草稿重大差異漏報 4／5、錯誤安心 0／5。這兩組結果用於定位錯誤，參考是作者草稿。 |
| A3 盲標註 | 以最終凍結生成候選 8 對的 A/B 空白表，各 33 項。獨立人核與第三人裁決為 gold 門檻，空表不能產生 gold。新版 dev 回放四組的完整評分與錯誤稽核和原本機 run 相同。[資料、指令與產物路徑](research-evaluation.md#2026-11-28-離線探索證據與限制) |
| B1–B3 展示 | 標準、分期、安全三案例經實際本機引擎執行。住宿第 1–3 個月一致，第 4 個月起有差異；安全案例保留不同幣別及缺附件的保守結論。工作台支援來源全文、主題／五態篩選、雙語警告與下載。已測離線封存、出錯切回本機及帶未人核警語的參考英譯。正式研究摘要正向渲染以受控資料驗證，實際工作台顯示正式成績待完成。 |
| B2 真實封存 | `private/eval/saved-ai-replay-standard-v1.json` 由既有 Codex 工程試跑的原始抽取封裝。實際應用離線重算薪資及住宿，得到 2 項差異及 1 項不可比。改動原文、文件範圍或主題的回放請求均拒絕。封存標籤 `gpt-6.2-sol`、提示 `migrant-extract-v2`、實際模型未知，現行設定的 OpenAI 提示版本為 `migrant-extract-v4`。 |
| C1–C2 作品證據 | 已由兩版實際探索計分產生各三份 SVG，保留水印、零分母及未執行項，三張新版圖經 Chromium 渲染檢查。私人升級稿含 293 字摘要、兩張流程圖、五項方法比較表、五份實際操作素材及 150 秒錄製腳本。原版 DOCX 及排練影片保留。[展示交接](competition.md#2026-11-28-展示更新) |
| 品質與整合 | 後端 `uv run --frozen ruff check app eval tests`、`ruff format --check app eval tests`、`mypy app eval`、`pytest -q` 通過（127 項）。前端 `pnpm lint`、`pnpm typecheck`、`pnpm build` 通過。以本機 FastAPI 8000 / Next.js 正式建置 3176 執行 `PLAYWRIGHT_BASE_URL=http://127.0.0.1:3176 pnpm test`，26 項全過，含桌面、手機尺寸與真實封存離線回放。本輪手機驗證使用 Chromium 手機尺寸。 |

最終資料凍結 `synthetic-draft-v2.a3-final.freeze.json` SHA-256 為 `2c08d6aa9fee58ab95eac241c39ab6d5adc7c375cf32bb145f5415be4b8576e8`。新版探索 score SHA-256 為 `aac2fde94ef0a03ec159a58ca853081e88681b0a66cb275826d1ad3505aad4d8`。展示用封存 SHA-256 為 `3c94f594befafe000b6c2f002913292f33eaa3c4ad0e99096b55f1feef90081f`。Next.js build ID 為 `TmGF-nZNyOCeoP1B5FvbD`。保留各一份可重現的最終開發與展示證據，清理本輪自建的重複中間檔。

2026-11-28 核對 OpenAI 官方模型頁。文件公開 `gpt-6.2-sol` 並支援 Responses 與結構化輸出，未列日期快照。正式評分仍需雙語獨立標註及第三人裁決、團隊確認可用帳號／確切服務模型／費用並核准一次候選集三版執行。學生實際貢獻、解說、簽署和送件由參賽隊伍完成。本輪無新模型請求、部署、簽署、報名或 Git 發布。[OpenAI 模型頁](https://developers.openai.com/api/docs/models/gpt-6.2-sol)

## 9. 2026-11-28 本機設定與隊伍交接

已建立 Git 忽略的本機 `backend/.env`，預設指定 OpenAI `gpt-6.2-sol`、`medium` 及現有離線封存，金鑰欄待帳號持有人填入。以 `uv run --frozen uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log --env-file .env` 啟動後端。透過 3176 工作台代理確認可用回放及雲端未啟用。實測標準案例 6 項，離線回放 3 項，未同意的雲端請求回 422，缺金鑰的雲端請求回 503，未送出模型請求。Ruff、mypy、127 項後端測試及 26 項 Playwright 測試通過。

隊伍先以虛構案例練習從五態追回兩側原文及條件，再獨立完成候選標註。本機已驗證 150 秒排練影片長度、1440×900 畫面與字幕軌，學生仍需錄製本人說明。[隊伍排練順序](competition.md#隊伍排練順序) · [本機啟用方式](../backend/README.md#選用-openai)

已套用官方 Word 範本完成 `private/competition/作品說明書_送件前確認稿.docx`。確認稿共 8 頁、299 字摘要，納入 5 張實際操作截圖。逐頁渲染檢查中文字形、表格及分頁，核對封面隊伍欄、官方六章及研究狀態。原始範本和前版草稿保留，定稿仍待隊伍填寫真實分工與資料。

## 10. 2026-11-30 即時 OpenAI 比對驗證

使用者於本機設定金鑰並請求測試。重啟後端後，工作台代理回報雲端模型與離線回放均可用。透過工作台 `POST /api/compare` 發送一次即時請求，輸入僅含兩段虛構薪資條款，HTTP 200、模式 `live`，實際回傳模型 `gpt-6.2-sol`。後端記錄 17,617 毫秒，提示版本 `migrant-extract-v4`，規則版本 `p0.2`。

兩份文件均為整月稅前基本薪，系統附上兩側引文並判為可比差異，契約 NT$33,000 比招募 NT$34,000 少 NT$1,000／月。本機規則基準得到相同差額。這次只驗證一組虛構條款的即時連線與比對流程。正式 V0／V1／V2 評測仍待人工裁決。

## 11. 2026-11-30 AI 實證、V0 對照與容器化

變更分類：已核准範圍內的新能力（V0 對照、Docker Compose、封存擷取指令）與缺陷修正（驗證層對真實模型輸出過嚴）。使用者當次授權：可用本機 OpenAI 金鑰跑合成資料評測、可用 Codex CLI 協作、直接在 `main` 提交並 push。

| 工作 | 實際結果 |
|---|---|
| 真實模型 dev 實跑 | `gpt-6.2-sol`（實際回應模型同名）跑 4 組 dev 的 V0/V1/V2 共三次。修正前 V2 5/19、技術拒答 13/19；最終 `p0.4` V0 16/19、V1 17/19、V2 16/19，V2 重大差異誤判一致 0/5、漏列 0、多報 0。參考為作者草稿，屬探索數據。[研究設計](research-evaluation.md#2026-11-30-真實模型-dev-探索) |
| 規則修正 `p0.4` | 逐條稽核拒絕原因後放寬格式比對，不放寬逐字引文、數值還原與反向語意檢查。新增 `backend/tests/test_live_dev_regressions.py`（15 項）。[比較引擎 A1b](comparison-engine.md#a1b-真實模型-dev-回饋修正2026-11-30規則版本-p04) |
| V0 vs 本系統對照 | Codex CLI（gpt-6.2-sol、xhigh）依規格實作 API `direct_baseline`、`baseline.py`、`replay.py`、`eval.cli capture-replay` 與前端並排區塊；Claude Code 審查並修正 V0 引文誤用 V2 欄位檢查（全部顯示無法驗證）的缺陷，補「結論不同」標記與測試。 |
| 封存回放 | `capture-replay --example standard` 實際送出一次抽取與一次 V0，產生 `private/eval/saved-ai-replay-standard-v2-20261130.json`；標準案例兩邊 6 項結論相同，V0 引文 6/6 可驗證。 |
| Docker Compose | `compose.yaml`（`name: migrantcontract_ai`、service `backend`/`web`）、兩個 Dockerfile 與 `.dockerignore`。Docker Engine 29.3.1 建置成功（backend 映像 301 MB、web 885 MB）；只發布 `127.0.0.1:3176`，主機連 8000 無回應；backend healthy。 |
| 容器內實際操作 | 以 Playwright 腳本在容器版操作：載入封存回放並截圖（桌面、390px 行動）；用分期案例發出一次真實「雲端 + V0」請求，回傳 HTTP 200、V0 延遲約 30 秒，此次發現上述引文檢查缺陷與試用期兩種寫法互不承認的問題，已修正並重測。 |
| 品質 | 後端 `ruff check`、`ruff format --check`、`mypy app eval`、`pytest -q` 通過（162 項）。前端 `pnpm lint`、`pnpm typecheck`、`pnpm build` 通過。Playwright 對本機正式建置與 Docker 容器各跑一次，28 項全過（含實際封存回放與 V0 區塊）。 |

同步文件：根 README（Docker、V0、實測摘要）、backend／web README、`.env.example`（根目錄與 backend）、架構、比較引擎、整合、介面、安全、資料、研究設計、競賽展示、簡章資料與本檔。未部署、未上傳任何送件資料；作品影片依使用者指示待專案完成後由學生錄製。候選測試集、人核 gold、學生分工與簽署仍為人工關卡。

## 12. 2026-11-30 多組回放、標註試算表、無障礙與映像縮減

變更分類：已核准範圍內的新能力與缺陷修正。使用者指示：刪除作品說明書草稿、以專案完成為主、可分派 Codex。

| 工作 | 實際結果 |
|---|---|
| 說明書草稿 | 依指示刪除 `private/competition/` 的 Word 工作稿、送件前確認稿與升級稿（不在 Git）；官方空白範本與截圖保留，150 秒影片逐段稿抽出為 `video-script-150s.md`。 |
| 多組封存回放 | Codex（gpt-6.2-sol、xhigh）實作 `MIGRANT_REPLAY_FILES`、`replays` 清單、`replay-example?id=` 與每案例按鈕。分期、安全防線案例各以 `capture-replay` 實際擷取一次；標準案例只補 `scenario_id`。三組 V0 引文全部可驗證；分期案例住宿結論不同。 |
| 標註試算表 | Codex 實作 `export/import-annotation-sheet` 與 `export/import-adjudication-sheet`（標準函式庫、UTF-8 BOM、自動定位引文、逐列錯誤）；10 項測試含 33 題合成往返至 gold。以最終程式重新凍結 `synthetic-draft-v2.20261130-final.freeze.json`，重產空白盲表並匯出 A/B 試算表，確認作答欄全空、無草稿答案。 |
| 無障礙 | 新增 `@axe-core/playwright`（開發依賴）與 `tests/a11y.spec.ts`。首次掃描發現對比不足（約 30 個文字色，比值 2.29–4.45）與語言按鈕名稱不符；調暗色彩至 ≥4.6:1、修正無障礙名稱後全數通過。僅自動規則，未做讀屏與真機稽核。 |
| 映像縮減 | Docker 建置時以 `NEXT_OUTPUT_STANDALONE=1` 輸出 standalone，web 映像 885 MB → 404 MB；本機 `pnpm start` 維持原設定。期間發現 Turbopack 快取保留舊 CSS，清除 `.next/` 後重建正常。 |
| 品質 | 後端 ruff、format、mypy 與 pytest 177 項通過。前端 lint、typecheck、build 通過。Playwright 34 項在本機正式建置與 Docker 容器各跑一次全過（含 axe 4 項與三組實際封存回放）；容器內另截圖檢查分期案例的 V0 對照。 |

同步文件：根／backend／web README、兩份 `.env.example`、架構、介面、整合、研究設計、競賽展示、來源與本檔。未部署、未送件。

## 13. 2026-11-30 教學與標註練習準備

變更分類：已核准範圍內的新能力與交接文件。使用者希望 agent 完成所有可代做的事、由老師直接教學生。人工 gold、學生貢獻、簽署與向主辦確認仍為人工關卡，未代做。

| 工作 | 實際結果 |
|---|---|
| 練習回饋工具 | Codex（gpt-6.2-sol、xhigh）實作 `check-practice-sheet`：只接受 dev 完成表，對照作者草稿逐題回饋並可報 A/B 一致率；9 項測試。 |
| 凍結與空白表 | 因研究工具程式變更，刪除一小時前產生、尚未填寫的正式空白表，以最終程式重新凍結（`draft-20261130T145048Z`），重產正式題 33 題與 dev 練習 19 題的空白表與 A/B 試算表。 |
| 教學文件 | 新增 [學生教學手冊](student-guide.md)：誠信界線、觀念課、三案例預期結果、V0 對照、標註課與指令、展示分工建議、問答、展示前檢查與貢獻紀錄模板。私有資料夾另放空白貢獻紀錄與未寄出的主辦提問信草稿。 |
| 品質 | 後端 ruff、format、mypy、pytest 186 項通過。 |

同步文件：README、研究設計、競賽展示、標註手冊（Codex）與本檔。

## 14. 2026-12-01 Task F 條件證據泛化

- 已驗證，分類為條件證據過度拒答的缺陷修正。AI Agent 從 `backend/` 以 `UV_OFFLINE=1 UV_NO_CACHE=1 uv run --frozen` 執行 `ruff check`、`ruff format --check`、`mypy app eval`、`pytest -q`，全數通過，pytest 為 329 項。
- 以相同離線環境執行 `python -m eval.cli rescore-saved --dataset <資料集> --runs <封存> --split <分組> --output <報告>`。用 v2 dev、v2 candidate_test、v3 candidate_test 的既存抽取及作者草稿重評。報告位於本機忽略路徑 `backend/eval/runs/private/`，檔名為 `v2-p06-rescored-dev-20261201-scores.json`、`v2-p06-rescored-candidate-20261201-scores.json`、`v3-p06-rescored-candidate-20261201-scores.json`。
- v3 一次保留集實跑後改列開發資料。定稿在三組的重大差異誤判一致均為 0，本次無新推論、人工標註或保留集驗證。規則、前後指標及限制見[比較引擎 A1d](comparison-engine.md#a1d-條件證據泛化2026-12-01規則版本-p06)。

## 15. 2026-12-01 v4 最終保留題與交付驗收

- **資料**：Codex（gpt-6.2-sol，xhigh）在不讀規則程式、v3 資料與既存 run 的條件下新增 `backend/eval/synthetic_v4.py`（`generate-draft --version v4`），10 組 41 題，dev R01–R02（8 題）、candidate_test R03–R10（33 題）；與 v2、v3、展示案例共用句子 0；`validate-data --verify-reproducible` 通過。
- **凍結與實跑**：以 `p0.6` 凍結 `synthetic-draft-v4.20261201-p06.freeze.json`，candidate_test 以 `--reference author_draft` 一次 live 實跑（`gpt-6.2-sol`）。V0 31/33、V1 31/33、V2 17/33（技術拒答 16/33、重大差異漏報 7/8、誤判一致 0/8；V0／V1 誤判一致也是 0/8）。之後未再修改規則。[研究設計](research-evaluation.md#v4-最終保留題2026-12-01規則-p06一次性實跑)
- **回歸**：7 個內建案例與 3 組 AI 回放在 HEAD（`p0.4`）與 `p0.6` 下的完整回應逐欄比對一致（僅 run_id、rules_version、耗時不同）。後端 ruff、format、mypy、pytest 329 項通過；Docker Compose 重建後容器規則為 `p0.6`，Playwright 對容器 34 項通過。
- **標註表**：v2 舊空白表的凍結已失效，改產 v4 空白表 `backend/eval/annotations/private/v4-candidate-blind-20261201/`（33 題）與 `v4-dev-practice-20261201/`（8 題），已檢查不含作者草稿。

## 16. 2026-12-01 工作台視覺改版與作品影片

- **視覺改版**：依 ui-ux-pro-max 與 unslop 的方法重訂「紙本文件」設計方向（紙白、藍黑墨水強調色、螢光筆引文、條文編號），移除綠色。Codex（gpt-6.2-sol）實作、Claude Code 以瀏覽器驗收三輪。新增 `web/tests/layout-quality.spec.ts`；獨立版面稽核（7 畫面 × 中英 × 1440／1280／390）由 34 處降到 0 處。Playwright 46 項在本機與 Docker 正式建置皆通過。[介面規格](ux-spec.md#2026-12-01-視覺改版與版面品質關卡)
- **作品影片**：`video/` 為 HyperFrames 專案（1920×1080、30 fps、170.4 秒）。`tools/record-demo.cjs` 以 2560×1440 擷取 Docker 版工作台的四段操作並記錄點擊、打字與焦點座標，驅動鏡頭縮放、圈選與音效；`tools/gen-music.py` 以本機 MusicGen 生成無人聲配樂（偵測無聲段落自動重生、拍點收尾）；`tools/build.mjs` 產生全部合成檔。背景數字引用政府資料開放平臺 2026-03-25〈移工人數創新高〉。`npx hyperframes check` 無錯誤，成片響度 −16.1 LUFS、峰值 −1.0 dBTP。成片上傳 YouTube（<https://youtu.be/Lm1klkXPozM>），mp4、錄影、配樂與字型不納入 Git。[影片 SPEC](../video/SPEC.md)
- **送件**：作品說明書 PDF 與影片縮圖整理至忽略路徑 `private/competition/submission/`，縮圖另存 `video/thumbnail.png` 供 README 使用。


## 17. 2026-12-13 決賽版 p0.7.1

- 已核准範圍調整與缺陷修正。以 [競賽規則與往屆作品](competition-rules-2026.md) 對照[現場操作](competition.md#決賽現場)，加入條件與否定驗證、分期和雙語追問、結果優先提問與一鍵定位。新增本機啟動自檢和獨立合成挑戰。保持五態、純文字輸入及原送件內容。
- Codex 在 backend 執行 Ruff check、Ruff format --check（58 檔）、`mypy app eval demo.py`（36 檔）、`.venv/bin/python -m pytest -q --tb=short`（403 項）均通過。包含本機、合成、模擬與封存路徑。原版基準 `928a030`。工程題與 AI 封存結果分列[重評紀錄](research-evaluation.md#決賽離線重評)。
- Codex 在 web 使用 Node 24，pnpm lint、typecheck、build 均通過。以 `PLAYWRIGHT_BASE_URL=http://127.0.0.1:3177 pnpm test --workers=3` 執行本機正式建置，含受控 API、鍵盤、中英版面、axe、下載及回放測試，56/56 通過。另檢視 390 與 1280 寬結果頁。由 3177 經 API 代理逐一送出三個虛構本機案例和三個封存案例，6/6 回應 HTTP 200。標準薪資 −1,000 元，分期回放住宿資訊不足。
- [學生試做](student-guide.md#決賽試做)的改數字、刪 full、加 not 均經本機規則核對。已驗證新凍結檔，建立空白練習與盲表。未執行真人研究、人核、學生答辯、實機讀屏、新的雲端推論或本輪 Docker 重測。未重新送件或部署。歷史紀錄依原版本保留。
- 另外用此機終端預設 Node 26.0.0 啟動既有建置，`backend/.venv/bin/python backend/demo.py --check` 與加上 `--local-only` 各跑一次均通過，回放分別為 3/3 和 0/3，雲端關閉。開發建置版本仍為 Node 24。

### 決賽前後模擬評分

2026-12-13 由 Claude 在兩個獨立的只讀工作階段，使用同一份自訂等權評分說明。各項滿分 25。初評創意與問題價值 20、技術與 AI 深度 19、跨域與團隊證據 11、完整性與展示解說 20，合計 70/100。複評依序 20、16、11、21，合計 68/100。主辦未公布對應配分，兩次評閱看到的執行證據不同，不能用分差推估名次。

複評重現了四個試做變化、403 項後端測試、挑戰題和無封存自檢。扣分集中在 v4 漏報、未有學生實作紀錄或真人試用、離線展示只能回放 AI、前端主檔過長及尚未提交。複評沒有查驗私有封存、瀏覽器測試或學生現場表現。工程測試和外部驗收分開記錄。

## 18. 2026-12-13 公開教材與固定版本驗收

- Codex 實作與驗證 p0.8.2。[比較規格](comparison-engine.md#a1g-教材欄位與條件2026-12-13p082)列出年資、雙語文字與付款條件的改動。保留貼上及 TXT 流程，新增[學生用虛構雙檔](student-guide.md#兩份文件找三個問題)。
- backend 執行 `.venv/bin/python -m pytest -q --tb=short` 453/453、`.venv/bin/ruff check .`、`.venv/bin/ruff format --check .`、`.venv/bin/mypy app eval demo.py` 通過。公開教材、原有封存重評與合成題分母見[評測紀錄](research-evaluation.md#教材與新題驗收)。已把新增的兩個引擎模組納入版本檢查。`verify_freeze` 核對 `synthetic-draft-v4.20261213-p082.freeze.json` 通過，兩份練習各 8 題、兩份盲表各 33 題，答案均空白。
- web 在 Node 24 完成 lint、typecheck；沿用同版前端正式建置。根目錄 `backend/.venv/bin/python backend/demo.py` 離線自檢通過，回放 3/3、雲端關閉。web 執行 `PLAYWRIGHT_BASE_URL=http://127.0.0.1:3177 pnpm test --workers=3` 通過 58/58，含桌面與手機 Chromium 匯入雙檔。未測實體手機、實際讀屏、Docker、新雲端模型或學生現場表現。未重新送件或部署。
- 另以 `backend/.venv/bin/python backend/demo.py --check --local-only` 測 p0.8.2，0/3 回放、雲端關閉，仍通過自檢。Claude 只讀評分為 21、20、12、20，合計 73/100。另一次缺少 8000 後端的瀏覽器測試無法驗證完整操作，與上述 3177 的整合驗收分列。

### p0.8.3 免付費用修正

Codex 重現並修正[英文住宿免付反例](research-evaluation.md#評審反例回歸)，包含 12 個新增測試。後端同上指令 465/465、Ruff 檢查與格式、mypy 均通過。本機正式建置搭配 p0.8.3，自檢通過、回放 3/3、雲端關閉，同一組瀏覽器測試 58/58。重建並驗證 `synthetic-draft-v4.20261213-p083.freeze.json`，確認 A、B 各有 8 題練習、33 題盲表，均空白。學生請用 [p083 表單路徑](student-guide.md#3-標註課選做升級為人工核對的參考答案)。p082 保留作歷史版本。

### 定稿模擬評分與限制

Claude 另一次只讀模擬評審對 p0.8.3 依序給創意 21、技術 18、跨域與團隊證據 10、完整性 20，合計 **69/100**。沿用每項 25 的隊內自訂量表。與 p0.8.2 的 73 分相比，技術、跨域與團隊證據各低 2 分。評審自擬案例與採用的驗證證據不同，不可解讀為同一份測驗退步 4 分。未有學生實作紀錄、真人試用或人工裁決。最終評審過程為程序內 API 測試，沒有獨立重跑 465 項後端與 58 項瀏覽器測試。Claude 僅評分及指出缺點。

Codex 以本機引擎重現三類邊界。將英文練習檔第 5 行改為 `Two rest days each week.` 或 `You get one day off each week.`，契約仍寫每七日，依 A1e 不推定週期起訖相同，回 PERIOD_MISMATCH。改為 `Rest: 2 days per week.` 則英文主張漏抓，錯成只有契約；第 3 行改為 `Workers who use the dorm pay TWD 1,450 per month.` 則退回資訊不足。保留這些例子作為限制，不調整既有驗收分數。

## 19. 2026-12-14 決賽 A1 展示海報

Codex 製作並核對[展示檔案](competition.md#決賽展示海報2026-12-14)。以 Playwright 在本機工作台開啟繁中標準虛構範例，擷取薪資結果。後端重跑 eval.holdout_pairs（14/25，漏報 4/10）、eval.teaching（16/16）、eval.handbook（8/8），均為 p0.8.3 回歸，無新推論或真人驗證。已檢查 HTML 離線修改、儲存後重開與列印隱藏工具列。Chromium 匯出並校準 PDF 頁框，pdfinfo 驗證一頁 A1，pdffonts 確認字型嵌入，pdfimages 顯示截圖 4096 × 2412 像素、331 × 330 ppi。pdftoppm 轉圖檢查版面。未做實體校色、打樣或攤位距離驗收。

同日印刷修訂版位於 `output/pdf/print/`。Codex 以 Playwright 重擷取本機工作台雙邊引文，改用底薪算式與住宿分期圖。PyMuPDF 量測主標約 132 pt、算式約 70 pt、案例內文約 24–25 pt。明確設定無出血版各頁框後，兩款 PDF 的 TrimBox 均為 594 × 841 mm，出血版 MediaBox 與 BleedBox 為 600 × 847 mm。pdffonts 確認字型嵌入，pdfimages 確認截圖 4368 × 1272 像素、335 × 335 ppi。pdftoppm 轉圖比對頁框修訂前後相同。兩款海報及 A4 原寸局部校樣均通過 Ghostscript 讀取檢查。未做印廠色彩轉換或實體試印，未新增評測結果。

Codex 同日移除海報最末行的版本、日期與製作註記，放大結語與限制說明，同步更新 HTML、兩款 A1 PDF 和預覽。以 PyMuPDF 比對頁尾以外的正文字符計數相同，另以 Poppler 轉圖檢查版面。兩款 PDF 均為單頁，成品尺寸與出血規格維持不變，字型已嵌入，截圖仍為 335 ppi，Ghostscript 讀取通過。A4 局部校樣不含頁尾，沿用原檔。

## 20. 2026-12-15 決賽整合與備課

**缺陷修正與展示調整。** Codex 在 p0.9.0 加強住宿收費、休息週期、單餐費用及特休年資，追加獨立合成題。Claude 在整合中唯讀審查並模擬評分，依創意、技術、團隊、展示依序 20、18、9、20，合計 67/100。這是自訂等權量表，並非官方評分。當時文件尚未同步，住宿附帶說明會攔下明列收費。後續 p0.9.1 修正並補測，另修正 H05 教學稿及歷史題組說明，沒有重估分數。團隊紀錄仍須由實作者填寫。

**工程驗收。** 以下由 Codex 在本機執行，使用虛構案例、已核准的離線回放或公開教材節錄，未發送新模型請求。已繳海報及初賽紀錄不變。

- backend 執行 `ruff check .`、`ruff format --check .`、`mypy app`、`python -m pytest -q --tb=short`，550 項測試通過。以 TestClient 核對甲乙題、每週下限、H05 和 H06。新題和已見題分開記於[研究驗收](research-evaluation.md#決賽整合驗收2026-12-15)。
- web 執行 `pnpm lint`、`pnpm typecheck`、`pnpm build`。使用根目錄 `backend/.venv/bin/python backend/demo.py`，雲端關閉，自檢可回放 3/3。另以 `--check --local-only` 驗證不載入回放亦可啟動。
- 正式建置上以 `PLAYWRIGHT_BASE_URL=http://127.0.0.1:3177 pnpm exec playwright test --workers=3` 跑桌面和行動 Chromium，72 項通過，含中英、試用檔、每餐單位、分期、下載、回放、鍵盤、版面和 axe 掃描。另於整合期間截圖檢查，寬 320、375、768、1366 CSS px 的標準流程均未量到頁面水平溢位。
- 隔離的 Docker Compose 專案使用相同兩個 Dockerfile 和獨立連接埠，未帶入本機環境檔或私有封存。建置後透過 web 的 /api/example 與 /api/compare 驗證 p0.9.1 本機模式回傳六列與 −1,000 元，已移除測試容器、網路與專案映像。這是單一案例，完整瀏覽器測試使用非容器建置。
- [教學包](student-guide.md#四堂課帶班稿)用 Chromium 匯出，pdfinfo 驗證實作單、試用單、教師答案依序為 A4 四、一、三頁，除文字抽查外，逐頁檢視預覽。Python 教學檔副本由原始 4/5、補收費方式 5/5、再加反向測試 6/6。原檔保留一題失敗供學生修正。

未測真人操作、實體列印、真機、人工讀屏、即時雲端或真實契約。演練用的學生紀錄表和試用計分表仍為空白。未進行部署或替換送件檔案。

## 21. 2026-12-15 高中職課堂講義與圖卡

**既有教學材料補強。** 新增[學生版、同頁教師詳解和投影圖卡](student-guide.md#三份講義一起用)，保留原實作單及交叉試用表。Codex 編寫教材和執行核對，Claude 獨立審校前 12 個單元。僅調整教學交付與文件，不改系統、已繳海報或歷史評測。

- 以 backend 的 FastAPI TestClient 在 p0.9.1 local 核對標準、分期、防護、七號線和甲乙題中的乙題。標準案例分別改上限、契約底薪、整月條件、否定詞與招募底薪。確認刪 full 後無底薪差額但小計仍為 31,500。新增的六號線教學題底薪差 +700、伙食收法不同、無小計。契約改扣薪後小計 35,250，另一次只補特休八日則該列一致。均為 AI 虛構教學題或既有案例，沒有另計研究成績。
- 重跑本機 `python -m eval.final_check` 為 21/25，漏報 2/10。初賽實跑與後續重評依研究文件核對。未重新呼叫雲端或讀取私有回放。
- 用 `node --check docs/classroom/teach.cjs` 檢查原始檔，`node docs/classroom/teach.cjs` 以 Chromium 匯出。pdfinfo 驗證學生 14 頁、教師 16 頁 A4，另有 14 張 16:9 圖卡。pdftotext 核對 29 道題號和 44 頁頁碼，pdffonts 檢查嵌字，Ghostscript 讀取，Poppler 逐頁轉圖檢查版面。未實體試印、投影或真人試教。

## 22. 2026-12-15 教師逐字稿

**已核准的教學補充。** 在原本三份教材外新增逐字稿與獨立匯出方式（已於 2026-12-15 移除）。Codex 撰寫、編排及執行測試，Claude 對照教材審校。未變更產品、海報或研究評分。

- Codex 於 macOS 用 `node docs/classroom/print-script.cjs` 及 Chromium 產生 20 頁 A4。pdfinfo、pdffonts、pdftotext 與 Ghostscript 檢查檔案，Poppler 轉圖逐頁檢視。逐頁比對原稿文字、學生與教師講義的 29 題題號、四堂及單堂的 0–45 分鐘時段。原三份 PDF 的 SHA-256 在匯出前後一致。
- 重建 web 後以 `backend/.venv/bin/python backend/demo.py --local-only` 及 Playwright 走查 p0.9.1 繁中標準案例、原文與判斷過程。核對第 20 頁的提問，並逐輪從標準案例重來。只改可能總收入為 60,000 元，底薪差額仍為 −1,000 元。契約底薪改為 34,000 元，底薪一致，小計 32,500 元。刪 full 則底薪不可直接比較、小計 31,500 元。加 not 否定招募金額則資訊不足且不顯示小計。
- 本輪只用虛構資料和本機規則，未驗證雲端、私有回放、實際投影、試印、真人授課或學生學習成效。課表時間為建議安排。

## 23. 2026-12-15 免安裝教學版 v1.0.0

**使用者核准新增能力。** 將原工作台包成可離線啟動的本機應用，新增桌面限定的 OpenAI 設定、退出和三組回放。沿用 p0.9.1 規則，不更動已發出的教材與研究成績。詳見[下載與啟動](portable.md)、[模型整合](integrations.md)與[安全邊界](security-and-privacy.md)。

- Codex 在 macOS Apple Silicon 執行後端 Ruff、格式、mypy、pytest（580 項通過）。web 的 lint、型別檢查和正式建置通過。本機規則入口 Chromium 桌機與手機視窗共 76 項通過，4 項回放測試依設定跳過。以桌面入口重跑這 4 項，含 V0 對照與 axe 檢查均通過。
- 本機打包 PyInstaller 6.22.3，驗證 DMG、App 臨時簽章、掛載後 --check。由唯讀 App 啟動後用 Chromium 繁中操作，在 360 至 1280 px 檢視版面。三模型用測試值設定與清除，標準案例六列及底薪差額 −1,000 元，結束程式後程序正常退出。三組核准的公開虛構案例以摘錄欄位和原句位置重新建構，已確認離線回放與 V0 對照可用。
- 發行各架構的建置及自檢以對應提交的 [Actions 紀錄](https://github.com/Sutdents-Project-Hub/MigrantContract_AI/actions/workflows/portable.yml)為準。測試分別為 AI 執行的本機規則、既有模型回放、模擬 OpenAI 傳輸。沒有用真實金鑰計費、真人試教、全平台人工試裝、Windows 發行者簽章或 Apple 公證。四份已發出 PDF 的 SHA-256 核對相同。
- 獨立審校後修正 macOS 版本資訊、開發套件排除與圖示授權。Codex 以兩個 Chromium 分頁在本機重現關頁通知遺失，改為由同源連線偵測分頁存活。重跑後確認關閉其中一頁及重新整理時仍可使用，最後一頁關閉後自動退出。打包自檢另核對心跳腳本與事件流。Release 採無開發依賴的乾淨建置，不使用早期開發環境的試作映像檔。

## 24. 2026-12-15 工作台示範影片與授課流程

**已核准的教學調整。** 移除教師逐字稿、匯出腳本和對應 PDF。Codex 錄製[工作台示範影片](../output/video/demo.mp4)、編寫[重錄腳本](classroom/record-demo.mjs)並更新文件，Claude 主管負責撰寫[授課流程](classroom/lesson-plan.md)與驗收。先介紹專案，播完示範，再搭配原講義說明技術與架構。

- Codex 從 `4308c2b` 建置桌面介面，以 Playwright Chromium 操作虛構案例。標準案例只將 A02 改為 60,000 元，底薪差額仍為 −1,000 元。分期住宿在本機規則下第 4 月起有差異，離線回放則退回資訊不足，另列模型直接判讀供對照。沒有新模型推論或真人試教。
- 以 ffprobe 核對成片為 1280 × 800、H.264、yuv420p，長 286.44 秒，共 11,729,525 位元組。逐一檢視 48 步的字幕與畫格。已發出的六份教材 PDF、產製腳本與練習檔共 17 份，錄製前後 SHA-256 逐檔相同。

## 25. 2026-12-16 工作台畫面精簡

**已核准的範圍調整。** 這次只整理網頁前端，讓主流程更直覺。後端、判斷規則、五態與模式名稱、教材都沒有變。調整內容寫在[UI／UX 規格](ux-spec.md#產品化精簡2026-12-16)。Codex 負責實作，Claude Sonnet 做只讀審查，Claude 主管負責驗收。

- 審查找出一項需修正的問題：日期只填一半時把「文件設定」收合，按送出不會有反應。現在遇到無效欄位，該區塊會自動展開並聚焦。其餘建議也一併處理，包括收合摘要、V0 位置、列印與焦點。
- 2026-12-16，在本機 Chromium 執行 Playwright，桌面與 390px 視窗合計 84/84 通過。主管另外在本機跑 `pnpm lint`、`typecheck`、`build`，都通過。實測示範路徑：標準案例底薪差額 −1,000；分期案例的離線回放中，住宿為資訊不足；展開 V0 對照可見「結論不同的主題 1」。
- 尚未驗證：真人操作、讀屏、Safari／Firefox、實機，以及即時雲端呼叫。學生使用的 v1.0.0 免安裝版與示範影片仍是舊畫面，和已發出的講義一致。

## 26. 2026-12-16 Vercel 單一專案與整站密碼

**已核准的新能力，T05／T06／T10。** Codex 以 `dc97ed4` 為基礎實作並做本機驗證。沿用 p0.9.1 五態判定、各模式和雲端同意流程。所有公開請求交給 Next.js，FastAPI 僅由內部 binding 連接。Vercel 入口預設重建三組公開教學回放。非 Vercel 環境未設 `SITE_PASSWORD` 或設空字串時維持原本機流程。教學網站必須同時設整站密碼和 `SITE_SESSION_SECRET`，登入後簽發 12 小時 cookie。已同步根與元件 README、Web 環境範例、Profile、概覽、架構、資料、整合、隱私、介面與[部署交接](deployment.md)。

- **後端 verified（local、fixture replay、模擬 provider）**。在 backend 執行 `uv run --frozen ruff check`、`uv run --frozen mypy app`（21 個來源檔）通過。`uv run --frozen pytest -q` 最終 582/582。單跑 `uv run --frozen pytest -q tests/test_desktop_session.py tests/test_portable.py` 30/30，已含在總數中。新工作區缺 v2 合成草稿會跳過兩項，測試前在虛擬環境以 `python -m eval.cli generate-draft --version v2` 與 `python -m eval.cli freeze --dataset eval/data/raw/synthetic-draft-v2.json --output eval/data/raw/synthetic-draft-v2.20261130-final.freeze.json` 暫時生成。此檔只供測試，非歷史原件或人工裁決，已移除。
- **Web verified（本機正式建置）**。Node 24.16.0、pnpm 11.16.0 執行 `pnpm lint`、`pnpm typecheck`、`pnpm build` 通過。首次建置受沙箱禁止綁定埠影響，允許本機建置後成功。調整登入頁為執行期讀取設定，複驗 `/login` 為動態路由，functions manifest 的 `/api/compare` 上限 150 秒。`node infra/portable/export.mjs` 匯出成功，產物有首頁且不含登入頁。
- **Playwright verified**。Chromium 桌面與 390px，未設密碼時 `PLAYWRIGHT_BASE_URL=http://127.0.0.1:3177 pnpm test --workers=3` 原有測試 84/84。`pnpm test --config=playwright.site.config.ts --workers=2` 整站密碼 10/10。涵蓋未登入導頁與 API 拒絕、跨站登入、雙語錯誤、密碼不進網址與瀏覽器儲存、cookie 屬性與期限、成功登入後比對、竄改被拒，分別輪替密碼或簽章秘密後拒絕舊 cookie、有效簽章的過期和超長 cookie、缺漏與空白設定、本機免登入的轉址及登入端點 404。
- **離線自檢 verified／模擬檔案來源**。直接執行 `backend/.venv/bin/python backend/demo.py --check --local-only` 通過，回放 0/3。為避免讀取私有封存，另以暫存測試程式將 `demo.captures` 的回傳值替換成 `teaching_replays()` 重建的三份暫存 ReplayBundle 路徑，執行未修改的 `demo.main()` 與瀏覽器驗收。輸出「離線自檢通過 · p0.9.1 · 本機比對可用 · AI 回放 3/3 · 雲端關閉」。原始私有檔案查找及 SHA-256 篩選本輪未驗證。

### 審查後修正與複驗

- `VERCEL=1` 時，整站密碼和簽章秘密任一缺漏或只有空白，頁面與登入回雙語 503，API 回 503 JSON `site_not_configured`。非 Vercel 有設密碼卻缺少有效簽章秘密時也回 503。測試輸出顯示每次拒絕記一行固定原因，不含設定值。部署須開啟系統環境變數存取。
- 拒絕已到期或到期時間距伺服器現在超過 12 小時的 cookie。介面只依 `options.hosted === true` 顯示 Vercel 資料傳輸提示。
- `.vercelignore` 改成預設排除全部。以 `ignore` 7.0.17 在 133 個候選檔案中選出 63 個，另驗證 199 個模擬的敏感資料、輸出與非必要檔案路徑都被排除。用同一批檔案和虛構的本機 `.vercel/project.json` 執行 `vercel build` 成功，確認根路由只指向 web、Python 3.12 函式清單含 `portable_replays.py` 及三份教學 JSON、後端和 Node.js 24 比對函式上限均為 150 秒。建置副本及其三個 `.vercel/` 目錄已移除，無遠端專案。

### 本機模擬 Vercel Services

隔離副本以 CLI 67.0.0 執行 `vercel dev --local --listen 127.0.0.1:3189`，設定測試密碼、簽章秘密及 `MIGRANT_PROVIDER=disabled`。初測時 CLI 轉送內部 Host 造成同源預覽被拒，調整為只在開發 binding 採用轉送的主機及埠。複驗 Chromium 1280px 與 390px 都能登入並操作範例。未登入 Vercel、未建立或連結專案，已停止服務並刪除暫存副本及兩個無專案連結的 `.vercel/` 目錄。

```sh
# 測試程式分別用錯誤及正確的假值呼叫，以下遮蔽密碼。只擷取狀態與標頭屬性。
origin=http://127.0.0.1:3189
curl -sS -i -H "Origin: $origin" -d 'password=[已遮蔽]' "$origin/login/session"
```

| 請求（curl 登入，httpx 驗證前後狀態） | 本機結果 |
|---|---|
| 未登入 `/`、`/login` | 303 → `/login`、200 |
| 未登入 `/api`、`/api/options`、`/api/v1/options`、`/api/replay-example` | 各 401 |
| 錯誤密碼 | 303 → `/login?error=1`，沒有 cookie，未回顯密碼 |
| 正確密碼 | 303 → `/`，未回顯密碼，cookie 值已遮蔽，Max-Age=43200、HttpOnly、Secure、SameSite=Lax、Path=/ |
| 登入後 `/`、`/api/options`、`/api/v1/options` | 200、200、404，無公開 FastAPI 路由 |
| 同源／異源預覽、竄改 cookie 再查 options | 200／403、401 |
| 經相同入口執行 `demo.check_demo` | 標準差額及 AI 回放 3/3 通過 |

**尚未部署。** vercel.json 未通過離線 schema 驗證，原因是工具不相容；實際部署時以 Vercel build 結果為準，尚未驗證。Ajv 6 在讀取官方 schema 時中止。平台打包、正式 HTTPS 下的 `Host` 與 `x-forwarded-proto`、OpenAI 計費、分散式限流、回復、桌面發行包及真人操作尚未驗證。沒有真實模型請求。程序內額度無法跨實例共用，須另設帳號費用上限及警示。

## 27. 2026-12-16 決賽工作台與即時比對

**已核准範圍調整與缺陷修正，AI 執行。** 本機 Chromium 操作使用公開虛構文件，含 local、公開 fixture replay 和受控雲端回應。這是 UI 與整合驗收，沒有更動評測資料、參考標註或五態規則，沒有新推論或真人測試。操作以[工作台規格](ux-spec.md#決賽工作台與即時比對2026-12-16)為準。

| 稽核發現 | 處理 |
|---|---|
| 一般範例原本固定本機，旁邊的同名回放容易混淆 | 範例只帶入文件與主題。與自填共用模式預設，實際提交至 compare。回放收進進階設定 |
| 首頁看不出可自行貼上，輸入與預覽重複說明 | 首頁及輸入頁說明貼上，確認頁可直接改字或換模式 |
| 首屏留白、手機按鈕擠壓、兩欄來源和字數高度不一 | 縮短留白、調整字級與手機換行，對齊文件頁尾、原文按鈕與登入標題 |
| 同意藏在收合區，預覽前就被擋住 | 移至確認頁送出旁，未勾停用並說明。V0 雲端預設關閉，回放有 V0 時預設開啟 |
| 雲端等待與失敗後的下一步不清楚 | 顯示約 30 秒的提示，處理時隱藏送出。雲端模型失敗可回文件重新同意或用本機，另提示回放。服務中斷時首頁可重新整理 |
| 切換頁面後鍵盤焦點不明確 | 處理時聚焦處理卡標題，其他步驟聚焦工作頁標題。驗證鍵盤選例、同意、篩選、展開、日期錯誤聚焦和 axe 規則 |

| 本機驗證 | 實際結果 |
|---|---|
| backend 的 `uv run --frozen ruff check .`、`uv run --frozen pytest -q` | All checks passed! ／ 586 passed, 2 skipped in 2.63s |
| `uv run --frozen mypy .` | 未通過。修改前 `tests/test_engine.py` 同時被識別為 test_engine 及 tests.test_engine，1 error in 1 file。另加 --explicit-package-bases 診斷為 11 errors in 7 files (checked 72 source files)。依 backend README 的 `uv run --frozen mypy app eval` 通過 44 個原始檔。未修改後端 |
| web 的 `pnpm lint`、`pnpm typecheck`、`pnpm build` | 通過 |
| `pnpm exec playwright test --workers=3`，PLAYWRIGHT_BASE_URL 指向本機正式建置與停用模型的 vercel_app | 96 passed (53.0s)，含桌面和手機、axe、真實本機規則、封存、模擬雲端及桌面工作階段。早期新增測試的品牌連結定位已修正，另一次服務提前停止的結果已棄用並全套重跑 |
| `pnpm exec playwright test -c playwright.site.config.ts` | 10 passed (12.6s)，整站驗證行為未調整 |
| `backend/.venv/bin/python backend/demo.py --local-only --check` | p0.9.1 本機比對可用、AI 回放 0/3、雲端關閉。未讀私人封存 |
| `node infra/portable/export.mjs` 及 `backend/.venv/bin/python backend/portable.py --check` | 靜態匯出及自檢皆結束碼 0，含本機標準案例與 3 組公開教學回放、V0 |

另以 Chromium 1440、1280、390 px 各測英文與繁中，6/6 組完成登入、三例、自填、篩選、細節、列印媒體 PDF、V0、過長、無效日期、雲端未同意及模擬錯誤。另將前端指向已停止的後端，6/6 組顯示連線錯誤及重新整理按鈕。抽查頁面寬度未超過視窗。未實測真實雲端耗時、實體印表機、讀屏、桌面發行包或線上部署。

### 審查後複驗（AI 執行，2026-12-16）

本機重現手動選本機後換例跳回雲端、斷線時同時提示本機不可用與改用本機。修正後將手動模式與封存案例分開保存。回放僅保留案例按鈕，避免把使用者的文字誤當封存輸入。連不上服務時僅提示檢查連線，確認模型錯誤或額度限制時才提供替代模式。

上表為複驗結果，整目錄 mypy 的既有問題沿用前次紀錄，本次依後端 README 重跑 mypy app eval。Playwright 由 88 項增為 96 項。涵蓋 options 延後回覆、修改封存文字後恢復預設、手動模式跨案例與首頁保留及清除重設、預覽和送出斷線、明確載入封存、處理標題焦點與時間提示的無障礙描述。另複跑六組視窗與語言，模擬雲端斷線和後端關閉分開驗證，更新 16 張本機截圖，登入頁沿用同一雙語版面。

## 28. 2026-12-17 本機 Codex CLI 錄影模式與實際操作驗證

- 教師要求錄製操作教學影片時，AI 暫用 Codex CLI。Vercel 無法執行本機已登入的 Codex CLI，因此只在本機加入：`MIGRANT_PROVIDER=codex_cli` 時 `create_app` 改用 `CodexCLIProvider`（`synthetic_only`，只送虛構文字），Vercel 入口不受影響；`backend/demo.py --codex` 一次啟動前後端並設定模型、240 秒模型逾時與 270 秒代理逾時（`MIGRANT_PROXY_TIMEOUT_SECONDS`）。代理預設逾時由 120 秒改為 140 秒，處理中提示改為「通常需要 30 秒到 2 分鐘」。
- 選模型（AI 執行，標準範例單次抽取）：`gpt-6.2-sol` medium 117.8 秒、low 96.9 秒；四個設定並行時 `gpt-6-luna`、`gpt-6.3-astra`、`gpt-5.6-luna` 約 58–66 秒；`gpt-5.4`、`gpt-5.4-mini` 在此 Codex 帳號不可用。經 API 跑完整比對：`gpt-6.3-astra` medium 三組範例多數項目為「資訊不足」，不採用；`gpt-6.2-sol` medium 標準範例六項判定與本機規則一致（118.3 秒），分期範例住宿兩項「資訊不足」（與封存的 OpenAI 回放相同，原文「餐宿合計另計」與住宿費條款衝突），防線範例住宿一次為「資訊不足」、回放為「可比差異」。同一模型多次執行的判定會變動，錄影前須先試跑。
- 瀏覽器實際操作（AI 執行，Chromium 1440 px，真實 Codex CLI，`gpt-6.2-sol` medium）：標準範例 115 秒 6 項；分期範例勾選 V0 82 秒 3 項並顯示 V0 對照；防線範例 65 秒 3 項；匯入課堂虛構 TXT 119 秒 6 項；同意前送出按鈕停用；全程無瀏覽器錯誤。
- 語言改為依瀏覽器語言預設，並記住使用者的切換；頁首在雲端可用時顯示「服務可用」。
- 驗證：ruff 通過；pytest 590 passed、2 skipped；前端 lint、typecheck、build 通過；Playwright 94 passed、4 skipped；登入測試 10 passed；`demo.py --check` 與 `demo.py --codex --check` 通過（此工作區無私人封存，回放 0/3）。真實 OpenAI API 與 Vercel 線上雲端流程尚未實測。

