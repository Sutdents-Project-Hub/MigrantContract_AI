# 系統架構與元件邊界

## 架構原則

- Repository 預設為單一 Git repository，只有根目錄可擁有 `.git/`。
- `web/`、`app/`、`cms/`、`backend/`、`worker/` 等 component 本身就是 framework root；manifest 與 lockfile 直接位於該目錄。
- 不建立 project-name 或 framework-name wrapper。跨 component 共用程式碼只有在至少兩個真實使用者存在時才放入 `packages/`。
- 未指定技術時採公司基線：Node.js 24 LTS、TypeScript、pnpm、Next.js、React Native with Expo、Payload CMS、NestJS 與 PostgreSQL。
- 學生因競賽、既有 starter、硬體、授權或團隊能力採不同技術時，以核准 Profile 記錄的選型為準。
- 本機 Docker Compose project 固定為 `migrantcontract_ai`。
- 主要 Compose 檔明確設定頂層 `name: migrantcontract_ai`，service 使用責任角色且原則上不設定 `container_name`。



## 已核准元件

- `web/`：Web 前端；framework=`Next.js`；package_manager=`pnpm`；technology_source=`specified`。
- `backend/`：後端／API；framework=`FastAPI`；package_manager=`uv`；technology_source=`specified`。

## 結構例外

無；使用公司固定 component root。

## 跨元件與信任邊界

- UI 可見性不是授權；秘密、資料庫、重要外部 API 與高風險操作由可信任的 backend／platform 邊界持有。
- 新增 component、改變 framework／runtime／package manager、移動責任或建立新的外部服務前，先更新本文件與 Profile 並取得批准。

## 專案限制

- P0 限臺灣製造業、中英文字；不實作 OCR、法律效力判斷、實領薪資預測或自動申訴
- 已建立可執行的本機 P0，並部署為受整站密碼保護的 Vercel 正式站
- 原文不得進公開 Git、日誌或未經同意的外部 API；展示只用虛構或合法去識別資料
- 競賽禁止中國或中資來源的相關 AI 模型、訓練／推論介接；逐項查核
- 不得偽造實驗、人工標註、參與者與學生貢獻；公開 AI 協作方式

## 實作架構

前端為 Next.js App Router／TypeScript／pnpm。FastAPI／Pydantic／uv 管理資料契約，Python Decimal 處理金額。直接在本機執行時，兩個程序以 loopback 連線；以根目錄 `compose.yaml` 執行時，web 透過 Compose 內部服務名稱 `backend` 連線，只有 web 發布在 `127.0.0.1:3176`，backend 不對主機發布。瀏覽器一律透過 Next.js 同源代理。環境的安裝與檢查指令在各元件 README。

~~~mermaid
flowchart LR
    UI["英文優先工作台"] --> Proxy["同源 API 代理"]
    Proxy --> API["輸入限制與段落預覽"]
    API --> Local["本機詞彙與條件擷取"]
    API --> OpenAI["可選 OpenAI 結構化擷取"]
    Local --> Engine["證據核實、配對、分期、五態"]
    OpenAI --> Engine
    API -. 選用 V0 對照 .-> Direct["同一模型直接判讀（僅顯示）"]
    Direct -. 不進五態與金額 .-> UI
    Engine --> UI
    Eval["離線研究 CLI"] --> Engine
~~~

- web/src/app/ 維護工作台、頁面與 API 轉送。結果狀態及金額使用 API 值，前端只做顯示。
- backend/app/main.py 管理輸入、大小、同一職缺確認、雲端同意及錯誤。models.py 定義 API 與領域資料，ingest.py 定義原文段落。
- local_extract.py 和 providers/ 提供不同擷取來源。validation.py、engine.py 和 render.py 處理證據、比較和雙語理由。
- baseline.py 把同一模型直接判讀（V0）的列轉成顯示用資料，只驗證引文的段落、位置與逐字相符，不影響五態、金額、小計或下載。replay.py 定義封存回放格式。
- backend/eval/ 產生研究草稿、封存、執行與計分；V2 重用產品引擎。`eval.cli capture-replay` 只對內建虛構範例發出一次抽取與一次 V0 請求，寫成可回放的封存。專案使用記憶體處理原文，無登入、DB、worker 或公開部署。

### Vercel 單一專案（已部署）

[部署設定](deployment.md) 將所有公開路徑交給 web。Route Handler 由執行期 binding 取得 `MIGRANT_BACKEND_URL`，呼叫無公開路由的 `backend/vercel_app.py`。一般本機與 Compose 繼續使用 `BACKEND_BASE_URL`。只有公開版入口預設將 `MIGRANT_REPLAY_FILES` 解讀為 `teaching`，透過 `portable_replays.py` 重建三組公開案例，仍由同一引擎驗證與比較。

