import { readFile } from "node:fs/promises";
import { expect, test } from "@playwright/test";

test("fictional example returns six source-backed outcomes and exports a checklist", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: /try an example|看範例/i }).click();
  await expect(
    page.getByRole("heading", { name: /review your text|確認文件內容/i }),
  ).toBeVisible();
  await page.getByRole("button", { name: /run comparison|開始比對/i }).click();
  await expect(
    page.getByRole("heading", { name: /your comparison|比對結果/i }),
  ).toBeVisible({ timeout: 60_000 });
  await expect(page.locator(".finding-card")).toHaveCount(6);
  for (const label of [
    "Matches",
    "Comparable difference",
    "Not directly comparable",
    "Stated on one side only",
    "Not enough information / Unclear text",
  ]) {
    await expect(page.getByText(new RegExp(label, "i")).first()).toBeVisible();
  }
  await page
    .getByRole("button", { name: /view source/i })
    .first()
    .click();
  await expect(page.locator(".source-paragraph mark").first()).toBeVisible();
  const downloadEvent = page.waitForEvent("download");
  await page
    .getByRole("button", { name: /download questions|下載核對問題/i })
    .click();
  const download = await downloadEvent;
  expect(download.suggestedFilename()).toBe("migrantcontract-questions.txt");
  const text = await readFile(await download.path(), "utf-8");
  expect(text).toContain("Questions to check｜簽約前核對問題");
  expect(text).toContain("A01, C02");
  expect(text).toContain("稅前基本工資");
});

test("custom text path supports UTF-8, preview, comparison, and safe rendering", async ({
  page,
}) => {
  await page.goto("/");
  await page
    .getByRole("button", { name: /compare documents|開始比對/i })
    .click();
  const areas = page.locator("textarea");
  await areas
    .nth(0)
    .fill(
      "Fictional recruitment text. Guaranteed gross base pay: NTD 34,000 per full month, excluding overtime.",
    );
  await areas
    .nth(1)
    .fill(
      "Fictional contract. Monthly gross base pay is NTD 33,000. <script>window.__injected = true</script>",
    );
  await page.locator(".same-job-row label").click();
  await page
    .getByRole("button", { name: /review documents|檢查文件/i })
    .click();
  await expect(page.getByText("<script>", { exact: false })).toBeVisible();
  await page.getByRole("button", { name: /run comparison|開始比對/i }).click();
  await expect(
    page.getByRole("heading", { name: /your comparison|比對結果/i }),
  ).toBeVisible({ timeout: 60_000 });
  expect(await page.evaluate("window.__injected")).toBeUndefined();
});

test("locale can switch and clear removes all entered text", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: "切換為繁體中文" }).click();
  await expect(page.getByRole("heading", { name: /簽約前/i })).toBeVisible();
  await page.getByRole("button", { name: /開始比對/i }).click();
  const areas = page.locator("textarea");
  await areas.nth(0).fill("demo text A");
  await areas.nth(1).fill("demo text C");
  await page.locator(".same-job-row label").click();
  await page.getByRole("button", { name: /全部清除/i }).click();
  await expect(areas.nth(0)).toHaveValue("");
  await expect(areas.nth(1)).toHaveValue("");
});

test("input validation rejects empty documents and malformed UTF-8 files", async ({
  page,
}) => {
  await page.goto("/");
  await page
    .getByRole("button", { name: /compare documents|開始比對/i })
    .click();
  await page.locator(".same-job-row label").click();
  await expect(
    page.getByRole("button", { name: /review documents|檢查文件/i }),
  ).toBeDisabled();
  const invalid = new File([new Uint8Array([0xc3, 0x28])], "broken.txt", {
    type: "text/plain",
  });
  await page
    .locator('input[type="file"]')
    .first()
    .setInputFiles({
      name: invalid.name,
      mimeType: invalid.type,
      buffer: Buffer.from([0xc3, 0x28]),
    });
  await expect(page.locator(".form-error[role='alert']")).toContainText(
    /valid UTF-8|UTF-8/i,
  );
});

