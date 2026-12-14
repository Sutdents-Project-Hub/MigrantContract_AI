# 來源與證據登錄（2026-11-27）

## 原始專題構想
使用者上傳「2026全國AI專題創意競賽_跨國移工合約比對助手_完整計畫.md」v1.0；完整檔本機 private/original-research-plan.md，SHA-256：92f9dd21da0558a0125201624b955efa33cd31bdcd3ff78a311ef88e7cbc2ef4；73,890 bytes／692 行。該檔為私有參考，包含合成案例，已 Git 忽略。規格來源第 1–19 節；本文保留來源連結，不假裝已再次下載每個原始文獻。

## 問題背景、現有方法與資料（原計畫 S1–S11）
| ID | 來源 | 用途與限制 |
|---|---|---|
| S1 | https://www.ilo.org/resource/ilos-2016-general-principles-and-operational-guidelines-fair-recruitment | 公平招募、可理解契約與避免契約替換；非本系統效益證明 |
| S2 | https://publications.iom.int/system/files/pdf/IRIS-Handbook-Ch-4-Inter-State-cooperation.pdf | IRIS 跨國合作、標準契約，非臺灣現行法律依據 |
| S3 | https://fw.wda.gov.tw/wda-employer/home/foreign-worker-affairs/index/2c95efb38430b589018431be219f0612?locale=zh | WDA 契約與工資切結書定位 |
| S4 | https://www.wda.gov.tw/News_Content.aspx?n=66&s=11114 | WDA 多語切結書；原計畫記 2022 修正 |
| S5 | https://meco-labor.org.tw/download.php | MECO 廠工契約/需求書，模板不是實際廣告 |
| S6 | https://www.legalontech.com/review | 商用多語審閱已有，不宣稱全球首創 |
| S7 | https://www.legalontech.com/post/chatgpt-for-contracts-foundational-models-vs-lawyer-trained-ai | 既有比較功能，不以宣傳效率當基線 |
| S8 | https://aclanthology.org/2021.findings-emnlp.164/ | ContractNLI (2021) 契約推論與 evidence spans，607 份標註契約；不是本案跨語真實資料 |
| S9 | https://fw.wda.gov.tw/wda-employer/home/file/2c95efb39d981afa019d994c0e5d0429 | 多語簽約宣導，區分產業/家事 |
| S10 | https://meco-labor.org.tw/Forms/LBR%2003-C-IW%28new%29.docx | 中英空白 DOCX，原計畫已讀，修訂日期不明，非現行法律保證 |
| S11 | https://meco-labor.org.tw/Forms/LBR%2002-B-MR2.pdf | 人力需求書，非實際面向移工廣告 |

本次重新核對競賽官網與校方公告： https://phpweb4.nutn.edu.tw/ilt/wordpress/?page_id=4308 與 https://management.nutn.edu.tw/news-view_707.html 。模型候選查核入口 https://platform.openai.com/docs/models 與 https://platform.openai.com/pricing（不要硬選 deprecated ID）。

## 實作階段登錄模板
source_id、URL、downloaded_at、visible_version_date、sha256、license/terms URL、permission/redistribution、data_type、family_id、provenance、reviewer、notes。未標明版本、來源不明、授權不明需保留 unknown，不能自行補造。實際下載後記真值；未核可再散布則只保留來源資訊。研究假設、預算與設計門檻屬原計畫或工程選擇，不是文獻成果。

## P0 實作查核（2026-11-27）

