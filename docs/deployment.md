# Vercel 教學網站部署與回復

**已部署。** 正式站 https://migrantcontract.vercel.app 由 Vercel 從 GitHub `main` 自動部署，受整站密碼保護。2026-12-17 由 AI 以 Playwright 在正式站實測登入、本機規則、雲端 AI + 規則及已封存 AI 回放，紀錄見[正式站實測紀錄](booth-script.md#正式站實測紀錄)。回復步驟尚未實測。決賽離線展示和免安裝教學版仍可獨立使用。

## 學生會用到什麼

- 先在中英雙語登入頁輸入教師提供的整站密碼。登入後可用「本機規則」與「已封存 AI 回放（離線）」。此處的離線指不呼叫模型。輸入的文字在預覽和比對時都會傳送到 Vercel。**只可使用虛構或已合法去識別的教學文字。**
- 「雲端 AI + 規則」沿用同一次登入，每次仍須確認同一職缺及同意傳送。只有雲端比對會再把文字送往 OpenAI，勾選 V0 會加送一次。介面只在後端 options 回傳 `hosted=true` 時顯示 Vercel 提示，不依主機名稱推測。不能保證平台零留存。
- 共用密碼無法識別個人或阻止轉傳。請用隨機長密碼、定期更換，授課結束停用雲端。不可將 API 金鑰發給學生。

## 單一專案架構

