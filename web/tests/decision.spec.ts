import { expect, test } from "@playwright/test";

test("the engine's numbers, tax basis and work condition are available by keyboard", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Try an example", exact: true }).click();
  await page.getByRole("button", { name: "Run comparison" }).click();
  const salary = page.locator(".finding-card").first();
  const details = salary.locator(".decision");
  await expect(page.locator(".priority-delta strong")).toHaveText("-1,000 TWD");
  await expect(details.getByRole("table")).toBeHidden();
  await details.locator("summary").focus();
  await page.keyboard.press("Enter");
  await expect(details).toContainText("No AI was called");
  const rows = details.getByRole("row");
  await expect(rows.filter({ hasText: "Value" }).getByRole("cell")).toHaveText(["34,000", "33,000"]);
  await expect(rows.filter({ hasText: "Tax" }).getByRole("cell")).toHaveText(["before tax", "before tax"]);
  await expect(rows.filter({ hasText: "Overtime" }).getByRole("cell")).toHaveText(["Excluded", "Excluded"]);
  await page.getByRole("button", { name: /切換為繁體中文/ }).click();
  await expect(rows.filter({ hasText: "適用條件" }).getByRole("cell")).toHaveText(["以整月工作計", "以整月工作計"]);
  await expect(salary.locator(".calculation-expression")).toContainText("33,000 − 34,000 TWD = -1,000 TWD");
  await details.locator("summary").press("Space");
  await expect(details.getByRole("table")).toBeHidden();
});

test("changing the earnings ceiling does not change base pay, removing full removes the calculation", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: /切換為繁體中文/ }).click();
  await page.getByRole("button", { name: "看範例" }).click();
  const run = page.getByRole("button", { name: "開始比對" });
  await run.click();
  for (const [from, to] of [["45,000", "60,000"], ["per full month", "per month"]]) {
    await page.locator(".result-tools").getByRole("button", { name: "修改文件" }).click();
    const ad = page.locator("textarea").first();
    await ad.fill((await ad.inputValue()).replace(from, to));
    await page.getByRole("button", { name: "檢查文件", exact: true }).click();
    await run.click();
    await expect(page.locator(".finding-card").first()).toBeVisible();
    if (to === "60,000") await expect(page.locator(".priority-delta strong")).toHaveText("-1,000 TWD");
  }
  const salary = page.locator(".finding-card").first();
  await salary.locator(".decision summary").click();
  await expect(salary.getByRole("row").filter({ hasText: "適用條件" }).getByRole("cell")).toHaveText(["未確認", "以整月工作計"]);
  await expect(salary.locator(".calculation-box")).toHaveCount(0);
  await expect(page.locator(".priority-delta")).toHaveCount(0);
});

test("phased fees retain both contract terms without inventing a subtraction", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Phases and probation", exact: true }).click();
  await page.getByRole("button", { name: "Run comparison" }).click();
  const fees = page.locator(".finding-card").filter({ has: page.locator(".segment-item").nth(1) });
  await fees.locator(".decision summary").click();
  await expect(fees.getByRole("table")).toContainText("From month 4");
  await expect(fees.getByRole("table")).toContainText("Through month 3");
  await expect(fees.getByRole("table")).toContainText("2,000");
  await expect(fees.locator(".calculation-box")).toHaveCount(0);
});

test("narrow English and Chinese views keep all fields within the screen", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 750 });
  await page.goto("/");
  await page.getByRole("button", { name: "Try an example" }).click();
  await page.getByRole("button", { name: "Run comparison" }).click();
  await expect(page.locator(".decision")).toHaveCount(6);
  for (const summary of await page.locator(".decision summary").all()) {
    await summary.click();
  }
  await expect(page.locator(".decision[open]")).toHaveCount(6);
  for (const lang of ["en", "zh-TW"]) {
    if (lang === "zh-TW") await page.getByRole("button", { name: /切換為繁體中文/ }).click();
    await expect(page.locator("html")).toHaveAttribute("lang", lang);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
  }
});

for (const [set, delta, line] of [["a", "-800", "二號線"], ["b", "800", "五號線"]]) {
  test(`trial ${set} distinguishes payment method from amount`, async ({ page }) => {
    await page.goto("/");
    await page.getByRole("button", { name: /compare documents/i }).click();
    const files = page.locator('input[type="file"]');
    await files.nth(0).setInputFiles(`../docs/classroom/trial-${set}-offer-en.txt`);
    await files.nth(1).setInputFiles(`../docs/classroom/trial-${set}-terms-zh.txt`);
    await expect(page.locator("textarea").nth(1)).toHaveValue(new RegExp(line));
    await page.locator(".same-job-row label").click();
    await page.getByRole("button", { name: /review documents/i }).click();
    await page.getByRole("button", { name: /run comparison/i }).click();
    const cards = page.locator(".finding-card");
    await expect(cards).toHaveCount(6);
    await expect(page.locator(".priority-delta strong")).toHaveText(delta + " TWD");
    const food = cards.filter({ hasText: "One side deducts" });
    await expect(food.locator(".calculation-expression")).toHaveCount(0);
    await food.locator(".decision summary").click();
    const methods = food.getByRole("row").filter({ hasText: "Collection" });
    await expect(methods.getByRole("cell")).toHaveText(set === "a"
      ? ["separate payment", "payroll deduction"] : ["payroll deduction", "separate payment"]);
    await expect(cards.last()).toContainText("C07");
  });
}

test("a single-meal difference is labelled by meal in both languages", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: /compare documents/i }).click();
  const input = page.locator("textarea");
  await input.nth(0).fill("Meal fee: TWD 36/meal.");
  await input.nth(1).fill("每餐新臺幣40元。");
  await page.locator(".same-job-row label").click();
  await page.getByRole("button", { name: /review documents/i }).click();
  await page.getByRole("button", { name: /run comparison/i }).click();
  await expect(page.locator(".priority-delta")).toContainText("per meal");
  await expect(page.locator(".priority-delta strong")).toHaveText("4 TWD");
  await page.getByRole("button", { name: /切換為繁體中文/ }).click();
  await expect(page.locator(".priority-delta")).toContainText("每餐");
  await expect(page.locator(".calculation-meta")).toContainText("每餐");
});
