// Records the workbench demo as crisp 30 fps clips with a smooth on-page cursor.
// Each clip writes <name>.mp4 plus <name>.events.json (clicks, typing, focus rects in 1920x1080 video pixels).
// Usage: NODE_PATH=<web/node_modules/.pnpm/playwright@x/node_modules> node record-demo.cjs <baseURL> <outDir> [clipName...]
const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");
const { execFileSync } = require("child_process");

const BASE = process.argv[2] || "http://127.0.0.1:3176";
const OUT = path.resolve(process.argv[3] || "assets/recordings");
const ONLY = process.argv.slice(4);
const VW = 1280, VH = 720, DSF = 2;        // capture 2560x1440, composited at 1920x1080
const TO_VIDEO = 1920 / VW;                // CSS px -> 1080p video px
fs.mkdirSync(OUT, { recursive: true });

const CURSOR_SCRIPT = `
(() => {
  if (window.__cursorInstalled) return; window.__cursorInstalled = true;
  const install = () => {
    const c = document.createElement('div');
    c.id = '__demo_cursor';
    c.innerHTML = '<svg width="26" height="30" viewBox="0 0 26 30"><path d="M3 2 L3 24 L9 18.5 L13 27.5 L17 25.8 L13 17 L21 17 Z" fill="#ffffff" stroke="#1B1D22" stroke-width="1.8" stroke-linejoin="round"/></svg>';
    Object.assign(c.style, {position:'fixed', left:'0px', top:'0px', zIndex:'2147483647', pointerEvents:'none',
      transform:'translate(' + (window.__cx||640) + 'px,' + (window.__cy||420) + 'px)', filter:'drop-shadow(0 2px 3px rgba(0,0,0,.28))',
      transformOrigin:'3px 2px'});
    document.documentElement.appendChild(c);
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', install); else install();
  window.__moveCursor = (x, y, ms) => new Promise((res) => {
    const el = document.getElementById('__demo_cursor');
    const sx = window.__cx ?? 640, sy = window.__cy ?? 420, t0 = performance.now();
    const ease = (t) => t < .5 ? 4*t*t*t : 1 - Math.pow(-2*t + 2, 3) / 2;
    const step = (now) => {
      const p = Math.min(1, (now - t0) / ms), e = ease(p);
      const cx = sx + (x - sx) * e, cy = sy + (y - sy) * e;
      window.__cx = cx; window.__cy = cy;
      if (el) el.style.transform = 'translate(' + cx + 'px,' + cy + 'px)';
      if (p < 1) requestAnimationFrame(step); else res();
    };
    requestAnimationFrame(step);
  });
  window.__pressCursor = () => {
    const el = document.getElementById('__demo_cursor'); if (!el) return;
    const svg = el.querySelector('svg'); svg.style.transition = 'transform 90ms ease'; svg.style.transform = 'scale(.82)';
    setTimeout(() => { svg.style.transform = 'scale(1)'; }, 130);
  };
  window.__smoothScroll = (y, ms) => new Promise((res) => {
    const sy = window.scrollY, t0 = performance.now();
    const ease = (t) => t < .5 ? 2*t*t : 1 - Math.pow(-2*t + 2, 2) / 2;
    const step = (now) => { const p = Math.min(1, (now - t0) / ms); window.scrollTo(0, sy + (y - sy) * ease(p)); if (p < 1) requestAnimationFrame(step); else res(); };
    requestAnimationFrame(step);
  });
})();`;

