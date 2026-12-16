import { expect, test } from "@playwright/test";
import { createHmac } from "node:crypto";

const fake = "test-only-site";

test("all pages and APIs require the site session", async ({ request }) => {
  for (const path of ["/", "/unknown", "/index.html"]) {
    const response = await request.get(path, { maxRedirects: 0 });
    expect(response.status()).toBe(303);
    expect(response.headers().location).toBe("/login");
  }
  for (const path of ["", "/options", "/example", "/examples", "/replay-example", "/evaluation-summary", "/other"]) {
    const response = await request.get("/api" + path);
    expect(response.status()).toBe(401);
    expect(await response.json()).toEqual({ code: "unauthorized" });
    expect(response.headers()["cache-control"]).toContain("no-store");
  }
  for (const path of ["/api/preview", "/api/compare"]) {
    const response = await request.post(path, { data: {} });
    expect(response.status()).toBe(401);
    expect(await response.json()).toEqual({ code: "unauthorized" });
  }
  const crossSite = await request.post("/login/session", {
    headers: { Origin: "https://invalid.example" }, form: { password: fake },
  });
  expect(crossSite.status()).toBe(403);
  expect(crossSite.headers()["set-cookie"]).toBeUndefined();
});

test("login, private cookie, tampering and rotation of either credential", async ({ page, context }) => {
  await page.goto("/");
  await expect(page).toHaveURL(/\/login$/);
  const password = page.getByLabel("Site password");
  const submit = page.getByRole("button", { name: /Continue/ });
  await expect(password).toHaveAttribute("type", "password");
  await expect(password).toHaveAttribute("autocomplete", "off");
  await password.fill("test-only-wrong");
  await submit.click();
  const error = page.locator("#login-error[role=alert]");
  await expect(error).toContainText("Sign-in failed");
  await expect(error).toContainText("登入失敗");
  await expect(password).toHaveValue("");
  expect((await context.cookies()).some(c => c.name === "__Host-migrant-site")).toBe(false);
  expect(await page.content()).not.toContain("test-only-wrong");
  expect(page.url()).not.toContain("test-only-wrong");
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await password.fill(fake);
  const response = page.waitForResponse(r => r.url().endsWith("/login/session"));
  await submit.click();
  const login = await response;
  expect(login.status()).toBe(303);
  const headers = await login.allHeaders();
  expect(headers["set-cookie"]).toContain("Max-Age=43200");
  expect(JSON.stringify(headers)).not.toContain(fake);
  await expect(page.getByRole("button", { name: "Compare documents" })).toBeVisible();
  const cookie = (await context.cookies()).find(c => c.name === "__Host-migrant-site")!;
  expect(cookie).toMatchObject({ httpOnly: true, secure: true, sameSite: "Lax", path: "/" });
  expect(cookie.expires).toBeGreaterThan(Date.now() / 1000 + 43100);
  expect(await page.evaluate(() => JSON.stringify([localStorage, sessionStorage, document.cookie]))).not.toContain(fake);
  expect(await page.evaluate(() => document.cookie)).not.toContain(cookie.name);
  expect(page.url()).not.toContain(fake);
  const authenticated = await page.evaluate(async () => {
    const options = await (await fetch("/api/options")).json();
    const example = await (await fetch("/api/example")).json();
    const comparison = await fetch("/api/compare", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(example),
    });
    return [options.replays.length, comparison.status];
  });
  expect(authenticated).toEqual([3, 200]);

  // Send the original cookie to servers that changed only one credential.
  const check = (port: number, value: string) =>
    page.request.get(`http://127.0.0.1:${port}/api/options`, {
      headers: { Cookie: `${cookie.name}=${value}` },
    });
  expect((await check(3193, cookie.value)).status()).toBe(200);
  expect((await check(3194, cookie.value)).status()).toBe(401);
  expect((await check(3195, cookie.value)).status()).toBe(401);
  const bad = cookie.value.slice(0, -1) + (cookie.value.endsWith("A") ? "B" : "A");
  expect((await check(3193, bad)).status()).toBe(401);
  await context.clearCookies();
  expect(await page.evaluate(async () => (await fetch("/api/options")).status)).toBe(401);
  await page.reload();
  await expect(page).toHaveURL(/\/login$/);
});

test("valid signatures cannot extend the 12-hour session window", async ({ request }) => {
  const key = createHmac("sha256", "test-only-signing-secret-not-for-deployment")
    .update("migrant-site-v1\0").update(fake).digest();
  const check = async (seconds: number) => {
    const payload = `${Math.floor(Date.now() / 1000) + seconds}.${"x".repeat(22)}`;
    const mac = createHmac("sha256", key).update(payload).digest("base64url");
    const result = await request.get("/api/options", {
      headers: { Cookie: `__Host-migrant-site=${payload}.${mac}` },
    });
    return result.status();
  };
  expect(await check(43200)).toBe(200);
  expect(await check(-60)).toBe(401);
  expect(await check(43200 + 60)).toBe(401);
});

test("local site without a password bypasses login", async ({ request }) => {
  const url = "http://127.0.0.1:3197";
  const login = await request.get(url + "/login", { maxRedirects: 0 });
  expect(login.status()).toBe(307);
  expect(login.headers().location).toBe("/");
  expect((await request.post(url + "/login/session", { form: { password: fake } })).status()).toBe(404);
  expect((await request.get(url + "/api/options")).status()).toBe(200);
});

test("incomplete site settings block pages, login and APIs before authentication", async ({ request }) => {
  // Local missing secret, then Vercel missing/blank password and blank/missing secret.
  for (const port of [3196, 3198, 3199, 3200, 3201]) {
    const url = `http://127.0.0.1:${port}`;
    for (const response of [
      await request.get(url + "/", { maxRedirects: 0 }),
      await request.get(url + "/login", { maxRedirects: 0 }),
      await request.post(url + "/login/session", { form: { password: fake }, maxRedirects: 0 }),
    ]) {
      expect(response.status()).toBe(503);
      expect(response.headers()["set-cookie"]).toBeUndefined();
      const text = await response.text();
      expect(text).toContain("網站設定未完成");
      expect(text).toContain("Site configuration is incomplete");
      expect(text).not.toContain(fake);
    }
    for (const response of [
      await request.get(url + "/api"),
      await request.get(url + "/api/options"),
      await request.post(url + "/api/compare", { data: {} }),
    ]) {
      expect(response.status()).toBe(503);
      expect(response.headers()["cache-control"]).toContain("no-store");
      expect(await response.json()).toEqual({ code: "site_not_configured" });
    }
  }
});
