# 教學版下載與啟動

從 [v1.0.0 發行頁](https://github.com/Sutdents-Project-Hub/MigrantContract_AI/releases/tag/v1.0.0) 的 Assets 選一個檔案。GitHub 附的 Source code 是給開發者的原始碼，學生無須下載。

| 電腦 | 下載檔案 | 第一次操作 |
|---|---|---|
| Windows 10／11 x64 | `MigrantContract-Windows-x64.exe` | 下載完成後雙擊 |
| Mac，Apple 晶片 | `MigrantContract-macOS-arm64.dmg` | 開啟映像檔，將 App 拖到「應用程式」，再開啟 App |
| Mac，Intel 處理器 | `MigrantContract-macOS-x64.dmg` | 操作同上，可在「關於這台 Mac」查晶片或處理器 |
| Linux x64 | `MigrantContract-Linux-x64` | 在檔案屬性允許執行，或在下載目錄執行下方指令 |

```sh
chmod +x MigrantContract-Linux-x64
./MigrantContract-Linux-x64
```

適用有圖形桌面、預設瀏覽器的電腦。Linux 以 Ubuntu 22.04 x64 為建置基準。其他發行版、舊版系統和校管電腦請先在課前測試。程式沒有 Windows 發行者簽章或 Apple Developer ID 公證，可能出現安全提示或被擋。只從上方專案下載，可用發行頁的 SHA256SUMS.txt 核對檔案。若遇到學校裝置限制，請資訊老師協助或使用教師展示機，不要關閉系統防護。

若 Mac 顯示無法驗證開發者，先核對來源與檔案完整性。確認校方允許使用後，依 [Apple 官方指引](https://support.apple.com/zh-tw/102445)處理該 App 的開啟提示。若提示有害或檔案損毀，請停止使用。

## 第一分鐘

1. 等預設瀏覽器開啟本機頁面。網址從 `http://127.0.0.1:` 開始，埠號由系統分配。不要用同學的網址或上次的書籤。
2. 切換繁體中文，按「看範例」與「開始比對」。核對標準案例的底薪差額 −1,000 元，按「查看原文與問題」回查兩邊原句。
3. 課堂改字請使用本機規則。要看之前 AI 如何抽取，改選「已封存 AI 回放」下的案例。三組回放只適用於原範例，沒有新推論。
4. 下課按「結束程式」再確認。誤關最後一個分頁時，可立即還原分頁，或等約 6 秒讓程式退出後再開啟。若瀏覽器未能建立分頁連線，最後一次操作約五分鐘後自動退出。若電腦休眠或分頁長時間被暫停，畫面失去連線時請重開程式。要保留問題清單，先自行下載。

## 老師選用 OpenAI

學生不需要帳號、API 金鑰、Docker、Python 或 Node.js。課堂只用公開虛構案例，不上傳真實契約。需要即時抽取時，在自己的電腦操作，請先停止投影再輸入金鑰。

1. 按「OpenAI 設定」。預設選 [GPT-5.4 mini](https://developers.openai.com/api/docs/models/gpt-5.4-mini)，也可選 [GPT-5.4](https://developers.openai.com/api/docs/models/gpt-5.4) 或與歷史封存同名的 [GPT-6.2 Sol](https://developers.openai.com/api/docs/models/gpt-6.2-sol)。可用權限與費用依自己的 API 專案而定。
2. 輸入自己的完整 API 金鑰，按「設定金鑰」。此時只檢查格式，不會送出測試請求，也不會自動啟用雲端。
3. 進入「比對文件」，選「雲端 AI + 規則」並確認同意。核對文件後開始比對才會呼叫 OpenAI，可能產生費用。另選模型直接判讀對照會多一個請求。若權限不足或連線失敗，可切回本機規則。
4. 用完按「清除金鑰」或「結束程式」。重新整理後需重新設定。正在執行中的請求不會因撤銷而撤回。不要把金鑰放進文件、截圖、訊息或版本庫。

以上步驟適用於已發行版。使用 12 月 16 日改版原始碼重新建置時，沒有金鑰預選本機，設定金鑰後預選雲端，僅在確認頁手動同意並開始比對才送出。回放改由「進階設定」載入，範例卡只填文件和設定。課堂操作可跟著[示範影片](../output/video/demo.mp4)練習，講義、圖卡和練習題沿用原版。

## 開發與回復

- 按根目錄 README 安裝 web 依賴並從根目錄執行 `node infra/portable/export.mjs`。在 backend 以 Python 3.12 執行 `uv sync --frozen --no-dev`，再執行 `uv run --frozen --no-sync --with pyinstaller==6.22.3 python ../infra/portable/package.py`。建議使用全新工作區。開發環境需要測試工具時再執行 `uv sync --frozen`。
- [GitHub Actions](../.github/workflows/portable.yml) 分別在四種環境建置，用實際執行檔跑 `--check`，通過才保留成品。只給工作流程讀取權。發布時核對 main 的確切提交、四個成品及 SHA-256。發行號與比較規則版本 p0.9.1 分開記錄。
- [PyInstaller](https://pyinstaller.org/en/stable/license.html) 封裝 Python 與相依套件。圖示衍生自專案 `web/src/app/icon.svg`。執行時可於本機網址的 `/python-licenses.txt` 和 `/frontend-licenses.txt` 查閱相依套件聲明。
- 無資料庫遷移。關閉程式後即可移除本機應用程式或執行檔。需要回復展示時可用原有離線展示指令。自行下載的問題清單須另外保管。
