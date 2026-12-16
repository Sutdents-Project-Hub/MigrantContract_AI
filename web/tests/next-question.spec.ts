import { expect, test, type Page } from "@playwright/test";
import { STATUSES, type Status, type Unit } from "../src/lib/contracts";

const docs = ["Salary is NTD 34,000.", "薪資為新臺幣 33,000 元。"].map((text, i) => {
  const id = i ? "C" : "A";
  return {
    id, text, role: i ? "contract" : "advertisement", language: i ? "zh-TW" : "en",
    scope: "full", document_date: null, missing_attachment: false, unclear_ranges: [],
    paragraphs: [{ id: id + "01", text, start_char: 0, end_char: text.length, reading_status: "readable", source_page: null }],
  };
});

async function showResults(page: Page, statuses: Status[]) {
  const units: Unit[] = statuses.map((status, i) => ({
    unit_id: String(i), topic: i ? "income" : "food", subtype: "base_salary",
    anchor_claim_id: null, contract_claim_ids: [], other_ad_claim_ids: [], status,
    reason_codes: [], basis: {}, segments: [], uncertainties: [], calculation: null,
    evidence_spans: docs.map((doc) => ({ document_id: doc.id, paragraph_id: doc.id + "01",
      start_char: 0, end_char: doc.text.length, quote: doc.text, supports: [] })),
    explanation_en: "Check item " + i, explanation_zh: "核對項目 " + i,
    questions_en: status === "CONSISTENT" ? [] : ["Please confirm item " + i],
    questions_zh: status === "CONSISTENT" ? [] : ["請確認項目 " + i],
  }));
  const responses: Record<string, unknown> = {
    options: {}, examples: [], "evaluation-summary": null,
    example: { same_job: true, topics: ["income", "food"], documents: docs, mode: "local" },
    preview: { documents: docs },
    compare: { mode: "local", documents: docs, units, claims: [], warnings: [],
      rules_version: "test", timing_ms: 1,
      summary_counts: Object.fromEntries(STATUSES.map((s) => [s, statuses.filter((v) => v === s).length])) },
  };
  await page.route("**/api/*", (route) => route.fulfill({ json: responses[new URL(route.request().url()).pathname.split("/").pop()!] ?? {} }));
  await page.goto("/");
  await page.getByRole("button", { name: /try an example/i }).click();
  await page.getByRole("button", { name: /run comparison/i }).click();
}

test("prioritizes the returned difference and opens both original passages with keyboard focus", async ({ page }) => {
  await showResults(page, ["ONE_SIDED", "COMPARABLE_DIFFERENCE"]);
  const next = page.getByRole("region", { name: "Ask first · Pay" });
  await expect(next).toContainText("Please confirm item 1");
  await next.getByRole("button").focus();
  await page.keyboard.press("Enter");
  const target = page.getByRole("article", { name: "Check item 1" });
  await expect(target).toBeFocused();
  const passages = target.locator(".source-document");
  await expect(passages).toHaveCount(2);
  for (const [index, doc] of docs.entries()) {
    await expect.poll(async () => (await passages.nth(index).locator(".source-paragraph mark").allTextContents()).join("")).toBe(doc.text);
  }
  await expect(target.locator(".questions-box")).toContainText("Please confirm item 1");
  await page.locator(".filter-settings summary").click();
  await page.getByLabel("Filter by topic").selectOption("food");
  await page.getByRole("button", { name: /切換為繁體中文/ }).click();
  await expect(page.getByRole("region", { name: "先問這一項 · 伙食" })).toContainText("請確認項目 0");
  await page.getByLabel("依主題篩選").selectOption("annual_leave");
  await expect(page.locator(".next-question")).toHaveCount(0);
});

for (const status of ["NOT_DIRECTLY_COMPARABLE", "INSUFFICIENT_OR_UNCERTAIN"] as const) {
  test("recommends an unresolved item when there is no difference · " + status, async ({ page }) => {
    await showResults(page, ["CONSISTENT", status]);
    await expect(page.getByRole("region", { name: "Ask first · Pay" })).toContainText("Please confirm item 1");
  });
}

test("matching text alone leads to the source without a safety verdict", async ({ page }) => {
  await showResults(page, ["CONSISTENT"]);
  const next = page.getByRole("region", { name: "Check the wording · Food" });
  await expect(next).toContainText("for this item");
  await expect(next).not.toContainText(/safe|sign with confidence/i);
  await next.getByRole("button", { name: "See wording" }).click();
  await expect(page.getByRole("article", { name: "Check item 0" })).toBeFocused();
});
