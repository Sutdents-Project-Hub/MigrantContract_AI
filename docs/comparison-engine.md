# 核心比較引擎規格 v1

本文件是演算法、schema、規則及單元測試的權威規格；原始計畫第 6–10 節為研究依據。前端只呈現引擎輸出，不自行分類。首版不是法規審查。

## 1. 三層資料結構與型別

Document：id、role、language、text、sha256（UTF-8 bytes）、scope、document_date、missing_attachment、unclear_ranges、reading_status。保留原始 CRLF/全形字符；切段可另建 normalized_text 但需映射原始位置。Paragraph：id（A01/C01…）、start_char/end_char（Unicode code point、0-based、半開區間）、text、reading_status、source_page nullable（TXT 一律 null）。使用 Python code-point index；JS 顯示前以 Array.from 轉換索引或以 paragraph ID+quote 精準找位置，不混 UTF-16。不得刪除原文、以首個全篇匹配取代段落定位。
Claim（原子主張）：
- claim_id、document_id、topic = income/accommodation/food/regular_rest/annual_leave。
- subtype = base_salary/total_earnings/overtime/bonus/accommodation_fee/food_fee/combined_food_lodging/regular_day_off/paid_annual_leave；未知保留 unknown，不用它猜值。
- quantity = {kind: exact|min|max|range|text|unknown, value: decimal string|null, lower, upper, lower_inclusive, upper_inclusive, text}; currency TWD/其他明示代碼/null；unit money/days/hours/null；period = {unit: day/week/month/year/contract/null, count: decimal string|null}。
- pay_basis base/total/overtime/bonus/fee/unknown；tax_basis gross/net/unspecified；modality fixed/guaranteed_min/possible_max/estimate/unknown；includes_overtime true/false/null。
- payer、recipient = worker/employer/other/unspecified；collection_method salary_deduction/separate_payment/unspecified。費用 0 表明免費，null 才未知；不可將另付費用混進扣薪。
- conditions = 結構化條件集合（service_month_start/end、probation、attendance、overtime_guarantee、full_month、other）；條件值均須 evidence；condition_review_status = reviewed_document_context/pending_document_context；未記載不等於無條件。
- evidence_spans = [{document_id, paragraph_id, start_char, end_char, quote, supports: [field...]}]，span 是段落局部索引，另可推導絕對索引；原文必須完全相等，包含跨段例外與文件層條件。reading_status = readable/uncertain/incomplete/abstained。translation 分欄，標記 machine_unreviewed/human_reviewed，不替代原文。

ComparisonUnit：unit_id、topic、anchor_claim_id|null、contract_claim_ids[]、other_ad_claim_ids[]、status、reason_codes[]、evidence_spans[]、basis（type/currency/period/modality/tax/conditions）、segments[]、calculation|null（operation, operands, result, label, assumptions, segment）、uncertainties[]、questions_en/zh、explanation_en/zh。每個 segment 獨立 status、evidence、interval。status enum 唯一五態；模型不能直接輸出 V2 最終結果。Schema 不容許未知欄位；null 表明缺資料，禁止浮點、NaN、無窮、混幣別；無證據的值不進運算。

## 2. 工作管線

