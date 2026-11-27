# backend｜比較引擎及研究工具

FastAPI 接收兩份文字，為每個核對項目回傳適用條件、五態、原文位置及中英提問。相同引擎也用於 V2 評測。產品預設以本機規則擷取文字，可在未設定模型的環境中比較及展示。

## 本機啟動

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

## 選用 OpenAI

複製 `.env.example` 到本機 `.env`。將 `MIGRANT_PROVIDER=openai`、`OPENAI_MODEL=gpt-6.2-sol` 和自己的 `OPENAI_API_KEY` 設好，並在啟動命令最後加 `--env-file .env`。可先使用 `OPENAI_REASONING_EFFORT=medium` 及已知允許公開的範例檢查輸出。用正式文件前先核對參賽、成本及資料處理條件。若要做正式對照，V0、V1、V2 都需凍結同一確切 model ID 並保存實際 response model。

`MIGRANT_OPENAI_DAILY_REQUESTS` 是單程序、UTC 每日的呼叫預留上限，包含可配置的格式重試次數。重啟會清空計數。這個數值控制呼叫量，實際費用於使用者的 OpenAI 專案管理。

## 品質指令

```shell
uv run --frozen ruff check app eval tests
uv run --frozen mypy app eval
uv run --frozen pytest -q
```

研究工具入口 `uv run --frozen python -m eval.cli --help`。合成草稿、真實推論、錄存回放、人核 gold 的要求見 [研究規格](../docs/research-evaluation.md)；模型與隱私見 [整合文件](../docs/integrations.md)及[安全規格](../docs/security-and-privacy.md)。
