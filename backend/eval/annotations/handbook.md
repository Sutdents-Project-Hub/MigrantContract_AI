# 合約比對評測標註手冊（草案）

## 資料身分與標註邊界

目前 generator 產物一律是 `synthetic_draft_not_gold`。預期狀態只是工程草擬答案，不可拿來作主要成績或人工一致率。Gold 只有在兩位可閱讀中英的標註者獨立完成、分歧留存並由第三位／教師 adjudicate 後，才可在 manifest 標記 `human_adjudicated`。AI 不可代填 annotator ID，也不可把自己的抽取或驗證寫成人工審閱。

只標註文字明示了什麼，不判斷法律效力、真實雇主意圖或使用者是否安全。每段引文必須逐字對應文件與段落位置。未提供資料標 unknown；不因日常常識補上期間、幣別、稅基、條件或扣款方式。

## 標註單位與對齊

以招募主張為錨，連結一個或多個契約主張；契約獨有項目另成單位；兩側可檢查但都未載明才建立 `BOTH_NOT_STATED` 單位。相同錨點的分段條件留在一個 unit 的 segments，不重複增加分母。每單位填 pair/family/split/topic、anchor claim ID 或逐字 anchor quote、相關契約 claim IDs、條件簽章、證據 spans、status、reason codes、數量/期間/模態/條件、允許運算、重要性及 review status。

若有多個合理配對，記錄歧義與理由，不為提高模型分數選配對。評分器採一對一最大權重匹配；配對不讀五態標籤。缺列按 `MISSING`，多餘列按 `EXTRA`。

## 五態（互斥）

1. `INSUFFICIENT_OR_UNCERTAIN`：關鍵頁／附件缺漏、模糊、證據失敗、雙邊沒有主張、關鍵欄位未知或模型棄答。
2. `ONE_SIDED`：兩份提供範圍可檢查，只有一側有相關主張；若缺附件會改變判斷，改用第五態。
3. `NOT_DIRECTLY_COMPARABLE`：兩側可讀，但類別、幣別、期間、稅基、模態、條件或共同適用範圍不足以比較。
4. `CONSISTENT`：雙側證據可驗證，且可比前提成立、明示內容相符。
5. `COMPARABLE_DIFFERENCE`：雙側證據可驗證、可比前提成立，數量或明示義務不同。

先檢查讀取與證據，再看雙邊/單邊，再判可比性，最後才判一致或差異。可能收入上限不可對固定底薪；扣薪和另付是不同義務；未拆分餐宿費不可直接當住宿費；不以空白推定免費。重要差異 importance 必須在查看任何模型輸出前決定，使用事先固定的定義並記錄標註者。

## 獨立標註與 adjudication

兩位標註者先各自標兩組 dev，不看模型輸出；記錄各態與關鍵數字/期間/模態/條件一致數及分母，保留分歧原文。修訂手冊後再做 candidate-test gold。第三位／教師只裁決文字含義，不裁法律效力。無法裁決的 unit 保留爭議記錄並阻擋主要成績，不可在凍結 roster 中選擇性排除；必須在主測試前另版修訂資料並重新獨立標註。

## Split、凍結與執行

以來源/模板 family 分組。改數字、改寫、翻譯、OCR 或排版變體仍屬同 family，不可跨 split。`candidate_test` manifest、gold、prompt、規則及來源雜湊在第一次正式執行前凍結。開發、提示與規則變更只能使用 dev。凍結後只可由受限 runner 執行一次主測試；若修正資料，升新版本、保留舊版並標明已看過舊 test。


## v2 工具交換格式（2026-11-28）

操作命令與真實執行狀態見 `docs/research-evaluation.md`。`prepare-blind-sheets` 只輸出原文／段落索引及空欄，不可交付 authoring_reference 或模型答案給 A/B。`annotator_id` 必須由實際標註者填寫，並以 `completed_by_human`、`independence_attested` 確認真實獨立完成。每 task 填 `alignment_kind`、`condition_key`、`conditions`、`quantity`、`allowed_operations`、`status`、`evidence_spans`、`importance`、`rationale`、完整兩側 `inspected_paragraph_ids`。無主張時保留空值／空陣列並明示理由；不可把未載明句當招募承諾。

`merge-annotations` 的第一階段只報原始一致率／κ／結構分歧及空裁決表，不會產生 gold。第三位不同人員須逐題（包含 A/B 一致者）提供完整 resolution、理由／證據及 resolved；無法以只有人名或只填分歧者繞過。全部通過才輸出 human_adjudicated 與新的不可覆寫 freeze。程式只能驗證輸入身份欄位、格式、精確引文與 hash，不能證明自然人或獨立性。團隊須保存真實原始工作紀錄。