1. validate_input → ingest：正確驗證 scope、角色、長度、同職缺、模糊範圍；生成 hash、穩定段落 ID；先掃描文件級條件與附件依賴，不用 regex 抓數字就定案。
2. extract：固定 prompt 逐份或合併抽取原子主張。對每個選定 topic 標記已檢查段落與 reading issue，避免空回傳被解讀為未載明。抽取應保留語意（保障／可能、另計、條件與例外）、主張及引文；附語意候選關係但不直接算錢。
3. validate：schema 驗證、同側文檔、paragraph 存在、quote 等於原文 slice、supports 指向真欄位、數字可在對應片段解析（全形/千分位/中文數字如有明確規則；不可靠時 null）；不得用 fuzzy matching 偽造引用。證據不存在、矛盾或關鍵例外缺失 => EVIDENCE_INVALID 或 SOURCE_INCOMPLETE。
4. align：招募原子主張為錨，先同 topic/subtype、相同語意與相關條件；候選 score 只用於排序非真實機率。若找不到同 subtype，仍檢查同 topic 的 relevant claims（總收入與基本薪）；允許一對多與一段支持多列。歧義、互斥候選保留並標記不確定，禁止任選。契約獨有項目僅在未被任何招募錨點合理覆蓋時另成一列；雙邊無主張才加該 topic 的空單位。不因分期或重複引文新增計分分母。
5. merge_context/segment：只支援全契約、前 N 個服務月、第 N 個月起與明示長度試用期。用整數月邊界，第一月起為 1；前 N 月為 [1,N+1)，第 N 月起 [N,∞) 且受實際明示契約期約束。取兩邊分界點交集，檢查共同適用區間；未定義試用期、出勤、複雜期限不可推測。相同條件若一側不知，先區分不可比與資訊不足。
6. compare/render：依下述優先順序確定五態，用 Decimal 及固定雙語模板、不得捏造數字或安全結論；生成驗證後的計算、證據、問題；摘要計數按 unit 不按 topic/segment。使用者修正輸入是新 run，保留版本標記。

## 3. 五態判定優先序

| 狀態 | 先決條件及規則 | UI 英文 |
|---|---|---|
| INSUFFICIENT_OR_UNCERTAIN | 關鍵缺頁/模糊/失敗/雙邊未載明/關鍵值不明；不猜 | Not enough information / Unclear text |
| ONE_SIDED | 兩份提供範圍均可檢查；僅一側有相應主張；缺附件可能改變結論時退第五態 | Stated on one side only |
| NOT_DIRECTLY_COMPARABLE | 雙邊語意可讀但薪資類別、期間、稅基、模態、條件或共同覆蓋不足 | Not directly comparable |
| CONSISTENT | 可比前提成立且值、支付方式與明示義務相符；限範圍 | Matches |
| COMPARABLE_DIFFERENCE | 可比前提成立且數量或明示義務衝突（同額扣薪 vs 另付、同條件免費 vs 收費） | Comparable difference |

實際順序：先讀取/證據/關鍵不確定，再雙邊無值、單邊，再雙邊可比性，最後一致或差異。證據驗證失敗不能因模型信心高而跳過。原因碼至少 BOTH_NOT_STATED、SOURCE_INCOMPLETE、READING_UNCERTAIN、VALUE_UNSPECIFIED、EVIDENCE_INVALID、MODEL_ABSTAIN、CURRENCY_UNKNOWN_OR_MISMATCH、PAY_BASIS_MISMATCH、PERIOD_MISMATCH、MODALITY_MISMATCH、CONDITION_MISMATCH、COVERAGE_GAP、COLLECTION_METHOD_DIFF、QUANTITY_DIFF、MATCH、AMBIGUOUS_ALIGNMENT；記錄可讀但期間不明/未知語意的不同。理由碼可多個，主 status 互斥。

分段聚合：存在已驗證可比差異 => 第二態且列適用範圍、保留其他段未知；若缺漏可能否定「已驗證」前提，不能把該段定為差異。無差異時，關鍵讀取不確定 => 第五態；已讀清但範圍/基礎對不上 => 第三態；只單側 => 第四態；全核對範圍皆相符 => 第一態。整列不能隱藏未確認子段。

## 4. 可比性與運算決策表

- 必須同幣別、單位、收入類別、稅前/後與同期間、條件；NTD/NT$/新臺幣可正規化 TWD；未寫幣別不能猜。週/每月、日薪×30、時薪×未知工時禁止。整月/加班條件不確定要拒絕差額。
- exact 對 exact：同基礎且相等為一致，不等為差異，signed_delta = contract - advertisement，顯示方向與絕對值。
- guaranteed_min 對同基礎 exact 低於下限：差異；高於/等於僅在保證與條件明確相容時一致，無法核實保證時不可比。possible_max 或 estimated range 對固定額，不因數值重疊/不重疊判一致或差異；先不可比。若未定義更多 range 規則則拒答，保留區間與模態。規則變更同步標註手冊與測試。
- 合併餐宿費不拆分成住宿/伙食；住宿 free vs combined fee 不可比。費用 payer/收取方式不同屬明示義務差異，金額相同不代表一致。小計只使用已證實同一期間基本薪與明列薪資扣除項；不減另付伙食費；標明「明列扣款後小計」，禁止實領/匯款金額推論。沒有合法來源的稅率或保險費不得補入。
- 年資/週期不同不可硬算，每七日一天與每月四天不可直接換算；特休工齡基礎不同需確認共同時段，不自行補法定假。

