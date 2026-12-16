import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

const models = ["gpt-5.4-mini", "gpt-5.4", "gpt-6.2-sol"];
const fake = "sk-" + "A_0-".repeat(5);

async function mock(page: Page, desktop = true) {
  const requests: { path: string; token?: string; body: string | null; method: string }[] = [];
  await page.route("**/api/**", (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
    const body = request.postData();
    const method = request.method();
    requests.push({ path, token: request.headers()["x-migrant-session"], body, method });
    switch (path) {
      case "/api/options":
        return route.fulfill({ json: { model_available: false, desktop_models: desktop ? models : undefined } });
      case "/api/desktop-session":
        if (method === "DELETE") return route.fulfill({ status: 204 });
        return route.fulfill({ json: { token: "mock-session", model: request.postDataJSON().model } });
      case "/api/desktop-quit":
        return route.fulfill({ status: requests.filter((r) => r.path === path).length === 1 ? 503 : 200, json: {} });
      case "/api/preview":
        return route.fulfill({ json: { documents: [] } });
      case "/api/compare":
        return route.fulfill({ status: 503, json: { code: "provider_unavailable", message: "Unavailable" } });
      default:
        return route.fulfill({ json: [] });
    }
  });
  await page.goto("/");
  await expect(page.getByText("Local comparison ready")).toBeVisible();
  return requests;
}

async function scan(page: Page) {
  const { violations } = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  expect(violations.map((v) => [v.id, v.nodes[0].target])).toEqual([]);
  expect(await page.evaluate(() => [document.documentElement, document.querySelector("dialog")!]
    .every((el) => el.scrollWidth <= el.clientWidth))).toBe(true);
}

test("normal web has no desktop actions", async ({ page }) => {
  await mock(page, false);
  await expect(page.locator(".desktop-tools")).toHaveCount(0);
});

test("session is opt-in, revocable and sent only on live comparison", async ({ page }) => {
  const requests = await mock(page);
  const settings = page.getByRole("button", { name: /OpenAI settings/ });
  const key = page.getByLabel("OpenAI API key");
  const cloud = page.locator('input[value="live"]');
  await page.getByRole("button", { name: "Compare documents" }).click();
  await page.locator(".advanced-settings summary").click();
  await expect(cloud).toBeDisabled();
  await settings.press("Enter");
  await expect(key).toHaveAttribute("type", "password");
  await expect(page.locator("dialog option")).toHaveText(models);
  await scan(page);
  await key.fill("sk-short");
  await key.press("Enter");
  await expect(page.locator("dialog [role=alert]")).toContainText("full key");
  expect(requests.some((r) => r.path.endsWith("session"))).toBe(false);
  await page.getByRole("combobox", { name: "Model", exact: true }).selectOption(models[2]);
  await key.fill(fake);
  await key.press("Enter");
  await expect(page.locator("dialog [role=status]")).toContainText("not verified");
  await expect(key).toHaveValue("");
  expect(JSON.parse(requests.find((r) => r.path.endsWith("session"))!.body!)).toEqual({ api_key: fake, model: models[2] });
  await page.keyboard.press("Escape");
  await expect(cloud).not.toBeChecked();
  await page.locator(".mode-card").filter({ hasText: "Cloud AI + rules" }).click();
  await page.locator(".cloud-consent").click();
  await settings.click();
  await page.getByRole("button", { name: "Clear key" }).click();
  await expect(cloud).toBeDisabled();
  expect(requests.find((r) => r.method === "DELETE")).toMatchObject({ token: "mock-session", body: null });
  await key.fill(fake);
  await key.press("Enter");
  await expect(cloud).toBeEnabled();
  await page.keyboard.press("Escape");
  await page.locator("textarea").first().fill("Fictional job");
  await page.locator("textarea").last().fill("虛構契約");
  await page.locator(".same-job-row label").click();
  await page.locator(".mode-card").filter({ hasText: "Cloud AI + rules" }).click();
  await expect(page.locator(".cloud-consent input")).not.toBeChecked();
  await page.locator(".cloud-consent").click();
  await page.getByRole("button", { name: "Review documents" }).click();
  await page.getByRole("button", { name: "Run comparison" }).click();
  await page.getByRole("button", { name: "Use local rules" }).click();
  await page.getByRole("button", { name: "Run comparison" }).click();
  await expect(page.locator(".error-panel")).toBeVisible();
  expect(requests.filter((r) => r.path.endsWith("compare")).map((r) => [JSON.parse(r.body!).mode, r.token]))
    .toEqual([["live", "mock-session"], ["local", undefined]]);
  expect(requests.filter((r) => !r.path.endsWith("session") && !r.path.endsWith("compare")).every((r) => !r.token)).toBe(true);
  await page.reload();
  await expect(settings).toHaveText("OpenAI settings");
});

test("360px Chinese settings and quit confirmation support keyboard cancellation and retry", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 640 });
  const requests = await mock(page);
  await page.getByRole("button", { name: /切換為繁體中文/ }).click();
  await page.getByRole("button", { name: "OpenAI 設定" }).click();
  await scan(page);
  await page.keyboard.press("Escape");
  const quit = page.getByRole("button", { name: "結束程式", exact: true });
  await quit.click();
  await expect(page.getByRole("button", { name: "取消" })).toBeFocused();
  await page.keyboard.press("Escape");
  expect(requests.some((r) => r.path.endsWith("quit"))).toBe(false);
  await quit.press("Enter");
  const confirm = page.getByRole("button", { name: "確認結束" });
  await confirm.click();
  await expect(page.locator("dialog [role=alert]")).toContainText("重試");
  await scan(page);
  await confirm.click();
  await expect(page.getByText("可以關閉這個分頁了。")).toBeVisible();
  expect(requests.filter((r) => r.path.endsWith("quit")).map((r) => r.body)).toEqual(["{}", "{}"]);
});

test("session failures never echo server content and allow retry", async ({ page }) => {
  await mock(page);
  await page.getByRole("button", { name: "OpenAI settings" }).click();
  const key = page.getByLabel("OpenAI API key");
  const fail = () => page.route("**/api/desktop-session", (route) =>
    route.fulfill({ status: 503, json: { message: fake } }), { times: 1 });
  await fail();
  await key.fill(fake);
  await key.press("Enter");
  const alert = page.locator("dialog [role=alert]");
  await expect(alert).toContainText("Retry");
  await expect(page.locator("body")).not.toContainText(fake);
  await page.getByRole("button", { name: "Set key" }).click();
  const clear = page.getByRole("button", { name: "Clear key" });
  await expect(clear).toBeVisible();
  await fail();
  await clear.click();
  await expect(alert).toContainText("Retry");
  await clear.click();
  await expect(page.locator("dialog [role=status]")).toHaveText("Key cleared.");
});
