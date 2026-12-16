import { readFile } from "node:fs/promises";
import { expect, test } from "@playwright/test";
import type { CompareRequest, CompareResponse, DirectBaseline, Document, ReplayOption } from "../src/lib/contracts";

test("a change to the full-month condition replaces the pay difference with a question", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: /切換為繁體中文/ }).click();
  await page.getByRole("button", { name: "看範例" }).click();
  const preview = page.getByRole("heading", { name: "確認文件內容" });
  const run = page.getByRole("button", { name: "開始比對" });
  await expect(preview).toBeVisible();
  await run.click();
  await expect(page.locator(".next-question")).toContainText("稅前基本工資");
  await page.locator(".result-tools").getByRole("button", { name: "修改文件" }).click();
  const ad = page.locator("textarea").first();
  await ad.fill((await ad.inputValue()).replace("per full month", "per month"));
  await page.getByRole("button", { name: "檢查文件", exact: true }).click();
  await expect(preview).toBeVisible();
  await run.click();
  const salary = page.locator(".finding-card").first();
  await expect(salary).toContainText("不可直接比較");
  await expect(salary).toContainText("工作滿整月");
  await expect(salary.locator(".calculation-expression")).toHaveCount(0);
  await expect(page.locator(".next-question")).toContainText("住宿");
});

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

test("submitting an incomplete date opens its document settings and focuses the date", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Compare documents" }).click();
  await page.locator("textarea").first().fill("Fictional job.");
  await page.locator("textarea").last().fill("Fictional contract.");
  await page.locator(".same-job-row label").click();
  const settings = page.locator(".doc-settings").first();
  const summary = settings.locator("summary");
  await summary.click();
  const date = settings.locator('input[type="date"]');
  await date.focus();
  await page.keyboard.type("12");
  expect(await date.evaluate((input: HTMLInputElement) => input.validity.badInput)).toBe(true);
  await summary.click();
  await expect(date).toBeHidden();
  await page.getByRole("button", { name: "Review documents" }).click();
  await expect(date).toBeVisible();
  await expect(date).toBeFocused();
  await date.fill("2026-12-16");
  await summary.click();
  await expect(summary).toContainText("2026-12-16");
  await page.getByRole("button", { name: "Review documents" }).click();
  await expect(page.locator(".preview-runbar")).toBeVisible();
});