## 5. 工程測試矩陣

| 測項 | 預期 |
|---|---|
| 稅前整月基本薪 34,000 對 33,000 | 第二態、契約少 1,000 |
| 可能含加班 45,000 對基本薪 33,000 + 加班另計 | 第三態、不計 12,000 |
| 全期免費對全期每月扣 1,500 | 第二態，明列住宿 |
| A 未寫伙食/C 另付 1,000（節錄可查） | 第四態，限提供文字 |
| 每七日一天兩側相同 | 第一態 |
| 特休滿一年七天對「□」 | 第五態 |
| 全期免費 vs 前三月免費、第4月起2,000 | 分段前一致後差異，整列第二態 |
| 全期免費 vs 只寫前三月免費 | 整列第三態，後期不猜 |
| 稅前 vs 稅後、無幣別、週 vs 月、試用期未定義 | 不可比或資訊不足，不能算 |
| 相同住宿費、扣薪 vs 另付 | 第二態，收取方式不同 |
| 房租免費 vs 餐宿合計未拆 | 第三態 |
| 0、空白、模糊數字、全形數字 | 0 明示，空白未知，模糊拒答，格式確定才正規化 |
| 附件缺失、跨段例外、文件注入、重複引文、emoji/罕字 | 不誤認完整、跨段驗證、不改任務、精準定位 |
| 雙邊未寫主題 | 第五態 BOTH_NOT_STATED；與技術失敗分開 |
| 同 topic 多主張/契約獨有 | 不重複、主張錨點與 unit 分母正確 |

展示案例在 backend/app/example.py，點選示例後以規則即時運算。此案例供工程驗證和展示，正式研究單位另外封存。pytest 驗證六列、金額、分段及拒答場景，結果見實作路線圖。

## 6. 實作交界

- 證據定位先看指定文件與段落，優先接受正確位置。對唯一逐字匹配的引文可重建位置。重複出現而無有效位置的引文保留為未核實。這個步驟驗證位置，語意仍須核對。模型若遺漏本機可辨認的相關主張或跨段付款條件，保留待核對。
- 擷取後會檢查金額、幣別、期間、稅基、款項及可辨識的條件。無法驗證的主張保留問題及可回查的逐字部分，數值不參與計算。
- 金額 0 和免費需有原文。只有一方明示免費時可指出收費義務不同。差額仍須兩邊有相同幣別與給付週期。未擬定的區間比較規則保留不可比。
- 明示試用期長度可從同份文件取得，按「試用期內／期滿後」決定分界，並附上定義段落。月份分段採左閉右開，條款不重疊、期間缺口或模糊內容皆在分段上呈現。小計只計契約中的明列扣薪金額，伙食另付由單列顯示。
- 本機擷取以雙語常見措辭及明示格式為範圍。複合段落或不常見同義詞可能遺漏或觸發資訊不足。研究工具可獨立測出遺漏、分段與過度拒答。

### A1 證據分層與安全邊界（2026-11-28）

此次確定性規則版本為 `p0.2`，與既有 `p0.1` 封存結果區分；舊模型原始抽取可離線重算，重算不得冒稱原始模型輸出或既有凍結成績。

