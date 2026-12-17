# web 元件

## 元件責任

- 類型：Web 前端
- 專案：MigrantContract_AI｜跨國移工合約比對助手
- 工作範圍：兩份文字輸入、同源 API proxy、來源預覽、比較結果、中英問題清單下載與列印。

## 技術

- Next.js App Router 16.4.6、React 19、TypeScript strict、Tailwind CSS 4。
- pnpm 11.16.0；Node.js 24。
- 依賴與版本鎖定於 `package.json`、`pnpm-lock.yaml`。

## 本機開發

先啟動 FastAPI backend（預設 `http://127.0.0.1:8000`），再於 `web/` 執行：

```sh
pnpm install --frozen-lockfile
pnpm dev
```

開發網址依 Next.js 預設為 `http://localhost:3000`；實際啟動以終端輸出為準。需要更換 backend 位址時，可在本機 `.env.local` 設定 `BACKEND_BASE_URL`。本機開發使用 HTTP loopback 位址（`127.0.0.1`、`localhost`、`::1`），預設值已可直接使用。

## 功能與限制

- 英文預設，提供繁體中文切換；桌面與行動尺寸可操作。
- 僅接受貼上文字或嚴格 UTF-8 `.txt`，每份最多 12,000 字元，單次 JSON 請求上限 256 KiB；不支援 OCR。
- 預覽採用 backend 回傳的段落 ID；結果引用以段落 ID 和 Unicode code point 範圍呈現，不改寫原文。
- 一般範例和自填文字依 options 的 model_available 預選雲端或本機。預覽不呼叫模型，雲端須於送出旁逐次勾選同意。可在預覽頁的進階設定切換模式。手動選擇會保留到清除重設。回放只從封存案例按鈕載入，改字後恢復預設模式。
- 首頁及工作台提供標準、分期／試用期、安全防線三組虛構案例；一鍵載入後須確認再比較，不是實驗成果或真實雇主文件。
- 後端開放時可在進階設定手動載入 Saved AI replay（離線），仍須確認文件；執行後標示回放、封存模型標籤、實際模型（未知時明列）、提示及規則版本。僅符合封存原文及 metadata 的輸入可回放。
- 狀態計數可與主題交集篩選；來源可切換周邊段落／全文，選用契約參考英譯固定註明機器翻譯未人核且保留引文。
- 後端設定多筆封存回放時，每筆有自己的載入按鈕（以內建案例命名）。
- 架構與實證抽屜只顯示後端驗證的正式評測彙總；尚無人核成績時明確顯示不可用。
- 雲端模式可勾選 V0 對照（預設不勾，多一次雲端請求）；含 V0 的封存回放預設顯示。結果頁並排列出同一模型直接判讀與本系統的五態，標記超出主題、引文是否驗證及「結論不同」的主題；V0 不影響五態摘要、金額與下載。
- 比對與預覽 proxy 僅接受 JSON POST；若帶 `Origin`，必須符合 Web 入口的協定、主機及埠，並拒絕 cross-site Fetch Metadata。請求與回應採 `no-store`，不記錄文件內容。
- 本工具只比對本次提供的內容，不提供法律結論、實領薪資預測或簽約建議。
- 部署狀態：已部署為受整站密碼保護的 Vercel 正式站，見[部署說明](../docs/deployment.md)。

## 品質檢查