test("the size error stays visible outside collapsed settings", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Compare documents" }).click();
  await page.locator("textarea").first().fill("A".repeat(12_001));
  await expect(page.locator(".advanced-settings")).toHaveJSProperty("open", false);
  const error = page.locator("form").getByRole("alert");
  await expect(error).toBeVisible();
  await expect(error).toHaveText("The text exceeds the supported size. Nothing was cut off.");
  await page.locator("textarea").first().fill("A".repeat(12_000));
  await expect(error).toHaveCount(0);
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
  await page.locator(".doc-settings summary").first().click();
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
  await page.locator(".advanced-settings summary").click();
  await page.getByLabel(/cloud AI \+ rules/i).check({ force: true });
  const advanced = page.locator(".advanced-settings summary");
  await advanced.click();
  await expect(advanced).toContainText("Cloud AI + rules");
  await page.getByRole("button", { name: "Review documents" }).click();
  await expect(page.locator("#review-blocker")).toBeVisible();
  await expect(page.locator("#review-blocker")).toContainText("agree to send the documents to OpenAI");
  await expect(page.getByRole("button", { name: "Run comparison" })).toBeDisabled();
  await page.locator(".cloud-consent").click();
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
  await expect(accommodation).toContainText("From month 4, is there a fee");
  await expect(page.getByRole("button", { name: "Safety and interference", exact: true })).toBeHidden();
  await page.getByText(/Switch example · Phases and probation/).click();
  await page.getByRole("button", { name: "Safety and interference", exact: true }).click();
  await page.getByRole("button", { name: "Run comparison", exact: true }).click();
  await expect(page.locator(".finding-card")).toHaveCount(3);
  await page.locator(".summary-totals button").filter({ hasText: "Comparable difference" }).click();
  await expect(page.locator(".finding-card")).toHaveCount(1);
  const clearStatus = page.getByRole("button", { name: /Clear status/ });
  await expect(clearStatus).toBeVisible();
  await page.emulateMedia({ media: "print" });
  await expect(page.locator(".clear-status")).toBeHidden();
  await page.emulateMedia({ media: "screen" });
  await clearStatus.press("Enter");
  await expect(page.locator(".filter-settings summary")).toBeFocused();
  await expect(page.locator(".finding-card")).toHaveCount(3);
  await page.locator(".summary-totals button").filter({ hasText: "Comparable difference" }).click();
  await expect(page.locator(".finding-card")).toHaveCount(1);
  await page.locator(".filter-settings summary").click();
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
  const example = await (await request.get("/api/example")).json();
  await page.route("**/api/replay-example", (route) => route.fulfill({json: {...example, mode: "fixture_replay"}}));
  await page.goto("/");
  await page.locator(".home-backup summary").click();
  await page.locator(".replay-chip").click();
  await page.route("**/api/compare", (route) => route.fulfill({status: 503, json: {code: "fixture_unavailable", message: "No saved result is available for these inputs."}}));
  await page.getByRole("button", { name: "Run comparison", exact: true }).click();
  await expect(page.getByRole("heading", {name: "We could not complete the comparison"})).toBeVisible();
  await expect(page.locator(".error-panel")).toContainText("No saved result");
  await expect(page.getByRole("button", {name: "Use local rules"})).toHaveCount(0);
  await page.getByRole("button", {name: "Return to documents"}).click();
  await expect(page.locator(".preview-runbar")).toContainText("Saved AI replay (offline)");
  const real = await (await request.post("/api/compare", { data: example })).json();
  real.mode = "fixture_replay";
  real.replay_source_kind = "codex_extraction";
  real.model_id = "recorded-label";
  real.actual_model = null;
  real.prompt_version = "saved-prompt";
  real.warnings = ["SOURCE_INCOMPLETE", "READING_UNCERTAIN", "DOCUMENT_DATES_DIFFER", "CONTEXT_UNVERIFIED"];
  const claim = real.claims.find((c: {document_id: string; claim_id: string}) => c.document_id === "C" && real.units[0].contract_claim_ids.includes(c.claim_id));
  claim.translation = {en: "The monthly gross base salary is NTD 33,000.", status: "machine_unreviewed"};
  await page.route("**/api/compare", (route) => route.fulfill({json: real}));
  await page.locator(".advanced-settings summary").click();
  await page.getByRole("button", {name: "Load saved AI replay (offline)", exact: true}).click();
  await page.getByRole("button", {name: "Run comparison", exact: true}).click();
  await expect(page.locator(".mode-label")).toHaveText("Saved AI replay · offline");
  await expect(page.locator(".run-meta")).toContainText("Unknown / not recorded");
  await expect(page.locator(".run-meta")).toContainText("Recorded model label: recorded-label");
  await expect(page.locator(".reference-translation").first()).toContainText("Machine translation · unreviewed");
  await expect(page.locator(".evidence-quote blockquote").filter({hasText: "每月稅前基本工資"}).first()).toBeVisible();
  await expect(page.locator(".warnings-box")).toContainText("Part of the source");
  await page.getByText("Why not ask a general AI? Architecture and evidence", {exact: true}).click();
  await expect(page.locator(".evaluation-panel")).toContainText("Formal human-adjudicated test results are unavailable");
  expect(remote).toEqual([]);
});