根目錄 [vercel.json](../vercel.json) 使用 [Vercel Services（Beta）](https://vercel.com/docs/services)。[公開路由](https://vercel.com/docs/services/routing)全部交給 `web/` 的 Next.js，包括 `/api/*`。伺服器端 Route Handlers 使用 [Service binding](https://vercel.com/docs/services/bindings) 注入的 `MIGRANT_BACKEND_URL` 呼叫同一部署的 FastAPI。沒有指向 backend 的公開 rewrite。瀏覽器不能直接使用 `/api/v1/*`。不開跨來源 CORS。請保留 [service 層級的 framework、entrypoint 與 functions](https://vercel.com/docs/services/config-reference)。

- Web 使用 `web/package.json` 與 `web/pnpm-lock.yaml`，Node.js 24、pnpm 11.16.0。請按 [Vercel 套件管理說明](https://vercel.com/docs/package-managers) 啟用 Corepack。Vercel 只讀根目錄 `package.json` 的 `packageManager`，所以根目錄另有一個只宣告 `pnpm@11.16.0`、沒有任何依賴的 `package.json`。少了它，平台會改用舊版 pnpm，忽略 lockfile 並在安裝時失敗（2026-12-16 線上實測）。
- Python 服務入口必須是 `backend/vercel_app.py` 的 `vercel_app:app`。它呼叫 `create_app(hosted=True)`。一般開發用的 `app.main:app` 仍沿用原有行為。依 [Python runtime](https://vercel.com/docs/functions/runtimes/python) 使用 `backend/.python-version`、`pyproject.toml` 和 `uv.lock`，本機驗證為 Python 3.12。
- `includeFiles` 指定 `teaching_replays/*.json`。三份 JSON 是公開案例的結構化摘錄，缺少完整封存中的文件與逐字引文。以 `MIGRANT_REPLAY_FILES=teaching` 載入時，`portable_replays.py` 由公開範例重建引文並驗證雜湊、範圍和展示許可。請勿直接把三個檔名串成清單。無須上傳研究資料或私人封存。
- [函式執行時間](https://vercel.com/docs/functions/configuring-functions/duration)在啟用 Fluid compute 時，Hobby 上限 300 秒。Python 的 `functions.vercel_app.py` 及 Next.js 的 `/api/compare` 都設為 150 秒。模型逾時 100 秒，代理逾時 140 秒，保留啟動和回傳時間。[既有本機實跑紀錄](implementation-roadmap.md#10-2026-11-30-即時-openai-比對驗證)約 18 秒，含並行 V0 的案例約 30 秒。線上延遲與實際生效上限尚未驗證。

## 整站登入與安全邊界

- 啟用 [Vercel 系統環境變數](https://vercel.com/docs/environment-variables/system-environment-variables)（Enable access to System Environment Variables），確認平台提供 `VERCEL=1`。此時 `SITE_PASSWORD`、`SITE_SESSION_SECRET` 任一未設、空字串或只有空白，所有頁面（含登入）會回 503「網站設定未完成 · Site configuration is incomplete.」，`/api` 及其子路徑回 503 JSON `{"code":"site_not_configured"}`。每次拒絕只記一行固定的設定原因，不記設定值。
- **不要停用系統變數存取。** 缺少 `VERCEL=1` 會採用本機規則。本機與 Docker 未設密碼或設空字串時免登入，`/login` 轉至首頁、`POST /login/session` 回 404。密碼只有空白，或有密碼但缺少有效簽章秘密時也回 503。免登入狀態禁止公開付費服務。
- [Next.js Proxy](https://nextjs.org/docs/app/api-reference/file-conventions/proxy) 允許登入頁、登入端點及所需的框架靜態資源與圖示。未登入時其他頁面回 303 至 `/login`，`/api` 及子路徑只回 401。`POST /login/session` 用同源 HTTPS 表單提交，伺服器以 `timingSafeEqual` 比對固定長度摘要，錯誤時延遲 750 毫秒。固定延遲無法阻擋分散或並行猜測，建議評估 [Vercel 防火牆限流](https://vercel.com/docs/vercel-firewall/vercel-waf/rate-limiting)的費用，優先限制登入端點，再評估 `/api/compare`。
- 登入後保存 `__Host-migrant-site` cookie（HttpOnly、Secure、SameSite=Lax、Path=/，12 小時）。內容為到期時間、隨機值和 HMAC-SHA256 簽章。即使簽章有效，已到期或到期時間超過伺服器當前時間加 12 小時的 cookie 仍會被拒絕。應用不保存瀏覽器中的明文密碼。更換密碼或簽章秘密並重新部署後，新版本會拒絕舊 cookie。共用電腦用完請清除網站資料。
- 代理在轉送前再次驗證 cookie，不轉送登入資訊。Binding 只提供內部連線，不驗證使用者。FastAPI 本身不檢查網站密碼，**不得新增指向 backend 的公開 rewrite 或另行公開後端**。

## 教師在後台填寫的環境變數

Vercel 入口 [backend/vercel_app.py](../backend/vercel_app.py) 把模型固定為 `gpt-6.2-sol`、reasoning effort 固定為 `medium`、模型逾時固定為 100 秒，模型與三組教學回放相同，effort 與本機 `.env` 預設及既有實跑紀錄一致。平台上的 `OPENAI_MODEL`、`OPENAI_REASONING_EFFORT`、`MIGRANT_PROVIDER_TIMEOUT_SECONDS` 不會生效。**有填 `OPENAI_API_KEY` 就啟用雲端模式，沒填就關閉。** 本版工作台在模型可用時預選雲端模式，學生仍須於確認頁逐次勾選同意並開始比對才會送出到 OpenAI。可在進階設定切換本機或手動載入回放。

在 Settings → Environment Variables 填寫，適用環境勾選 Production 與 Preview。兩個服務共用專案環境，由 FastAPI 讀取模型金鑰，Next.js 驗證密碼。不要將秘密放在 Git、建置指令、網址、日誌或 `NEXT_PUBLIC_*`。[變更只套用於新的部署](https://vercel.com/docs/environment-variables)，填完要重新部署。

**教師要填的三個：**

| 變數 | 設定方式 |
|---|---|
| `SITE_PASSWORD` | 給學生的整站密碼，類型選 Sensitive。不可空白，最長 512 字元，區分大小寫，前後空格也算。建議至少 12 個字元 |
| `SITE_SESSION_SECRET` | 另產生至少 32 個隨機位元組（例如 `openssl rand -base64 32`），類型選 Sensitive。不可與密碼相同，不交給學生 |
| `OPENAI_API_KEY` | 教師的 OpenAI 專用金鑰，類型選 Sensitive。填之前先在 OpenAI 後台設定每月費用上限 |

**已由部署設定預先填好，教師不用動：**`ENABLE_EXPERIMENTAL_COREPACK=1`（讓平台使用 pnpm 11.16.0）、`MIGRANT_REPLAY_FILES=teaching`（三組教學回放；未設定時也預設如此，不要設空字串）。

**選填：**

| 變數 | 用途 |
|---|---|
| `MIGRANT_PROVIDER` | 緊急關閉開關。設為 `disabled` 並重新部署即關閉雲端模式，不必刪除金鑰；平常不設 |
| `MIGRANT_FORMAT_RETRIES` | 建議保留預設 `0`，避免增加呼叫預留與逾時風險 |
| `MIGRANT_MAX_OUTPUT_TOKENS` | 輸出上限，預設 12,000 tokens |

`MIGRANT_BACKEND_URL` 由 Vercel 在執行期產生，教師不填。不要在平台填入本機或 Docker 用的 `BACKEND_BASE_URL`、`MIGRANT_REPLAY_FILE`、`MIGRANT_EVAL_SUMMARY_FILE` 或 `MIGRANT_CONTAINER_*`。

**費用限制。** 線上版不限制雲端請求次數，也允許多位學生同時送出（Vercel 入口以 `cloud_limits=False` 關閉本機與桌面版的每日 20 次、一次一個的 `CloudQuota`；`MIGRANT_OPENAI_DAILY_REQUESTS` 在線上不生效）。控制花費的是整站密碼與 OpenAI 端的費用上限。設定 [OpenAI 帳號或專案的費用上限和警示](https://help.openai.com/en/articles/9186755-managing-projects-in-the-api-platform)，確認是否啟用強制上限。單有預算通知不會阻止請求，強制限制也可能延遲生效。公開前另評估平台限流與監控，勿記錄請求本文、登入資訊、cookie 或金鑰。

## 部署與驗收（部分已線上驗證，見下節）

1. 確認授權、團隊、方案與資料範圍。檢查要發布的版本及 [.vercelignore](../.vercelignore)，[CLI 上傳允許清單](https://vercel.com/docs/deployments/vercel-ignore) 預設排除全部，只允許 `vercel.json`、兩個服務的程式、建置設定、依賴清單、靜態圖檔和三份教學回放。另排除環境檔、金鑰、憑證、法律及商務資料、桌面包、測試與日誌。新增檔案類型時請更新清單，Git 匯入前也須審查版本內容。Vercel CLI 比對資料夾時不帶結尾斜線，`!/web/` 這種寫法會讓整個資料夾被排除，清單內的資料夾規則一律不加結尾 `/`。請勿把未公開資料交給平台。
2. 在 Vercel 匯入已核准的 repository，建立**一個**專案，Root Directory 保留 repository 根目錄。讓 Services 分別偵測兩個元件的建置設定，勿把全專案指定為單一 Next.js 或 FastAPI。選用 Node.js 24 與 Fluid compute（新專案預設 Node.js 26，須手動改），先設定整站密碼與簽章秘密；尚未填金鑰時雲端模式自動關閉。
3. 部署後檢查 build log 的兩個服務、Python 與 pnpm 版本、兩份 lockfile、教學 JSON 及兩端 150 秒上限。確認預覽保護、正式網域公開範圍和系統環境變數。**正式環境的 `Host` 與 `x-forwarded-proto` 尚未驗證**。確認同源登入、預覽及比對 POST 能以公開主機名及 HTTPS 通過，若回 403，先查轉送標頭，勿放寬來源檢查。用未登入的瀏覽器確認首頁導向登入頁、API 回 401、密碼錯誤沒有 cookie。成功登入後用同源 HTTPS 測試首頁、兩份文字預覽、標準案例底薪差額 −1,000 元和三組回放含 V0。確認 `/api/options` 顯示 `hosted=true`、三筆 replays，直接請求 `/api/v1/options` 不應取得 FastAPI 回應。
4. 保留一個已驗證可回復的雲端關閉版本。教師確認支出上限，再填入 `OPENAI_API_KEY`，重新部署。重驗整站保護，登入後確認 options 的 `model_available` 為 true。取得計費授權後，才用虛構案例測試同意、模型與延遲。任一安全檢查失敗即停止分享，並以 `MIGRANT_PROVIDER=disabled` 或移除金鑰後重新部署來停用雲端。
5. 確認學生可用整站密碼登入指定網址。舊部署可能仍有獨立網址，需逐一確認存取範圍。

## 回復與緊急停用（尚未驗證）

在 Deployments 選擇先前安全且符合資格的 Production 版本，依 [Instant Rollback](https://vercel.com/docs/instant-rollback) 回復，重驗未登入時的導頁和 API 拒絕、登入後的首頁、同源 API、三組回放及付費模式是否符合預期。沒有可回復版本時，以 `MIGRANT_PROVIDER=disabled` 重新部署已檢查版本。回復可能帶回舊環境設定，且自動指派正式網域會暫停，修正後須重新 Promote。若懷疑外洩，由教師立即限制或撤銷受影響金鑰、更新密碼與簽章秘密並處理舊部署的存取。只改後台變數無法立即停掉舊版本。

## 線上預覽驗證（2026-12-16，AI 執行）

- 已在團隊 Felix 建立專案 `migrantcontract`（framework：Services，Node.js 24，Fluid compute，開啟系統環境變數，未連 Git）。先填入 `ENABLE_EXPERIMENTAL_COREPACK=1`、`MIGRANT_REPLAY_FILES=teaching`；整站密碼、簽章秘密與金鑰尚未設定。
- 以 CLI 部署 preview 時須明確指定 `--target preview`。新專案沒有正式版本時，CLI 預設把第一次部署標為 Production。首次嘗試因此被標為 Production，但建置在上傳階段就失敗，沒有任何內容上線。
- 修正上傳清單與根目錄 `packageManager` 後，preview 建置成功。平台實際收到 64 個原始檔，全部是 Git 追蹤的檔案，沒有環境檔、測試、研究資料或文件。
- 未設密碼時，經 Vercel 驗證後讀取首頁、`/login` 皆回 503「網站設定未完成」，`/api/options` 與 `/api/v1/options` 皆回 503 JSON `site_not_configured`。這證實平台上 `VERCEL=1` 生效，缺設定時不會公開。
- 外層的 Vercel Authentication 使未登入 Vercel 的訪客收到 302。登入、比對、回放、正式網址、HTTPS 轉送標頭與雲端模型尚未在線上驗證。

## 本機驗證（2026-12-16，AI 執行）

- 在隔離副本以 Vercel CLI 67.0.0 執行 `vercel dev --local --listen 127.0.0.1:3189`。依[官方 CLI 說明](https://vercel.com/docs/cli/dev)，此模式不需登入或連結，不拉遠端專案變數。CLI 辨識兩個服務。使用測試密碼，未登入時首頁導向 `/login`、API 回 401，錯誤密碼不發 cookie，登入後首頁及 `/api/options` 回 200，`/api/v1/options` 回 404。同源預覽 200、異源 403，經代理跑 `demo.check_demo` 回放 3/3。桌面與 390px 的 Chromium 都能登入並比對。只驗證本機服務，未建立遠端專案。暫存副本產生的兩個 `.vercel/` 目錄無專案連結，已隨副本清除。
- 另以 `ignore` 7.0.17 模擬 [`.vercelignore`](../.vercelignore) 的檔案選擇，從兩個元件與根設定的 133 個候選檔案保留 63 個，另測 199 個應排除的模擬路徑均未放行。隔離副本使用純本機虛構專案設定執行 [`vercel build`](https://vercel.com/docs/cli/build) 成功。Python 3.12 函式的 `filePathMap` 含 `portable_replays.py` 與三份 JSON。Python 函式與 Node.js 24 的 `/api/compare` 皆為 150 秒。已刪除建置副本與其三個 `.vercel/` 目錄。根路由僅指向 web。實際上傳、平台端篩選和建置尚未驗證。
- CLI 曾從 lockfile 推估 pnpm 9。本機建置雖提示根目錄缺少 packageManager，web 服務仍使用 pnpm 11.16.0 並沿用 lockfile，後端從 `uv.lock` 安裝。線上須核對版本。
- vercel.json 未通過離線 schema 驗證，原因是工具不相容；實際部署時以 Vercel build 結果為準，尚未驗證。Ajv 6 在載入官方 schema 時因 draft-04 與部分關鍵字格式不相容中止，未檢查到專案設定。本機建置無實際專案連結，未拉取遠端設定或執行平台建置。線上打包、HTTPS、密碼與模型實際處理、計費、限流和回復皆尚未驗證。