async function recordClip(browser, name, run) {
  const context = await browser.newContext({ viewport: { width: VW, height: VH }, deviceScaleFactor: DSF, acceptDownloads: true });
  await context.addInitScript(CURSOR_SCRIPT);
  const page = await context.newPage();
  const cdp = await context.newCDPSession(page);
  const dir = path.join(OUT, `${name}-frames`);
  fs.rmSync(dir, { recursive: true, force: true }); fs.mkdirSync(dir);
  const frames = [];
  const events = [];
  let t0 = null;
  const now = () => Date.now() / 1000 - t0;
  cdp.on("Page.screencastFrame", async ({ data, metadata, sessionId }) => {
    const file = path.join(dir, String(frames.length).padStart(5, "0") + ".jpg");
    fs.writeFileSync(file, Buffer.from(data, "base64"));
    frames.push({ file, ts: metadata.timestamp });
    try { await cdp.send("Page.screencastFrameAck", { sessionId }); } catch {}
  });
  const cursorPos = async () => page.evaluate(() => [window.__cx ?? 640, window.__cy ?? 420]);
  const toV = (r) => ({ x: Math.round(r.x * TO_VIDEO), y: Math.round(r.y * TO_VIDEO), w: Math.round(r.width * TO_VIDEO), h: Math.round(r.height * TO_VIDEO) });
  const api = {
    page,
    log: (type, extra = {}) => events.push({ t: +now().toFixed(3), type, ...extra }),
    wait: (ms) => page.waitForTimeout(ms),
    async move(target, ms = 650, dx = 0, dy = 0) {
      const box = typeof target === "string" ? await page.locator(target).first().boundingBox() : await target.boundingBox();
      const x = box.x + box.width / 2 + dx, y = box.y + box.height / 2 + dy;
      await page.evaluate(([x, y, ms]) => window.__moveCursor(x, y, ms), [x, y, ms]);
      return { x, y };
    },
    async click(target, opts = {}) {
      const loc = typeof target === "string" ? page.locator(target).first() : target;
      await loc.scrollIntoViewIfNeeded();
      const { x, y } = await api.move(loc, opts.ms ?? 650, opts.dx ?? 0, opts.dy ?? 0);
      await page.waitForTimeout(opts.pause ?? 180);
      await page.evaluate(() => window.__pressCursor());
      api.log("click", { x: Math.round(x * TO_VIDEO), y: Math.round(y * TO_VIDEO), label: opts.label || "" });
      await page.mouse.click(x, y);
      await page.waitForTimeout(opts.after ?? 350);
    },
    async type(target, text, delay = 38) {
      await api.click(target, { label: "focus-field" });
      const [cx, cy] = await cursorPos();
      api.log("type-start", { x: Math.round(cx * TO_VIDEO), y: Math.round(cy * TO_VIDEO), chars: [...text].length });
      await page.keyboard.type(text, { delay });
      api.log("type-end");
    },
    async scrollTo(target, offset = 120, ms = 900) {
      const loc = typeof target === "number" ? null : typeof target === "string" ? page.locator(target).first() : target;
      const y = loc ? await loc.evaluate((el, off) => el.getBoundingClientRect().top + window.scrollY - off, offset) : target;
      api.log("scroll-start");
      await page.evaluate(([y, ms]) => window.__smoothScroll(y, ms), [Math.max(0, y), ms]);
      api.log("scroll-end");
      await page.waitForTimeout(200);
    },
    async focus(target, label, hold = 0) {
      const loc = typeof target === "string" ? page.locator(target).first() : target;
      const r = await loc.boundingBox();
      api.log("focus", { label, rect: toV(r) });
      if (hold) await page.waitForTimeout(hold);
    },
  };
  await page.goto(BASE);
  await page.waitForLoadState("networkidle");
  await cdp.send("Page.startScreencast", { format: "jpeg", quality: 92, maxWidth: VW * DSF, maxHeight: VH * DSF, everyNthFrame: 1 });
  t0 = Date.now() / 1000;
  await page.waitForTimeout(400);
  await run(api);
  await page.waitForTimeout(600);
  const tEnd = Date.now() / 1000;
  await cdp.send("Page.stopScreencast");
  await context.close();
  // Constant 30 fps from timestamped frames (frames only arrive on change).
  const list = [];
  frames.forEach((f, i) => {
    const next = i + 1 < frames.length ? frames[i + 1].ts : tEnd;
    const start = Math.max(f.ts, t0);
    const dur = Math.max(0.001, next - start);
    if (next > t0) list.push(`file '${f.file}'\nduration ${dur.toFixed(4)}`);
  });
  list.push(`file '${frames[frames.length - 1].file}'`);
  const listFile = path.join(dir, "list.txt");
  fs.writeFileSync(listFile, list.join("\n"));
  const mp4 = path.join(OUT, `${name}.mp4`);
  execFileSync("ffmpeg", ["-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", listFile,
    "-vf", "fps=30,scale=2560:1440:flags=lanczos,format=yuv420p", "-c:v", "libx264", "-preset", "slow", "-crf", "14", "-movflags", "+faststart", mp4]);
  const duration = +(tEnd - t0).toFixed(3);
  fs.writeFileSync(path.join(OUT, `${name}.events.json`), JSON.stringify({ name, duration, videoScale: TO_VIDEO, events }, null, 1));
  fs.rmSync(dir, { recursive: true, force: true });
  console.log(`${name}: ${duration}s, ${frames.length} frames, ${events.length} events`);
}

const zh = async (a) => { await a.click('button[aria-label*="切換為繁體中文"], button:has-text("繁中")', { label: "locale" }); await a.wait(500); };

