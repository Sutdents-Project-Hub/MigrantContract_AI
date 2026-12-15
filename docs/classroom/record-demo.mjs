/**
 * 重錄教學版工作台（macOS，Node 24、Python 3.12、ffmpeg 含 libx264）。
 * 依 README 安裝 web、backend 依賴後，從專案根目錄執行
 *   (cd web && pnpm exec playwright install chromium)
 *   node infra/portable/export.mjs
 *   node docs/classroom/record-demo.mjs
 * 只啟動這份原始碼的桌面模式，產出並替換 output/video/demo.mp4。
 * 若使用其他已安裝好依賴的 Python 3.12，可用 DEMO_PYTHON 指定執行檔。
 * 只使用內建虛構案例。字幕與提示框只在錄影分頁中出現。
 */
import assert from "node:assert/strict";
import { execFileSync, spawn } from "node:child_process";
import { once } from "node:events";
import { copyFileSync, mkdirSync, mkdtempSync, rmSync, statSync } from "node:fs";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("../../", import.meta.url));
const { chromium } = createRequire(join(root, "web/package.json"))("@playwright/test");
const viewport = { width: 1280, height: 800 };

function installGuide() {
  const style = document.createElement("style");
  style.textContent = `
    body { padding-bottom: 86px }
    [data-point] { outline: 3px solid #e37319 !important; outline-offset: 2px; border-radius: 5px }
    #guide, #pointer, #ring { position: fixed; z-index: 100000; pointer-events: none }
    #guide {
      inset: auto 0 0; height: 72px; background: #10284b; color: white;
      display: flex; align-items: center; padding: 0 48px; gap: 26px;
      white-space: nowrap; font: 600 25px/1.4 "PingFang TC", sans-serif;
    }
    #guide b {
      color: #9debe0; font: 600 20px/1.5 "PingFang TC", sans-serif;
      padding-right: 26px; border-right: 1px solid #6f839b;
    }
    #pointer, #ring { top: 0; left: 0; opacity: 0 }
    #pointer { filter: drop-shadow(0 1px 2px #17202c88); transition: transform .48s ease, opacity .15s }
    #ring { border: 4px solid #ed7412; width: 56px; height: 56px; border-radius: 50% }
  `;
  document.head.append(style);
  const layer = document.createElement("div");
  layer.setAttribute("aria-hidden", "true");
  layer.innerHTML = `
    <div id="guide"><b></b><span></span></div>
    <div id="ring"></div>
    <svg id="pointer" width="30" height="36" viewBox="0 0 30 36">
      <path d="M2 2L4 29L11 22L17 34L23 31L17 20L28 19Z"
        fill="#132947" stroke="white" stroke-width="2.5" stroke-linejoin="round"/>
    </svg>`;
  document.body.append(layer);
}

