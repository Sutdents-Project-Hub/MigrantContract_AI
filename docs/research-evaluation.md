# 資料、研究設計、評測與實驗交付

決賽最新版請先讀[教材與新題驗收](#教材與新題驗收)與[凍結後首次驗收](#凍結後首次驗收)。前輪紀錄保留當時版本和分母。

## 研究問題與假設
H1：可比性與確定性規則降低基礎混用的誤報，同時監控可比差異漏報。
H2：結構抽取與引用驗證降低錯引、缺條件、不可重現計算，同時監控覆蓋率。
H3：雙邊原文/具體核對問題可能改善使用者理解；僅小型探索，不推論法律保護或真實社會效益。

## 資料製作與 AI 自動化
目標 12 組控制文件對（4 dev、8 candidate_test）；v2 已產生 52 個合成 draft units，尚無 human gold。兩側材料同職缺；設計案例矩陣涵蓋五態、收入基礎、扣薪/另付、分期、幣別、模態、條件與缺頁、注入、完全一致/同義改寫。合成稿由 AI 依預先變更表草擬並驗證格式；建立來源家族清單與 derivation chain。不能拿另一公司契約假裝真實成對。

Gold schema 每單位：pair_id/family_id/split/topic/anchor type+id/相關主張、兩側 evidence（原文、paragraph ID、span）、status、reason、quantity/conditions、可允許運算及適用範圍、importance（預先定義，非看答案後選）、annotator_id、review_status。兩位可閱讀雙語者先獨立標兩組 dev、不看模型答案；比對分歧，修訂標註手冊；正式測試再獨立標註、第三位或教師 adjudicate（文本理解，不作法律裁定）。未核草稿不可叫 gold。記錄原始 A/B、分歧、版本及一致率（分子/分母；kappa 可選，報小樣本限制）。

同模板／改數字／翻譯／OCR／改寫都同 family；dev/test 以 family 分開，理想有獨立寫作者/布局。AI agent 僅 dev 調提示；凍結 manifest、gold、prompt/rules hash、split 及變更表；test 只在凍結後由 runner 讀取，禁止直接餵給模型或調參。發現題目錯誤獨立審查與記錄版本，重算並留前版；不能事後刪難題。時間不夠寧可 6–8 對人核並縮小結論；沒有雙語審閱只報 synthetic exploratory / fixture，不能宣稱正確率實驗已完成。

## 對照組設計

| 版本 | 同模型任務 | 程式行為 |
|---|---|---|
| V0 direct | 兩份完整原文、同選題/五態/拒答/引用要求，直接產生單位/判斷 | 格式解析、評分，不修答案 |
| V1 structured | 先抽取證據與候選，再由同模型依抽取判定 | 基本解析，不加完整比較與驗證規則 |
| V2 hybrid | 與 V1 共用相同原始 extraction | 驗證、配對、分段、Decimal、確定性五態、固定模板 |

同 exact model ID、同資料、同可見範圍、同公平說明/示例、相同拒答標準；不得弱化 V0。V1/V2 shared extraction raw file hash 相同；V0 不少讀附件。模型 ID、actual model、provider、SDK、提示 hash、規則、git commit、測試 manifest hash、seed/temperature（支援才用）、開始時間、token/cost、延遲、重試/失敗、raw response、錯誤類型及 output mode 寫入 run manifest。若 provider 更新且不可固定，揭露，勿將差異歸因方法。快取僅明示 replay。先每組一次主成績，預先挑少量高風險題重跑 2 次並全報。人工修正後結果獨立標，不混主結果。

## 評測單位與指標

N = frozen gold comparison units（招募錨點+契約獨有+雙邊未載明）；依 pair/topic/anchor evidence/conditions 匹配，一對一；多餘警告另算 FP，缺列算錯，人工配對不看哪個讓成績更好。各態 PR/F1 與 confusion matrix 包含 MISSING/EXTRA 輔助欄。macro-F1 只對可估類別且揭露，零分母 N/A，不能當 100%。

| 指標 | 分子 / 分母 |
|---|---|
| 五態 accuracy | status 正確的 gold units / N |
| 五態 macro-F1 | 逐態 precision/recall 算 F1；附每態支持數與 N/A |
| 主張 discovery recall | 找到的 gold 原子主張 / gold 原子主張 |
| 關鍵欄位完整正確率 | 金額/期間/模態/條件皆對的 gold 主張 / 該類 gold 主張 |
| 可比差異 precision | 正確對應第二態警告 / 所有第二態警告（重複/額外均算） |
| 可比差異 recall | 正確找出第二態 / gold 第二態 |
| 引文存在率 | 原文與位置均驗證成功的引文 / 實際輸出引文 |
| 證據語意支持率 | 人核證據充分支持且涵蓋必要條件的單位 / 輸出需證據單位 |
| 證據覆蓋率 | 正確充分證據的 gold 可判讀單位 / gold 可判讀單位 |
| 總完成覆蓋率 | 輸出第一到第四態的 gold 單位 / N |
| 可判讀題覆蓋率 | gold 1–4 中系統也輸出 1–4 / gold 1–4 |
| 技術/模型拒答率 | 讀取、格式、引用或模型棄答的單位 / N；BOTH_NOT_STATED 另計 |
| 重大漏報率 | 未正確找出重要第二態 / 預定重要第二態 |
| 錯誤安心率 | 重要差異被判 CONSISTENT / 預定重要第二態 |
| 端到端完成、成本/延遲 | 完成文件對/全部文件對；每對平均及中位、可報 p95 但樣本少註明 |

每個比率附 n/N；不同文件內 units 相關，勿把其視為全獨立做誇大顯著性。若擴增樣本，用 family/pair bootstrap；P0 報全逐題和錯誤。必交三張表：V0/V1/V2 指標+成本；混淆矩陣；全部重大漏報/錯誤安心案例（原文+因果分類）。額外比較人工修正、OCR、真實配對需分開；無真實人核即不出正式數據。

## 本機評測工具（2026-11-28 A2／A3）

變更分類：缺陷修正與已核准研究工具擴充。所有產物仍為 synthetic draft／local dev 探索；**沒有人工 gold、正式 V0/V1/V2 主成績或新 live 請求**。

### 版本、資料與不可覆寫

- `synthetic-pairs-v1` 的預設 generator 產物與歷史版本逐值一致；未改寫原有資料、freeze 或研究輸出。Legacy P03 的「未述伙食費」是缺載說明，不能當招募承諾錨點；`dataset.draft_pairs()` 僅在衍生探索參考時轉為 `contract_only` 與精準契約引文。歷史輸出若受此錯誤影響，保留原檔，以新版本路徑重算，不能拿原錯誤配對當效能基線。
- `synthetic-pairs-v2` 是另立版本：12 個獨立撰寫的虛構製造業情境／文件布局 family，4 dev／8 candidate_test；每對 3–5 主題、4–5 units，共 **52 units（dev 19、candidate 33）**。同主題底薪＋總收入雙主張、服務月份、跨段試用期、未定試用期、合併費、收取方法、附件／附表、模糊字元、幣別、週／月休息及不可信注入文字皆有 authoring 案例。均為 AI 協作的工程合成資料，並非獨立作者或真實文件泛化證據。
- 五態 draft 假設分布為 CONSISTENT 10、COMPARABLE_DIFFERENCE 10、ONE_SIDED 9、NOT_DIRECTLY_COMPARABLE 11、INSUFFICIENT_OR_UNCERTAIN 12；預先標記 10 個重要差異。這些不是人核結論。每 unit 的側別、原文錨點、paragraph Unicode offsets、條件及 importance 置於獨立 `authoring_reference`；文件 pair 只帶原文與 task roster。盲表不匯出 reference，也不匯出任何模型答案。
- 生成、freeze、run、score、report、盲表及合併結果拒絕覆寫現有目標。Freeze 綁定精確 dataset bytes、split／family、程式／prompt／rules hashes；gold freeze 另綁定通過驗證的 annotation bytes。任何來源變更都需新路徑與新 freeze，保留舊版。資料與人工檔均在 ignored 本機路徑。

從 `backend/` 執行（若路徑已存在，必須升新的明確版本）：

```bash
uv run --frozen python -m eval.cli generate-draft --version v2 --output eval/data/raw/synthetic-draft-v2.json
uv run --frozen python -m eval.cli validate-data --dataset eval/data/raw/synthetic-draft-v2.json --verify-reproducible
uv run --frozen python -m eval.cli freeze --dataset eval/data/raw/synthetic-draft-v2.json --output eval/data/raw/synthetic-draft-v2.a3-final.freeze.json
uv run --frozen python -m eval.cli run --dataset eval/data/raw/synthetic-draft-v2.json --freeze eval/data/raw/synthetic-draft-v2.a3-final.freeze.json --split dev --variant v2 --mode local --output eval/runs/private/v2-a3-final-local-dev-20261128.json
uv run --frozen python -m eval.cli score --exploratory --dataset eval/data/raw/synthetic-draft-v2.json --freeze eval/data/raw/synthetic-draft-v2.a3-final.freeze.json --runs eval/runs/private/v2-a3-final-local-dev-20261128.json --output eval/runs/private/v2-a3-final-local-dev-20261128-scores.json
uv run --frozen python -m eval.cli report --scores eval/runs/private/v2-a3-final-local-dev-20261128-scores.json --markdown eval/runs/private/v2-a3-final-local-dev-20261128-report.md --csv eval/runs/private/v2-a3-final-local-dev-20261128-report.csv
```

Scorer 仍採 status-blind 一對一匹配，保留 `MISSING`／`EXTRA` 分母；條件只作來源錨點匹配的偏好，不用預測狀態挑答案。重複 pair/unit ID、未知狀態不得悄悄覆蓋或轉成「資訊不足」。本機模式只允許 V2；不能用規則冒充 V0/V1 的同模型結果。Fixture replay 只接受相同 dataset/freeze hash 的已存 dev output，標明 replay，沒有新推論。原始 freeze 的 source hash 驗證不因歷史檔案變舊而放寬。

### 雙盲標註、原始一致率與第三人裁決

```bash
uv run --frozen python -m eval.cli prepare-blind-sheets --dataset eval/data/raw/synthetic-draft-v2.json --freeze eval/data/raw/synthetic-draft-v2.a3-final.freeze.json --out-dir eval/annotations/private/v2-candidate-blind-a3-final-20261128
```

已產生的 `annotator-A.json`、`annotator-B.json` 是**空白表**。只含原文、段落編號、文件／段落字元範圍與固定 task ID/topic；沒有預填狀態、錨點、條件、importance、人名或模型輸出。A/B 各自保管並完成獨立雙語閱讀，不可查看 `authoring_reference`、模型回答或對方表格。每個 task 須填 status、側別／錨點、雙側適用條件、quantity、允許運算（不可算則空陣列）、importance、理由、逐字證據及完整 A/C 段落檢查清單；真實填入 `annotator_id`、`completed_by_human=true`、`independence_attested=true`。原文字段不可改寫。工具能驗證格式與來源，不能驗證自然人身份或其獨立性；由團隊負責真實紀錄與同意。

兩份實際完成的 A/B 可先產生**裁決前**一致率與分歧，不產生 gold：

```bash
uv run --frozen python -m eval.cli merge-annotations --dataset eval/data/raw/synthetic-draft-v2.json --freeze eval/data/raw/synthetic-draft-v2.a3-final.freeze.json --annotation-a eval/annotations/private/v2-candidate-blind-a3-final-20261128/annotator-A.json --annotation-b eval/annotations/private/v2-candidate-blind-a3-final-20261128/annotator-B.json --agreement-output eval/annotations/private/v2-agreement-before.json
```

報告含逐 pair 原始狀態一致數／分母、逐態雙方同判／至少一方判此態的計數、Cohen's κ（退化零分母 N/A）、所有結構性分歧，以及**全空白**裁決模板。這是小型合成題的相互一致，並非正確率；同文件 units 相關。

由與 A/B 不同的第三位實際人員，將報告中的 `adjudication_template` 另存裁決 JSON，填入自己的身份、獨立與實際完成聲明，對**全部 33 units（包含 A/B 一致者）**給出 `resolved=true`、完整 `resolution`、證據及理由。保留原始 A/B；工具不替其填答或自動採納一致答案。裁決輸入的 dataset/A/B hashes 必須相符；任何 unresolved、漏題、重題、空身份、錯原文或缺欄均阻擋 gold。

```bash
uv run --frozen python -m eval.cli merge-annotations --dataset eval/data/raw/synthetic-draft-v2.json --freeze eval/data/raw/synthetic-draft-v2.a3-final.freeze.json --annotation-a eval/annotations/private/v2-candidate-blind-a3-final-20261128/annotator-A.json --annotation-b eval/annotations/private/v2-candidate-blind-a3-final-20261128/annotator-B.json --agreement-output eval/annotations/private/v2-agreement-final.json --adjudication eval/annotations/private/v2-adjudication.json --gold-output eval/annotations/private/gold-v2.json --gold-freeze eval/annotations/private/gold-v2.freeze.json
```

最後指令**尚未由真人資料執行**。只有全部 gate 通過才輸出 `human_adjudicated` gold 與 sealed manifest；pytest 的合成人名／裁決 fixture 只在暫存目錄驗證程式，不構成研究標註。未能解決題目不得選擇性刪題；需保留分歧，於主測試前另版修訂 roster 及重新獨立標註。

Candidate test runner 與 primary score 保持原嚴格 gate：完整人核 gold、gold freeze、唯一 A/B／第三人、完整候選 split、一次性本機 lock，以及明確授權且已設定 provider/model/key 的 direct OpenAI live 模式，同時執行 V0/V1/V2。只有 `--authorize-live` 不會自動取得模型資格、資料條件或費用授權。Codex CLI 僅可 synthetic dev 探索，非可鎖定 snapshot 的正式科學基線。本任務沒有呼叫 live、沒有執行 candidate test，也沒有填入真實 API metadata。

團隊完成上列裁決和模型授權後，從 `backend/` 執行一次下列正式流程。第一個指令讀入本機忽略的 `.env`，會對 OpenAI 發出付費請求。執行後查對每次回傳模型、完成數與失敗紀錄，保留原始 run。

```bash
uv run --frozen --env-file .env python -m eval.cli run \
  --dataset eval/data/raw/synthetic-draft-v2.json \
  --freeze eval/annotations/private/gold-v2.freeze.json \
  --gold eval/annotations/private/gold-v2.json \
  --split candidate_test --variant all --mode live --provider openai --authorize-live \
  --output eval/runs/private/v2-primary.json
uv run --frozen python -m eval.cli score \
  --dataset eval/data/raw/synthetic-draft-v2.json \
  --freeze eval/annotations/private/gold-v2.freeze.json \
  --gold eval/annotations/private/gold-v2.json \
  --runs eval/runs/private/v2-primary.json \
  --output eval/runs/private/v2-primary-scores.json
```

### 2026-11-28 離線探索證據與限制

`uv run --frozen ruff check eval tests/test_evaluation.py tests/test_annotation_helper.py`、`uv run --frozen mypy app eval` 與 `uv run --frozen pytest tests/test_evaluation.py tests/test_annotation_helper.py -q` 通過（14 tests）。涵蓋 v1 bytes 不變、P03 契約錨點、v2 可重現與唯一 family、盲表不洩漏假設、空白／身份／裁決拒絕、完整封存 fixture、引文修改／freeze 偵測、strict scorer 重複／未知標籤，以及既有一對一 MISSING/EXTRA、condition preference、local provider 與 replay gate。

| 實際 dev 探索 | 假設相符 n/N | matched / missing / extra | 重要差異漏報 | 錯誤安心 |
|---|---:|---:|---:|---:|
| v1 新版正確對齊參考＋本機 V2 | 2/4 | 4 / 0 / 0 | 0/0（N/A） | 0/0（N/A） |
| v2 挑戰草稿＋本機 V2 | 8/19 | 19 / 0 / 1 | 4/5 | 0/5 |

兩列資料內容、units 與難度不同，**不得據此主張模型效益、顯著改善或正式準確率**。v1 P03 已正確配對契約單側；餘兩個錯誤為條件／稅基不可比。v2 全部 11 個狀態差異及 1 個額外輸出已保留 error_audit；原因包括本機抽取對英文數字字詞／語序及中文月期間辨識不足、同主題多主張歧義、跨段覆蓋／證據驗證拒答。未改資料迎合 extractor，也未調整 candidate-test。沒有達到計畫中「顯著提升」的效益主張；待真實雙語審閱及明確授權的模型 dev 驗證。

本機資料／freeze：`backend/eval/data/raw/synthetic-draft-v1-a2-20261128.json`／`synthetic-draft-v1-a2-20261128.a3-final.freeze.json`、`synthetic-draft-v2.json`／`synthetic-draft-v2.a3-final.freeze.json`。Run、scores、Markdown/CSV 完整逐題證據位於 `backend/eval/runs/private/v1-a2-20261128-a3-final-local-dev-20261128*` 與 `v2-a3-final-local-dev-20261128*`；皆 ignored，不自動提交。盲表位於 `backend/eval/annotations/private/v2-candidate-blind-a3-final-20261128/`。`v2-a3-final-fixture-replay-dev-20261128.json` 與其 `-scores.json` 已實跑並驗證四組 dev 的完整評分與 error_audit 均與原 local run 相同；replay 明示回放、不新增推論。最後重新驗證兩版 freeze source hashes 相符。本任務初次自建、已失效的中間 freeze/run/空白表在驗證與最後版本分數完全相同後已清理；任何任務開始前的研究資料與凍結輸出均未覆寫。

### SVG 報告（C1）

從 `backend/` 執行，圖檔可重生，計分輸入須保留原有紀錄。

```bash
uv run --frozen python -m eval.cli chart \
  --scores eval/runs/private/v2-a3-final-local-dev-20261128-scores.json \
  --out-dir ../private/eval/v2-exploratory-charts
```

輸出 `variant-metrics.svg`、`confusion-matrix.svg`、`error-distribution.svg`。圖表依計分檔的 `scoring_status` 標明探索或正式，未執行的版本、零分母均顯示 N/A，Macro-F1 標參與平均類別數。錯誤圖中的技術拒答可與狀態誤判重疊。兩組開發題已輸出 SVG；實際正式評測完成後可用相同指令讀取正式 score，指定另一個輸出目錄。展示用正式摘要設定見[模型整合](integrations.md)。

### 2026-11-30 真實模型 dev 探索

變更分類：已授權的研究執行與缺陷修正。使用者授權以本機 `backend/.env` 的 OpenAI 金鑰跑合成 dev 題；**只送虛構合成文件，候選測試集未讀取、未執行**（runner 對 candidate_test 仍要求人核 gold）。參考答案是作者草稿，不是人核 gold；以下數字是探索性工程觀察，不是研究成績。

| 執行 | 規則／凍結 | V0 符合草稿 | V1 | V2 | V2 重大差異誤判一致 | V0 重大差異誤判一致 | V2 技術拒答 |
|---|---|---:|---:|---:|---:|---:|---:|
| 修正前 | `p0.2`／`a3-final` | 16/19 | 17/19 | 5/19 | 0/5 | 1/5 | 13/19 |
| 中間版 | `p0.3`／`20261130-p03` | 15/19 | 16/19 | 16/19 | 0/5 | 2/5 | 4/19 |
| **最終** | `p0.4`／`20261130-p04` | **16/19** | **17/19** | **16/19** | **0/5** | **1/5** | 4/19 |

最終版其他指標（19 個草稿單位）：V2 配對 19、漏列 0、多報 0，引文位置 45/45；V0 漏列 2、多報 4，引文位置 42/42；V1 漏列 1、多報 2。同一規則的本機 V2（不用模型）為 15/19、重大差異誤判一致 0/5、技術拒答 0/19。

- **修正前的發現**：V2 遇到真實模型抽取時 13/19 退回「資訊不足」。逐條檢查後，原因是驗證層對格式過嚴，不是模型抽錯，例如：`supports` 列了閱讀狀態欄位、天數用英文或中文字詞、金額後接句號、否定扣薪、同段分期交叉比對、「未保證總收入」被當成總收入主張。修正內容與保留的安全邊界見[比較引擎 A1b](comparison-engine.md#a1b-真實模型-dev-回饋修正2026-11-30規則版本-p04)。
- **三次實跑共同現象**：V0 與 V1 都曾把 P02「全期免費住宿 vs 第 4 個月起扣 2,000 元」判成一致。V2 以分期引擎找出第 4 個月起的差異，三次都沒有重大差異被判一致。
- **V2 剩下的 3 題**：P04 基本薪（模型抽取的試用期條件無法由引文還原，退回資訊不足）、P01 特休（模型漏列服務年資條件）、P02 特休（原文有模糊字元，草稿也標資訊不足但對齊不同）。拒答是設計上的保守選擇，代價是可判讀覆蓋率下降。
- **限制**：只有 4 組 19 項，同文件單位彼此相關；規則依 dev 錯誤稽核調整，dev 成績偏樂觀；模型輸出不固定，三次 V0 結果不同；沒有人核 gold，也沒有真實文件。正式結論仍需雙語盲標、第三人裁決與候選集一次執行。

成本與延遲（最終 run，取自 API 回傳 metadata）：每對 V0 約 26–42 秒、輸入約 2.0–2.1k／輸出 1.7–2.9k tokens；共用抽取約 19–37 秒、輸入 3.6–5.1k／輸出 1.3–3.0k tokens。費用以 OpenAI 帳單為準，未自行換算。

檔案（皆在 Git 忽略路徑）：凍結 `backend/eval/data/raw/synthetic-draft-v2.20261130-p04.freeze.json`；run／scores／報告 `backend/eval/runs/private/v2-p04-openai-live-dev-20261130*`、`v2-p04-local-dev-20261130*`；修正前與中間版 `v2-a3-final-openai-live-dev-20261130.json`、`v2-p03-*`；SVG 圖 `private/eval/v2-p04-live-dev-charts/`。修正前 run 的計分在 `052bad5` 乾淨 worktree 完成，因凍結綁定當時原始碼。

### 2026-11-30 試算表標註流程與新版盲表（下一個人工關卡）

> **2026-12-13 更新**　目前的練習與盲表綁定 p0.7.1，路徑請用[學生手冊](student-guide.md#決賽試做)。下列 12 月 1 日的路徑只供查閱歷史。

> **2026-12-01 更新**：本節的 v2 盲表綁定的凍結檔已因規則改到 `p0.6` 而失效，未填寫的 v2 空白表（含 `a3-final`）已刪除，下列 v2 路徑僅作歷程紀錄。流程與指令不變，但請改用 v4 空白表 `backend/eval/annotations/private/v4-candidate-blind-20261201/`（33 題）與 `v4-dev-practice-20261201/`（8 題），資料集 `synthetic-draft-v4.json`，凍結 `synthetic-draft-v4.20261201-p06.freeze.json`。

研究工具程式在 dev 實跑後有變更，舊凍結 `a3-final` 的原始碼雜湊已不相符，舊盲表 `v2-candidate-blind-a3-final-20261128/` 不再使用。以最終程式重新凍結 `backend/eval/data/raw/synthetic-draft-v2.20261130-final.freeze.json`，重新產生空白盲表，並先匯出試算表：

```text
backend/eval/annotations/private/v2-candidate-blind-20261130/
├── annotator-A.json、annotator-B.json   空白盲表（33 題，未預填）
├── for-A/  annotator-A-tasks.csv、-documents.md、-guide.md
└── for-B/  annotator-B-tasks.csv、-documents.md、-guide.md
```

已檢查匯出的 CSV 只預填唯讀欄（文件組、題號、主題、來源雜湊），作答欄全空，文件中沒有作者草稿或模型答案。流程（從 `backend/` 執行，`$D` 為上列資料夾）：

1. A、B 各自用 Excel／Google 試算表／Numbers 開啟自己的 `*-tasks.csv`，對照 `*-documents.md` 填寫；引文直接貼原文，工具會自動找出段落與字元位置。填法見 `*-guide.md` 與 [標註手冊](../backend/eval/annotations/handbook.md)。
2. 各自執行 `import-annotation-sheet --sheet $D/annotator-X.json --csv <填好的 CSV> --annotator-id <本人代號> --completed-by-human --independence-attested --output $D/completed-X.json`。兩個聲明旗標只能由本人在確實獨立完成後加上。
3. 用既有 `merge-annotations`（`--freeze` 改為上述新凍結檔）產生一致率與裁決模板，再以 `export-adjudication-sheet`／`import-adjudication-sheet` 讓第三位人員逐題裁決（包含 A/B 一致的題目），最後 `merge-annotations --adjudication` 產生 human_adjudicated gold。
4. gold 凍結後，依上文「正式流程」一次執行候選集 V0/V1/V2。

工具與 33 題合成往返測試已通過，但 Excel／Google 試算表／Numbers 的實際介面操作與真人填答尚未驗證。

練習回合：`backend/eval/annotations/private/v2-dev-practice-20261130/` 提供 4 組 dev（19 題）的空白表與試算表，綁定同一凍結檔。`check-practice-sheet` 只接受 dev 完成表，對照作者草稿逐題回饋，並可用 `--other` 報 A/B 原始一致率；拒絕 candidate_test。教學步驟見[學生教學手冊](student-guide.md#3-標註課選做升級為人工核對的參考答案)。

最終凍結 `synthetic-draft-v2.20261130-final.freeze.json`（freeze_id `draft-20261130T145048Z`）綁定研究工具與規則原始碼；學生開始標註後不可再改這些程式，否則需重新凍結並重產空白表。

### 2026-12-01 保留題評測歷程（AI 執行，作者草稿參考）

依 2026-11-30 更新的 AGENTS.md，評測由 AI agent 直接執行；參考答案是 AI 撰寫的作者草稿，**不是人工核對的 gold**。每組保留題只在凍結後執行一次 live 評測，之後若用來調整規則，就改列為開發資料並另寫新的保留題。三版使用同一模型 `gpt-6.2-sol`（實際回應模型同名）。

| 保留題 | 規則 | 題數 | V0 | V1 | V2 | V2 技術拒答 | 重大差異誤判一致 V0／V1／V2 | 之後用途 |
|---|---|---:|---:|---:|---:|---:|---|---|
| v2 candidate（P05–P12） | `p0.4` | 33 | 29/33 | 32/33 | 19/33 | 18/33 | 1/5／1/5／0/5 | 改列開發資料，促成 `p0.5` |
| v3 candidate（Q03–Q10，新撰寫、撰寫者未讀規則程式） | `p0.5` | 32 | 28/32 | 28/32 | 9/32 | 25/32 | 2/8／2/8／0/8 | 改列開發資料，促成 `p0.6` |
| **v4 candidate（R03–R10，新撰寫、撰寫者未讀規則程式與 v3）** | `p0.6` | 33 | **31/33** | **31/33** | **17/33** | 16/33 | 0/8／0/8／0/8 | 最終保留題；**未用於調整規則** |

- `p0.5`（驗證改為「引文支持＋明示矛盾」）在已看過的資料上離線重算有大幅改善（v2 candidate 19→30/33），但在全新寫法的 v3 上仍大量拒答：25 項中多數是模型標示的條件（`other`、曆月、序數月份、年資週年）無法由規則詞彙還原。這是規則依開發資料調整、對新寫法泛化不足的直接證據。
- 各組實跑（dev 與三組保留題）中，本系統（V2）重大差異誤判一致始終為 0；V0、V1 在 v2、v3 保留題都曾把「全期免費 vs 後期收費」「試用期後調薪」等重大差異判成一致。**但 v4 中 V0、V1 也是 0/8**，因此 V2 在最終保留題上沒有顯示安全優勢。代價是覆蓋率：V2 在未看過的寫法上常退回資訊不足。
- v3 在單次保留集實跑後改列開發資料。p0.6 對既存抽取的離線重評，以及尚餘的拒答原因，見[比較引擎 A1d](comparison-engine.md#a1d-條件證據泛化2026-12-01規則版本-p06)。

檔案：`backend/eval/runs/private/v2-final-openai-live-candidate-20261130*`、`v3-p05-openai-live-candidate-20261201*`；凍結 `synthetic-draft-v2.20261130-final.freeze.json`、`synthetic-draft-v3.20261201-p05.freeze.json`；圖 `private/eval/v2-final-candidate-charts/`、`v3-p05-heldout-charts/`。離線重算指令 `eval.cli rescore-saved`。

#### v4 最終保留題（2026-12-01，規則 `p0.6`，一次性實跑）

v4 由另一個 Codex 代理在不讀規則程式、v3 資料與既存 run 的條件下新撰寫：10 組虛構臺灣製造業文件、41 題（dev R01–R02 共 8 題；candidate_test R03–R10 共 33 題，含 8 個預定重大差異），與 v2、v3 及展示案例正規化後共用句子為 0。以最終 `p0.6` 程式凍結（`synthetic-draft-v4.20261201-p06.freeze.json`）後只跑一次 live，之後未再改規則。

| 指標（作者草稿參考，非人核） | V0 直接問模型 | V1 抽取後讓模型判斷 | V2 本系統 |
|---|---:|---:|---:|
| 五態符合草稿 | 31/33 | 31/33 | 17/33 |
| 可回答題覆蓋 | 26/26 | 26/26 | 13/26 |
| 技術拒答 | 0/33 | 0/33 | 16/33 |
| 可比差異召回 | 8/8 | 8/8 | 1/8 |
| 可比差異精確 | 8/9 | 8/8 | 1/1 |
| 重大差異漏報 | 0/8 | 0/8 | 7/8 |
| 重大差異誤判一致 | 0/8 | 0/8 | 0/8 |
| 引文定位可回原文 | 62/62 | 62/62 | 62/62 |

- **結論如實寫：在 v4 上，V0／V1 明顯優於 V2。** V2 的 7 個重大差異漏報都是退回「資訊不足或不確定」，沒有誤報為一致；但對使用者而言，這仍代表該提醒的差異沒有被指出。
- V2 拒答原因（以本機診斷腳本逐筆追到第一個未通過的檢查，只用於記錄，**未據此修改規則**）：條件核對 11 項（「到職足六個月」「completed eighteen months」「第九個到職月屆滿」等年資／序數門檻、整曆月、出勤條件）、主題核對 4 項（合併食宿費、房租由雇主直接付給房東）、金額與期間各數項（「毋須分擔」對應 0、「每 7 日輪期」），其餘是模型自行標示的來源不完整或閱讀不確定。
- 解讀：結構化抽取＋規則驗證能保證「判一致」時有逐字依據，但用人工撰寫的詞彙規則確認模型抽取的條件，對新寫法泛化不足；v2→v3→v4 每輪修補只有部分轉移到下一組新題。可能方向（尚未實作、未驗證）：只對影響結論的欄位（金額、幣別、期間）做硬性核對，條件改為「引文有支持即採用、無法核對時標示待確認但仍顯示比較結果」，再用新的保留題與人工核對參考驗證。
- 檔案：`backend/eval/runs/private/v4-p06-openai-live-candidate-20261201*`（run、scores、report）；圖 `private/eval/v4-p06-heldout-charts/`。人工核對用空白表已改綁 v4 凍結：`backend/eval/annotations/private/v4-candidate-blind-20261201/`（33 題）與 `v4-dev-practice-20261201/`（8 題）。v2 舊空白表綁定的凍結檔已因程式變更失效，不再使用。

## 小型使用者研究（有條件）
3–5 位符合英文能力的成年移工、20–30 分鐘/人；同意、可撤回、匿名虛構情境；兩難度相近題組，交錯分派一般翻譯 vs 本工具。記錄找到原文、固定基本薪/伙食費/45,000 是否保證等問題的答對數與完成時間、理解一致與不足是否等於安全、信心及困難。只有教師/學生試用時標 proxy usability；無人則功能走查，未驗證目標使用者。禁止 AI 扮演真人研究或生成假訪談。將觀察與技術指標分開，按實際人數/情境報告。

## 交付證據表
- v1/v2 synthetic dataset、split/family manifest、annotation handbook、空白盲表及 freeze：已離線產生／驗證；2026-11-30 改以最終凍結重產盲表並提供試算表往返工具；獨立 A/B、第三人裁決與真人 gold：尚待人工完成
- V2 local dev run／fixture replay、探索性 scores／confusion／error audit：已產生；同模型 V0/V1/V2 的 dev 探索實跑：2026-11-30 已完成三次（見上節）；候選集正式主實驗：尚未執行
- 展示封存及操作測試：已完成，使用個別虛構案例，不計入主盲測。[本輪證據](implementation-roadmap.md#8-2026-11-28-競賽優化與驗收證據)
- 使用者研究：待招募/審閱/同意；可降級
- 真實成對資料：未取得；不可宣稱具真實泛化證據

## 決賽離線重評

2026-12-13 由 Codex 執行。本機規則與 AI 抽取後重評回答兩個不同的問題，不能合併成一個準確率。

### 只靠規則，換一個字還能判讀嗎？

[挑戰題與計分器](../backend/eval/finals_probe.py)由未參與引擎實作的 Codex 獨立合成、標註，跑引擎前固定題目。28 對虛構文件共 32 項，涵蓋五主題。整對通過要求所有預期主題、列數、狀態、子段、單邊方向、摘要及適用的運算都正確。例如差額必須等於契約減招募，還要核實兩個運算元及幣別。這批題每主題預期一列，不能用來衡量一般多列文件。

| 本機規則 | 整對通過 | 重大差異漏報 | 重大差異判為一致 | 誤報差異 | 不該算卻計算 |
|---|---:|---:|---:|---:|---:|
| p0.6 原版 | 19/28 | 4/13 | 0/13 | 0/19 | 0/13 |
| p0.7 首次跑題 | 21/28 | 3/13 | 0/13 | 0/19 | 0/13 |
| p0.7.1 看過失敗案例後 | 25/28 | 1/13 | 0/13 | 0/19 | 0/13 |

在 backend 執行 `.venv/bin/python -m eval.finals_probe`。原版以 `928a030` 的 backend/app 搭配同一份計分器。題組 SHA-256 為 `b0a8514fef8ce10e88d09dbfbb7553d924db35c95de6046559769a2c0dc482e5`。P2、P3、M2 仍不符合 AI 標註。標註期待比較薪資，但原句缺少稅前或稅後依據，程式保留待確認。沒有改標註或補猜稅基。這是開發回歸測試，不能推估真實文件的表現。

### 同一份 AI 抽取，換規則比較會如何？

以下使用封存的 `gpt-6.2-sol` 抽取，依作者草稿重算 V2。箭頭兩端為 p0.6 與 p0.7.1，模式為 `saved_extraction_rescore`。這輪沒有再呼叫模型，也沒有新增未見保留題。資料版本 v2、v3、v4 與方法代號 V2 請分開讀。

| 封存檔名，位於 backend/eval/runs/private | 判定相符 | 可回答項目覆蓋 | 技術拒答 | 重大差異漏報 | 重大差異判為一致 |
|---|---:|---:|---:|---:|---:|
| v2-p04-openai-live-dev-20261130.json | 16/19 → 16/19 | 13/15 → 13/15 | 2/19 → 2/19 | 1/5 → 1/5 | 0/5 → 0/5 |
| v2-final-openai-live-candidate-20261130.json | 30/33 → 30/33 | 22/25 → 22/25 | 3/33 → 3/33 | 1/5 → 1/5 | 0/5 → 0/5 |
| v3-p05-openai-live-candidate-20261201.json | 19/32 → 20/32 | 13/26 → 14/26 | 13/32 → 13/32 | 7/8 → 6/8 | 0/8 → 0/8 |
| v4-p06-openai-live-candidate-20261201.json | 17/33 → 16/33 | 13/26 → 12/26 | 16/33 → 14/33 | 7/8 → 7/8 | 0/8 → 0/8 |

v4 少了兩次技術拒答，但符合草稿的判定反而少一項。追查唯一由對變錯的一項（R05 U03），原句明示任職滿兩週年，封存模型僅給「其他條件未明」。新版在引文辨認到 24 個月門檻，卻無法在模型欄位核對，故依 `validation.py` 的 `missing_conditions` 回傳 `CONTEXT_UNVERIFIED`，從草稿預期的單邊記載退回待確認。保留該檢查，計分仍算錯。8 項重大差異只報出 1 項，不能把 0 次誤判一致解讀成沒有漏報。原始 v4 實跑 V0、V1 均為 31/33。資料量小且未人核，無法據此主張新版整體更準或優於直接詢問模型。

在有對應合成題和封存的本機，從 backend 重算到新檔，保留原始輸出。

```sh
.venv/bin/python -m eval.cli rescore-saved \
  --dataset eval/data/raw/synthetic-draft-v4.json \
  --runs eval/runs/private/v4-p06-openai-live-candidate-20261201.json \
  --split candidate_test --output eval/runs/private/v4-local-recheck.json
```

四份本機輸出為 `eval/runs/private/v*-p071-rescored-*-20261213-scores.json`。已另建並驗證 `eval/data/raw/synthetic-draft-v4.20261213-p071.freeze.json`，A、B 各有 8 題練習及 33 題空白盲表，見[學生手冊](student-guide.md#決賽試做)。舊表保留，尚無獨立人工裁決。若要評估新版本對陌生寫法的能力，需另備未參與調整的題目。

## 教材與新題驗收

2026-12-13 由 Codex 執行。以下分開看「找得到哪些欄位」、「兩份文件比得對嗎」和「換一批寫法還行嗎」。使用 local 或既有模型輸出重評，無新雲端推論、真人試用或人工裁決。

### 公開中英教材欄位

[來源與節錄範圍](sources.md#2026-12-13-公開教材辨識)。每個語言的每個欄位各算一項，兩種語言內容對應，並非 24 名使用者或 24 對獨立合約。Codex 選取節錄、整理文字、設定答案並用結果改過規則。分母只涵蓋列出的開發題。

| 固定節錄與 AI 參考 | p0.7.1 | p0.8.2 | 判對需符合 |
|---|---:|---:|---|
| 切結書與條文 | 6/16 | 16/16 | 4 個月薪與食宿欄保留金額未知、2 個固定休息欄同時抓到 7 日週期與 2 日休息、10 個特休欄同時抓到標題段號、該列段號、天數與年資上下界 |
| 移工手冊 | 3/8 | 8/8 | 每側各 4 項，辨認薪資與特休未列數值、休息天數及週期、食宿合計為上限。需有引文，該側只有一個主張 |
| 合計 | 9/24 | 24/24 | 只計指定欄位，不等同端到端五態正確率 |

兩版另有 4/4 個無關欄位未當成數量來源，空白表格與手冊均未產生差額。未驗證整份 PDF、影像、OCR、其他教材或真實配對準確率。這個測試從整理好的 TXT 等價文字開始。

在有本機節錄的 backend 執行 `.venv/bin/python -m eval.teaching` 與 `.venv/bin/python -m eval.handbook`。兩者各自核對 `eval/data/raw/teaching-20261213.json`、`handbook-20261213.json` 的 SHA-256，缺檔或不符時停止。前者包含交替排列中英文的 form、兩語 rest、兩組含標題的 leave 行列。後者為薪資、休息、特休、食宿四組中英陣列。快照已忽略，純 Git 副本可用 `tests/test_teaching.py` 測合成反例。

### 固定合成題與首測

每對經本機 API，沿用 `eval/finals_probe.py` 計分。同一對的所有預定列、子段、五態與應算差額均合格才通過。下列為 AI 合成與標註，教師和學生尚未核對。各批難度不同，不合併成單一準確率。

| 題組 | p0.7.1 | 第一次跑當時版本 | p0.8.2 回歸 | 末次重大差異漏報 | 末次禁止計算卻計算 |
|---|---:|---:|---:|---:|---:|
| finals_probe，已用於前輪調整 | 25/28 | 見前輪 | 25/28 | 1/13 | 0/13 |
| fresh_pairs | 17/24 | p0.8 為 17/24 | 24/24 | 0/10 | 0/8 |
| transfer_pairs | 8/25 | p0.8.1 為 11/25 | 22/25 | 0/10 | 0/10 |

第二、三組由不同的 Codex 工作階段先寫題再測。fresh_pairs 首跑前整合者曾看到部分題目，前後兩版首跑均漏報 5/10。transfer_pairs 出題者曾看過 README 歷史彙總，未讀舊題或實作。p0.7.1 和 p0.8.1 分別漏報 7/10、4/10，均誤報 2/15、違規計算 2/10。看到失敗案例後修正，重測分數只代表開發回歸。原題未刪改。

- T19、T21 首測誤將區間下限、估計天數當成固定值。新版都停止計算，回「不可直接比較」，AI 參考為「資訊不足」，兩題仍算錯。T11 未能核對前半年累積與後半年可用期間。另有舊題 P2、P3、M2 未過。
- 在 backend 執行 `.venv/bin/python -m eval.finals_probe`、`.venv/bin/python -m eval.fresh_pairs`、`.venv/bin/python -m eval.transfer_pairs`。程式印出版本及題組指紋。後兩份原始碼 SHA-256 分別為 `74090d2af8a1a21c084df4251a9a05ff517b0a6062cb254f3a3c111923dfdf76` 和 `aaaed07d442fc169cc68fb8ad6c3bddf2dfaac9641b07d16aa4ed7470afd22fb`。

### 固定 AI 抽取再驗證

沿用前節四份封存的 V2 抽取和作者草稿，指令同 `rescore-saved`，輸出另存於 `eval/runs/private/v*-p082-rescored-*-20261213-scores.json`。比較 p0.7.1 → p0.8.2，保留原實跑及先前退步紀錄。

| 題組 | 五態符合 | 可回答項目覆蓋 | 技術拒答 | 重大差異漏報 |
|---|---:|---:|---:|---:|
| v2 dev | 16/19 → 16/19 | 13/15 → 13/15 | 2/19 → 2/19 | 1/5 → 1/5 |
| v2 candidate | 30/33 → 30/33 | 22/25 → 22/25 | 3/33 → 3/33 | 1/5 → 1/5 |
| v3 candidate | 20/32 → 27/32 | 14/26 → 22/26 | 13/32 → 5/32 | 6/8 → 2/8 |
| v4 candidate | 16/33 → 32/33 | 12/26 → 25/26 | 14/33 → 5/33 | 7/8 → 0/8 |

各組這兩版均未把重大差異判一致。v4 已用來檢查和調整，初賽 V2 實跑仍為 17/33。不能用重評宣稱勝過 V0/V1。五態符合未要求理由碼相同，R07 參考是收取方式不同，引擎指出付款人不同。R06 U02 因條件引文未通過而退回待確認，與參考的條件不符判定不同。

### 凍結後首次驗收

固定 p0.8.2 後由另一個 Codex 工作階段獨立合成、標註 25 對，五個主題各 5 對。出題時不讀應用實作及舊題，先交付檔案雜湊。由 Codex 整合後在同一份計分器上先測新版，再測 p0.7.1。當日 p0.8.2 記錄結果後未再調整該版。12 月 15 日的規則已涵蓋相近的題型，後續一律視為已見題。AI 答案仍可能有歧義。重現用 `.venv/bin/python -m eval.holdout_pairs`。原始碼 SHA-256 為 `51b7476a562eddf97ee0d1426ad10809faf776fedc570b60d98dcbcd8ea305a7`。

| 本機規則 | 整對通過 | 重大差異漏報 | 重大差異判一致 | 其餘題誤報 | 禁止計算卻計算 |
|---|---:|---:|---:|---:|---:|
| p0.7.1 | 12/25 | 6/10 | 0/10 | 0/15 | 0/10 |
| p0.8.2 | 14/25 | 4/10 | 0/10 | 0/15 | 0/10 |

**新題通過 56%。** 漏掉的 4 項為 H05 保證每週休息天數、H06 第二年特休、H14 每餐費用、H25 首年後半年特休。前者和逐餐收費退回資訊不足，兩項特休分別因涵蓋期間及條件無法對齊而不可直接比較。新寫法能否抓到仍是限制，不能因為沒有誤判一致就聲稱已找出所有差異。新題沒有真人合約，也沒有測新的模型輸出。

### 評審反例回歸

2026-12-13，Codex 在 p0.8.2 重現模擬評審提供的虛構句。`Workers will not pay any dormitory fee.` 對「住宿費每月新臺幣 2,000 元、由勞工自付。」原判資訊不足。p0.8.3 改判免費與收費有差異，保留差額空白。另測部分免付、只免首月、改變付款人及裁掉限制的引文。這是已知反例修正，未用 holdout_pairs 調整。

Codex 以 p0.8.3 再跑兩套公開教材、四套合成題及四份 V2 固定抽取。欄位、整對通過及重大差異漏報數均與 p0.8.2 相同。`eval/runs/private/v*-p083-rescored-*-20261213-scores.json` 為本次重評。特別是 14/25 僅在 p0.8.2 是首次驗收，p0.8.3 為原題回歸。

## 決賽整合驗收（2026-12-15）

[final_check](../backend/eval/final_check.py) 是另一位 Codex 在隔離工作樹編寫的 25 對虛構文件，每個主題 5 對，每對只驗一個指定主題。AI 出題與標註，未經人工裁決。先固定題檔和引擎，再由 Codex 在本機透過 ASGI 呼叫 compare API。這批題目沒有用來調整規則。沒有新模型推論，也沒有真人試用。

| 本機規則 | 整對通過 | 重大差異漏報 | 重大差異判一致 | 其餘題誤報差異 | 禁算卻計算 |
|---|---:|---:|---:|---:|---:|
| p0.8.3（b707489） | 21/25 | 2/10 | 0/10 | 0/15 | 0/10 |
| p0.9.0 | 21/25 | 2/10 | 0/10 | 0/15 | 0/10 |

整對通過要求回傳列、五態、摘要及適用的差額或禁算檢查均符合 [finals_probe 計分器](../backend/eval/finals_probe.py)。兩版都達到本批 80% 的練習目標，結果相同，無法據此宣稱新版更準。84% 僅代表這 25 對合成題。海報的 14/25 是另一批題目的首次成績，不能相減當成進步幅度。

兩版未通過的編號相同。新版 FC06 住宿扣薪和 FC13 餐費另付預期一致，均回資訊不足。FC15 參加供餐後的月費差異回條件不符，FC20 兩週排班的休息日差異回資訊不足。後兩題是漏報，即使沒有錯判為一致，使用者仍可能沒收到重要提醒。

### 重現與回歸

在 `backend/` 執行 `.venv/bin/python -m eval.final_check`。舊版在獨立目錄取出 `b707489` 的 `backend/app` 和 `backend/eval`，只補入同一份 final_check.py，使用相同 Python 環境。題檔 SHA-256 為 `4324844974b9e6506290ba0a87b7fca961328a249b35ded7cdb83ab4ad49c4d1`，兩次輸出的 cases_sha256 均為 `f264f9be1376715e1a2d6e50dc5ee5a141c06b04993378c7a7fb76dec5360a13`。

下表使用相同本機入口重跑已見題，列出整對通過及重大差異漏報。不可與不同批次的新題合併計算。

| 模組 | p0.8.3 通過 → p0.9.0 通過 | 漏報變化 |
|---|---|---|
| eval.finals_probe | 25/28 → 25/28 | 1/13 → 1/13 |
| eval.fresh_pairs | 24/24 → 24/24 | 0/10 → 0/10 |
| eval.transfer_pairs | 22/25 → 22/25 | 0/10 → 0/10 |
| eval.holdout_pairs | 14/25 → 15/25 | 4/10 → 3/10 |

新版再跑公開教材開發節錄，eval.teaching 指定欄位 16/16、排除項 4/4，eval.handbook 指定欄位 8/8。這是指定欄位核對，不能推論整份真實契約表現。初賽 v4 及後續封存抽取重評保持原紀錄。

### 審查後複驗

p0.9.0 的首測程式與題檔保留於 `ac04257`。p0.9.1 處理住宿費附帶說明後，上述七個模組均重跑，除規則版本外，計分輸出（含失敗編號）與 p0.9.0 相同。這次是已見題回歸。holdout_pairs 在 p0.9.0 和 p0.9.1 都多通過 H05，餘下重大差異漏報為 H06、H14、H25。12 月 15 日已針對這些類型加強規則，這批題目不再獨立。