test("direct-model comparison shows scope and quote badges without changing the five-state summary", async ({ page }) => {
  const example: CompareRequest = {
    locale: "en",
    same_job: true,
    topics: ["income"],
    mode: "local",
    cloud_consent: false,
    direct_baseline: false,
    documents: [
      { role: "advertisement", text: "Base salary is NTD 34,000.", language: "en", scope: "full", document_date: null, missing_attachment: false, unclear_ranges: [] },
      { role: "contract", text: "每月底薪新臺幣33,000元。", language: "zh-TW", scope: "full", document_date: null, missing_attachment: false, unclear_ranges: [] },
    ],
  };
  const documents: Document[] = example.documents.map((doc, index) => {
    const id = index === 0 ? "A" : "C";
    return {
      ...doc, id, sha256: "fake-hash",
      paragraphs: [{ id: `${id}01`, start_char: 0, end_char: doc.text.length, text: doc.text, reading_status: "readable", source_page: null }],
    };
  });
  const result: CompareResponse = {
    schema_version: "1.0", run_id: "fake-run", mode: "live",
    model_id: "same-model", actual_model: "same-model-snapshot", prompt_version: "fake-extract", rules_version: "fake-rules",
    documents, claims: [], warnings: [], timing_ms: 60, subtotal: null, direct_baseline: null,
    summary_counts: { CONSISTENT: 0, COMPARABLE_DIFFERENCE: 1, NOT_DIRECTLY_COMPARABLE: 0, ONE_SIDED: 0, INSUFFICIENT_OR_UNCERTAIN: 0 },
    units: [{
      unit_id: "verified-pay", topic: "income", subtype: "base_salary", anchor_claim_id: null,
      contract_claim_ids: [], other_ad_claim_ids: [], status: "COMPARABLE_DIFFERENCE", reason_codes: [], evidence_spans: [], basis: {}, segments: [], calculation: null, uncertainties: [],
      explanation_en: "Base pay differs.", explanation_zh: "基本薪資有差異。", questions_en: [], questions_zh: [],
    }],
  };
  const verified = { document_id: "A", paragraph_id: "A01", start_char: 0, end_char: documents[0].text.length, quote: documents[0].text, verified: true } as const;
  const baseline: DirectBaseline = {
    source: "live", provider: "openai", model_id: "same-model", actual_model: "same-model-snapshot", prompt_version: "fake-direct", latency_ms: 55,
    out_of_scope_count: 1, unverified_evidence_count: 1, error_code: null,
    units: [
      { topic: "income", subtype: "base_salary", status: "CONSISTENT", reason_codes: [], evidence: [verified], in_scope: true, evidence_verified: true },
      { topic: "food", subtype: "long-model-subtype".repeat(10), status: "ONE_SIDED", reason_codes: [], evidence: [{ ...verified, start_char: 1, verified: false }], in_scope: false, evidence_verified: false },
    ],
  };
  const runs: CompareRequest[] = [];
  await page.route("**/api/options", (route) => route.fulfill({ json: { model_available: true, replay_available: true, replay_has_baseline: true } }));
  await page.route("**/api/examples", (route) => route.fulfill({ json: [] }));
  await page.route("**/api/evaluation-summary", (route) => route.fulfill({ json: { available: false } }));
  await page.route("**/api/example", (route) => route.fulfill({ json: example }));
  await page.route("**/api/preview", (route) => route.fulfill({ json: { documents } }));
  await page.route("**/api/compare", (route) => {
    const body = route.request().postDataJSON() as CompareRequest;
    runs.push(body);
    return route.fulfill({ json: { ...result, direct_baseline: body.direct_baseline ? baseline : null } });
  });

  await page.goto("/");
  await page.getByRole("button", { name: "Try an example", exact: true }).click();
  await page.getByRole("button", { name: "Edit documents", exact: true }).first().click();
  await page.locator(".advanced-settings summary").click();
  await page.route("**/api/replay-example", route => route.fulfill({ json: { ...example, mode: "fixture_replay" } }));
  await page.locator(".replay-chip").click();
  await expect(page.getByRole("checkbox", { name: "Show the saved direct-model answer (V0)" })).toBeChecked();
  await page.getByRole("button", { name: "Edit documents", exact: true }).first().click();
  await page.locator(".advanced-settings summary").click();
  await page.locator(".mode-card").filter({ hasText: "Cloud AI + rules" }).click();
  const option = "Also ask the same model directly (V0 comparison · one extra cloud request)";
  await expect(page.getByRole("checkbox", { name: option })).not.toBeChecked();
  await page.getByRole("button", { name: "Review documents", exact: true }).click();
  await page.locator(".cloud-consent").click();
  await page.getByRole("button", { name: "Run comparison", exact: true }).click();

  const summaryCounts = page.locator(".summary-totals button b");
  const panel = page.getByRole("region", { name: "Same model, asked directly (V0) vs this system" });
  await expect(summaryCounts).toHaveText(["0", "1", "0", "0", "0"]);
  await expect(panel).toHaveCount(0);
  await page.locator(".results-actions").getByRole("button", { name: "Edit documents" }).click();
  await page.locator(".advanced-settings summary").click();
  await page.getByText(option, { exact: true }).click();
  await page.getByRole("button", { name: "Review documents", exact: true }).click();
  await expect(page.getByRole("checkbox", { name: option })).toBeChecked();
  await expect(page.locator(".cloud-consent input")).not.toBeChecked();
  await page.locator(".cloud-consent").click();
  await page.getByRole("button", { name: "Run comparison", exact: true }).click();

  await page.locator(".baseline-details summary").click();
  await expect(panel).toBeVisible();
  for (const label of ["Live", "Outside selected topics", "Quote not found at stated position", "Quotes verified", "Matches", "Comparable difference"]) {
    await expect(panel.getByText(label, { exact: true })).toBeVisible();
  }
  await expect(panel.locator(".baseline-counts dd")).toHaveText(["1", "2", "1", "1", "1"]);
  await expect(panel.locator(".baseline-topic.differs h3")).toHaveText(["PayConclusions differ"]);
  await expect(panel.locator(".baseline-model-label")).toHaveText(["base pay", "long-model-subtype".repeat(10)]);
  await expect(summaryCounts).toHaveText(["0", "1", "0", "0", "0"]);
  expect(runs.map(({ mode, cloud_consent, direct_baseline }) => [mode, cloud_consent, direct_baseline])).toEqual([
    ["live", true, false], ["live", true, true],
  ]);
  await page.setViewportSize({ width: 360, height: 800 });
  expect(await panel.evaluate((element) => element.scrollWidth <= element.clientWidth)).toBe(true);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.getByRole("button", { name: "切換為繁體中文" }).click();
  await expect(page.getByRole("region", { name: "同一模型直接判讀（V0）vs 本系統" })).toContainText("引文位置無法驗證");
});

