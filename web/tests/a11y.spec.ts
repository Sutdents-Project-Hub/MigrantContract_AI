import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

// Automated WCAG 2.2 A/AA rule scan only; it does not replace manual or screen-reader review.
const TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];

async function scan(page: Page, label: string) {
  const { violations } = await new AxeBuilder({ page }).withTags(TAGS).analyze();
  const summary = violations.map((v) => `${v.id} (${v.impact}): ${v.nodes.length} × ${v.nodes[0]?.target.join(" ")}`);
  expect(summary, `${label} accessibility violations`).toEqual([]);
}

test("home, preview and results pass automated WCAG A/AA rules in both languages", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("button", { name: "Try an example", exact: true })).toBeVisible();
  await scan(page, "home");
  await page.getByRole("button", { name: "Try an example", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Review your text", exact: true })).toBeVisible();
  const contractPreview = page.getByRole("region", { name: "Contract preview", exact: true });
  await expect(contractPreview).toHaveAttribute("tabindex", "0");
  await contractPreview.focus();
  await expect(contractPreview).toBeFocused();
  await scan(page, "preview");
  await page.getByRole("button", { name: "Run comparison", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Your comparison", exact: true })).toBeVisible();
  await scan(page, "results");
  await page.locator(".decision summary").first().click();
  await scan(page, "expanded conditions");
  await page.getByRole("button", { name: "切換為繁體中文" }).click();
  await scan(page, "results zh-TW");
});

test("saved replay with the V0 comparison passes automated WCAG A/AA rules", async ({ page, request }) => {
  const options = await (await request.get("/api/options")).json();
  test.skip(!options.replay_has_baseline, "No saved replay with a V0 comparison configured");
  await page.goto("/");
  await page.getByRole("button", { name: /^(Saved AI replay · |Load saved AI replay)/ }).first().click();
  await page.getByRole("button", { name: "Run comparison", exact: true }).click();
  await page.locator(".baseline-details summary").click();
  await expect(page.getByRole("region", { name: "Same model, asked directly (V0) vs this system" })).toBeVisible();
  await page.locator(".decision summary").first().click();
  await expect(page.locator(".decision").first()).toContainText("No new inference");
  await scan(page, "replay results with V0");
});
