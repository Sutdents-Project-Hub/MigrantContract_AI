# 資料、研究設計、評測與實驗交付

## 研究問題與假設
H1：可比性與確定性規則降低基礎混用的誤報，同時監控可比差異漏報。
H2：結構抽取與引用驗證降低錯引、缺條件、不可重現計算，同時監控覆蓋率。
H3：雙邊原文/具體核對問題可能改善使用者理解；僅小型探索，不推論法律保護或真實社會效益。

## 資料製作與 AI 自動化
目標 12 組控制文件對（4 dev、8 frozen test），預估 60–90 gold units，非已完成。兩側材料同職缺；設計案例矩陣涵蓋五態、收入基礎、扣薪/另付、分期、幣別、模態、條件與缺頁、注入、完全一致/同義改寫。合成稿由 AI 依預先變更表草擬並驗證格式；建立來源家族清單與 derivation chain。不能拿另一公司契約假裝真實成對。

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

## 本機評測工具（2026-11-27 實作狀態）

`backend/eval/` 提供標準函式庫為主的研究工具：可重現合成草稿 generator、資料 hash/來源家族 leakage 驗證、不可覆寫的 freeze manifest、V0/V1/V2 provider runner、status-blind 一對一錨點/條件配對 scorer、明列分母與 confusion matrix 的 JSON/Markdown/CSV 報表，以及 miss/extra/status-mismatch error audit。V1 與 V2 使用同一次抽取物件；run record 保留 raw shared extraction、其 hash、provider/prompt/schema/model/token/latency/retry/error metadata。失敗不丟題，記為 failed，計分時仍將未輸出 gold unit 留在分母。Scorer 不使用五態作配對條件，額外輸出計 `EXTRA`，漏列計 `MISSING`。目前輸出五態 accuracy/per-class PRF/macro-F1、可比差異 precision/recall、重大漏報/錯誤安心、原文位置引文存在率、證據單位覆蓋、總完成/可判讀覆蓋與技術拒答分子分母；不推算成本或未提供的語意支持率。

目前的 12 組是新撰寫的虛構英語情境，四組 dev、八組 candidate_test，family ID 均不同。每組都有來源說明、文件 SHA-256、generator version 與一個僅供標註參考的 draft hypothesis。generator 不會產出 gold；檔案只寫入 `backend/eval/data/raw/`，此路徑已被 `.gitignore` 忽略。手冊與空白模板位於 `backend/eval/annotations/`。尚未有獨立標註、裁決或 human-adjudicated gold，因此目前沒有任何正式指標。

從 `backend/` 執行以下命令可再生並檢查本機草稿；freeze 檔若已存在，需使用新的明確版本路徑，避免悄悄改寫凍結快照：

```bash
uv run python -m eval.cli generate-draft
uv run python -m eval.cli validate-data --verify-reproducible
uv run python -m eval.cli freeze
```

dev 探索 run 範例（Codex CLI 僅送入以上虛構 dev 文件；請先確認本機已有 Codex CLI 並使用已授權登入）：

```bash
uv run python -m eval.cli run --split dev --pair-id P01 --variant all --mode live \
  --provider codex_cli --authorize-live \
  --output eval/runs/private/codex-cli-dev.json
```

`--pair-id` 可限縮一組或多組 dev 題。Codex CLI provider 被限定 synthetic-only，停用 shell、工具、browser、plugins、MCP、skills 與多代理等功能，使用 read-only sandbox、ephemeral 執行與明確 model/reasoning effort。它是工程探索合作方式，不等同可鎖定模型版本的正式 V0/V1/V2 科學基線；Codex 服務 runtime 開銷、重試與模型更新可能影響可比性。所有 live provider 均須明確提供 `--authorize-live`；OpenAI 另外要求已設定 provider、model ID 與 API key。本工具不會自行呼叫 provider；上述指令沒有在工具開發或本次離線驗證中執行，實際請求與結果須由操作者執行並如實保留。local 模式只接受 V2 並使用本機 extractor，不載入模型 provider。fixture replay 使用 `--mode fixture_replay --replay <saved-run.json>`，只接受同一資料與 freeze hash 的 dev run 輸出，不載入 provider 或發出模型請求。