test("multiple saved replays load the selected ID and its V0 availability", async ({ page }) => {
  const metadata = {
    provider: "openai",
    model_id: "fake-replay",
    actual_model: null,
    prompt_version: "saved-prompt",
    source_kind: "live_run",
  } as const;
  const replays: ReplayOption[] = [
    { ...metadata, id: "standard", scenario_id: "standard", name_en: "Standard comparison", name_zh: "標準綜合案例", has_baseline: true },
    { ...metadata, id: "phased", scenario_id: "phased", name_en: "Phases and probation", name_zh: "分期條件與試用期", has_baseline: false },
  ];
  await page.route("**/api/options", (route) => route.fulfill({ json: {
    model_available: false, replay_available: true, replay_has_baseline: true, replays,
  } }));
  await page.route("**/api/examples", (route) => route.fulfill({ json: [] }));
  await page.route("**/api/evaluation-summary", (route) => route.fulfill({ json: { available: false } }));
  const ids: (string | null)[] = [];
  await page.route(/\/api\/replay-example(?:\?.*)?$/, (route) => {
    const id = new URL(route.request().url()).searchParams.get("id");
    ids.push(id);
    const example: CompareRequest = {
      locale: "en", same_job: true, topics: ["income"], mode: "fixture_replay",
      direct_baseline: false, cloud_consent: false,
      documents: [
        { role: "advertisement", text: `Fictional ${id} recruitment.`, language: "en", scope: "full", document_date: null, missing_attachment: false, unclear_ranges: [] },
        { role: "contract", text: "虛構契約。", language: "zh-TW", scope: "full", document_date: null, missing_attachment: false, unclear_ranges: [] },
      ],
    };
    return route.fulfill({ json: example });
  });
  await page.route("**/api/preview", (route) => {
    const { documents } = route.request().postDataJSON() as CompareRequest;
    return route.fulfill({ json: {
      documents: documents.map((doc, index) => ({ ...doc, id: index === 0 ? "A" : "C", sha256: "fake", paragraphs: [] })),
    } });
  });

  await page.setViewportSize({ width: 360, height: 800 });
  await page.goto("/");
  await page.locator(".advanced-settings summary").click();
  const first = page.getByRole("button", { name: "Saved AI replay · Standard comparison", exact: true });
  const second = page.getByRole("button", { name: "Saved AI replay · Phases and probation", exact: true });
  const baseline = page.getByRole("checkbox", { name: "Show the saved direct-model answer (V0)" });
  await expect(first).toBeVisible();
  await expect(second).toBeVisible();
  await first.click();
  await expect(baseline).toBeChecked();
  await page.locator(".advanced-settings summary").click();
  await expect(first).toHaveAttribute("aria-pressed", "true");
  await second.click();
  await expect(baseline).toHaveCount(0);
  await expect(first).toHaveAttribute("aria-pressed", "false");
  await expect(second).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator(".preview-runbar")).toContainText("Saved AI replay (offline)");
  expect(ids).toEqual(["standard", "phased"]);
  await page.getByRole("button", { name: "切換為繁體中文" }).click();
  await expect(page.getByRole("button", { name: "已封存 AI 回放・標準綜合案例", exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "已封存 AI 回放・分期條件與試用期", exact: true })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.getByRole("button", { name: "修改文件", exact: true }).first().click();
  await expect(page.locator(".advanced-settings")).toHaveJSProperty("open", false);
  await expect(page.locator(".current-mode")).toBeVisible();
  await expect(page.locator(".current-mode")).toContainText("已封存 AI 回放（離線）");
  await page.getByRole("button", { name: /Switch to English/ }).click();
  await expect(page.locator(".current-mode")).toContainText("Saved AI replay (offline)");
  await expect(page.locator(".advanced-settings summary")).toContainText("Topics 1/");
});

