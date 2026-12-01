# 跨國移工合約比對助手：作品介紹影片 SPEC

GOAL:    評審看完知道這個工具解決什麼問題、怎麼操作、AI 在哪裡、實測結果與限制。
OUTPUT:  HyperFrames 1920×1080，30 fps，約 170 秒（2:50），無旁白，字幕＋綜藝字卡＋配樂＋操作音效。
LOOK:    與產品一致的「紙本文件」：紙白 #F6F5F2、墨色 #1B1D22、藍黑墨水 #2547B8（唯一強調）、螢光黃 #FFE58A（引文與重點）、
         五態色（藍／琥珀／紫／灰／紅）。標題 Noto Serif TC 700，介面字 Noto Sans TC 500–900，條文編號 JetBrains Mono。
         陰影 0 18px 48px rgba(27,29,34,.10)；卡片圓角 20；最小文字 28 px。
OBJECTS: 英文招募訊息與中文契約（紙卡＋條文編號＋螢光標記）、工作台真實錄影（2560×1440 擷取）、政府資料開放平臺原文截圖。
MOTION:  到位 expo.out 0.45–0.9 s；鏡頭 power2.inOut 0.5–0.9 s，最大 1.8×；字卡 back.out(2.2) 0.42 s 彈入；圈選以手繪線 0.55 s 畫出。
SHOTS:   intro 0–7.5 文件→片名／context 7.5–16.5 官方數字 87 萬＋來源／problem 16.5–31.5 全期免費 ≠ 第四個月起扣款／
         reveal 31.5–38.5 產品登場／phased 38.5–66.9 操作 6 步驟／states 66.9–76.9 五態長條／custom 76.9–100.7 自己貼文件（打字音效）／
         safety 100.7–113.6 藏在文件裡的指令／arch 113.6–127.6 AI 讀懂＋規則把關／replay 127.6–144.4 真實模型回放與直接問對照／
         results 144.4–159.4 實測數字（含限制）／outro 159.4–170.4 適用範圍、1955、片尾（隊名：跨語先鋒）。
BANNED:  暗色底、光暈粒子、漸層字、三卡並排、角落浮水印 logo、字幕持續漂移、把 AI 協作或操作者寫進畫面、未經來源的數字。
QA:      每段文字 ≥ 28 px 且不出現 1–2 字單獨成行；圈選對準目標；字卡停留 ≥ 0.5 s + 0.3 s／詞；音效對齊點擊與打字。

重建：`node tools/record-demo.cjs <工作台網址> assets/recordings`（需 Docker 版工作台）→ `python tools/gen-music.py facebook/musicgen-medium assets/audio/bed-raw.wav 190`
→ `node tools/build.mjs` → `npx hyperframes render`。音效來自 HyperFrames 內建 Pixabay 授權音效（assets/sfx/CREDITS.md）；字型為 OFL 授權的 Noto Sans/Serif TC。

## 2026-12-01 修訂
- 靜態頁內容垂直置中；架構圖方框改為依內容等高，內距一致。
- 圈選與字卡在畫面捲動或點擊前自動結束，不再停在已移走的位置。
- 產品截圖放大後與操作視窗完全重合（match cut）；操作段落加入視窗進出場與轉場音效。
- 配樂改為整首連續生成（偵測到無聲段落即重生該段），不再剪接；以動態等化平衡段落音量；在 168.26 s 的拍點收尾，配合低音重擊與殘響自然結束，不用淡出。