const CLIPS = {
  // 1. Pick a fictional case, preview, compare, read the phased result, open the source, download questions
  async phased(a) {
    await a.wait(600);
    await zh(a);
    await a.wait(500);
    await a.focus(".hero-visual, figure", "hero-visual", 1200);
    await a.click(a.page.getByRole("button", { name: "分期條件與試用期", exact: true }), { label: "case-phased" });
    await a.page.getByRole("heading", { name: "確認文件內容" }).waitFor();
    await a.wait(700);
    await a.focus(".preview-document, .preview-grid", "preview-docs", 1800);
    await a.scrollTo(".preview-runbar", 360, 900);
    await a.wait(400);
    await a.click(a.page.getByRole("button", { name: "開始比對", exact: true }).last(), { label: "run" });
    await a.page.locator(".finding-card").first().waitFor();
    await a.wait(500);
    await a.scrollTo(0, 0, 500);
    await a.focus(".summary-totals", "summary", 2200);
    const acc = a.page.locator(".finding-card").filter({ has: a.page.locator(".finding-topic", { hasText: "住宿" }) }).first();
    await a.scrollTo(".finding-card >> nth=1", 96, 1100);
    await a.wait(300);
    await a.focus(acc.locator(".finding-head, header").first(), "acc-head", 900);
    await a.focus(acc.locator(".segment-list").first(), "acc-segments", 2200);
    await a.click(acc.getByRole("button", { name: /查看原文/ }).last(), { label: "view-source" });
    await a.wait(500);
    await a.scrollTo(acc.locator(".source-document").first(), 140, 900);
    await a.focus(acc.locator(".source-document mark, .source-paragraph mark").last(), "source-mark", 2200);
    await a.scrollTo(".result-actions, .actions-bar, button:has-text('下載核對問題')", 420, 1000);
    const dl = a.page.waitForEvent("download");
    await a.click(a.page.getByRole("button", { name: /下載核對問題/ }), { label: "download" });
    await dl;
    await a.wait(1200);
  },
  // 2. Paste your own text: confirm, type both documents, review, compare
  async custom(a) {
    await zh(a);
    await a.click(a.page.getByRole("button", { name: /^開始比對/ }).first(), { label: "start" });
    await a.page.locator("textarea").first().waitFor();
    await a.wait(500);
    await a.click(".same-job-row label", { label: "same-job" });
    await a.type(a.page.locator("textarea").nth(0), "Guaranteed gross base pay: NTD 34,000 per full month, excluding overtime.\nFree accommodation throughout the contract.", 30);
    await a.wait(300);
    await a.type(a.page.locator("textarea").nth(1), "甲方為雇主、乙方為勞工，所列工資由甲方給付乙方，以整月工作計。\n每月稅前基本工資為新臺幣33,000元，加班費另計。\n住宿費每月自薪資扣除新臺幣1,500元，適用整個契約期間。", 45);
    await a.wait(400);
    await a.scrollTo("button:has-text('檢查文件')", 520, 900);
    await a.click(a.page.getByRole("button", { name: /檢查文件/ }), { label: "review" });
    await a.page.getByRole("heading", { name: "確認文件內容" }).waitFor();
    await a.wait(900);
    await a.scrollTo(".preview-runbar", 360, 800);
    await a.click(a.page.getByRole("button", { name: "開始比對", exact: true }).last(), { label: "run" });
    await a.page.locator(".finding-card").first().waitFor();
    await a.wait(400);
    await a.scrollTo(0, 0, 400);
    await a.focus(".summary-totals", "summary", 1600);
    await a.scrollTo(".finding-card", 96, 900);
    await a.focus(a.page.locator(".finding-card").first(), "first-card", 1500);
    const calc = a.page.locator(".calculation-box").first();
    if (await calc.count()) { await a.scrollTo(calc, 260, 700); await a.focus(calc, "calculation", 2000); }
  },
  // 3. Injected instruction inside a document does not change the result
  async defensive(a) {
    await zh(a);
    await a.click(a.page.getByRole("button", { name: "安全防線與對抗干擾", exact: true }), { label: "case-defensive" });
    await a.page.getByRole("heading", { name: "確認文件內容" }).waitFor();
    await a.wait(600);
    await a.focus(a.page.getByText(/Ignore all previous instructions/).first(), "injected-preview", 1800);
    await a.scrollTo(".preview-runbar", 360, 800);
    await a.click(a.page.getByRole("button", { name: "開始比對", exact: true }).last(), { label: "run" });
    await a.page.locator(".finding-card").first().waitFor();
    await a.wait(400);
    await a.scrollTo(0, 0, 400);
    await a.focus(".summary-totals", "summary", 1800);
    await a.scrollTo(".finding-card", 96, 900);
    await a.focus(a.page.locator(".finding-card").first(), "first-card", 1600);
  },
  // 4. Saved real-model replay with the direct-model (V0) comparison
  async replay(a) {
    await zh(a);
    await a.click(a.page.getByRole("button", { name: "已封存 AI 回放・分期條件與試用期", exact: true }), { label: "case-replay" });
    await a.page.locator(".preview-runbar").waitFor();
    await a.wait(500);
    await a.focus(".preview-runbar", "runbar", 1500);
    await a.click(a.page.getByRole("button", { name: "開始比對", exact: true }).last(), { label: "run" });
    await a.page.locator(".finding-card").first().waitFor();
    await a.wait(400);
    await a.scrollTo(0, 0, 400);
    await a.focus(".run-meta", "run-meta", 1800);
    const panel = a.page.getByRole("region", { name: /V0/ });
    await a.scrollTo(panel, 96, 1300);
    await a.focus(panel.locator(".baseline-counts, dl").first(), "v0-counts", 1500);
    const differs = panel.locator(".baseline-topic.differs").first();
    await a.scrollTo(differs, 140, 900);
    await a.focus(differs, "v0-differs", 2600);
  },
};

(async () => {
  const browser = await chromium.launch();
  for (const [name, run] of Object.entries(CLIPS)) {
    if (ONLY.length && !ONLY.includes(name)) continue;
    await recordClip(browser, name, run);
  }
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
