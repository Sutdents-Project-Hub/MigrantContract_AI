import { expect, test, type Page } from "@playwright/test";

async function expectCleanLayout(page: Page, state: string) {
  const issues = await page.evaluate(async () => {
    await document.fonts.ready;
    const issues: string[] = [];
    const root = document.documentElement;
    if (root.scrollWidth > root.clientWidth) {
      issues.push(`Page scrolls horizontally (${root.scrollWidth}px for a ${root.clientWidth}px viewport)`);
    }

    const range = document.createRange();
    const segmenter = new Intl.Segmenter(root.lang, { granularity: "grapheme" });
    const describe = (element: Element) => `<${element.localName}> "${element.textContent?.trim().replace(/\s+/g, " ").slice(0, 100)}"`;

    function isVisible(element: Element) {
      return element.checkVisibility({ checkVisibilityCSS: true }) && element.getClientRects().length > 0;
    }

    function textLines(container: Node) {
      const lines: { mid: number; characters: string[] }[] = [];
      const walker = document.createTreeWalker(container, NodeFilter.SHOW_TEXT);
      const nodes: Node[] = container.nodeType === Node.TEXT_NODE ? [container] : [];
      for (let node = walker.nextNode(); node; node = walker.nextNode()) nodes.push(node);
      for (const node of nodes) {
        if (!node.parentElement || !isVisible(node.parentElement)) continue;
        for (const { segment, index } of segmenter.segment(node.textContent ?? "")) {
          if (!segment.trim()) continue;
          range.setStart(node, index);
          range.setEnd(node, index + segment.length);
          const rect = range.getBoundingClientRect();
          if (!rect.width || !rect.height) continue;
          const mid = rect.top + rect.height / 2;
          const line = lines.find((line) => Math.abs(line.mid - mid) <= 5);
          if (line) line.characters.push(segment);
          else lines.push({ mid, characters: [segment] });
        }
      }
      return lines.sort((a, b) => a.mid - b.mid);
    }

    const blocks = [
      "h1", "h2", "h3", "h4", "p", "dd", "pre", "summary > span", "figcaption > span",
      ".questions-box li", ".warnings-box li", ".evaluation-panel li", ".case-description",
      ".scope-note > span", ".result-scope > span", ".baseline-counts dt", ".connection",
    ];
    for (const block of document.querySelectorAll(blocks.join(","))) {
      if (!isVisible(block)) continue;
      const lines = textLines(block);
      const last = lines.at(-1);
      if (lines.length > 1 && last && last.characters.length <= 2) {
        issues.push(`Orphan line "${last.characters.join("")}" in ${describe(block)}`);
      }
    }

    function adjacentText(icon: Element, side: "nextSibling" | "previousSibling") {
      for (let node = icon[side]; node; node = node[side]) {
        if (node.nodeType === Node.ELEMENT_NODE && (node as Element).matches("svg, input")) continue;
        const firstLine = textLines(node)[0];
        if (firstLine) return firstLine;
      }
    }

    for (const icon of document.querySelectorAll("main svg")) {
      const row = icon.parentElement;
      if (!row || !isVisible(icon)) continue;
      const { display, flexDirection } = getComputedStyle(row);
      if (!display.includes("flex") || !flexDirection.startsWith("row")) continue;
      const text = adjacentText(icon, "nextSibling") ?? adjacentText(icon, "previousSibling");
      if (!text) continue;
      const rect = icon.getBoundingClientRect();
      const offset = Math.abs(rect.top + rect.height / 2 - text.mid);
      if (offset > 2.5) issues.push(`Icon center is ${offset.toFixed(2)}px away from the first text line in ${describe(row)}`);
    }
    return issues;
  });

  expect(issues, `${state} layout issues`).toEqual([]);
}

for (const locale of ["en", "zh-TW"] as const) {
  for (const state of ["home", "standard", "phased"] as const) {
    test(`${state} layout quality in ${locale}`, async ({ page }, testInfo) => {
      const viewports = testInfo.project.name === "mobile-chromium"
        ? [{ width: 390, height: 844 }]
        : [{ width: 1440, height: 900 }, { width: 1280, height: 720 }];
      const en = locale === "en";
      await page.emulateMedia({ reducedMotion: "reduce" });
      await page.setViewportSize(viewports[0]);

      await page.goto("/");
      await expect(page.getByRole("region", { name: "Fictional cases", exact: true })
        .getByRole("button", { name: "Standard comparison", exact: true })).toBeVisible();
      if (!en) {
        await page.getByRole("button", { name: "切換為繁體中文" }).click();
        await expect(page.locator("html")).toHaveAttribute("lang", locale);
      }
      const cases = page.getByRole("region", { name: en ? "Fictional cases" : "虛構案例", exact: true });
      const caseName = state === "phased"
        ? (en ? "Phases and probation" : "分期條件與試用期")
        : (en ? "Standard comparison" : "標準綜合案例");
      const example = cases.getByRole("button", {
        name: caseName, exact: true,
      });
      await expect(example).toBeVisible();

      if (state !== "home") {
        await example.click();
        await expect(page.getByRole("heading", { name: en ? "Review your text" : "確認文件內容", exact: true })).toBeVisible();
        await expect(page.getByRole("group", { name: en ? "Fictional cases" : "虛構案例", exact: true })
          .getByRole("button", { name: caseName, exact: true })).toHaveAttribute("aria-pressed", "true");
        await page.getByRole("button", { name: en ? "Run comparison" : "開始比對", exact: true }).click();
        await expect(page.getByRole("heading", { name: en ? "Your comparison" : "比對結果", exact: true })).toBeVisible();
        await expect(page.locator(".finding-card").first()).toBeVisible();
        if (state === "phased") await expect(page.locator(".segment-list").first()).toBeVisible();
        if (state === "standard") {
          await page.getByRole("button", { name: en ? /^View source/u : /^查看原文/u }).first().click();
          await expect(page.locator(".source-paragraph mark").first()).toBeVisible();
        }
      }

      for (const viewport of viewports) {
        await page.setViewportSize(viewport);
        await expectCleanLayout(page, `${state} ${locale} at ${viewport.width}×${viewport.height}`);
      }
    });
  }
}