### 本機容器（Docker Compose）

根目錄 `compose.yaml` 設定 `name: migrantcontract_ai`，service 為 `backend` 與 `web`，不設 `container_name`。

| service | 映像來源 | 對外 | 主要設定 |
|---|---|---|---|
| backend | `backend/Dockerfile`（python:3.12-slim、uv 0.13.10、`uv sync --frozen --no-dev`、非 root） | 不發布，只在 Compose 網路的 8000 | `env_file: backend/.env`（可缺）；唯讀根目錄檔案系統與 `/tmp` tmpfs；`./private/eval` 唯讀掛載到 `/run/private-eval`；healthcheck `/healthz` |
| web | `web/Dockerfile`（node:24-slim、pnpm 11.16.0、以 `NEXT_OUTPUT_STANDALONE=1` 建置 Next.js standalone 輸出，映像約 404 MB） | `127.0.0.1:3176` | `BACKEND_BASE_URL=http://backend:8000`；等 backend healthy 才啟動 |

`backend/.env` 與研究資料不進映像（`.dockerignore` 排除 `.env`、`eval/`、`tests/`）。容器內的回放與正式摘要路徑由根目錄 `.env` 的 `MIGRANT_CONTAINER_REPLAY_FILE`、`MIGRANT_CONTAINER_REPLAY_FILES`（以 `:` 分隔）、`MIGRANT_CONTAINER_EVAL_SUMMARY_FILE` 指定，並覆寫 `backend/.env` 內的主機路徑。這是本機展示用容器，不是部署設定。

## API v1

| 後端 | Next.js 同源 | 用途 |
|---|---|---|
| GET /healthz |  | 服務存活 |
| GET /api/v1/options | GET /api/options | 雲端與合規展示回放可用性及有限來源 metadata |
| GET /api/v1/examples | GET /api/examples | 三組虛構展示輸入 |
| GET /api/v1/replay-example | GET /api/replay-example | 明確公開展示授權的已封存案例輸入 |
| GET /api/v1/evaluation-summary | GET /api/evaluation-summary | 驗證後的正式三版評測彙總或 unavailable |
| GET /api/v1/example | GET /api/example | 取得可進實際運算的示例輸入 |
| POST /api/v1/preview | POST /api/preview | 驗證並回傳原始文字、雜湊、段落及讀取狀態 |
| POST /api/v1/compare | POST /api/compare | 回傳所有核對單位、理由、可比數值、證據及提問 |

從本機 http://127.0.0.1:8000/openapi.json 讀取 Pydantic 生成契約。請求包含 locale、same_job、topics、documents、mode、cloud_consent 與選填 direct_baseline（預設 false）。文件各 12,000 Unicode code points、請求最多 256 KiB，兩側角色必須不同。scope 為完整或節錄，另有日期、缺附件和模糊區間。瀏覽器確認 UTF-8 TXT 後只傳文字。