- 本機抽取維持可重現的明確語法；模型抽取／fixture replay 另以有限的語意同義表驗證欄位引文，例如 `basic remuneration`、`prior to any withholding`、`without overtime pay`、`billed independently`、`whole calendar month`。只改驗證用文字，不改原文、位置或模型值。未知改寫仍保留不確定；沒有反向詞不代表有正向證據。
- 所有模式均要求逐字 span、同側段落、可辨讀原文及已檢查上下文。模型填寫稅基、加班、收取方式、條件與付款人時，須有 `supports` 指定該欄位的引文；反向稅基、否定詞、同一主張互相矛盾的收費方式或付款人不得通過。數值及範圍必須由對應數量引文還原，不能把服務月數拼成費用區間；單位依主題檢查，填寫幣別必須明示且不得混幣別。
- 金額支援前／後綴幣別（`TWD 34,000`、`34,000 NTD`、`1,100 USD`）及中英逗號句讀；未寫幣別仍不猜。支援「扣除前金額／扣款前／未扣除前」、`pre-tax`、`before deductions`、「完整工作月／足月」、`full working month`，與受僱人／乙方／甲方／company covers 等明示付款措辭。
- 「免收／無需支付／無須負擔／no fee／waived」可支持零費用，否定免費不能。`covered by employer` 僅在直接費用語境、未列非零費用或向勞工追收時支持免費；已列金額且雇主支付仍保留原金額與雇主付款人，不改成零。補助／津貼不當成費用，扣薪與另付分開；同額不同付款人或收取方式可列差異，但不捏造金額差額。
- 本機上下文檢查只找明示遺漏與衝突，不取代模型數值；先按語意同義表核對主張類型，避免把「不含加班」附近的底薪誤認為漏列加班費。明示條件與跨段付款方式仍必須引用、保留；未定義試用期不補月份。
- 使用者勾選缺附件仍影響整份文件。自動附件參照只有在每個依賴段落均可明確且唯一定位至一個主題時，才限該主題保留 `SOURCE_INCOMPLETE`；泛稱附件、多主題段落或模糊段落仍保守影響全文件。附件實際提供與否沿用既有辨識邊界，不推斷未提供內容。

歷史 synthetic dev P01 的完整來源已重建為 tiny fixture regression：契約「每月基本工資為新臺幣 34,000 元，為扣除前金額。加班費另行計算。」可驗證 gross 與加班另計，因此不再誤報 `EVIDENCE_INVALID` 或 `CONTEXT_UNVERIFIED`。但契約沒有招募的 `full month` 條件，結果仍是 `NOT_DIRECTLY_COMPARABLE / CONDITION_MISMATCH`，不宣稱一致。此測試是工程合成 fixture，不是新 live run、人工 gold 或研究成績。

本次 A1 的 focused 驗證：`uv run --frozen ruff check app tests/test_validation.py`、`uv run --frozen mypy app` 通過；`uv run --frozen pytest tests/test_engine.py tests/test_validation.py -q` 通過 74 tests。新增 27 個合成工程測試涵蓋 P01／P02、後綴幣別、欄位同義改寫、無根據語意／數字／條件、稅基與加班反向、免費否定、付款方向、缺附件主題隔離與區間誤拼。整合驗證與其他工作包結果由 roadmap evidence ledger 記錄；未發出模型請求。

### A1b 真實模型 dev 回饋修正（2026-11-30，規則版本 `p0.4`）

2026-11-30 以 OpenAI `gpt-6.2-sol` 對 synthetic dev 4 組實際執行 V0/V1/V2（只含虛構合成文件）。共用抽取的主張大多逐字正確，但 V2 有 13/19 單位因驗證過嚴退回第五態。逐一檢查拒絕原因後，只放寬「格式比對」，不放寬逐字引文、數值還原與反向語意檢查：