**決賽整合測試**需要先啟動後端。若已依[根目錄說明](../README.md#決賽離線展示)啟動 `backend/demo.py`，請在另一個終端機的 `web/` 下執行 `PLAYWRIGHT_BASE_URL=http://127.0.0.1:3177 pnpm test --workers=3`。這條路徑使用展示服務，包含兩份虛構 TXT 的手機和桌面測試。對應的原始檔位於 `../docs/classroom/`。若使用下方開發指令，須先另開 `127.0.0.1:8000` 的本機 FastAPI。

```sh
pnpm lint
pnpm typecheck
pnpm test
pnpm build
```

`tests/a11y.spec.ts` 以 `@axe-core/playwright` 掃描 WCAG A／AA 自動規則（首頁、預覽、結果、含 V0 的回放）。若改了 CSS 卻看到舊樣式，先刪除 `.next/` 再建置（Turbopack 快取曾保留舊 CSS）。

`pnpm test` 會啟動 Playwright Chromium 尺寸的桌面與行動視窗，並呼叫正在執行的本機 FastAPI `127.0.0.1:8000`；涵蓋六列虛構案例、貼上輸入、來源標記、UTF-8 錯誤、XSS 呈現、locale、清除、下載、proxy 限制、雲端錯誤 fallback 與行動版寬度。測試輸出寫入系統暫存目錄。

完成 `pnpm build` 後，可另執行 `pnpm test --config=playwright.site.config.ts --workers=2` 測試整站密碼。需先在 backend 安裝依賴，使用本機測試密碼與停用雲端的服務。

## 環境變數

- 非 Vercel 環境下 `SITE_PASSWORD` 留空維持原本機流程。若有密碼，還須設定獨立的 `SITE_SESSION_SECRET`。`VERCEL=1` 時兩者皆必填，設定不完整時頁面與 API 回 503。整站登入啟用後，未登入的頁面轉到 `/login`，API 回 401。`POST /login/session` 驗證後簽發 12 小時的 HttpOnly、Secure、SameSite=Lax cookie。更換任一秘密並重新部署可讓原有 cookie 在新版本失效。

- `BACKEND_BASE_URL`：FastAPI 位址；安全範例見 `.env.example`。只接受 loopback（`127.0.0.1`、`localhost`、`::1`）或 Docker Compose 內部服務名稱 `backend`，不支援遠端 backend。代理逾時 120 秒，涵蓋雲端抽取與選用 V0 對照。

## 容器

`Dockerfile` 以 node:24-slim、pnpm 11.16.0 正式建置，建置時設定 `NEXT_OUTPUT_STANDALONE=1` 產生 Next.js standalone 輸出（映像約 404 MB），容器內以 `node server.js` 監聽 3176。本機 `pnpm build`／`pnpm start` 不受影響。由根目錄 `compose.yaml` 啟動時只發布 `127.0.0.1:3176`，並以 `BACKEND_BASE_URL=http://backend:8000` 連到內部 backend。

## 部署

[Vercel Services](../docs/deployment.md) 由 binding 自動注入 `MIGRANT_BACKEND_URL`，伺服器優先使用它。公開站走 HTTPS，只有本機開發代理採用轉送的主機與埠。請勿手動設定 binding 或公開秘密。正式網域、production API、環境變數與 rollback 尚未驗證。

使用 `PLAYWRIGHT_BASE_URL=http://127.0.0.1:3176 pnpm test` 可驗證已啟動的正式建置。

### 獨立驗證連線

若需避開正在使用的工作台，先在另一個未使用的 loopback port 啟動 backend，再以 `BACKEND_BASE_URL=http://127.0.0.1:<backend-port> pnpm start --hostname 127.0.0.1 --port <web-port>` 啟動既有 build，使用 `PLAYWRIGHT_BASE_URL=http://127.0.0.1:<web-port> pnpm test`。2026-11-28 實際在 backend 8139 / web 3139 驗證 26 個桌面／行動視窗測試；封存 AI 實際回放測試需後端明確配置可展示的 replay，否則該兩個測試標示 skipped。其餘離線錯誤與翻譯測試是受控 fixture，不是 live AI 推論。

結果頁頂端會從目前篩選的項目選出優先核對的一項，使用後端提供的問題與狀態。點「查看原文與問題」會展開來源並將鍵盤焦點移到該項。執行模式直接顯示，模型、規則版本與處理時間可展開查看。

「查看判斷過程」由 `src/app/decision-details.tsx` 顯示抽取來源和雙邊欄位，`src/lib/compare-labels.ts` 負責格式與翻譯。優先問題旁的差額直接採用後端 subtract 結果。設計與鍵盤操作見[互動規格](../docs/ux-spec.md)。為避免重建時沿用舊樣式，正式建置停用 Turbopack 的建置檔案系統快取。修改後請重新 `pnpm build`，再啟動離線展示。以專案根目錄的 demo.py 啟動服務後，在 web 執行 `PLAYWRIGHT_BASE_URL=http://127.0.0.1:3177 pnpm exec playwright test tests/decision.spec.ts` 可驗證兩種語言、鍵盤操作、分期、每餐和甲乙組 TXT。

## 免安裝桌面版

只有同源 `/api/options` 提供 `desktop_models` 三個指定模型時，頁首才顯示「OpenAI 設定」和「結束程式」。桌面版由本機啟動器提供靜態頁面和 API，這兩個操作不經 Next.js proxy。離線比對不需金鑰。

- 選擇 `gpt-5.4-mini`、`gpt-5.4` 或 `gpt-6.2-sol`，輸入完整金鑰。設定只送至本機 `POST /api/desktop-session`，不測試 OpenAI 連線。設定成功會清空密碼欄，頁面只在記憶體保留工作階段憑證與模型。重新整理後需重設。
- 本版原始碼在設定金鑰後預選雲端，清除後回到本機。雲端比對仍須同意傳送文件，可能產生費用。只有 live 比對及清除金鑰的 DELETE 會附上 `X-Migrant-Session`。換新金鑰會取代原有設定。
- 清除文件與清除金鑰分開操作。請在設定中清除金鑰，或按「結束程式」並確認，以停止本機服務。單純關閉分頁無法確保服務已停止。

在 web 執行 `pnpm exec playwright test tests/desktop.spec.ts` 可用模擬 API 測試，不需要 OpenAI 金鑰或 FastAPI。
