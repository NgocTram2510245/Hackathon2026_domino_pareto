/* Run with Node and playwright-core. See docs/QR_ACQUISITION.md for setup. */
"use strict";

const assert = require("node:assert/strict");
const { createHash } = require("node:crypto");
const { mkdtemp, cp, readFile, writeFile, rm } = require("node:fs/promises");
const { createServer } = require("node:http");
const { tmpdir } = require("node:os");
const { join } = require("node:path");
const { test } = require("node:test");
const { chromium } = require("playwright-core");

const root = join(__dirname, "..");
const defaultApi = "http://127.0.0.1:8000";
const api = process.env.TRUSTGATE_BROWSER_API || defaultApi;
const simulation = process.env.TRUSTGATE_SIMULATION_URL || "http://127.0.0.1:5173";

async function listen(handler) {
  const server = createServer(handler);
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  return { server, origin: `http://127.0.0.1:${server.address().port}` };
}

test("MV3 popup acquisition, screenshot, and API handoff", { timeout: 120000 }, async (t) => {
  const dir = await mkdtemp(join(tmpdir(), "trustgate-browser-"));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const extension = join(dir, "extension");
  await cp(join(root, "extension"), extension, { recursive: true });
  const manifestPath = join(extension, "manifest.json");
  const manifest = JSON.parse(await readFile(manifestPath, "utf8"));
  assert.deepEqual(manifest.permissions, ["activeTab", "scripting", "storage"]);
  assert.deepEqual(manifest.host_permissions, ["http://127.0.0.1:8000/*"]);
  if (api !== defaultApi) {
    const popupPath = join(extension, "popup.js");
    const script = await readFile(popupPath, "utf8");
    await writeFile(popupPath, script.replace(JSON.stringify(defaultApi), JSON.stringify(api)));
    manifest.host_permissions = [`${api}/*`];
  }
  // A background extension document cannot receive a toolbar gesture in headless
  // Chromium. Grant capture/injection to the temporary copy only.
  manifest.host_permissions.push("<all_urls>");
  await writeFile(manifestPath, JSON.stringify(manifest));
  const extensionId = createHash("sha256").update(Buffer.from(manifest.key, "base64")).digest("hex")
    .slice(0, 32).replace(/[a-f0-9]/g, (digit) => String.fromCharCode(97 + parseInt(digit, 16)));
  const photos = new Map(await Promise.all(Object.entries({
    "/image.png": "dynamic/SV001.png", "/different.png": "partner.png",
  }).map(async ([path, file]) => [path, await readFile(join(root, "demo", "assets", file))])));
  const cross = await listen((request, response) => {
    const image = photos.get(request.url);
    response.writeHead(image ? 200 : 404, { "Content-Type": "image/png" });
    response.end(image);
  });
  t.after(() => cross.server.close());
  const image = '<img width="200" height="200" src="/image.png">';
  const crossImage = `<img width="210" height="210" src="${cross.origin}/image.png">`;
  const dataUrl = `data:image/png;base64,${photos.get("/image.png").toString("base64")}`;
  const fixtures = new Map([
    ["/mail", `<article><h2>Thông báo học phí</h2>${image}</article>`],
    ["/cross", crossImage],
    ["/banner", `<div style="width:1050px;height:440px;background:#fff url(${cross.origin}/image.png) 92% 75% / 150px no-repeat"></div>`],
    ["/small-banner", `<div style="width:910px;height:500px;image-rendering:pixelated;background:#fff url(${cross.origin}/image.png) 96% 92% / 84px no-repeat"></div>`],
    ["/background", '<div style="width:240px;height:240px;background:url(/image.png) center / contain no-repeat"></div>'],
    ["/dynamic", `<script>window.addQR = () => document.querySelector('main').insertAdjacentHTML('beforeend', ${JSON.stringify(image)});</script>`],
    ["/iframe", '<iframe src="/mail" width="500" height="350"></iframe>'],
    ["/svg", `<svg viewBox="0 0 200 200" width="200" height="200" xmlns="http://www.w3.org/2000/svg"><image href="${dataUrl}" width="200" height="200"/></svg>`],
    ["/empty", "<p>Không có ảnh.</p>"],
    ["/multi", `${image}<img src="/different.png" width="200" height="200">`],
    ["/multi-screen", `${crossImage}<img src="${cross.origin}/different.png" width="210" height="210">`],
    ["/multi-scale", `<div style="width:910px;height:500px;image-rendering:pixelated;background:#fff url(${cross.origin}/image.png) 96% 92% / 84px no-repeat"><img src="${cross.origin}/different.png" width="210" height="210"></div>`],
    ["/url", '<img src="/different.png" width="200" height="200">'],
  ]);
  for (const mode of ["canvas", "damaged"]) {
    fixtures.set(`/${mode}`, `<canvas width="240" height="240"></canvas><script>
      const qr = new Image();
      qr.onload = () => {
        const ctx = document.querySelector('canvas').getContext('2d');
        ctx.imageSmoothingEnabled = false;
        ctx.drawImage(qr, 0, 0, 240, 240);
        if (${mode === "damaged"}) {
          ctx.fillStyle = '#fff';
          ctx.fillRect(85, 85, 155, 155);
        }
        document.body.dataset.ready = 'yes';
      };
      qr.src = '/image.png';
    </script>`);
  }
  const fixture = await listen((request, response) => {
    const imageFile = photos.get(request.url);
    if (imageFile) {
      response.writeHead(200, { "Content-Type": "image/png" });
      return response.end(imageFile);
    }
    response.setHeader("Content-Type", "text/html; charset=utf-8");
    response.end(`<!doctype html><main>${fixtures.get(request.url) || ""}</main>`);
  });
  t.after(() => fixture.server.close());
  const context = await chromium.launchPersistentContext(join(dir, "profile"), {
    channel: "chromium", headless: true, viewport: { width: 1280, height: 900 }, deviceScaleFactor: 2,
    args: [`--disable-extensions-except=${extension}`, `--load-extension=${extension}`],
  });
  t.after(() => context.close());
  const popup = await context.newPage();
  await popup.goto(`chrome-extension://${extensionId}/popup.html`);
  const page = await context.newPage();
  await popup.evaluate(() => {
    window.probe = { logs: [], requests: [], captures: 0, rejectCapture: false, offline: false };
    const originalFetch = window.fetch.bind(window);
    const capture = chrome.tabs.captureVisibleTab.bind(chrome.tabs);
    chrome.tabs.captureVisibleTab = (...args) => {
      window.probe.captures++;
      return window.probe.rejectCapture ? Promise.reject(new Error("test rejection")) : capture(...args);
    };
    const debug = console.debug.bind(console);
    console.debug = (...args) => {
      if (args[0] === "[TrustGate]") window.probe.logs.push(args[1]);
      debug(...args);
    };
    window.fetch = (url, options) => {
      if (String(url).endsWith("/api/scan")) {
        window.probe.requests.push(JSON.parse(options.body));
        if (window.probe.offline) return Promise.reject(new TypeError("test offline"));
      }
      return originalFetch(url, options);
    };
  });
  assert.equal(await popup.locator(".manual").isHidden(), true);
  assert.equal(await popup.evaluate(() => window.probe.captures), 0);

  async function open(path) {
    await page.goto(fixture.origin + path);
    await page.bringToFront();
  }

  async function scan({ error = false, captureFailure = false, onStart } = {}) {
    await popup.evaluate(({ error, captureFailure }) => {
      Object.assign(window.probe, { logs: [], requests: [], captures: 0, offline: error, rejectCapture: captureFailure });
      const button = ["#scan", "#rescan", "#retry"].map((id) => document.querySelector(id))
        .find((node) => !node.closest("section").hidden);
      button.click();
    }, { error, captureFailure });
    if (onStart) await onStart();
    await popup.locator(error ? "#view-error" : "#view-result").waitFor({ state: "visible" });
    const probe = await popup.evaluate(() => window.probe);
    assert.equal(probe.requests.length, 1);
    assert.equal(probe.requests[0].qr_image_base64, undefined);
    assert.ok(probe.logs.every((log) => !("raw" in log || "page_text" in log || "url" in log)));
    return { request: probe.requests[0], captures: probe.captures, logs: probe.logs,
      text: await popup.locator(error ? "#error-text" : "#result").innerText() };
  }

  let vietqr;
  for (const [path, source] of [["/mail", "img"], ["/canvas", "canvas"], ["/svg", "svg"],
    ["/background", "background"], ["/iframe", "img"], ["/dynamic", "img"]]) {
    await t.test(`DOM ${path}`, async () => {
      await open(path);
      if (path === "/canvas") await page.locator('body[data-ready="yes"]').waitFor();
      const result = await scan(path === "/dynamic" ? { onStart: async () => {
        await popup.waitForFunction(() => window.probe.logs.some(({ event }) => event === "DOM_SCAN_STARTED"));
        await page.evaluate(() => window.addQR());
      } } : {});
      vietqr ||= result.request.qr_raw_payload;
      assert.match(vietqr, /^000201010212/);
      assert.equal(result.request.qr_raw_payload, vietqr);
      assert.equal(result.captures, 0);
      assert.equal(result.logs.find(({ event }) => event === "QR_DECODE_SUCCESS")?.source, source);
    });
  }

  await t.test("cross-origin screenshots, small banner QR, and zoom at DPR 2", async () => {
    await open("/cross");
    let result = await scan();
    assert.equal(result.request.qr_raw_payload, vietqr);
    assert.equal(result.captures, 1);
    assert.ok(result.logs.some(({ event }) => event === "DOM_IMAGE_ACCESS_FAILED"));
    await open("/small-banner");
    result = await scan();
    assert.equal(result.request.qr_raw_payload, vietqr, JSON.stringify(result.logs));
    assert.equal(result.captures, 1);
    await open("/banner");
    await popup.evaluate(async () => {
      const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
      await chrome.tabs.setZoom(tab.id, 1.25);
    });
    assert.ok(await page.evaluate(() => devicePixelRatio >= 2));
    result = await scan();
    assert.equal(result.request.qr_raw_payload, vietqr);
    assert.equal(result.captures, 1);
  });

  await t.test("no QR, rescan of changed content, and backend unavailable", async () => {
    await open("/empty");
    const empty = await scan();
    assert.equal(empty.captures, 1);
    assert.match(empty.text, /Không thấy mã QR/);
    assert.equal(await popup.locator(".manual").isVisible(), true);
    await page.locator("main").evaluate((main, markup) => main.insertAdjacentHTML("beforeend", markup), image);
    await page.locator("img").waitFor();
    assert.equal((await scan()).request.qr_raw_payload, vietqr);
    assert.equal(await popup.locator(".manual").isHidden(), true);
    assert.match((await scan({ error: true })).text, /127\.0\.0\.1:8000/);
  });

  await t.test("capture failure stays distinct from missing QR", async () => {
    await open("/cross");
    const result = await scan({ captureFailure: true });
    assert.equal(result.captures, 2);
    assert.equal(result.request.qr_raw_payload, undefined);
    assert.match(result.text, /Không chụp được/);
    assert.doesNotMatch(result.text, /Không thấy mã QR/);
  });

  await t.test("manual image fallback is one scan and rescan starts fresh", async () => {
    await open("/empty");
    await scan();
    const finished = popup.waitForResponse((response) => response.url() === `${api}/api/scan`);
    await popup.locator("#qr-file").setInputFiles(join(root, "demo", "assets", "dynamic", "SV001.png"));
    assert.equal((await (await finished).json()).qr.status, "DECODED");
    await popup.locator("#view-result").waitFor({ state: "visible" });
    assert.equal(await popup.locator(".manual").isHidden(), true);
    const result = await scan();
    assert.equal(result.request.qr_raw_payload, undefined);
    assert.equal(result.captures, 1);
  });

  await t.test("damaged QR is detected but unreadable", async () => {
    await open("/damaged");
    await page.locator('body[data-ready="yes"]').waitFor();
    const result = await scan();
    assert.equal(result.request.qr_raw_payload, undefined);
    assert.equal(result.request.qr_scan_status, "UNREADABLE");
    assert.equal(result.captures, 1);
  });

  await t.test("empty decoder output needs confirmed finder patterns to block a decoded QR", async () => {
    await open("/empty");
    await page.addScriptTag({ path: join(root, "extension", "vendor", "jsQR.js") });
    await page.addScriptTag({ path: join(root, "extension", "qr-decoder.js") });
    const results = await page.evaluate(async ({ dataUrl, expected }) => {
      const image = await createImageBitmap(await (await fetch(dataUrl)).blob());
      const canvas = new OffscreenCanvas(560, 320);
      canvas.getContext("2d").drawImage(image, 280, 36, 240, 240);
      image.close();
      const decode = window.jsQR;
      const outcomes = [];
      for (const confirmed of [false, true]) {
        let first = true;
        window.jsQR = (pixels, width, height, options) => {
          if (!first) return decode(pixels, width, height, options);
          first = false;
          const topLeft = { x: 32, y: 32 };
          const topRight = { x: 116, y: 32 };
          const bottomLeft = { x: 32, y: 116 };
          if (confirmed) options.onLocate({ topLeft, topRight, bottomLeft });
          return {
            chunks: [], data: "",
            location: { topLeftCorner: topLeft, topRightCorner: topRight, bottomLeftCorner: bottomLeft,
              bottomRightCorner: { x: 116, y: 116 } },
          };
        };
        const result = await window.trustGateQrDecoder.scan(canvas, canvas.width, canvas.height,
          performance.now() + 3000);
        outcomes.push({ correctPayload: result.codes.length === 1 && result.codes[0].raw === expected,
          suspected: result.suspected });
      }
      window.jsQR = decode;
      return outcomes;
    }, { dataUrl, expected: vietqr });
    assert.deepEqual(results, [
      { correctPayload: true, suspected: false },
      { correctPayload: true, suspected: true },
    ]);
  });

  await t.test("distinct QR payloads in DOM and in one screenshot are ambiguous", async () => {
    for (const path of ["/multi", "/multi-screen", "/multi-scale"]) {
      await open(path);
      const result = await scan();
      assert.equal(result.captures, path === "/multi" ? 0 : 1);
      assert.equal(result.request.qr_scan_status, "MULTIPLE");
      assert.equal(result.request.qr_raw_payload, undefined);
      assert.match(result.text, /nhiều mã QR/);
    }
  });

  await t.test("URL QR stays on the original tab and carries over to Web App", async () => {
    await open("/url");
    const original = popup.waitForResponse((response) => response.url() === `${api}/api/scan`);
    const result = await scan();
    const originalResult = await (await original).json();
    assert.match(result.request.qr_raw_payload, /^https?:\/\//);
    assert.equal(page.url(), fixture.origin + "/url");
    const repeated = [];
    const recordScan = (request) => {
      if (request.url() === `${api}/api/scan` && request.method() === "POST") repeated.push(request);
    };
    context.on("request", recordScan);
    const newPage = context.waitForEvent("page");
    await popup.locator("#details").evaluate((button) => button.click());
    const web = await newPage;
    await web.waitForURL(`${api}/`);
    await web.getByText("Kết quả từ Chrome Extension", { exact: true }).waitFor();
    assert.deepEqual(JSON.parse(await web.locator("#result .raw pre").textContent()), originalResult);
    assert.deepEqual(repeated, []);
    context.off("request", recordScan);
    await web.close();
  });

  await t.test("clearing the Web App ignores an outstanding scan result", async () => {
    const web = await context.newPage();
    try {
      await web.goto(api);
      let releaseRequest;
      let requestStarted;
      const holdRequest = new Promise((resolve) => { releaseRequest = resolve; });
      const started = new Promise((resolve) => { requestStarted = resolve; });
      await web.route(`${api}/api/scan`, async (route) => {
        requestStarted();
        await holdRequest;
        await route.continue();
      });
      await web.locator("#url").fill("https://example.test/tuition");
      await web.getByRole("button", { name: "Kiểm tra thanh toán", exact: true }).click();
      await started;
      const response = web.waitForResponse(`${api}/api/scan`);
      try {
        await web.locator("#clear-form").click();
        assert.equal(await web.getByRole("button", { name: "Kiểm tra thanh toán", exact: true }).isEnabled(), true);
      } finally {
        releaseRequest();
      }
      await (await response).finished();
      await web.waitForFunction(() => performance.getEntriesByName(`${location.origin}/api/scan`).length > 0);
      assert.equal(await web.locator("#result .empty-state").count(), 1);
      assert.equal(await web.getByRole("button", { name: "Kiểm tra thanh toán", exact: true }).isEnabled(), true);
    } finally {
      await web.close();
    }
  });

  await t.test("simulation student lookup, VNPAY selection, and QR verification", async () => {
    await page.goto(simulation);
    await page.locator('input[name="student_id"], input[id*="student"]').first().fill("SV001");
    await page.getByRole("button", { name: "Tìm kiếm", exact: true }).click();
    await page.locator('input[value="VNPAY"]').check();
    await page.getByRole("button", { name: "Thanh toán", exact: true }).click();
    await page.locator('img[src="/fixtures/SV001.png"]').waitFor();
    await page.bringToFront();
    const original = popup.waitForResponse((response) => response.url() === `${api}/api/scan`);
    const result = await scan();
    assert.equal(result.request.qr_raw_payload, vietqr);
    const verification = result.logs.find(({ event }) => event === "VERIFICATION_RESPONSE_RECEIVED");
    assert.equal(verification?.qrStatus, "DECODED");
    assert.equal(verification?.qrType, "VIETQR");
    assert.match(result.text, /Dữ liệu mô phỏng/);
    const originalResult = await (await original).json();
    assert.equal(originalResult.harness.qr_binding, "BOUND");
    const contextPanel = popup.locator(".context-summary");
    assert.match(await contextPanel.innerText(), /TrustGate AI đã phân tích được gì/);
    assert.match(await contextPanel.innerText(), /Trường Demo UTE/);
    assert.match(await contextPanel.innerText(), /12\.500\.000 VND/);
    assert.match(await contextPanel.innerText(), /Quét mã VietQR/);
    assert.match(await contextPanel.innerText(), /quy tắc cục bộ/);
    assert.match(await contextPanel.innerText(), /Khớp nguồn đối chứng về đích nhận/);
    assert.doesNotMatch(await contextPanel.innerText(), /INV-SV001|FEE-SV001|MSSV SV001/);
    assert.equal(await popup.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
    const newPage = context.waitForEvent("page");
    await popup.locator("#details").evaluate((button) => button.click());
    const web = await newPage;
    await web.waitForURL(`${api}/`);
    assert.deepEqual(JSON.parse(await web.locator("#result .raw pre").textContent()), originalResult);
    assert.match(await web.locator(".context-summary").innerText(), /Trường Demo UTE/);
    await web.close();
  });

  await t.test("context panel presents missing data and renders Gemini claims as text", async () => {
    await open("/empty");
    const { request } = await scan();
    assert.ok(request);
    assert.match(await popup.locator(".context-summary").innerText(), /Chưa nhận diện được/);
    await popup.evaluate(() => {
      const section = renderContextSummary({
        extracted: { university_name: '<img src=x onerror="window.contextInjected=true">',
          purpose: "TUITION", action: "PAY_TUITION", method: "BANK_TRANSFER" },
        extraction_source: "llm", qr: {}, checks: [],
      });
      document.querySelector("#result").replaceChildren(section);
    });
    assert.match(await popup.locator(".context-summary").innerText(), /Đã phân tích bằng Gemini/);
    assert.match(await popup.locator(".context-summary").innerText(), /Chuyển khoản ngân hàng/);
    assert.equal(await popup.locator(".context-summary img").count(), 0);
    assert.equal(await popup.evaluate(() => window.contextInjected), undefined);
    await popup.evaluate(() => {
      document.querySelector("#result").replaceChildren(renderContextSummary({
        extraction_source: "fallback", extracted: {}, qr: {}, checks: [],
        harness: { execution_trace: [], ai_analysis: {
          status: "FALLBACK", calls: 1, reason: "GEMINI_RATE_LIMIT", error_codes: ["GEMINI_RATE_LIMIT"],
        }},
      }));
    });
    assert.match(await popup.locator(".context-summary").innerText(), /sau 1 lượt gọi/);
    assert.match(await popup.locator(".context-summary").innerText(), /đang giới hạn lượt gọi/);
    await popup.evaluate(() => {
      document.querySelector("#result").replaceChildren(renderContextSummary({
        extraction_source: "llm", extracted: {}, qr: {}, checks: [],
        harness: { execution_trace: [], ai_analysis: {
          status: "USED", calls: 1, reason: "GROUNDED_MODEL_CONTEXT", error_codes: [],
        }},
      }));
    });
    assert.match(await popup.locator(".context-summary").innerText(), /Gemini đã bổ sung dữ kiện có căn cứ/);
  });

  await t.test("Gmail-like selected message excludes other page text and QR", async () => {
    const mail = "https://mail.google.com/mail/u/0/";
    await page.route(`${mail}**`, async (route) => {
      const url = new URL(route.request().url());
      const photo = photos.get(url.pathname.slice("/mail/u/0".length));
      if (photo) return route.fulfill({ contentType: "image/png", body: photo });
      await route.fulfill({ contentType: "text/html; charset=utf-8", body: `<div role="main">
        <div>UNRELATED_MESSAGE_INBOX <img width="180" height="180" src="${mail}different.png"></div>
        <article class="a3s"><p>Trường Demo UTE yêu cầu đóng học phí bằng VietQR.</p>
        <iframe title="Message attachment" sandbox="" width="240" height="240"
          srcdoc="&lt;img width='210' height='210' src='${dataUrl}'&gt;"></iframe></article>
      </div>` });
    });
    try {
      await page.goto(mail);
      await page.frameLocator(".a3s iframe").locator("img").evaluate((image) => image.decode());
      await page.bringToFront();
      const result = await scan();
      assert.equal(result.request.qr_raw_payload, vietqr, JSON.stringify({ text: result.text, logs: result.logs }));
      assert.equal(result.request.browser_qr_status, "QR_RECOVERY_SUCCESS");
      assert.equal(result.captures, 1);
      assert.doesNotMatch(result.request.page_text, /UNRELATED_MESSAGE_INBOX/);
    } finally {
      await page.unrouteAll();
    }
  });

  async function enterScenario(scenario) {
    await page.goto(simulation);
    await page.locator(".demo-scenario select").selectOption(scenario);
    await page.locator('input[name="student_id"]').first().fill("SV001");
    await page.getByRole("button", { name: "Tìm kiếm", exact: true }).click();
    await page.locator('input[value="VNPAY"]').check();
    await page.bringToFront();
  }

  async function scanBody() {
    const response = popup.waitForResponse(`${api}/api/scan`);
    const observed = await scan();
    return { body: await (await response).json(), observed };
  }

  await t.test("journey detects changed student and invoice across simulated pages", async () => {
    await enterScenario("journey");
    await popup.locator("#journey-start").evaluate((button) => button.click());
    await popup.getByText(/Đã bắt đầu hành trình/).waitFor({ state: "attached" });
    const initial = await scanBody();
    assert.equal(initial.body.journey?.consistency_status, "OBSERVED");
    await page.getByRole("button", { name: "Thanh toán", exact: true }).click();
    await page.locator('[data-trustgate-payment-step="PAYMENT_GATEWAY_PAGE"]').waitFor();
    const gateway = await scanBody();
    assert.equal(gateway.body.status, "RED", JSON.stringify({
      journey: gateway.body.journey, step: gateway.observed.request.journey?.step,
      pageText: gateway.observed.request.page_text, initialText: initial.observed.request.page_text,
    }));
    assert.deepEqual(gateway.body.journey.mismatches, ["invoice_reference", "student_id"]);
    await page.getByRole("link", { name: "Hiện mã QR" }).click();
    await page.locator('img[src="/fixtures/SV002.png"]').waitFor();
    const final = await scanBody();
    assert.equal(final.body.status, "RED");
    assert.equal(final.body.journey.consistency_status, "MISMATCH");
    assert.match(final.observed.text, /Hành trình thanh toán/);
    const anotherTab = await context.newPage();
    try {
      await anotherTab.goto(simulation);
      await anotherTab.bringToFront();
      assert.equal(await popup.evaluate(async () => getJourney(await activePageTab())), null);
    } finally {
      await anotherTab.close();
      await page.bringToFront();
    }
    await popup.locator("#journey-clear").evaluate((button) => button.click());
    await popup.getByText(/Đã xóa hành trình/).waitFor({ state: "attached" });
    const cleared = await scanBody();
    assert.equal(cleared.body.status, "GREEN");
    assert.equal(cleared.body.journey, null);
  });

  await t.test("destination, illustration and isolated-frame recovery scenarios", async () => {
    for (const [scenario, status] of [["destination", "RED"], ["unrelated", "YELLOW"], ["recovery", "GREEN"]]) {
      await enterScenario(scenario);
      await page.getByRole("button", { name: "Thanh toán", exact: true }).click();
      await page.locator('[data-trustgate-payment-step="QR_PAYMENT_PAGE"]').waitFor();
      if (scenario === "recovery") {
        await page.frameLocator("iframe[title='Ảnh QR mô phỏng trong khung cô lập']").locator("img").evaluate((image) => image.decode());
      } else {
        await page.locator(".qr-frame img").evaluate((image) => image.decode());
      }
      const { body, observed } = await scanBody();
      assert.equal(body.status, status, JSON.stringify({
        scenario, summary: body.summary, binding: body.harness?.qr_binding,
        pageText: observed.request.page_text, qr: body.qr, browserStatus: observed.request.browser_qr_status,
      }));
      if (scenario === "unrelated") assert.equal(body.harness.qr_binding, "EXPLICITLY_UNRELATED");
      if (scenario === "unrelated") {
        assert.match(await popup.locator(".context-summary").innerText(), /Chưa đủ căn cứ liên kết/);
      }
      if (scenario === "recovery") {
        assert.equal(body.harness.browser_qr_status, "QR_RECOVERY_SUCCESS");
        assert.equal(observed.captures, 1);
      }
    }
  });

  await t.test("opt-in payment reminder stays local during repeated DOM updates", async () => {
    await enterScenario("valid");
    assert.equal(await page.getByText(/TrustGate AI: hãy quét trang/).count(), 0);
    const sendsBefore = await popup.evaluate(() => window.probe.requests.length);
    await popup.locator("#guardian").evaluate((box) => box.click());
    await page.getByText(/TrustGate AI: hãy quét trang/).waitFor();
    await page.evaluate(() => {
      const main = document.querySelector("main");
      for (let index = 0; index < 50; index++) main.append(document.createElement("span"));
    });
    assert.equal(await page.getByText(/TrustGate AI: hãy quét trang/).count(), 1);
    assert.equal(await popup.evaluate(() => window.probe.requests.length), sendsBefore);
    await popup.locator("#guardian").evaluate((box) => box.click());
    await page.getByText(/TrustGate AI: hãy quét trang/).waitFor({ state: "detached" });
  });
});