- 引文 `supports` 可另列 `reading_status`、`condition_review_status`。這兩個欄位不承載數值，引文仍須逐字存在；先前整條主張會因此被判 `EVIDENCE_INVALID`。
- 金額後接句號（`TWD 35,000.`）仍可辨識。天數接受英文／中文數字字詞，例如 `one fixed rest day`、`seven paid annual leave days`、`annual leave is seven days`、「一日例假」、「四日休息」。
- 期間比對改為檢查引文中「所有」明示期間，不只取第一個；新增「每一完整工作月」「seven-day cycle」。特休主張填每年時，引文須明寫 annual leave／特別休假／特休／年假，且非無薪假。
- 「不自薪資扣除」「not deducted from wages」等否定扣薪不再當成扣薪。`paid … by the worker／employer`、「由雇主另付」列入明示付款人。費用寫明另付、未指名雇主時，模型可標勞工付款。
- 條件：「第 1 至第 3 個月」等同前 3 個月；「第 1 個月起」是預設起點，不算額外條件；`after one year`、`overtime is not guaranteed`、`probation period is three months` 可辨識。同一主張同時引用「試用期為 N 個月」與「試用期滿後」時，解讀為第 N+1 個月起；主張可寫成 `probation: after` 或 `service_month_start: N+1`，兩者視為同一分界。
- 上下文完整性：同段分期有多條主張時，只要其中一條涵蓋本機辨識的條件即可；沒有數值也沒有條件的提及（如「未保證總收入」）不再使整個主題標成未驗證。
- 基本薪一側寫「不含加班」、另一側未提加班時，視為相同基礎；只有一側明示「含加班」才是不同基礎。

中間版 `p0.3` 曾完成一次 dev 實跑；容器操作驗收再發現上述試用期兩種寫法互不承認，修正後升為 `p0.4` 並重新凍結、重跑，正式回報只採 `p0.4` 結果。V0 對照列的引文只檢查段落、位置與逐字相符（V0 的 `supports` 填主張 ID，不適用 V2 欄位檢查）。這些修正依 dev 錯誤稽核調整，dev 成績因此偏樂觀；候選測試集未讀取、未調參，保留給人核 gold 後一次執行。回歸測試見 `backend/tests/test_live_dev_regressions.py`。

### A1c 驗證層泛化（2026-12-01，規則版本 p0.5）

- 逐字引文、同側段落、可辨讀性、缺附件、重複主張及模型自報未完成的上下文仍有硬檢查。排除可辨識的內嵌指令句，保留原文及位置。
- 數量引文須包含每個數值，支援全形、千分位及中英文數詞。零須明示免收，界限與區間須符合明示措辭。幣別須逐字明示且不得混用。週期引文須出現對應單位，非單一週期須另有數字，明示矛盾仍拒絕。
- 主題依引文的詞彙判斷。付款人、收取方式、稅基與加班可接受沒有明示反證的模型值，漏列明示資訊仍保留待核對。條件查核關鍵詞、月份與門檻，保留試用期長度換算。同引文的明確分期分別查核，本機語法仍可提示漏列條款。
- AI Agent 使用 `rescore-saved --dataset <v2.json> --runs <run.json> --split <split> --output <scores.json>` 離線重算保存的抽取。以作者草稿計分，候選集已用於規則開發。符合草稿、可回答覆蓋、重大差異誤判一致、技術拒答依序為：
  - dev（19 項）`16/19 → 16/19`、`12/15 → 13/15`、`0/5 → 0/5`、`4/19 → 2/19`。
  - candidate_test（33 項）`19/33 → 30/33`、`11/25 → 22/25`、`0/5 → 0/5`、`18/33 → 3/33`。
- 離線 Ruff 檢查及格式、mypy 與 pytest 通過（260 項）。本次未發出模型請求。

### A1d 條件證據泛化（2026-12-01，規則版本 p0.6）