`VERCEL=1` 時，`SITE_PASSWORD` 和 `SITE_SESSION_SECRET` 任何一項缺漏或空白均回 503。其他環境未設定密碼時可直接使用。整站密碼啟用後，[Next.js Proxy](https://nextjs.org/docs/app/api-reference/file-conventions/proxy) 讓未登入的頁面導向 `/login`，所有 `/api` 路徑回 401。`POST /login/session` 驗證密碼，使用 `SITE_SESSION_SECRET` 和密碼衍生的金鑰簽發 12 小時 cookie。Route Handler 轉送前再驗簽，不傳 cookie 或登入資料給 FastAPI。內部 binding 只提供網路連線，後端沒有另驗整站密碼，不得新增公開路由。`GET /api/v1/options` 的 `hosted=true` 是前端顯示 Vercel 資料傳輸提示的唯一依據。

成功結果含 run_id、mode、模型與提示版本、規則版本、文件及段落、通過驗證的主張、五態數量、比較單位、分期結果、明列扣款小計、限制及延遲。

`direct_baseline=true` 只在 live 或 fixture_replay 有效，local 模式回 422 `invalid_input`。live 時後端在同一次雲端同意下，同時送出抽取與 V0 直接判讀，並一次預留兩次呼叫的額度；V0 失敗時主結果照常回傳，`direct_baseline.error_code` 記錄穩定代碼。fixture_replay 只在封存檔含 `direct_baseline` 時回傳封存的 V0。回應的 `direct_baseline` 含來源（live／saved_replay）、要求與實際模型、提示版本、延遲、每列主題、狀態、理由碼、引文驗證結果、是否超出所選主題及各項計數。`/api/v1/options` 另回 `replay_has_baseline`。原文定位採半開區間，計算欄位採十進位字串。錯誤格式為 {code, message, retryable, trace_id}，包含 413 大小、415 格式、422 輸入、429 頻率、502 回應、503 可用性和 504 逾時。回應採 Cache-Control: no-store。

## 封存展示與正式分數信任邊界

`MIGRANT_REPLAY_FILE`（單檔）與 `MIGRANT_REPLAY_FILES`（以 `os.pathsep` 分隔的多個絕對路徑，單檔先載入）是僅由後端環境指定的本機 JSON 檔；API 不接受檔案路徑。每個檔案各自驗證，壞檔或重複綁定只產生通用警告，不停用其他有效封存。每筆公開回放的 ID 取自封存的 `scenario_id`（`^[a-z][a-z0-9_-]{0,39}$`），沒有時用 `replay-<n>`。`/api/v1/options` 的 `replays` 列出 ID、對應內建案例名稱、是否含 V0 及模型 metadata；舊欄位維持代表第一筆。`GET /api/v1/replay-example?id=<id>` 取指定回放（省略取第一筆，未知 ID 回 fixture_unavailable，Next.js 代理先檢查 ID 格式）；比對時依雜湊、主題與完整文件挑出相符的那一筆。檔案不存在、JSON 或 schema 不符時停用回放並提供不含私有路徑的通用設定提示，本機比對仍可使用。ReplayBundle 維持既有 `document_hashes`、`topics`、`extraction`，新增完整 `documents: DocumentInput[]` 與 `provenance`。凡有來源的封存都必須提供 documents，啟動時驗證其 hash，執行時比較原文 hash、topics 及完整文件 metadata；回放只重用抽取，五態與金額由當次確定性引擎產生。模式及 schema 保持 `fixture_replay`，介面名稱為 Saved AI replay。

ReplayBundle 可選 `direct_baseline`（V0 原始判讀、provider、model_id、actual_model、prompt_version、latency_ms），必須搭配已綁定的 documents。

provenance 包含 provider（openai/codex）、model_id（記錄標籤，可空）、actual_model（實際回應值，未知為 null）、prompt_version、source_kind（live_run/codex_extraction）、source_id（內部追溯，不傳 UI）及 publishable_demo（預設 false）。provider 與 source_kind 必須相符；來源欄位不是外部真實性的自動認證，仍由封存建立者核對原始證據。只有明確標記可公開的虛構／合法去識別展示才可設 `publishable_demo=true`，才開放回放選項及載入原文 endpoint。options 不回傳文件、抽取、source_id 或檔案位置。

相容舊測試：無 provenance 的 caller-supplied legacy fixture 仍只檢查原有 hash/topics；不得視為可展示 AI 回放，不提供 options metadata 或載入原文。需要驗證範圍的測試應提供 documents；新 Saved AI 路徑一律使用完整綁定。

`MIGRANT_EVAL_SUMMARY_FILE` 只讀取明確指定的正式 `eval.cli score` JSON。必須有 `scoring_status=human_adjudicated_primary`、gold SHA256、run_id 及 v0/v1/v2 metrics；僅白名單的計數比例可輸出，檢查整數 `0 ≤ n ≤ N`、有限比例且等於 n/N，N=0 僅接受 null。缺檔、探索結果或格式不符回 unavailable，不回原始 JSON、路徑、文件或分項回答。這是展示來源的格式與範圍檢查，不取代正式 CLI 對人核／凍結／同模型的流程驗證。

## 本機決賽啟動

`backend/demo.py` 在 127.0.0.1 啟動已建置的 Next.js（3177）及 FastAPI（8177），經同一個前端代理測試選項、標準差額及所有已載入回放。雲端停用，後端仍是唯一判定來源。Ctrl+C 或自檢結束會停止子程序。[啟動方式](../README.md#決賽離線展示)

## 免安裝教學版

`infra/portable/export.mjs` 隔離匯出 Next.js 用戶端頁面，排除僅供 Node 伺服器使用的 API handlers。PyInstaller 將靜態檔與 FastAPI 放進同一套本機程式。瀏覽器不需安裝執行環境。`backend/portable.py` 先由作業系統分配 loopback 埠，沿用同一 socket，將允許的 /api 路徑交給 /api/v1，比對規則沿用正式後端。每個分頁連上一條同源 EventSource。最後一條斷線後預留約六秒讓頁面重新整理，若從未連上，啟動或最後一次 API 操作約五分鐘後退出。「結束程式」會停止該次程序。詳見[使用與打包](portable.md)。
