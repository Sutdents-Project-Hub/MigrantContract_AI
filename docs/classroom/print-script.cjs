// Standalone renderer for teacher-script.md. Never run the original kit exporter here.
const fs = require("node:fs");
const path = require("node:path");
const root = path.resolve(__dirname, "../..");
const { chromium } = require(require.resolve("@playwright/test", { paths: [path.join(root, "web")] }));
const target = path.join(root, "output/pdf/teaching/teacher-script.pdf");
const source = fs.readFileSync(path.join(__dirname, "teacher-script.md"), "utf8");
const pages = source.trim().split(/^# /m).slice(1);
const escape = s => s.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");
const css = `
@page {size:A4; margin:0}
* {box-sizing:border-box; print-color-adjust:exact; -webkit-print-color-adjust:exact}
body {margin:0; font:17px/1.56 "PingFang TC","Microsoft JhengHei","Noto Sans CJK TC",sans-serif; color:#12294c}
section {--accent:#2148bb; width:210mm; height:296.8mm; padding:11mm 15mm; break-after:page; display:flex; flex-direction:column}
section:last-child {break-after:auto}
section.quick {--accent:#00685f}
header,footer,.title,nav {display:flex; align-items:center; justify-content:space-between; gap:14px}
header {border-top:4px solid; padding-top:9px; font-size:14px; font-weight:600; color:var(--accent)}
header span {letter-spacing:2px}
.title {justify-content:flex-start; margin:14px 0 2px}
h1,h2,p,aside {margin:0}
h1 {font-size:29px; line-height:1.35; letter-spacing:-.4px}
.title b {color:var(--accent); font:700 38px/1.15 Arial; font-variant-numeric:tabular-nums}
.meta {color:#435b77;font-size:14px;border-bottom:1px solid #c6d4e6;padding:4px 0 11px}
main {display:flex;flex-direction:column;flex:1;justify-content:space-evenly;gap:12px;padding:12px 0 16px}
h2 {font-size:1.13em;line-height:1.32;color:var(--accent)}
aside {background:#fff6d9; border-left:4px solid #f3c448; padding:5px 10px; font-size:.865em; color:#544117; line-height:1.48}
code {font:600 .9em Menlo,monospace; color:var(--accent)}
article>*+* {margin-top:7px}
p,aside {text-wrap:pretty;line-break:strict}
p strong {font-size:.87em;color:var(--accent);padding-right:5px}
footer {border-top:1px solid #c6d4e6; padding-top:9px; font-size:13px; color:#475f7c}
footer b {font:700 14px Arial;color:#12294c}
a {color:var(--accent);text-decoration:none}
`;

function line(s) {
  if (s.startsWith("*") && s.endsWith("*")) return "<aside>" + escape(s.slice(1, -1)) + "</aside>";
  if (s.startsWith("`") && s.endsWith("`")) return "<code>" + escape(s.slice(1, -1)) + "</code>";
  return "<p>" + escape(s).replace(/^(12-[123])/, "<strong>$1</strong>") + "</p>";
}

function section(text, i) {
  const [top, content] = [text.split(/^## /m)[0], text.split(/^## /m).slice(1)];
  const [heading, meta] = top.trim().split("\n");
  const id = String(i + 1).padStart(2, "0");
  if (!heading.startsWith(id + " ") || !meta.startsWith("> ") || !content.length)
    throw Error("Check page " + id);
  const articles = content.map(part => {
    const [title, ...lines] = part.trim().split("\n");
    return "<article><h2>" + escape(title) + "</h2>" + lines.filter(Boolean).map(line).join("") + "</article>";
  });
  const quick = i >= 16 && i < 19;
  return `<section id="p${id}" class="${quick ? "quick" : ""}">
    <header>MigrantContract AI　跨國移工合約比對助手<span>教師逐字稿</span></header>
    <div class="title"><b>${id}</b><h1>${escape(heading.slice(3))}</h1></div>
    <div class="meta">${escape(meta.slice(2))}</div>
    <main>${articles.join("")}</main>
    <footer><span>淺黃提示不用念　／　先作答，再投影</span><nav>
    <a href="#p01">四堂課</a><a href="#p15">備課</a><a href="#p17">單堂快講</a><a href="#p20">操作</a>
    </nav><b>${id} / ${pages.length}</b></footer>
  </section>`;
}

async function print() {
  if (pages.length !== 20) throw Error("Expected 20 pages");
  const html = `<!doctype html><html lang="zh-Hant"><meta charset="utf-8">
    <title>跨國移工合約比對助手｜教師逐字稿</title><style>${css}</style><body>
    ${pages.map(section).join("")}</body></html>`;
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage();
    await page.emulateMedia({ media: "print" });
    await page.setContent(html);
    const layout = await page.evaluate(async () => {
      await document.fonts.ready;
      return Array.from(document.querySelectorAll("section"), s => {
        const body = s.querySelector("main");
        const sizes = [18, 17.5, 17, 16.5, 16, 15.5, 15];
        for (const size of sizes) {
          body.style.fontSize = size + "px";
          const margin = s.getBoundingClientRect().bottom - s.querySelector("footer").getBoundingClientRect().bottom;
          if (margin >= 40 && [...s.querySelectorAll("*")].every(el => el.scrollWidth <= el.clientWidth + 1 || !el.clientWidth)) return size;
        }
        throw Error("Page overflow " + s.id);
      });
    });
    console.log("Body text (px)", layout.join(", "));
    const pdf = await page.pdf({ preferCSSPageSize:true, printBackground:true, tagged:true, outline:true });
    fs.mkdirSync(path.dirname(target), {recursive:true});
    fs.writeFileSync(target, pdf);
  } finally {
    await browser.close();
  }
}
print().catch(error => { console.error(error); process.exitCode = 1; });
