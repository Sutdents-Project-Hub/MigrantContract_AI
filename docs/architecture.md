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
- 已建立可執行的本機 P0，尚未部署
- 原文不得進公開 Git、日誌或未經同意的外部 API；展示只用虛構或合法去識別資料
- 競賽禁止中國或中資來源的相關 AI 模型、訓練／推論介接；逐項查核
- 不得偽造實驗、人工標註、參與者與學生貢獻；公開 AI 協作方式

## 實作架構

前端為 Next.js App Router／TypeScript／pnpm。FastAPI／Pydantic／uv 管理資料契約，Python Decimal 處理金額。兩個程序以 loopback 連線，瀏覽器透過 Next.js 同源代理。環境的安裝與檢查指令在各元件 README。

~~~mermaid
flowchart LR
    UI["英文優先工作台"] --> Proxy["同源 API 代理"]
    Proxy --> API["輸入限制與段落預覽"]
    API --> Local["本機詞彙與條件擷取"]
    API --> OpenAI["可選 OpenAI 結構化擷取"]
    Local --> Engine["證據核實、配對、分期、五態"]
    OpenAI --> Engine
    Engine --> UI
    Eval["離線研究 CLI"] --> Engine
~~~

- web/src/app/ 維護工作台、頁面與 API 轉送。結果狀態及金額使用 API 值，前端只做顯示。
- backend/app/main.py 管理輸入、大小、同一職缺確認、雲端同意及錯誤。models.py 定義 API 與領域資料，ingest.py 定義原文段落。
- local_extract.py 和 providers/ 提供不同擷取來源。validation.py、engine.py 和 render.py 處理證據、比較和雙語理由。
- backend/eval/ 產生研究草稿、封存、執行與計分；V2 重用產品引擎。專案使用記憶體處理原文，無登入、DB、worker 或公開部署。

## API v1

| 後端 | Next.js 同源 | 用途 |
|---|---|---|
| GET /healthz |  | 服務存活 |
| GET /api/v1/options | GET /api/options | 雲端擷取能否選擇 |
| GET /api/v1/example | GET /api/example | 取得可進實際運算的示例輸入 |
| POST /api/v1/preview | POST /api/preview | 驗證並回傳原始文字、雜湊、段落及讀取狀態 |
| POST /api/v1/compare | POST /api/compare | 回傳所有核對單位、理由、可比數值、證據及提問 |

從本機 http://127.0.0.1:8000/openapi.json 讀取 Pydantic 生成契約。請求包含 locale、same_job、topics、documents、mode、cloud_consent。文件各 12,000 Unicode code points、請求最多 256 KiB，兩側角色必須不同。scope 為完整或節錄，另有日期、缺附件和模糊區間。瀏覽器確認 UTF-8 TXT 後只傳文字。

成功結果含 run_id、mode、模型與提示版本、規則版本、文件及段落、通過驗證的主張、五態數量、比較單位、分期結果、明列扣款小計、限制及延遲。原文定位採半開區間，計算欄位採十進位字串。錯誤格式為 {code, message, retryable, trace_id}，包含 413 大小、415 格式、422 輸入、429 頻率、502 回應、503 可用性和 504 逾時。回應採 Cache-Control: no-store。