| 來源 | 實際查核與使用 |
|---|---|
| [競賽官網與 FAQ](https://phpweb4.nutn.edu.tw/ilt/wordpress/?page_id=4308) | 核對 2026-12-01 23:59:59、高中組統一評選、AI 及三方素材揭露、模型介接來源限制。 |
| [勞發署多語工資切結書](https://www.wda.gov.tw/News_Content.aspx?n=66&s=11114) | 核對公開中英表單頁，僅作欄位背景。 |
| [1955 外國人勞動權益網](https://fw.wda.gov.tw/wda-employer/home/file/2c95efb3a0fa9fe101a0fb88a4780619) | 工作台的政府人員協助入口。 |
| [MECO 文件索引](https://meco-labor.org.tw/download.php) | 重新查核廠工勞動契約與人力需求表欄位來源。檔案原件僅在查核期間存於暫存位置。 |
| [GPT-6.2 Sol](https://developers.openai.com/api/docs/models/gpt-6.2-sol) · [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs) | 查核 Responses 結構化輸出支援。Codex CLI 僅用於本案工程案例，正式 API 帳號和提交版本待團隊確認。 |
| [Next.js](https://nextjs.org/docs/app/getting-started/installation) · [FastAPI](https://fastapi.tiangolo.com/tutorial/first-steps/) · [uv](https://docs.astral.sh/uv/guides/projects/) | 官方啟動指令和相容性依據。依賴固定於元件 lockfile。 |
| [axe-core](https://github.com/dequelabs/axe-core) · [@axe-core/playwright](https://github.com/dequelabs/axe-core-npm) | 2026-11-30 加入前端開發依賴，僅在測試中掃描 WCAG 自動規則；MPL-2.0，不隨產品散布。 |
| [Docker 官方 python 映像](https://hub.docker.com/_/python) · [Docker 官方 node 映像](https://hub.docker.com/_/node) · [uv Docker 整合](https://docs.astral.sh/uv/guides/integration/docker/) | 2026-11-30 本機容器的基礎映像：`python:3.12-slim`、`node:24-slim`、`ghcr.io/astral-sh/uv:0.13.10`。只用於本機建置，不再散布映像。 |

重新下載空白公開表單以確認檔案和雜湊。再散布許可未確認，研究語料保持自製案例。

- S10 廠工契約 DOCX。SHA-256 67727724b322b37fd70c5a3ab1e890b5a953a4e6dfd2aa16feeb72af81570cf2。
- S11 人力需求書一頁 PDF。SHA-256 25f21791ba8939e38126308c66554ee3d48ec34fb9acb5ae7a58e46534123420。

## 競賽規則複核（2026-11-28）

已下載競賽官網 HTML，查核最新公告、參賽資格、FAQ、動態評審資料與高中職組獎勵。四份報名用 Word 範本及主辦海報也已核對。來源、查核日期及頁面雜湊見[簡章與評審資料](competition-rules-2026.md)。

## 競賽優化查核（2026-11-28）

- 官方 GPT-6.2 Sol 頁列 `gpt-6.2-sol` 並支援 Responses 及結構化輸出，頁面未列日期快照 ID。Codex 封存的請求標籤與正式 Responses API 的回傳型號各自記錄。參賽隊伍的帳號存取、計費與服務回傳待確認。[OpenAI 模型頁](https://developers.openai.com/api/docs/models/gpt-6.2-sol)
- 第三方比較按公開用途整理。Google Translate 支援文件翻譯。LegalOn 提供法務審閱、翻譯及修改工作流程。ContractNLI 的論文任務是一份契約搭配多個假設，輸出三類推論與證據。這三項沒有在本案題組做同條件實驗。[Google Translate 說明](https://support.google.com/translate/answer/2534559?hl=en) · [LegalOn Review](https://www.legalontech.com/review) · [ContractNLI 原論文](https://aclanthology.org/2021.findings-emnlp.164/)

## 2026-12-13 公開教材辨識

Codex 只用下列公開文本的短節錄做離線工程查核。保留雙語段落，去除換頁、版面字與多餘換行，表格分欄。節錄、原 PDF 和真實文件均不放進 Git。這些歷史材料用於辨識測試，沒有用來決定現行合法金額或權利。輸入整理與 AI 參考標註見[評測紀錄](research-evaluation.md#教材與新題驗收)。

- [勞動力發展署中英切結書第 3 頁](https://fw.wda.gov.tw/wda-employer/home/download-file/2c95efb38f0c8d9a018f0f2ad8bf050b.pdf#page=3)取薪資及膳宿空白欄，另取保險與居留欄作負例。沒有套用私人資料。
- 勞動部[英文條文](https://laws.mol.gov.tw/Eng/PrintFLAWDAT0201.aspx?beginpos=4&id=FL014930)及中文[第 36 條](https://laws.mol.gov.tw/FLAW/PrintFLAWDOC01.aspx?flno=36&id=FL014930)、[第 38 條](https://laws.mol.gov.tw/FLAW/FLAWDOC01.aspx?flno=38&id=FL014930)取固定休息首句及特休標題、前五列。未測第六列累加或其他例外。
- [勞動力發展署 2021 年版移工在臺工作須知](https://fw.wda.gov.tw/wda-employer/home/download-file/2c95efb375ce7d0d0175e350695c4a18.pdf)取 PDF 頁序 12、18、72、76 的薪資、休息、特休及膳宿片段。PDF SHA-256 為 `90040b884c4df73ed54faf791de4315bd2494d698e971a2a1049076b64c356aa`。