- `other: unspecified` 與 `attendance: unspecified` 可隨已驗證的逐字引文保留。比較引擎在計算前判為條件不可比，即使兩側皆填相同的未明條件，也不產生一致、差異或差額。引文位置、數字、幣別及明示矛盾仍分別查核。
- 服務月依句中語義分別驗證起點、終點及門檻。支援中英文數詞、序數、連續月份區間、年轉月及明示試用期範圍。明示第二年服務週年後緊接十二個月時，可核實門檻 24 月、適用服務月 25–36。非連續月份並列不視為連續區間，金額或不相干的期間數字不充當邊界。
- 擴充整曆月、到班／工作日、加班不保證與全期用語。逐月收費只在模型確實聲稱全期、引文具每月收費證據且查核未發現適用期限時支援該條件。省略可辨識的明示條件仍回傳 `CONTEXT_UNVERIFIED`，內嵌指令句不提供條件證據。
- **v3 candidate_test 只做過一次保留集實跑，之後即改列開發資料並用於本次迭代。** AI Agent 以 `rescore-saved` 離線重評三份既存的 `gpt-6.2-sol` 共用抽取，以作者草稿為參考。以下是開發重評的 V2 數字。本輪未呼叫模型，未取得新保留集或人工核對結果。

| 封存資料 | 五態符合草稿 p0.5 → p0.6 | 可回答覆蓋 | 技術拒答 | 重大差異誤判一致 |
|---|---:|---:|---:|---:|
| v2 dev | 16/19 → 16/19 | 13/15 → 13/15 | 2/19 → 2/19 | 0/5 → 0/5 |
| v2 candidate_test | 30/33 → 30/33 | 22/25 → 22/25 | 3/33 → 3/33 | 0/5 → 0/5 |
| v3 candidate_test | 9/32 → 19/32 | 3/26 → 13/26 | 25/32 → 13/32 | 0/8 → 0/8 |

