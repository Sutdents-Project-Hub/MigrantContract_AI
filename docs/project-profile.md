# 學生專案 Profile

## 基本資訊

- Project name：MigrantContract_AI｜跨國移工合約比對助手
- Repository name：`MigrantContract_AI`
- Project slug：`migrantcontract-ai`
- Local Docker Compose project：`migrantcontract_ai`
- Stage：`competition`（已晉級，決賽操作與限制見[競賽文件](competition.md#決賽現場)）
- Product type：`web`
- Bootstrap mode：`executable`
- Distribution：本機瀏覽器工作台另有[可攜教學版](portable.md)，封裝工具在 `infra/portable/`。

- Deployment：已部署為 Vercel 正式站，整站密碼保護，設定見 [Vercel Services 設定](deployment.md)
- Team collaboration：`true`
- Technology policy：未指定時採公司技術基線
- Structure exception：無；使用固定 component root

## 摘要

以可追溯的中英雙邊證據與確定性比較規則，協助能讀英文的臺灣製造業移工於簽約前核對招募承諾與契約記載。

## 元件

- `web`：path=`web`，kind=`web`，framework=`Next.js`，package_manager=`pnpm`，quality=lint, typecheck, test, build，technology_source=`specified`
- `backend`：path=`backend`，kind=`backend`，framework=`FastAPI`，package_manager=`uv`，quality=lint, typecheck, test，technology_source=`specified`

## 功能領域

- 中英雙文件貼上與 UTF-8 TXT、範圍確認、原文段落定位
- 五個主題的原子主張抽取、證據驗證、配對與條件分期
- 五態確定性核對、雙語說明與可下載問題清單
- V0/V1/V2 公平對照、作者草稿／AI／人工參考答案、錯誤分析與可重現評測

## 專案限制

- P0 限臺灣製造業、中英文字；不實作 OCR、法律效力判斷、實領薪資預測或自動申訴
- 已建立可執行的本機 P0，並部署為受整站密碼保護的 Vercel 正式站
- 原文不得進公開 Git、日誌或未經同意的外部 API；展示只用虛構或合法去識別資料
- 競賽禁止中國或中資來源的相關 AI 模型、訓練／推論介接；逐項查核
- 不得偽造實驗、人工標註、參與者與學生貢獻；公開 AI 協作方式

## 關注事項

- ai
- external-api
- personal-data
- uploads

## 假設

- Next.js + TypeScript + pnpm 採公司預設；Python FastAPI + uv 為研究引擎例外，便於 Decimal、Pydantic、pytest 與離線評測共用，避免兩套判定邏輯
- P0 不需微調、向量資料庫、登入、持久資料庫或多代理；只開兩個必要元件
- 本機工作台已建立。正式 OpenAI 帳號、模型版本、預算與上線授權待確認
- 規格按 2026-11-27 原始研究計畫與官網建立，實際執行命令及結果見實作路線圖

## 未決定事項

- 確切 LLM snapshot、提供者資料處理條款與競賽適用性
- 雙語獨立標註者、真實配對與成年目標使用者是否可取得
- 高中職獨立權重與外部 AI 開發指導邊界須向主辦確認
- 是否需要對外部署及資料權限、著作授權；未核准前不公開