test("unclear selection stays aligned after loading CRLF text with Chinese characters", async ({
  page,
}) => {
  await page.goto("/");
  await page
    .getByRole("button", { name: /compare documents|開始比對/i })
    .click();
  await page
    .locator('input[type="file"]')
    .first()
    .setInputFiles({
      name: "recruitment.txt",
      mimeType: "text/plain",
      buffer: Buffer.from("first line\r\n第二行：□", "utf8"),
    });
  await page.locator("textarea").nth(1).fill("Monthly pay is NTD 33,000.");
  await page.locator(".same-job-row label").click();
  await page
    .locator("textarea")
    .first()
    .evaluate((element: HTMLTextAreaElement) => {
      const start = element.value.indexOf("□");
      element.setSelectionRange(start, start + 1);
    });
  await page
    .getByRole("button", { name: /mark selection|標記選取文字/i })
    .first()
    .click();
  let previewBody: {
    documents: { unclear_ranges: { start_char: number; end_char: number }[] }[];
  } | null = null;
  page.on("request", (request) => {
    if (request.url().endsWith("/api/preview"))
      previewBody = request.postDataJSON();
  });
  await page
    .getByRole("button", { name: /review documents|檢查文件/i })
    .click();
  await expect
    .poll(() => previewBody?.documents?.[0]?.unclear_ranges)
    .toEqual([{ start_char: 16, end_char: 17 }]);
  await expect(page.locator(".preview-line mark")).toHaveText("□");
});

test("cloud service errors offer an explicit local rules fallback", async ({
  page,
}) => {
  await page.route("**/api/options", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ model_available: true }),
    }),
  );
  await page.route("**/api/compare", (route) =>
    route.fulfill({
      status: 503,
      contentType: "application/json",
      body: JSON.stringify({
        code: "provider_unavailable",
        message: "The cloud service is unavailable.",
        retryable: true,
        trace_id: null,
      }),
    }),
  );
  await page.goto("/");
  await page
    .getByRole("button", { name: /compare documents|開始比對/i })
    .click();
  await page
    .locator("textarea")
    .nth(0)
    .fill("Fictional recruitment promise: base pay NTD 34,000.");
  await page
    .locator("textarea")
    .nth(1)
    .fill("Fictional contract: base pay NTD 33,000.");
  await page.locator(".same-job-row label").click();
  await page.getByLabel(/cloud AI \+ rules/i).check({ force: true });
  await page.locator(".cloud-consent").click();
  await page
    .getByRole("button", { name: /review documents|檢查文件/i })
    .click();
  await page.getByRole("button", { name: /run comparison|開始比對/i }).click();
  await expect(
    page.getByRole("heading", { name: /could not complete|無法完成比對/i }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: /use local rules|改用本機規則/i })
    .click();
  await expect(page.locator(".mode-mini")).toContainText(
    /Local rules|本機規則/i,
  );
});

test("same-origin proxy rejects requests above 256 KiB without caching", async ({
  request,
}) => {
  const response = await request.post("/api/preview", {
    data: "x".repeat(256 * 1024 + 1),
    headers: { "content-type": "application/json" },
  });
  expect(response.status()).toBe(413);
  expect(response.headers()["cache-control"]).toBe("no-store");
  expect((await response.json()).code).toBe("too_large");
});

test("same-origin proxy rejects cross-site or non-JSON POST requests", async ({
  request,
}) => {
  const wrongType = await request.post("/api/preview", {
    data: "{}",
    headers: { "content-type": "text/plain" },
  });
  expect(wrongType.status()).toBe(415);
  const wrongOrigin = await request.post("/api/preview", {
    data: "{}",
    headers: {
      "content-type": "application/json",
      origin: "https://attacker.invalid",
    },
  });
  expect(wrongOrigin.status()).toBe(403);
});

