# MigrantContract_AI｜跨國移工合約比對助手

**簽約前，核對承諾。** 比較臺灣製造業同一職缺的中英文招募文字和勞動契約。使用者可追查薪資、住宿費、伙食費、固定休息及帶薪特休的原文與條件，再下載問題清單。

[![作品展示影片：跨國移工合約比對助手](video/thumbnail.png)](https://youtu.be/Lm1klkXPozM)

2026 全國 AI 專題創意競賽・大會專題類・高中組・隊名「跨語先鋒」。作品展示影片（2:50）：<https://youtu.be/Lm1klkXPozM>。影片的原始檔、錄製與合成工具在 [`video/`](video/SPEC.md)。

## 學生下載

[下載免安裝教學版](https://github.com/Sutdents-Project-Hub/MigrantContract_AI/releases/tag/v1.0.0) · [依電腦選檔、啟動與設定說明](docs/portable.md) · [示範影片](output/video/demo.mp4)

Windows x64 選 EXE，Mac 依晶片選 arm64 或 x64 的 DMG，Linux x64 選單一執行檔。啟動後在瀏覽器按「看範例」。本機比對和三組已封存 AI 回放都不需要金鑰。要實際呼叫模型，另由教師在桌面版的「OpenAI 設定」輸入自己的金鑰，選擇雲端並同意。下課按「結束程式」。本版未做 Windows 發行者簽章或 Apple 公證。

## 決賽離線展示

「跨語先鋒」已晉級 [12 月 19 日決賽](docs/competition-rules-2026.md)。[現場操作稿](docs/competition.md#決賽現場)和[學生試做](docs/student-guide.md#決賽試做)使用同一個例子。上方影片保留初賽時的畫面。

**老師備課**　[學生講義 PDF](output/pdf/teaching/student.pdf) · [教師詳解 PDF](output/pdf/teaching/teacher.pdf) · [投影圖卡 PDF](output/pdf/teaching/cards.pdf)。先看[授課流程](docs/classroom/lesson-plan.md)與[示範影片](output/video/demo.mp4)，另有[實作與試用材料](docs/student-guide.md#課前先分好材料)。出發前核對[匿名展示與報到](docs/competition-rules-2026.md)。

先依下節安裝兩端依賴，在 `web/` 完成 `pnpm build`。已有本機建置時，在專案根目錄執行一行即可（macOS／Linux）。

```sh
backend/.venv/bin/python backend/demo.py
```

等終端機顯示「離線自檢通過」，開啟 [展示工作台](http://127.0.0.1:3177)。按 Ctrl+C 同時停止前後端。加 `--check` 可只跑自檢，加 `--local-only` 可只用本機規則。展示指令關閉雲端，不需要金鑰。錄製操作影片時可加 `--codex`，讓「雲端 AI + 規則」改用本機已登入的 Codex CLI（預設 `gpt-6.2-sol`、medium，只送內建或自行撰寫的虛構文字），每次比對約需 1–2 分鐘。回放數量依本機是否有核准的虛構封存而定，未附封存的新電腦仍能跑三個本機案例。既有網站若改過原始碼，需重新建置。

**試試只刪一個英文單字。** 切到繁中，選「看範例」後開始比對。按「查看原文與問題」，底薪差額是契約少 1,000 元。回上方「修改文件」，把 `per full month` 改成 `per month` 再比一次。兩邊金額沒變，薪資列改問是否須做滿整月。結果頁優先列出仍有差異的住宿費。

**換一份沒內建的例子。** 下載[英文招募](docs/classroom/offer-en.txt)及[中文契約](docs/classroom/terms-zh.txt)兩個虛構 TXT，從「比對文件」分別匯入。[學生練習](docs/student-guide.md#兩份文件找三個問題)會帶你查看薪資、住宿與特休原文。

## 本機操作

需要 **Node.js 24 LTS、pnpm、Python 3.12 及 uv**。首次安裝會下載固定版本的依賴。

在第一個終端機：

```shell
cd backend
uv python install 3.12
uv sync --frozen
uv run --frozen uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

在第二個終端機：

```shell
cd web
pnpm install --frozen-lockfile
pnpm build
pnpm start --hostname 127.0.0.1 --port 3176
```

開啟[本機工作台](http://127.0.0.1:3176)。三張範例卡會填入文件與主題，按「開始比對」才由後端重新核對。範例和自行輸入都依模型可用性預選「雲端 AI + 規則」或「本機規則（建議）」。雲端須在確認頁勾選同意才可送出。自備文件可貼上文字或選擇 UTF-8 TXT，再確認同一職缺與提供範圍。若已設定可公開的模型封存，工作台「進階設定」也會提供[離線回放](docs/competition.md#2026-11-28-展示更新)。

### Docker Compose 一鍵啟動

需要 Docker Desktop（已在 Docker Engine 29.3.1 驗證）。在根目錄：

```shell
cp .env.example .env   # 選填：設定容器內的離線回放檔
docker compose up -d --build
```

開啟[本機工作台](http://127.0.0.1:3176)。只有 web 發布在 `127.0.0.1:3176`，backend 留在 Compose 內部網路。若有 `backend/.env` 會一併載入（例如 OpenAI 金鑰）；沒有也能用本機規則與範例。根目錄 `.env` 的 `MIGRANT_CONTAINER_REPLAY_FILES` 以 `:` 列出 `/run/private-eval/<檔名>`，對應唯讀掛載的 `private/eval/`，可同時提供多組離線回放。停止用 `docker compose down`。這是本機展示用容器，不是部署。

即時 OpenAI 模式需使用本機金鑰與[啟用指令](backend/README.md#選用-openai)。帶學生走查案例與練習標註時，可依[隊伍排練順序](docs/competition.md#隊伍排練順序)操作。

## 功能與邊界

- 英文預設、可切換繁體中文。比較前預覽，結果可點回逐字引文並展開全文。模型若有附英文參考譯文，會標示尚未人核。
- 可按主題與五態篩選、核對分期及下載雙語 UTF-8 問題清單。金額以後端 Decimal 計算。
- 本機規則支援明確語句。缺少幣別、期間、附件或例外時，結果保留需確認的資訊。可在[後端](backend/README.md)選用 OpenAI 結構化抽取，最終五態仍由比較引擎產生。
- 三個內建案例各有一組真實模型封存，可離線回放。雲端或封存回放可並排顯示「同一模型直接判讀（V0）vs 本系統」，標出結論不同的主題與無法驗證的引文。V0 只供對照，不影響五態、金額與下載。
- 以 `gpt-6.2-sol` 對合成 dev 題與三組未看過的保留題實跑（AI 執行，以作者草稿為參考、非人核）。本系統在各組都沒有把重大差異誤判為一致，直接問模型（V0）與結構化判斷（V1）在其中兩組曾誤判。但本系統遇到新寫法常退回資訊不足：最終 v4 保留題 V2 為 17/33，V0／V1 為 31/33，且 V0／V1 在 v4 也未誤判。數字與限制見[研究設計](docs/research-evaluation.md#2026-12-01-保留題評測歷程ai-執行作者草稿參考)。
- 結果限於提供的文字及適用條件。作品處於競賽展示階段，使用既有測試材料，不提供法律判斷或實領預測。**尚未部署**。已備妥 [Vercel 單一專案部署與回復說明](docs/deployment.md)，教學網站須先輸入教師提供的整站密碼。僅用虛構或去識別文字，預覽與比對都會送至 Vercel，雲端 AI 另需使用者同意傳送到 OpenAI。

## 專案與驗證

| 元件 | 主要檔案 | 責任 |
|---|---|---|
| [Web](web/README.md) | `web/src/`、`pnpm-lock.yaml` | Next.js 工作台、同源代理、Playwright |
| [Backend](backend/README.md) | `backend/app/`、`uv.lock` | FastAPI、驗證、確定性比較、OpenAI adapter |
| [研究工具](docs/research-evaluation.md) | `backend/eval/` | 生成草稿、雙盲標註匯出與裁決、封存、V0/V1/V2、計分與 SVG 報告 |
| [作品影片](video/SPEC.md) | `video/` | HyperFrames 合成、工作台操作錄製、配樂與音效；成片不納入 Git |

2026-12-15，決賽版 p0.9.1 補強休息週期、住宿收費、逐餐單價及特休分段。在結果頁展開「查看判斷過程」可對照兩份文件的條件與抽取方式。[另測 25 對 AI 合成題](docs/research-evaluation.md#決賽整合驗收2026-12-15)，p0.8.3 與 p0.9.0 均通過 21 對，漏報 2/10 項重大差異，p0.9.1 回歸結果相同。[本機驗收](docs/implementation-roadmap.md#20-2026-12-15-決賽整合與備課)通過 550 項後端與 72 項瀏覽器測試。沒有人工裁決或移工試用。

**海報引用的歷史紀錄**　2026-12-13，Codex 在本機驗證 p0.8.3，後端 465 項及瀏覽器 58 項測試通過。人工核對和移工試用尚未完成。見[驗證紀錄](docs/implementation-roadmap.md#18-2026-12-13-公開教材與固定版本驗收)。

| 用什麼測 | p0.7.1 → p0.8.3 | 怎麼解讀 |
|---|---|---|
| 公開中英教材指定欄位 | 9/24 → 24/24 | 用過這些節錄調整規則 |
| v4 沿用同一批 AI 抽取 | 16/33 → 32/33 | 依作者草稿重評五態，初賽實跑仍為 17/33 |
| p0.8.2 首測的新合成文件，p0.8.3 重測 | 12/25 → 14/25 | 仍漏掉 4/10 個重大差異，不能拿前兩項代表真實合約準確率 |

[資料來源、首測、失敗案例與重現方式](docs/research-evaluation.md#教材與新題驗收)。

2026-12-01 初賽紀錄：後端 329 項 pytest；Playwright 46 項（含 axe 無障礙自動掃描與版面品質檢查），在本機與 Docker 正式建置各跑一次全過。研究草稿與技術試跑支援重現，正式三版主成績需經獨立雙語裁決後產生。實際模型、資料及研究限制見[研究設計](docs/research-evaluation.md)。

## 規格與交接

- [專案 Profile](docs/project-profile.md)、[目標與驗收](docs/project-overview.md)、[架構與 API](docs/architecture.md)
- [比較引擎](docs/comparison-engine.md)、[介面行為](docs/ux-spec.md)、[模型整合](docs/integrations.md)
- [資料與儲存](docs/data-and-storage.md)、[安全與隱私](docs/security-and-privacy.md)、[來源與授權](docs/sources.md)
- [競賽簡章與評審資料](docs/competition-rules-2026.md)、[競賽展示與交接](docs/competition.md)、[學生教學手冊](docs/student-guide.md)、[維護規則](AGENTS.md)、[Claude Code 入口](CLAUDE.md)

Repository 為 `MigrantContract_AI`，slug 為 `migrantcontract-ai`。本機 Compose 的 project name 為 `migrantcontract_ai`。私有原始研究計畫保存在忽略路徑 `private/original-research-plan.md`。網站部署需在平台設定 `SITE_PASSWORD` 和 `SITE_SESSION_SECRET`。`VERCEL=1` 時任一缺漏或只有空白，網站與 API 都回 503。本機預設不設兩者，可直接操作。金鑰只放本機忽略的環境檔或平台環境變數，推論前依[模型整合](docs/integrations.md)完成設定。
