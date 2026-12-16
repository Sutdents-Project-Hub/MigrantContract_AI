# 資料與儲存

## 適用原因

本專案 concerns：ai, external-api, personal-data, uploads。

## 必須確認

- Schema、資料來源、擁有元件、測試資料與 production 資料邊界。
- Migration、seed、刪除、修復、備份與還原方式；不得用不可回復操作處理學生成果。
- Upload、媒體或文件的儲存位置、存取權限、容量、保留期與部署持久性。
- README 與元件文件只記錄安全的資料契約，不放真實資料或 credentials。

## 研究資料與儲存路徑

P0 在瀏覽器與後端記憶體內處理，原文段落使用 ID、Unicode 半開位置及 SHA-256。英文解釋獨立於引文。修改後重新送出會產生新 run_id，清除或重新整理會移除瀏覽器狀態。

- `backend/app/example.py` 含三個獨立於研究題的虛構案例。標準案例有六列、包含模糊字元。其他案例展示分期與安全情境。工作台以本機引擎執行。
- `backend/eval/synthetic.py` 與 `backend/eval/synthetic_v2.py` 分別定義既有和新版草稿。盲表僅提供主題、原文、定位與待填欄位，作者假設與模型輸出保留在私有評測材料。人核流程見[研究規格](research-evaluation.md)。
- 已封存 AI 回放以環境設定明確選用；可展示版本同時綁定完整文件資料、SHA-256、主題與擷取來源。只有明確可公開的虛構封存可顯示於工作台。封存可另含同一模型的 V0 直接判讀，只供對照顯示。相關資料放在 `private/eval/`；Docker Compose 以唯讀方式掛載此資料夾。
- backend/eval/annotations/ 提供審閱手冊與欄位樣板。真人審閱、同意及聯絡對照存放於 Git 忽略的 private/。
- 輸出建議放 private/eval/，並以分開的 run 及 freeze 檔管理。含原始文字的 provider 輸出也視為原文。公開包須逐檔查授權和個資。

來源原計畫 S1–S11 詳見 docs/sources.md；官方空白契約、工資切結書、人力需求書不是實際廣告／真實配對。合成情境只支持控制測試；若找到真實成對文件必證明同職缺、階段與當事人同意。模板衍生、翻譯、改數字、OCR、同源改寫全部同 family；按家族切 dev/test，凍結 hash；不可用 test 改 prompt 仍稱未見。

## 教學版回放資料

`backend/teaching_replays` 僅含三組經核准公開的內建虛構案例之結構化衍生欄位。來源為 2026-11-30 OpenAI 實跑的抽取與直接判讀，保留模型、提示版本、段號、位置與文件雜湊。移除原文、逐字引文、翻譯、原始來源 ID 和原始回應，改用教學識別碼。`portable_replays.py` 由公開案例補回原文與引文，檢查雜湊和範圍，再用 ReplayBundle 驗證。回放時重新跑現行引擎，不計入新題成果。免安裝版與 [Vercel 教學版](deployment.md) 共用此重建方式。私有研究檔無須跟著程式發行。