test("configured archived AI demo replays through the actual local engine without remote network", async ({ page, request }) => {
  const options = await (await request.get("/api/options")).json();
  test.skip(!options.replay_available, "No publishable archived AI demo configured");
  const remote: string[] = [];
  page.on("request", (r) => { if (!r.url().startsWith("http://127.0.0.1:")) remote.push(r.url()); });
  await page.goto("/");
  // The first offered replay matches options.replay_metadata; label differs when several are configured.
  await page.locator(".advanced-settings summary").click();
  await page.getByRole("button", {name: /^(Load saved AI replay \(offline\)|Saved AI replay · )/}).first().click();
  await expect(page.getByRole("heading", {name: "Review your text", exact: true})).toBeVisible();
  await expect(page.locator(".preview-runbar")).toContainText("Saved AI replay (offline)");
  await expect(page.locator(".preview-runbar")).not.toContainText("Cloud AI");
  await page.getByRole("button", {name: "Run comparison", exact: true}).click();
  await expect(page.getByRole("heading", {name: "Your comparison", exact: true})).toBeVisible();
  await expect(page.locator(".mode-label")).toHaveText("Saved AI replay · offline");
  await expect(page.locator(".finding-card").first()).toBeVisible();
  await expect(page.locator(".run-meta")).toContainText(options.replay_metadata?.actual_model || "Unknown / not recorded");
  if (options.replay_has_baseline) {
    const panel = page.getByRole("region", { name: "Same model, asked directly (V0) vs this system" });
    await page.locator(".baseline-details summary").click();
    await expect(panel).toBeVisible();
    await expect(panel.locator(".baseline-source")).toHaveText("Saved replay");
  }
  expect(remote).toEqual([]);
});

test("classroom documents separate payer, salary and two service bands", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: /compare documents/i }).click();
  const files = page.locator('input[type="file"]');
  await files.nth(0).setInputFiles("../docs/classroom/offer-en.txt");
  await files.nth(1).setInputFiles("../docs/classroom/terms-zh.txt");
  await expect(page.locator("textarea").nth(1)).toHaveValue(/七號線/);
  await page.locator(".same-job-row label").click();
  await page.getByRole("button", { name: /review documents/i }).click();
  await page.getByRole("button", { name: /run comparison/i }).click();
  const cards = page.locator(".finding-card");
  await expect(cards).toHaveCount(6);
  await expect(cards.nth(0).locator(".calculation-expression")).toContainText("500");
  await expect(cards.nth(1)).toContainText(/different parties/);
  await expect(cards.nth(1).locator(".calculation-expression")).toHaveCount(0);
  await expect(cards.nth(4)).toContainText("A07");
  await expect(cards.nth(4)).toContainText("C07");
  await expect(cards.nth(4)).not.toContainText("C08");
  await expect(cards.nth(5)).toContainText("C08");
  await expect(cards.nth(5)).toContainText("Matches");
});

test("a manual mode survives case switches and home until clear", async ({ page }) => {
  await page.route("**/api/options", route => route.fulfill({ json: { model_available: true } }));
  await page.goto("/");
  await page.locator(".case-card-button").first().click();
  await page.locator(".advanced-settings summary").click();
  await page.locator(".mode-card").filter({ hasText: "Local rules (recommended)" }).click();
  await page.locator(".preview-runbar .button-primary").click();
  await page.locator(".result-tools summary").click();
  await page.locator(".result-tools .example-chip").nth(1).click();
  await expect(page.locator(".mode-mini")).toContainText("Local rules (recommended)");
  await page.locator(".topbar .brand").click();
  await page.locator(".hero-actions .button-primary").click();
  await expect(page.locator('input[value="local"]')).toBeChecked();
  await page.locator(".form-footer .button-quiet").click();
  await expect(page.locator('input[value="live"]')).toBeChecked();
  await page.locator(".workspace-examples .example-chip").first().click();
  await page.locator(".cloud-consent").click();
  await page.locator(".workspace-examples .example-chip").nth(1).click();
  await expect(page.locator(".cloud-consent input")).not.toBeChecked();
  await expect(page.locator(".preview-runbar .button-primary")).toBeDisabled();
});

