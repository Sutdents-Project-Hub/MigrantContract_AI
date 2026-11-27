# 系統架構與元件邊界

## 架構原則

- Repository 預設為單一 Git repository，只有根目錄可擁有 `.git/`。
- `web/`、`app/`、`cms/`、`backend/`、`worker/` 等 component 本身就是 framework root；manifest 與 lockfile 直接位於該目錄。
- 不建立 project-name 或 framework-name wrapper。跨 component 共用程式碼只有在至少兩個真實使用者存在時才放入 `packages/`。
- 未指定技術時採公司基線：Node.js 24 LTS、TypeScript、pnpm、Next.js、React Native with Expo、Payload CMS、NestJS 與 PostgreSQL。
- 學生因競賽、既有 starter、硬體、授權或團隊能力採不同技術時，以核准 Profile 記錄的選型為準。
- 本機 Docker Compose project 固定為 `migrantcontract_ai`。
- 主要 Compose 檔明確設定頂層 `name: migrantcontract_ai`，service 使用責任角色且原則上不設定 `container_name`。



## 已核准元件

- `web/`：Web 前端；framework=`Next.js`；package_manager=`pnpm`；technology_source=`specified`。
- `backend/`：後端／API；framework=`FastAPI`；package_manager=`uv`；technology_source=`specified`。

## 結構例外

無；使用公司固定 component root。

## 跨元件與信任邊界

- UI 可見性不是授權；秘密、資料庫、重要外部 API 與高風險操作由可信任的 backend／platform 邊界持有。
- 新增 component、改變 framework／runtime／package manager、移動責任或建立新的外部服務前，先更新本文件與 Profile 並取得批准。

## 專案限制

- P0 限臺灣製造業、中英文字；不實作 OCR、法律效力判斷、實領薪資預測或自動申訴
- 本次只做 scaffold 與規格，未安裝框架、不部署、不建立 GitHub remote
- 原文不得進公開 Git、日誌或未經同意的外部 API；展示只用虛構或合法去識別資料
- 競賽禁止中國或中資來源的相關 AI 模型、訓練／推論介接；逐項查核
- 不得偽造實驗、人工標註、參與者與學生貢獻；公開 AI 協作方式
