# UI／UX 及展示規格

## 設計定位
不是法律判決工具，而是「簽約前核對工作台」。英文預設、繁體中文可切換；行動版優先、英文字句清晰，保留中文契約原文及機器翻譯狀態。設計使用低刺激、可信賴的中性色＋藍綠識別色，差異用琥珀色及文字、不以大紅大綠暗示違法/安全。遵循 WCAG 2.2 AA 作為目標，字體大小、鍵盤、focus、語意標籤、顏色對比、觸控區域、讀屏測試；不冒稱已符合認證。

## 頁面與狀態
1. Landing：主張「Check the promises before you sign」／簽約前，核對承諾；短說明與英文主要 CTA Compare documents、Try an example；範圍/非法律意見/雲端處理說明可見。
2. Compare：兩欄或手機堆疊 advertisement/contract；Paste / TXT file（無 OCR 按鈕），語言、日期 optional、full/excerpt、附件缺失與標記模糊字；即時字數、大小與 UTF-8 錯誤。選擇五 topics（全選），確認同一職缺與外部 API 同意才啟動。可清除，不用登入。
3. Preview：兩份原文可折疊段落，指明核對範圍、缺頁/模糊，允許回編；節錄不聲稱整份契約。
4. Processing：階段文字（reading/extracting/checking/compare）；若無可靠進度，不用假百分比；取消時清除/不再呈現回傳，避免重複請求。429、timeout、provider unavailable、invalid extraction 均給明確重試/返回/範例回放，不將錯誤當一致。
5. Results：文檔範圍、run mode 與模型/規則版本；五態的數量與文字 legend、topic filter，預設完整所有 rows。每列主張、兩側原文摘錄、理由、相同/不同比較基礎、適用子期間、允許差額、具體問題；按 View source 展開前後段落和完整原文，highlight 正確 span。手機先上方招募、下方契約；固定標籤，避免水平捲動。原文文字不能被翻譯覆蓋，機器翻譯註明未人核，展示已核譯文才能標 human reviewed。所有五態可用文字辨識，不能只靠顏色。
6. Checklist：問題依 topic、原文位置、條件與 scope；下載純文字（UTF-8）及列印友好頁；無需送第三方 PDF API。避免「確認安全」或「建議簽約」CTA；提供官方求助資訊（核實後）、下載、回原文、修改輸入、清除。

### 核心狀態文案
- Matches：The provided statements match for this item. 不代表安全或合法。
- Comparable difference：The statements differ on the same basis. Please confirm [condition/value].
- Not directly comparable：These describe different conditions or types of income. Do not subtract the amounts.
- Stated on one side only：Found only in [document] within the text provided.
- Not enough information / Unclear text：Cannot verify this item; [missing information]. 不同原因各自顯示。

### 主要驗收場景
虛構 demo 六列，包含基本月薪少 1,000、總收入不可比、住宿扣款、契約獨有伙食、休息一致、特休模糊。輸入 A/C、切換英/中、查看全期/分期、定位跨段引用、下載提問單；任何 API 中斷時可選標明 saved replay，不冒充 live。手機 360px、平板、桌面、鍵盤與讀屏檢查；過長 TXT、不正確編碼、empty、附件缺失、混幣別、刷新/清除、API 429/timeout、惡意 HTML/指令於各層驗證。展示影片全程使用 synthetic data，不顯示真人合約。

## 本機工作台

介面依序顯示輸入、文件預覽、處理、結果及錯誤。無 API 金鑰時，範例仍以即時本機運算取得結果。結果列可回到來源段落及鄰近原文。英文及繁體中文說明使用固定模板，保留比較基礎、限制和核對問題，金額由後端輸出。

展示建議在正式建置下開啟本機工作台，使用同一版本完成全部操作。瀏覽器測試與裝置限制記錄在實作路線圖。無實際目標使用者觀察或完整的輔助技術稽核時，作品說明保留這兩項邊界。
