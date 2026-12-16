# backend｜比較引擎及研究工具

FastAPI 接收兩份文字，為每個核對項目回傳適用條件、五態、原文位置及中英提問。相同引擎也用於 V2 評測。產品預設以本機規則擷取文字，可在未設定模型的環境中比較及展示。

## 決賽版離線驗收

p0.9.1 區分住宿扣款和附帶說明。p0.9.0 補強每週休息、住宿付款人、逐餐單價和特休分段，見[比較規格](../docs/comparison-engine.md)。由 `app/leave_table.py` 解析特休分列，`app/situations.py` 核對給付與使用條件。凍結清單涵蓋這兩個模組。從 backend 執行以下命令，使用同一個本機比較入口與計分器，不需要模型金鑰。

```sh
.venv/bin/python -m eval.finals_probe
.venv/bin/python -m eval.fresh_pairs
.venv/bin/python -m eval.transfer_pairs
.venv/bin/python -m eval.holdout_pairs
.venv/bin/python -m eval.final_check
```

final_check 在 p0.9.0 固定後首次執行，25 對中通過 21 對，和 p0.8.3 同分。另有 `.venv/bin/python -m eval.teaching` 與 `.venv/bin/python -m eval.handbook`，須有雜湊相符的本機公開教材節錄。詳見[驗收方法和分母](../docs/research-evaluation.md#教材與新題驗收)。

## 本機啟動

決賽使用[離線啟動](../README.md#決賽離線展示)。`demo.py` 只啟動本機正式建置與停用雲端的 API，使用 3177 與 8177。它只嘗試載入 `private/eval/` 下三筆已知的 2026-11-30 展示封存，逐一比對 SHA-256，再由原有載入器確認文件綁定及展示許可。未找到或雜湊不符會略過，請檢查啟動時的回放筆數。自檢會透過 Next.js 代理比對標準案例並實跑每筆已載入的回放和直接判讀對照，失敗時停止兩個程序。一般開發仍可用下列方式獨立啟動。

在 `backend/` 使用 Python 3.12 和 uv：

```shell
uv python install 3.12
uv sync --frozen
uv run --frozen uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

- [後端健康檢查](http://127.0.0.1:8000/healthz)
- [OpenAPI 文件](http://127.0.0.1:8000/docs)
- [契約 JSON](http://127.0.0.1:8000/openapi.json)

`uv.lock` 固定執行與開發依賴。前端與後端各自有啟動程序。應用程式無資料庫，對照資料只在請求中處理。

`Dockerfile` 以 python:3.12-slim 與 uv 0.13.10 建置只含執行依賴的映像，非 root 執行、監聽容器內 8000。建議從根目錄 `docker compose up` 啟動，見[根 README](../README.md#docker-compose-一鍵啟動)。

## 選用 OpenAI

若尚無本機 `.env`，先在 `backend/` 複製 `.env.example`。將 `MIGRANT_PROVIDER=openai`、`OPENAI_MODEL=gpt-6.2-sol`、`OPENAI_REASONING_EFFORT=medium` 與 `OPENAI_API_KEY` 寫到這份 Git 忽略的設定，並重新啟動後端。

```shell
uv run --frozen uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log --env-file .env
```

[/api/v1/options](http://127.0.0.1:8000/api/v1/options) 回傳 `model_available=true` 代表後端讀到設定。用一組可公開的虛構案例完成一次雲端比對，才能確認帳號、模型權限及回傳的實際模型。用正式文件前先核對參賽、成本及資料處理條件。正式 V0、V1、V2 對照需凍結同一 model ID 並保存實際回傳模型。

雲端模式可加送 `direct_baseline=true`，讓同一模型另外直接判讀（V0），結果只做並排顯示，不改五態與金額；每次會用掉兩次呼叫額度。V0 約需 30–40 秒，`MIGRANT_PROVIDER_TIMEOUT_SECONDS` 建議 100。

`MIGRANT_OPENAI_DAILY_REQUESTS` 是單程序、UTC 每日的呼叫預留上限，包含可配置的格式重試次數。重啟會清空計數。這個數值控制呼叫量，實際費用於使用者的 OpenAI 專案管理。

[Vercel 入口](../docs/deployment.md) 使用 `vercel_app:app`，預設以 `MIGRANT_REPLAY_FILES=teaching` 從三份教學 JSON 重建回放。整站登入由 Next.js 驗證。FastAPI 只供內部 binding 呼叫，切勿另外公開後端。

### 免安裝桌面版

桌面啟動器須在匯入 `app.main` 前清理環境，因為模組也會建立一般 Web 用的 `app`。桌面版使用 `create_app(desktop=True, desktop_replays=bundles)`，只接收啟動器核准並載入記憶體的虛構回放。省略清單就沒有回放。這個實例不採用環境中的金鑰、模型、回放、研究摘要或限額設定。

預設使用本機規則。要試雲端時，先在桌面版設定自備金鑰和模型，再手動選用雲端並同意傳送。設定時只檢查格式，不連線驗證帳號。每個桌面實例只保留一組設定，更換或移除會讓舊 token 失效，結束程序即清除設定。已開始的比對仍可能完成並計費。預設每個 UTC 日最多預留 20 次呼叫，同時只允許一組比對，換設定不重設額度。

一般 Web、Docker 與 `demo.py` 都沒有這個設定端點。詳見[桌面 API 契約](../docs/integrations.md#免安裝桌面版)。可在 `backend/` 執行 `python -m pytest -q tests/test_desktop_session.py`，測試只用虛構資料與模擬的 OpenAI 傳輸。

## 離線封存與研究摘要

在本機 `.env` 設定 `MIGRANT_REPLAY_FILE`（單檔），或以 `MIGRANT_REPLAY_FILES` 列出多個絕對路徑（macOS／Linux 用 `:` 分隔），指向已封存、可公開展示的虛構案例。工作台會提供已封存 AI 回放，採用相同來源與主題，由目前規則重新計算並保留原擷取提示版本。專案本機封存的切換方法見[競賽展示](../docs/competition.md#2026-11-28-展示更新)。

選填 `MIGRANT_EVAL_SUMMARY_FILE` 為人核正式評測的三版計分檔，工作台只顯示聚合數值。開發草稿、探索計分和真實文件不應用於此設定。

## 品質指令

```shell
uv run --frozen ruff check app eval tests
uv run --frozen ruff format --check app eval tests
uv run --frozen mypy app eval
uv run --frozen pytest -q
```

研究工具入口 `uv run --frozen python -m eval.cli --help`。人工盲標註可用試算表：`export-annotation-sheet`／`import-annotation-sheet`（標註者）與 `export-adjudication-sheet`／`import-adjudication-sheet`（裁決者），填法見 `eval/annotations/handbook.md`。合成草稿、盲標註、真實推論、錄存回放、人核 gold 與 SVG 圖表指令見[研究規格](../docs/research-evaluation.md)。模型與隱私見[整合文件](../docs/integrations.md)及[安全規格](../docs/security-and-privacy.md)。

## 選用離線展示與評測彙總

後端啟動前可設定 `MIGRANT_REPLAY_FILE` 指向自己已核實的本機封存 JSON；不讀取預設 private 路徑、不自行搜尋或連線取得。封存必含 extraction、document_hashes、topics；可展示 AI 回放另須完整 documents 與 provenance（格式見[架構](../docs/architecture.md)），並明確設 publishable_demo=true 才會提供選項及載入原文。只可展示虛構或合法去識別資料；請勿把真實契約或 private 原始研究檔標記為可展示。封存來源與模型資格由建立者核實，actual_model 未有實際證據就維持 null。比對時須符合 exact 原文、topics 與文件 metadata；不符回 fixture_unavailable，不改用雲端或本機結果冒充回放。

用真實模型封存內建虛構範例（各一次抽取與一次 V0，會產生費用）：

```shell
uv run --frozen --env-file .env python -m eval.cli capture-replay \
  --example standard --output ../private/eval/<新檔名>.json --authorize-live
```

`--example` 可選 `standard`、`phased`、`defensive`，不接受其他輸入。輸出含 `scenario_id` 與 `direct_baseline`，回放時工作台以案例名稱列出，並可顯示封存的 V0 對照。2026-11-30 三個案例各封存一次，檔名為 `private/eval/saved-ai-replay-{standard-v2,phased-v1,defensive-v1}-20261130.json`。

無 provenance 的舊 fixture 保留 hash/topics 測試相容性，但不開放 UI AI 回放或原文載入。產品新封存一律完整綁定。回放無網路呼叫、無 API 費用；過往推論的成本與模型記錄仍須如實揭露。

`MIGRANT_EVAL_SUMMARY_FILE` 可指向正式 `eval.cli score` 產物，後端只顯示通過格式與比例檢查的 human_adjudicated_primary 三版彙總。未配置、探索性或損壞資料皆顯示 unavailable，不產生假成績。這個展示介面不代替人核與正式凍結流程。
