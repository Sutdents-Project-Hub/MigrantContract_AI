import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

// Automated WCAG 2.2 A/AA rule scan only; it does not replace manual or screen-reader review.
const TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];

// Buttons fade from their disabled colours once /api/options answers. Scan the
// settled state rather than a colour caught halfway through that transition.
test.use({ contextOptions: { reducedMotion: "reduce" } });

async function scan(page: Page, label: string) {
  const { violations } = await new AxeBuilder({ page }).withTags(TAGS).analyze();
  const summary = violations.map((v) => `${v.id} (${v.impact}): ${v.nodes.length} × ${v.nodes[0]?.target.join(" ")}`);
  expect(summary, `${label} accessibility violations`).toEqual([]);
}

test("home, preview and results pass automated WCAG A/AA rules in both languages", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("button", { name: "Try an example", exact: true })).toBeEnabled();
  await expect(page.getByRole("button", { name: "Compare documents", exact: true })).toBeEnabled();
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
  await page.locator(".home-backup summary").click();
  await page.getByRole("button", { name: /^(Saved AI replay · |Load saved AI replay)/ }).first().click();
  await page.getByRole("button", { name: "Run comparison", exact: true }).click();
  await page.locator(".baseline-details summary").click();
  await expect(page.getByRole("region", { name: "Same model, asked directly (V0) vs this system" })).toBeVisible();
  await page.locator(".decision summary").first().click();
  await expect(page.locator(".decision").first()).toContainText("No new inference");
  await scan(page, "replay results with V0");
});

for (const available of [false, true]) {
  test(`examples and free input use the available engine (cloud: ${available})`, async ({ page }) => {
    const requests: string[] = [];
    let releaseOptions!: () => void;
    const optionsPending = new Promise<void>(resolve => { releaseOptions = resolve; });
    await page.route("**/api/options", async route => {
      await optionsPending;
      return route.fulfill({ json: { model_available: available, replay_available: true } });
    });
    page.on("request", request => {
      if (request.url().includes("/api/replay-example")) requests.push("replay");
    });
    let release!: () => void;
    const pending = new Promise<void>(resolve => { release = resolve; });
    await page.route("**/api/compare", async route => {
      const body = route.request().postDataJSON();
      requests.push(body.mode);
      if (!available) return route.continue();
      await pending;
      return route.fulfill({ status: 503, json: { message: "Cloud unavailable" } });
    });
    await page.goto("/");
    await expect(page.locator(".case-card-button")).toHaveCount(3);
    await expect(page.locator(".case-card-button:disabled")).toHaveCount(3);
    await expect(page.locator(".hero-actions button:disabled")).toHaveCount(2);
    releaseOptions();
    await expect(page.locator(".home-backup")).toHaveJSProperty("open", false);
    await page.locator(".hero-actions .button-primary").click();
    await expect(page.locator('input[name="mode"]:checked')).toHaveValue(available ? "live" : "local");
    await page.locator(".topbar .brand").click();
    await expect(page.locator(".case-card")).toHaveCount(3);
    for (let i = 0; i < 3; i++) {
      await page.locator(".case-card-button").nth(i).click();
      await expect(page.locator(".mode-mini")).toContainText(available ? "Cloud AI + rules" : "Local rules (recommended)");
      await expect(page.locator(".workspace-heading h1")).toBeFocused();
      if (i < 2) await page.locator(".topbar .brand").click();
    }
    const run = page.locator(".preview-runbar .button-primary");
    if (available) {
      await expect(run).toBeDisabled();
      await expect(page.locator(".cloud-consent input")).not.toBeChecked();
      await expect(page.locator(".baseline-option input")).not.toBeChecked();
      await scan(page, "cloud preview");
      await page.locator(".cloud-consent input").press("Space");
    }
    expect(requests).toEqual([]);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    await run.press("Enter");
    if (available) {
      await expect(page.locator(".processing-card")).toContainText("30 seconds to 2 minutes");
      await expect(page.locator(".processing-card h2")).toBeFocused();
      await expect(page.locator(".processing-card h2")).toHaveAccessibleDescription(/30 seconds to 2 minutes/);
      await expect(run).toHaveCount(0);
      release();
      await expect(page.locator(".error-panel")).toContainText("Cloud unavailable");
    } else {
      await expect(page.locator(".mode-label")).toContainText("Local");
    }
    expect(requests).toEqual([available ? "live" : "local"]);
  });
}