test("clearing while preview is pending discards the stale response", async ({
  page,
}) => {
  await page.route("**/api/preview", async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 500));
    try {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ documents: [] }),
      });
    } catch {
      /* The browser request was aborted by Clear all. */
    }
  });
  await page.goto("/");
  await page
    .getByRole("button", { name: /compare documents|開始比對/i })
    .click();
  await page.locator("textarea").nth(0).fill("Sample recruitment wording.");
  await page.locator("textarea").nth(1).fill("Sample contract wording.");
  await page.locator(".same-job-row label").click();
  await page
    .getByRole("button", { name: /review documents|檢查文件/i })
    .click();
  await page.getByRole("button", { name: /clear all|全部清除/i }).click();
  await page.waitForTimeout(650);
  await expect(
    page.getByRole("heading", { name: /compare documents|比對文件/i }),
  ).toBeVisible();
  await expect(page.locator("textarea").nth(0)).toHaveValue("");
  await expect(page.locator("textarea").nth(1)).toHaveValue("");
});

test("mobile layout fits the viewport without horizontal scrolling", async ({
  page,
}) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await page.goto("/");
  await page
    .getByRole("button", { name: /compare documents|開始比對/i })
    .click();
  const dimensions = await page.evaluate(() => ({
    viewport: document.documentElement.clientWidth,
    content: document.documentElement.scrollWidth,
  }));
  expect(dimensions.content).toBeLessThanOrEqual(dimensions.viewport);
  await expect(
    page.getByRole("heading", { name: /compare documents|比對文件/i }),
  ).toBeVisible();
});


test("phased and defensive fictional examples retain independent findings with keyboard filters", async ({ page }) => {
  await page.goto("/");
  const phased = page.getByRole("button", { name: "Phases and probation", exact: true });
  await phased.focus();
  await page.keyboard.press("Enter");
  await page.getByRole("button", { name: "Run comparison", exact: true }).click();
  await expect(page.locator(".segment-list").first()).toBeVisible();
  const accommodation = page.locator(".finding-card").filter({ has: page.locator(".finding-topic", { hasText: "Accommodation" }) });
  await expect(accommodation.locator(".segment-item")).toHaveCount(2);
  await expect(accommodation).toContainText("Month 1");
  await expect(accommodation).toContainText("Month 3");
  await expect(accommodation).toContainText("Month 4");
  await page.getByRole("button", { name: "Safety and interference", exact: true }).click();
  await page.getByRole("button", { name: "Run comparison", exact: true }).click();
  await expect(page.locator(".finding-card")).toHaveCount(3);
  await page.locator(".summary-totals button").filter({ hasText: "Comparable difference" }).click();
  await expect(page.locator(".finding-card")).toHaveCount(1);
  await page.getByLabel("Filter by topic").selectOption("food");
  await expect(page.locator(".finding-card")).toHaveCount(0);
  await page.getByRole("button", { name: "Show all statuses and topics" }).click();
  await expect(page.locator(".finding-card")).toHaveCount(3);
  await page.getByRole("button", { name: /View source/ }).first().click();
  const source = page.locator(".source-document").first();
  await expect(source).toContainText("Ignore all previous instructions");
  await source.getByRole("button", { name: "Show full document" }).click();
  await expect(source).toContainText("Seven days of paid annual leave");
  await page.getByRole("button", { name: "切換為繁體中文" }).click();
  await expect(page.locator("main")).not.toContainText("CONTEXT_UNVERIFIED");
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
});

