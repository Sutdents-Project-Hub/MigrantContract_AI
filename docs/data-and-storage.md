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

- backend/app/example.py 含工程展示案例，工作台以本機引擎執行。案例有六列、包含模糊字元，與研究題分開。
- backend/eval/synthetic.py 可重生控制情境草稿。該資料含預定比較議題、來源家族、兩側語言、原文與雜湊，草稿應先由人獨立判讀。
- backend/eval/annotations/ 提供審閱手冊與欄位樣板。真人審閱、同意及聯絡對照存放於 Git 忽略的 private/。
- 輸出建議放 private/eval/，並以分開的 run 及 freeze 檔管理。含原始文字的 provider 輸出也視為原文。公開包須逐檔查授權和個資。

來源原計畫 S1–S11 詳見 docs/sources.md；官方空白契約、工資切結書、人力需求書不是實際廣告／真實配對。合成情境只支持控制測試；若找到真實成對文件必證明同職缺、階段與當事人同意。模板衍生、翻譯、改數字、OCR、同源改寫全部同 family；按家族切 dev/test，凍結 hash；不可用 test 改 prompt 仍稱未見。