async function demonstrate(page) {
  const locate = selector => page.locator(selector);
  const button = name => page.getByRole("button", { name, exact: true });
  const wait = ms => page.waitForTimeout(ms);
  const start = Date.now();
  async function caption(sheet, line) {
    console.log(((Date.now() - start) / 1000).toFixed(1), line);
    await page.evaluate(({sheet, line}) => {
      document.querySelectorAll("[data-point]").forEach(el => el.removeAttribute("data-point"));
      document.querySelector("#pointer").style.opacity = 0;
      const guide = document.querySelector("#guide");
      guide.querySelector("b").textContent = "對照講義第 " + sheet + " 頁";
      guide.querySelector("span").textContent = line;
      if (guide.scrollWidth > innerWidth) throw Error("字幕超出畫面");
    }, {sheet, line});
  }
  async function frame(target, top = 80) {
    await target.evaluate((el, top) => {
      scrollBy({top: el.getBoundingClientRect().top - top, behavior: "smooth"});
    }, top);
    await wait(1100);
  }
  async function highlight(target) {
    await target.evaluate(el => {
      const rect = el.getBoundingClientRect();
      if (rect.top < 4 || rect.bottom > 723) throw Error("提示框超出畫面：" + el.className);
      el.setAttribute("data-point", "");
    });
  }
  async function show(sheet, line, target, ms = 5500) {
    await caption(sheet, line);
    await highlight(target);
    await wait(ms);
  }
  async function click(target, xRatio = 0.5) {
    const box = await target.boundingBox();
    assert(box && box.y >= 0 && box.y + box.height <= 725, "按鈕未完整入鏡：" + target);
    const x = box.x + box.width * xRatio;
    const y = box.y + box.height / 2;
    await page.mouse.move(x, y);
    await page.evaluate(({x, y}) => {
      const cursor = document.querySelector("#pointer");
      cursor.style.transform = "translate(" + (x - 2) + "px," + (y - 2) + "px)";
      cursor.style.opacity = 1;
    }, {x, y});
    await wait(840);
    await page.evaluate(({x, y}) => {
      const ring = document.querySelector("#ring");
      ring.style.left = x - 28 + "px";
      ring.style.top = y - 28 + "px";
      ring.animate([{opacity:1, transform:"scale(.35)"}, {opacity:0, transform:"scale(1.6)"}],
        {duration:750, easing:"ease-out"});
    }, {x, y});
    await wait(240);
    await page.mouse.click(x, y);
    await wait(950);
  }
  async function press(sheet, line, target, xRatio) {
    await caption(sheet, line);
    await highlight(target);
    await wait(2900);
    await click(target, xRatio);
  }
  const preview = id => locate(".preview-line").filter({hasText:id});
  const run = locate(".preview-runbar .button-primary");
  const delta = locate(".priority-delta");
  const cards = locate(".finding-card");
  const first = cards.first();
  const jump = locate(".next-question button");
  const switcher = locate(".result-tools summary");
  const phased = "分期條件與試用期";

  await press("02", "開啟工作台，按右上角「繁中」切換語言。", locate(".locale-switch"));
  await press("02", "按「看範例」，載入虛構的「標準綜合案例」。", button("看範例"));
  await show("02", "確認文件內容，左邊 A 是招募訊息，右邊 C 是契約。", locate(".preview-docs"));
  await show("02", "先看 A01 的保證底薪，再找 A02 含加班的可能總收入。", preview("A01"), 3100);
  await highlight(preview("A02"));
  await wait(3200);
  await show("02", "契約要連著讀，C01 寫整月條件，C02 才寫底薪。", preview("C01"), 2200);
  await highlight(preview("C02"));
  await wait(3600);
  await frame(locate(".preview-docs"), 90);
  await press("03", "確認左下方是「本機規則（建議）」，按「開始比對」。", run);
  assert.match(await delta.innerText(), /-1,000/);
  await show("01", "看「先問這一項」，契約的每月底薪比招募少 1,000 元。", locate(".next-question"), 6200);
  await press("04", "按「查看原文與問題」，找出支持這筆差額的原句。", jump);
  await show("04", "對照黃色引文，招募 A01 對應契約 C01、C02。", first.locator(".evidence-grid"));
  await show("06", "用契約減招募，33,000 − 34,000 ＝ −1,000 元。", first.locator(".calculation-box"), 6000);
  await press("04", "展開「查看判斷過程」，核對兩邊的計算條件。", first.locator("summary"), .07);
  const decision = first.locator(".decision");
  await frame(decision, 105);
  await show("04", "看「稅別」，兩邊都是稅前底薪，也都不含加班費。", decision.locator("tr").filter({hasText:"稅別"}));
  await show("06", "再看「適用條件」，兩邊都以整月工作計，才能相減。", decision.locator("tr").filter({hasText:"以整月工作計"}));
  await click(decision.locator("summary"), .07);
  await frame(locate(".results-toolbar"), 45);
  await show("05", "往下看六列結果，第一列底薪金額不同，屬於可比差異。", first.locator(".finding-head"));

  const rows = [
    ["不可直接比較", "總收入要看加班機會和時數，兩邊不可直接比較。"],
    ["可比差異", "住宿一邊寫免費，另一邊每月扣 1,500 元，也有可比差異。"],
    ["僅單邊載明", "只有契約 C05 提到伙食費，所以是「僅單邊載明」。"],
    ["一致", "例假休息都是每七日一天，這一項一致。"],
    ["資訊不足／文字不清", "特休天數只看見方框，這一列是「資訊不足／文字不清」。"],
  ];
  assert.equal(await cards.count(), 6);
  for (const [index, [state, line]] of rows.entries()) {
    const card = cards.nth(index + 1);
    const pill = card.locator(".finding-head .status-pill");
    assert.equal(await pill.innerText(), state);
    await caption("05", line);
    await frame(card, 115);
    await highlight(pill);
    await wait(5300);
  }
  const download = page.waitForEvent("download");
  await press("03", "按「下載核對問題」，把中英雙語問題清單帶走。", button("下載核對問題"));
  assert.equal(await (await download).failure(), null);
  await press("09", "按「修改文件」，這次只改一個數字。", locate(".results-actions").getByText("修改文件"));
  const ad = page.getByRole("textbox", {name:"招募訊息", exact:true});
  const contract = page.getByRole("textbox", {name:"契約", exact:true});
  const original = await ad.inputValue();
  const terms = await contract.inputValue();
  assert(original.split("\n")[1].includes("45,000"));
  await frame(ad, 155);
  await caption("09", "選取招募第二行 A02 的 45,000，保留第一行底薪。");
  await ad.evaluate(el => {
    el.focus();
    const start = el.value.indexOf("45,000");
    el.setSelectionRange(start, start + 6);
  });
  await wait(4500);
  await caption("09", "把可能總收入改成 60,000 元，底薪差額會跟著變嗎？");
  await page.keyboard.type("60,000", {delay:180});
  assert.equal(await ad.inputValue(), original.replace("45,000", "60,000"));
  assert.equal(await contract.inputValue(), terms);
  await wait(5100);
  await frame(button("檢查文件"), 550);
  await press("09", "保留本機規則，按「檢查文件」回到預覽。", button("檢查文件"));
  assert.match(await preview("A02").innerText(), /60,000/);
  await show("09", "確認只有 A02 改成 60,000，A01 仍是 34,000 元。", preview("A02"));
  await frame(locate(".preview-docs"), 90);
  await press("09", "再按「開始比對」，看最上方的基本薪資。", run);
  assert.match(await delta.innerText(), /-1,000/);
  await show("09", "A02 改成 60,000 元後，底薪差額仍是 −1,000 元。", delta, 6500);
  await press("07", "按「切換案例」，這次要分月份核對住宿費。", switcher, .05);
  await press("07", "在「虛構案例」選「分期條件與試用期」。", button(phased));
  await show("07", "招募 A02 承諾全期免費，契約 C02、C03 把住宿分成兩段。", locate(".preview-docs"), 6000);
  await press("07", "先用本機規則，按「開始比對」。", run);
  await press("07", "優先問題變成住宿，按「查看原文與問題」。", jump);
  const lodging = cards.nth(1);
  const periods = lodging.locator(".segment-item");
  assert.match(await periods.first().innerText(), /第 1 月.*第 3 月\s+一致/);
  assert.match(await periods.last().innerText(), /第 4 月.*持續\s+可比差異/);
  await show("07", "先看左邊，第 1 至 3 月兩邊都免費，判為一致。", periods.first(), 5700);
  await show("07", "第 4 月起契約每月扣 2,000 元，和免費承諾有可比差異。", periods.last(), 6500);
  await frame(switcher, 130);
  await press("03", "再按「切換案例」，換一種方式讀同一份文件。", switcher, .05);
  await press("03", "這次在「AI 回放（離線）」選「分期條件與試用期」。", locate(".result-tools .replay-chip").filter({hasText:phased}));
  assert(await locate(".baseline-option input").isChecked());
  await show("10", "保留「顯示封存的模型直接判讀（V0）」，稍後左右對照。", locate(".baseline-option"));
  await press("03", "按「開始比對」，重新核對先前 AI 找到的條款。", run);
  await press("03", "展開「查看這次比對的方法」，確認這次用的是封存回放。", locate(".method-row summary"));
  await show("03", "這裡列出封存模型和規則版本，這次沒有呼叫模型。", locate(".run-meta"));
  await press("07", "按「查看原文與問題」，再看一次住宿列。", jump);
  assert.match(await lodging.innerText(), /資訊不足／文字不清/);
  await show("07", "這次住宿退回「資訊不足／文字不清」，先看右邊的引文。", lodging.locator(".finding-head"), 6100);
  await show("07", "C05 寫「餐宿合計另計」，要追問住宿費會不會重複收。", lodging.locator(".clause-quote").filter({hasText:"C05"}), 6100);
  await caption("10", "往下看「同一模型直接判讀（V0）vs 本系統」，找住宿列。");
  await frame(locate(".baseline-panel"), 36);
  const columns = locate(".baseline-topic.differs .baseline-columns > div");
  await highlight(locate(".baseline-topic.differs h3"));
  await wait(4700);
  await show("10", "左邊 V0 直接判讀住宿費，列出一致和可比差異。", columns.first(), 5600);
  await show("10", "右邊 V2 核對原文和條件後，住宿費與餐宿合計都要再確認。", columns.last(), 6100);
  await frame(locate(".result-summary"), 190);
  await caption("03", "本機規則直接讀文字，離線回放重用先前的 AI 抽取結果。");
  await wait(6400);
  await show("01", "帶著問題回查原文，工具不判斷合法性、不預測實領薪資。", locate(".result-summary > p"), 6600);
}