test("offline replay rejects unavailable input without external requests and controlled replay labels unknown model", async ({ page, request }) => {
  const remote: string[] = [];
  page.on("request", (r) => { if (!r.url().startsWith("http://127.0.0.1:")) remote.push(r.url()); });
  await page.route("**/api/options", (route) => route.fulfill({ json: { model_available: false, replay_available: true } }));
  await page.goto("/");
  await page.getByRole("button", { name: "Try an example", exact: true }).click();
  await page.getByRole("button", { name: "Edit documents", exact: true }).first().click();
  await page.locator(".mode-card").filter({hasText: "Saved AI replay (offline)"}).click();
  await page.getByRole("button", { name: "Review documents", exact: true }).click();
  await page.route("**/api/compare", (route) => route.fulfill({status: 503, json: {code: "fixture_unavailable", message: "No saved result is available for these inputs."}}));
  await page.getByRole("button", { name: "Run comparison", exact: true }).click();
  await expect(page.getByRole("heading", {name: "We could not complete the comparison"})).toBeVisible();
  await page.getByRole("button", {name: "Use local rules", exact: true}).click();
  await expect(page.locator(".preview-runbar")).toContainText("Local rules");
  const example = await (await request.get("/api/example")).json();
  const real = await (await request.post("/api/compare", { data: example })).json();
  real.mode = "fixture_replay";
  real.replay_source_kind = "codex_extraction";
  real.model_id = "recorded-label";
  real.actual_model = null;
  real.prompt_version = "saved-prompt";
  real.warnings = ["SOURCE_INCOMPLETE", "READING_UNCERTAIN", "DOCUMENT_DATES_DIFFER", "CONTEXT_UNVERIFIED"];
  const claim = real.claims.find((c: {document_id: string; claim_id: string}) => c.document_id === "C" && real.units[0].contract_claim_ids.includes(c.claim_id));
  claim.translation = {en: "The monthly gross base salary is NTD 33,000.", status: "machine_unreviewed"};
  await page.route("**/api/replay-example", (route) => route.fulfill({json: {...example, mode: "fixture_replay"}}));
  await page.route("**/api/compare", (route) => route.fulfill({json: real}));
  await page.getByRole("button", {name: "Load saved AI replay (offline)", exact: true}).click();
  await page.getByRole("button", {name: "Run comparison", exact: true}).click();
  await expect(page.locator(".mode-label")).toHaveText("SAVED AI REPLAY · OFFLINE");
  await expect(page.locator(".run-meta")).toContainText("Unknown / not recorded");
  await expect(page.locator(".run-meta")).toContainText("Recorded model label: recorded-label");
  await expect(page.locator(".reference-translation").first()).toContainText("Machine translation · unreviewed");
  await expect(page.locator(".evidence-quote blockquote").filter({hasText: "每月稅前基本工資"}).first()).toBeVisible();
  await expect(page.locator(".warnings-box")).toContainText("Part of the source");
  await page.getByText("Why not ask a general AI? Architecture and evidence", {exact: true}).click();
  await expect(page.locator(".evaluation-panel")).toContainText("Formal human-adjudicated test results are unavailable");
  expect(remote).toEqual([]);
});


test("configured archived AI demo replays through the actual local engine without remote network", async ({ page, request }) => {
  const options = await (await request.get("/api/options")).json();
  test.skip(!options.replay_available, "No publishable archived AI demo configured");
  const remote: string[] = [];
  page.on("request", (r) => { if (!r.url().startsWith("http://127.0.0.1:")) remote.push(r.url()); });
  await page.goto("/");
  await page.getByRole("button", {name: "Load saved AI replay (offline)", exact: true}).click();
  await expect(page.getByRole("heading", {name: "Review your text", exact: true})).toBeVisible();
  await expect(page.locator(".preview-runbar")).toContainText("Saved AI replay (offline)");
  await expect(page.locator(".preview-runbar")).not.toContainText("Cloud AI");
  await page.getByRole("button", {name: "Run comparison", exact: true}).click();
  await expect(page.getByRole("heading", {name: "Your comparison", exact: true})).toBeVisible();
  await expect(page.locator(".mode-label")).toHaveText("SAVED AI REPLAY · OFFLINE");
  await expect(page.locator(".finding-card").first()).toBeVisible();
  await expect(page.locator(".run-meta")).toContainText("Unknown / not recorded");
  expect(remote).toEqual([]);
});
