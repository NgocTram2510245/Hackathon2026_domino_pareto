/* Requires API demo mode with OFFICIAL_SOURCE_VERIFICATION_ENABLED=1 and running Vite. */
"use strict";

const assert = require("node:assert/strict");
const { createHash } = require("node:crypto");
const { cp, mkdtemp, readFile, writeFile, rm } = require("node:fs/promises");
const { tmpdir } = require("node:os");
const { join } = require("node:path");
const { test } = require("node:test");
const { chromium } = require("playwright-core");

const repo = process.env.TRUSTGATE_REPO || join(__dirname, "..");
const api = process.env.TRUSTGATE_BROWSER_API || "http://127.0.0.1:8000";
const simulation = process.env.TRUSTGATE_SIMULATION_URL || "http://demo-ute.localhost:5173";

test("the HCM-UTE tuition notice renders in the web app and the MV3 scan", { timeout: 60000 }, async () => {
  const dir = await mkdtemp(join(tmpdir(), "trustgate-obligation-"));
  const extension = join(dir, "extension");
  let context;
  let connection;
  try {
    await cp(join(repo, "extension"), extension, { recursive: true });
    const manifestPath = join(extension, "manifest.json");
    const manifest = JSON.parse(await readFile(manifestPath, "utf8"));
    manifest.host_permissions = [`${api}/*`, `${new URL(simulation).origin}/*`];
    await writeFile(manifestPath, JSON.stringify(manifest));
    const popupPath = join(extension, "popup.js");
    await writeFile(popupPath, (await readFile(popupPath, "utf8")).replace("http://127.0.0.1:8000", api));
    let extensionId = createHash("sha256").update(Buffer.from(manifest.key, "base64")).digest("hex")
      .slice(0, 32).replace(/[a-f0-9]/g, (digit) => String.fromCharCode(97 + parseInt(digit, 16)));
    const executablePath = process.env.TRUSTGATE_BROWSER_EXECUTABLE;
    const profile = join(dir, "profile");
    context = await chromium.launchPersistentContext(profile, {
      channel: executablePath ? undefined : "chromium", executablePath, headless: true,
      ignoreDefaultArgs: ["--disable-extensions"],
      args: executablePath ? ["--enable-unsafe-extension-debugging", "--remote-debugging-port=0"] :
        [`--disable-extensions-except=${extension}`, `--load-extension=${extension}`],
    });
    const simulationPage = await context.newPage();
    if (executablePath) {
      const [port] = (await readFile(join(profile, "DevToolsActivePort"), "utf8")).split("\n");
      connection = await chromium.connectOverCDP(`http://127.0.0.1:${port}`);
      const cdp = await connection.newBrowserCDPSession();
      extensionId = (await cdp.send("Extensions.loadUnpacked", { path: extension })).id;
      await cdp.detach();
    }
    async function openQr(scenario = "valid") {
      await simulationPage.goto(`${simulation}/student-payment?student_id=SV001&scenario=${scenario}`);
      await simulationPage.locator('input[value="VNPAY"]').check();
      await simulationPage.getByRole("button", { name: "Thanh toán", exact: true }).click();
    }
    await openQr();
    const claim = await simulationPage.locator(".invoice-context").innerText();
    assert.match(claim, /Học kỳ I · Năm học 2026–2027/);
    assert.match(claim, /Sinh viên đại học chính quy/);

    const web = await context.newPage();
    await web.goto(api);
    await web.locator("#page-text").fill(claim);
    await web.locator("#scan-submit").click();
    const webResult = web.locator(".official-payment");
    await webResult.getByRole("link", { name: "Mở PDF công văn gốc" }).first().waitFor();
    assert.match(await webResult.innerText(), /49\/TB-KHTC/);

    const popup = await context.newPage();
    await popup.goto(`chrome-extension://${extensionId}/popup.html`);
    await simulationPage.bringToFront();
    await popup.evaluate(() => document.querySelector("#scan").click());
    await popup.locator("#view-result:visible, #view-error:visible").first().waitFor({ timeout: 15000 });
    assert.equal(await popup.locator("#view-error").isHidden(), true, await popup.locator("#error-text").textContent());
    const popupResult = popup.locator(".official-payment");
    assert.match(await popupResult.innerText(), /49\/TB-KHTC/);
    const expiredWarning = popupResult.locator("details[open] .official-payment-expired").first();
    assert.equal(await expiredWarning.innerText(), "Hạn nộp công bố đã qua.");
    assert.deepEqual(await expiredWarning.evaluate((node) => {
      const style = getComputedStyle(node);
      return [style.color, style.fontWeight];
    }), ["rgb(185, 28, 28)", "700"]);
    assert.doesNotMatch(await popupResult.innerText(), /Tài liệu mô phỏng|TB-DEMO/);
    assert.match(await popupResult.getByRole("link", { name: "Mở PDF công văn gốc" }).first().getAttribute("href"),
      /^https:\/\/www\.hcmute\.edu\.vn\//);

    await openQr("destination");
    const qrImage = simulationPage.locator(".qr-frame img");
    await qrImage.scrollIntoViewIfNeeded();
    await simulationPage.waitForFunction(() => document.querySelector(".qr-frame img")?.naturalWidth > 0);
    await simulationPage.bringToFront();
    const scanResponse = popup.waitForResponse((response) => response.url() === `${api}/api/scan`);
    await popup.evaluate(() => document.querySelector("#rescan").click());
    const destination = await (await scanResponse).json();
    assert.ok(destination.obligation_verification.official_citations.some((citation) =>
      citation.document_number === "49/TB-KHTC"));
    assert.equal(destination.status, "RED", JSON.stringify(destination.reason_codes));
    assert.ok(!destination.reason_codes.includes("OFFICIAL_AMOUNT_MISMATCH"));
    await popupResult.getByRole("link", { name: "Mở PDF công văn gốc" }).first().waitFor();
  } finally {
    if (connection) await connection.close();
    if (context) await context.close();
    await rm(dir, { recursive: true, force: true });
  }
});