- 第一輪條件泛化把 v3 提升到 19/32。另試切分同句中的兩段試用期薪資時，v3 草稿的一項重大差異配對到前段一致，錯誤安心變為 1/8，因此撤回該切法。定稿保留可獨立核實的月份邊界。
- v3 仍有 11 項 `EVIDENCE_INVALID` 和 2 項 `SOURCE_INCOMPLETE` 計為技術拒答。剩餘證據問題包含分期付款合計、休息週期、明示幣別及尚未辨識的年資窗口語句。兩份 v2 的 5 項技術拒答均為 `SOURCE_INCOMPLETE`。同句試用期分段、關鍵欄位缺值及保守的條件不可比也會限制覆蓋。
- 新增 63 項合成測試，涵蓋中英條件、錯誤或省略的邊界、相同未明條件、被省略的全期限縮、逐字引文、金額及內嵌指令。後端離線 Ruff 檢查、格式、mypy 與全套 pytest（329 項）通過。[執行紀錄](implementation-roadmap.md#14-2026-12-01-task-f-條件證據泛化)
- **v4 新保留題一次性實跑（`p0.6` 定稿後）**：V2 17/33、技術拒答 16/33、重大差異誤判一致 0/8；V0／V1 皆 31/33、誤判一致 0/8。主要拒答仍是條件核對（年資／序數門檻、整曆月、出勤）與合併費用主題核對，顯示 p0.6 的條件泛化只部分轉移到新寫法。未據此修改規則。[研究設計](research-evaluation.md#v4-最終保留題2026-12-01規則-p06一次性實跑)

### A1e 年資、費用與週期證據（2026-12-13，規則版本 p0.7）

本版修正條件改寫造成的拒答及部分數字錯配。沿用五態、資料格式與既有逐字定位、附件、閱讀狀態及上下文檢查。以下規則適用於新執行的比較，舊版封存與歷史成績保留原版本。

- **年資與分期**　特休的「到職足 N 個月」、英文完成年資及服務週年可還原為月數門檻。年資中的「N 個完整月」不會另加按整月給付的條件。費用的「第 N 個服務月起」從 N 開始，「第 N 個服務月屆滿後」從 N+1 開始，前 N 月仍以 N 為含端點的末月。未滿、混合年月與衝突門檻保留待確認。
- **整月與出勤**　`per month` 和 `per calendar month` 只表示每月，另有完整月份用語才主張 `full_month`。明示全勤、所有排定班次出勤與只寫實際到班日分開處理。出勤條件未明時不推算可得金額。模型提供的薪資稅基在進入比較前還需有同側可辨識的正向引文。
- **食宿與付款**　支援雙語合併費用、房租、直接付給房東等寫法。合併費用不拆分。雇主負擔明列房租時保留金額和付款人，同額不同付款人可報義務差異。勞工明示毋須分擔可支持零費用，僅寫未列項目不代表免費、雇主毋須負擔或同時明列追收均不足以支持零。模型仍需明示免收語意，單獨的數字 0 不足。若僅能核實免費與收費的差異，未核實同幣別與同週期時不列差額。
- **休息與數量**　先區分輪期和實際休息天數，例如「每 14 日輪期安排一日例假」的週期是 14 日，數量是 1 日。不將七日、每週或每月互換。模型可用明示週期詞和數字佐證本機句型以外的寫法。僅有年資、休息數量或否定換算不能支持給付週期。同一階段的明示週期、幣別或數量互相矛盾時保留不確定。對本機可辨識的單一條款，也檢查引文截斷處遺漏的幣別和週期。

AI Agent 在 `backend/` 使用自行撰寫的合成工程案例，以 local 與模擬模型引文（fixture_replay 路徑）測試。[新增測試](../backend/tests/test_comparison_p07.py) 48/48 通過。`pytest -p no:cacheprovider --ignore=tests/test_synthetic_v4.py -q --tb=short -rs` 通過 369 項，另 2 項因本機合成資料缺少而跳過。此次隔離 v4 題庫。Ruff 檢查與格式檢查涵蓋 app 及排除該檔的 tests，`mypy app` 通過。未呼叫外部模型，未使用人工標註或舊封存計分。這些案例只能驗證列出的語法與反例，複合分期、未涵蓋的同義說法與無法定位的跨段例外仍可能漏判或拒答。

### A1f 否定與特休期間（2026-12-13，p0.7.1）

- 看見「並非 400 元」不能把 400 當成已確認的費用。對支援的否定句型，本機與模型引文均檢查數值前的原句，避免引文只截到數字而漏掉否定詞。前一句的否定與本句分開。遇到未核實的值不算差額。
- 「做滿 15 個月後，接下來 6 個月」對應第 16 至 21 月，程式記為左含右不含的 [16, 22)。門檻和長度都對上才能比天數。假設招募 9 天、契約 8 天，差額為 −1 天。若一邊只涵蓋 3 個月就不算。不能用推算覆寫已明列的衝突條件。
- 雙語問題由後端依原因和期間產生。每月缺少整月前提時，問是否須工作滿整月。缺少稅基時，先確認稅前或稅後。按月分段時，指出要確認的月份。提問不改五態。
- [否定及年資反例](../backend/tests/test_finals_evidence.py)、[問題測試](../backend/tests/test_follow_up.py)、[離線重評與退步](research-evaluation.md#決賽離線重評)。僅涵蓋可識別的語句，尚無跨所有語序或多重否定的保證。

### A1g 教材欄位與條件（2026-12-13，p0.8.2）

1. `leave_table.py` 把可辨識的特休標題與其下連續的中英文年資列一起引用。已完成的月數在 [12,24) 代表任職第 13 至 24 月。每列各自配對，未列出的級距不外推。標題和數值列都要能回到原文。
2. `local_extract.py` 與 `text_rules.py` 處理表格欄位、英文數字、全形數字、薪資與排休週期。區間後的句點或逗號須與小數點、千分位分開。`validation.py` 同時檢查本機與模型，避免拿區間端點當固定值。推估、上限與空白欄保留各自意義。時薪對月薪、逐餐對逐月不直接換算。
3. `situations.py` 從驗過的引文辨識住宿、班別、訂餐、出勤和一次性給付。明示同一月份分兩筆且幣別一致時才用 Decimal 合計。雇主全期負擔與入住者按月付費有衝突時，可指出付款人不同，不能把全額負擔直接當成月費零元。時段、付款條件或未列例外仍可能辨識失敗。
4. 五態及差額仍由 `engine.py` 決定。`render.py` 會把可定位的月份放進提問。API 格式與輸入方式不變。見[反例測試](../backend/tests/test_teaching.py)及[成績與失敗案例](research-evaluation.md#教材與新題驗收)。

### A1h 勞工明示免付費用（2026-12-13，p0.8.3）

`text_rules.WORKER_WAIVER` 辨識獨立一段、由勞工或員工明示不付任何指定食宿費的英文句子。`validation.py` 會從原段查核，避免引文切掉期間限制。若另一側是勞工付費，顯示免費與收費的差異。缺少同幣別或同週期證據時不算金額。僅說不付全額、不直接付、雇主不付、只免首月，均不能據此判為全期零元。未涵蓋所有否定句及跨段例外。

### A1i 休息週期、住宿付款人、逐餐單價與特休區段（2026-12-15，p0.9.0）

這次修正本機辨識與引文核對，沿用原有 API 和五態。歷史成績與已繳展示資料維持原版本。

- **休息日**　`Rest: 2 days per week.`、`Two guaranteed rest days each week.` 可辨識為每週兩天。明示至少或至多時保留下限或上限。每週和每七日的起訖未必相同，兩者對照回傳 `PERIOD_MISMATCH`，不計天數差。數量被否定、未保證或週期衝突時保留疑問。
- **住宿**　獨立成段的 `Workers pay no housing fee.` 和「住宿費全免」可支持零費用。部分補助、折扣、要求償還或否定免付不能作為全免證據。雇主支付明列費用時保留付款人與金額，不能據此推定勞工被收費。入住者按月付款須對齊入住條件。雇主明示全期負擔全部宿舍費，契約卻要求同條件的入住者按月繳費時，只指出付款人不同。
- **伙食**　僅在兩邊皆能核實單餐單價且幣別與條件相容時，比較每餐金額。例 `TWD 36 per meal` 對「每餐新臺幣40元」為每餐多 4 元，計算假設記錄 `per_meal`。逐餐對逐月不可比。同句同時寫逐餐計價與每月扣款，或引文裁掉逐餐限制，保留待確認，不計月費差額或納入扣薪小計。
- **特休**　`second service year`、「第二個服務年度」和「任職滿一年未滿二年」均對應第 13 至 24 服務月。滿一年後接下來半年對應第 13 至 18 月。各段分別引用，天數只比完整起訖相同的區段，僅部分重疊時不按比例換算。

AI Agent 使用自建虛構工程案例執行 [p0.9.0 回歸](../backend/tests/test_finals_ready.py)。local 與以本機主張模擬的 fixture_replay 合計 71/71 通過，含截短引文反例。標準展示案例仍有六列及五態，契約底薪少 1,000 元。分期住宿前三個月一致，第 4 個月起有差異。

在 `backend/` 使用既有 Python 環境與 `PYTHONPATH=.` 執行 `pytest -p no:cacheprovider -q --tb=short -rs --ignore=tests/test_synthetic_v4.py`，528 項通過，2 項因缺本機合成資料跳過。Ruff 檢查與格式檢查涵蓋 app 和本次兩個測試檔，`mypy app` 通過。此工作樹未驗收 v4、未用新評測題或呼叫外部模型，沒有人工標註。多重否定、跨段限定與未收錄句型仍可能漏判或拒答。

補充驗證（整合環境）　「每週至少休一天」對「每週休息二日」符合下限，回一致，不算多一天。已見的 H05 每週固定兩日對一日可算出少一日。H06 特休仍不可直接比較。原 holdout 題組於此版重測為 15/25，初次驗收數字不變，見[分批結果](research-evaluation.md#決賽整合驗收2026-12-15)。

### A1j 住宿費的附帶說明（2026-12-15，p0.9.1）

審查重現 p0.9.0 對「期滿無須償還」、另發交通津貼及英文薪資扣款說明的誤攔。分類和引文驗證共用相同的附帶說明排除規則，僅排除已辨識的特定語境，保留原文及位置。仍需償還、住宿津貼、部分補助或只列部分租金，仍保留待確認。「契約剩餘期間」沒有明示起點時，不能推論為整段契約適用，仍不相減。補入 14 項 local 與模擬回放回歸，未變更 API。未涵蓋所有跨段例外、否定及付款語句。