候選 test runner 只有在兩位不同標註者、獨立 adjudicator、每單位 A/B 原始標註與裁決紀錄都存在，`review_status=human_adjudicated`、candidate_test gold 已凍結且 hash 綁定精確資料檔後才可執行；只能使用明確授權、已設定 key/model 的 direct OpenAI live provider，並同時執行 V0/V1/V2。runner 以資料/gold/freeze hash 建立一次性本機 lock；即使中斷或失敗也保留首次嘗試，不可換輸出路徑重跑同一版本。test 不可用於提示調整。正式 score 再次驗證 gold 狀態、不同標註者/裁決者、unit review status、dataset hash、gold freeze hash、candidate_test split 與 family；任何 gate 不符即停止。合成 draft 可用 `score --exploratory` 在 dev 做流程檢查，但產物只含實際執行的 variants/pairs，標記為非 gold 探索結果，不能支持研究成績主張。

```bash
uv run python -m eval.cli score --exploratory --dataset eval/data/raw/synthetic-draft-v1.json \
  --freeze eval/data/raw/synthetic-draft-v1.freeze.json \
  --runs eval/runs/private/codex-cli-dev.json --output eval/runs/private/dev-exploratory.json
uv run python -m eval.cli report --scores eval/runs/private/dev-exploratory.json \
  --markdown eval/runs/private/dev-exploratory.md --csv eval/runs/private/dev-exploratory.csv
```

除 local/replay 外，live mode 僅接受固定的 `codex_cli` 或 `openai` 名稱；不支援動態載入 module/factory。`app.engine` 與 local extractor 已存在，runner 已接上 V2/local extractor 呼叫，但端到端 runner/report 尚未實跑。此版本尚未完成：candidate-test gold、實際 Codex CLI dev request/raw output、端到端 V0/V1/V2 run/score/report、錯誤分類人工審核及使用者研究。產生草稿、freeze 或離線測試不得被描述成上述成果。

本次本機檢查：`python3 -m compileall -q eval tests/test_evaluation.py` 通過；`python3 -m eval.cli generate-draft` 產生 12 組、4/8 split，`python3 -m eval.cli validate-data --verify-reproducible` 回報 `valid=true`、`reproducible=true`；`.venv/bin/pytest tests/test_evaluation.py -q` 通過 7 項測試。另以 `.venv/bin/ruff check app eval tests/test_evaluation.py`、`.venv/bin/ruff format --check app eval tests/test_evaluation.py`、`.venv/bin/mypy app eval` 驗證通過。測試涵蓋 family/split、freeze hash 變更偵測、跨模型證據配對、condition preference、contract-only/both-absent、嚴格引文位置、MISSING/EXTRA、19+ extras 的 polynomial matching、local provider 禁止及 fixture replay hash gate。未執行 Codex CLI、OpenAI API、正式 candidate-test 或模型評分。

## 小型使用者研究（有條件）
3–5 位符合英文能力的成年移工、20–30 分鐘/人；同意、可撤回、匿名虛構情境；兩難度相近題組，交錯分派一般翻譯 vs 本工具。記錄找到原文、固定基本薪/伙食費/45,000 是否保證等問題的答對數與完成時間、理解一致與不足是否等於安全、信心及困難。只有教師/學生試用時標 proxy usability；無人則功能走查，未驗證目標使用者。禁止 AI 扮演真人研究或生成假訪談。將觀察與技術指標分開，按實際人數/情境報告。

## 交付證據表（初始化全部未完成）
- dataset manifest、annotation handbook、獨立 A/B 與 adjudicated gold、split/hash：待產生及人核
- V0/V1/V2 raw outputs、run manifests、metrics、confusion、error analysis：待實際執行
- demo golden fixture 與操作測試：待實作（不計入主盲測）
- 使用者研究：待招募/審閱/同意；可降級
- 真實成對資料：未取得；不可宣稱具真實泛化證據