async function record(folder) {
  const python = process.env.DEMO_PYTHON || join(root, "backend/.venv/bin/python");
  const service = spawn(python, ["-B", "backend/portable.py", "--no-browser"],
    {cwd:root, stdio:["ignore", "pipe", "inherit"]});
  let browser;
  try {
    const [data] = await Promise.race([
      once(service.stdout, "data"),
      once(service, "exit").then(() => { throw Error("桌面模式未啟動，請先建置介面"); }),
    ]);
    const origin = String(data).trim();
    assert.match(origin, /^http:\/\/127\.0\.0\.1:\d+$/);
    browser = await chromium.launch();
    const context = await browser.newContext({viewport, recordVideo:{dir:folder, size:viewport}});
    await context.route("**/*", route => {
      const request = route.request();
      const url = new URL(request.url());
      if (url.origin !== origin || url.pathname === "/api/desktop-session") return route.abort();
      if (request.method() === "POST" && !["local", "fixture_replay"].includes(request.postDataJSON().mode))
        return route.abort();
      return route.continue();
    });
    const page = await context.newPage();
    page.setDefaultTimeout(8000);
    await page.goto(origin);
    await page.locator(".replay-chip").first().waitFor();
    await page.locator(".desktop-tools").waitFor();
    await page.evaluate(installGuide);
    await demonstrate(page);
    await context.close();
    return await page.video().path();
  } finally {
    await browser?.close();
    service.kill();
  }
}

const folder = mkdtempSync(join(tmpdir(), "classroom-"));
try {
  const input = await record(folder);
  const mp4 = join(folder, "demo.mp4");
  execFileSync("ffmpeg", ["-loglevel", "error", "-ss", "0.4", "-i", input, "-an", "-c:v", "libx264",
    "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-movflags", "+faststart", mp4]);
  assert(statSync(mp4).size <= 20_000_000, "影片超過 20 MB");
  mkdirSync(join(root, "output/video"), {recursive:true});
  copyFileSync(mp4, join(root, "output/video/demo.mp4"));
} finally {
  rmSync(folder, {recursive:true, force:true});
}