for (const available of [false, true]) {
  test(`replay requires a saved case and editing restores the default (cloud: ${available})`, async ({ page, request }) => {
    const example = await (await request.get("/api/example")).json();
    await page.route("**/api/options", route => route.fulfill({ json: {
      model_available: available, replay_available: true, replay_has_baseline: true,
    } }));
    let loads = 0;
    await page.route("**/api/replay-example", route => {
      loads++;
      return route.fulfill({ json: { ...example, mode: "fixture_replay" } });
    });
    await page.goto("/");
    await page.locator(".hero-actions .button-primary").click();
    await page.locator("textarea").first().fill("A fictional offer");
    await page.locator(".advanced-settings summary").click();
    await expect(page.locator('input[value="fixture_replay"]')).toHaveCount(0);
    await expect(page.locator("textarea").first()).toHaveValue("A fictional offer");
    expect(loads).toBe(0);
    await page.locator(".replay-chip").click();
    await expect(page.locator(".mode-mini")).toContainText("Saved AI replay (offline)");
    expect(loads).toBe(1);
    await page.locator(".preview-document .text-button").first().click();
    await expect(page.locator("textarea").first()).toHaveValue(example.documents[0].text);
    await page.locator("textarea").first().fill("Edited fictional offer");
    await expect(page.locator('input[name="mode"]:checked')).toHaveValue(available ? "live" : "local");
    await page.locator(".form-footer .button-primary").click();
    await expect(page.locator(".mode-mini")).toContainText(available ? "Cloud AI + rules" : "Local rules");
    if (available) {
      await expect(page.locator(".cloud-consent input")).not.toBeChecked();
      await expect(page.locator(".baseline-option input")).not.toBeChecked();
    }
    expect(loads).toBe(1);
  });
}

test("connection loss during preview and live submission never suggests an engine change", async ({ page }) => {
  await page.route("**/api/options", route => route.fulfill({ json: {
    hosted: true, model_available: true, replay_available: true,
  } }));
  await page.goto("/");
  await page.locator(".case-card-button").first().click();
  await page.locator(".preview-document .text-button").first().click();
  await page.route("**/api/preview", route => route.abort("internetdisconnected"), { times: 1 });
  await page.locator(".form-footer .button-primary").click();
  await expect(page.locator("form .form-error")).toContainText("Cannot connect to the comparison service");
  await page.locator(".form-footer .button-primary").click();
  await page.locator(".locale-switch").click();
  for (const proxyError of [false, true]) {
    await page.route("**/api/compare", route => proxyError
      ? route.fulfill({ status: 503, json: { code: "backend_unavailable", message: "Local comparison unavailable" } })
      : route.abort("internetdisconnected"), { times: 1 });
    await page.locator(".cloud-consent").click();
    await page.locator(".preview-runbar .button-primary").click();
    await expect(page.locator(".error-panel")).toContainText("無法連線至比對服務");
    await expect(page.locator(".error-panel")).not.toContainText(/本機|回放|Local/);
    await page.locator(".error-panel button").click();
    await expect(page.locator(".cloud-consent input")).not.toBeChecked();
  }
});

test.describe("language preference", () => {
  test.use({ locale: "zh-TW" });

  test("follows a Chinese browser and remembers the reader's switch", async ({ page }) => {
    await page.goto("/");
    await expect(page.locator("html")).toHaveAttribute("lang", "zh-TW");
    await expect(page.getByRole("button", { name: "看範例", exact: true })).toBeVisible();
    await page.getByRole("button", { name: "EN: Switch to English" }).click();
    await expect(page.locator("html")).toHaveAttribute("lang", "en");
    await page.reload();
    await expect(page.locator("html")).toHaveAttribute("lang", "en");
    await expect(page.getByRole("button", { name: "Try an example", exact: true })).toBeVisible();
  });
});
