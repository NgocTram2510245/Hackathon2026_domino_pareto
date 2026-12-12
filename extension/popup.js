/* TrustGate AI — popup. Manual scan only: nothing runs until the user clicks "Quét trang này".
 * Flow: read the page → decode QR from DOM or viewport pixels locally →
 * POST /api/scan on the local server → show a compact verdict. All API values are
 * rendered with textContent. */
"use strict";

const API = "http://127.0.0.1:8000";
const TIMEOUT_MS = 25000;
const MAX_SIDE = 1600;           // keep uploads well inside the API pixel limit
const MAX_IMAGE_BYTES = 3 * 1024 * 1024;
const MAX_PIXELS = 8000000;

const VERDICT = {
  RED: { status: "RED · NGUY HIỂM", title: "Phát hiện mâu thuẫn — dừng thanh toán" },
  YELLOW: { status: "YELLOW · CẦN XÁC MINH", title: "Chưa đủ bằng chứng để xác nhận" },
  GREEN: { status: "GREEN · KHỚP ĐỐI CHỨNG", title: "Thông tin khớp nguồn đối chứng" },
};
const ICON = { PASS: "✓", MISMATCH: "×", UNKNOWN: "?" };
const LABELS = [
  [/^UNIVERSITY$/, "Trường được nêu trên trang"],
  [/^PAGE_DOMAIN$/, "Tên miền của trang"],
  [/^PAGE_URL_LOOKALIKE$/, "Tên miền na ná trường"],
  [/^PAGE_AMOUNT$/, "Số tiền cần đối chiếu"],
  [/^OFFICIAL_TUITION_GUIDANCE$/, "Hướng dẫn học phí chính thức"],
  [/^OFFICIAL_TUITION_POLICY$/, "Chính sách học phí chính thức"],
  [/^PAYMENT_CONTEXT$/, "QR thuộc đúng yêu cầu học phí"],
  [/^PAYMENT_METHOD$/, "Phương thức thanh toán"],
  [/^QR_READ$/, "Đọc mã QR"],
  [/^QR_URL$/, "Liên kết trong mã QR"],
  [/^URL_PAYMENT_DETAILS$/, "Chi tiết thanh toán qua liên kết"],
  [/^QR_ACCOUNT_/, "Số tài khoản: trang ↔ QR"],
  [/^QR_BANK_/, "Ngân hàng (BIN): trang ↔ QR"],
  [/^QR_AMOUNT_/, "Số tiền: trang ↔ QR"],
  [/^QR_STUDENT_ID$/, "MSSV trong mã QR"],
  [/^BANK_NAME$/, "Tên ngân hàng"],
  [/^ACCOUNT_POLICY$/, "Chính sách tài khoản nhận học phí"],
  [/^QR_DESTINATION$/, "Tài khoản nhận đã xác minh"],
];
const KEY_PASSES = /^(PAGE_DOMAIN|QR_ACCOUNT_PASS|QR_AMOUNT_PASS|ACCOUNT_POLICY|QR_DESTINATION|QR_URL)$/;

const $ = (selector) => document.querySelector(selector);
function el(tag, props, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props || {})) {
    if (value === null || value === undefined) continue;
    if (key === "class") node.className = value;
    else if (key === "text") node.textContent = value;
    else node.setAttribute(key, value);
  }
  for (const child of children.flat()) {
    if (child === null || child === undefined || child === false) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
}

let lastResult = null;
let scanning = false;

class ScanError extends Error {
  constructor(title, text) {
    super(title);
    this.title = title;
    this.text = text;
  }
}

function show(view) {
  for (const name of ["ready", "scanning", "result", "error"]) $(`#view-${name}`).hidden = name !== view;
}
function step(text) { $("#scan-step").textContent = text; }
function label(code) {
  const found = LABELS.find(([pattern]) => pattern.test(code));
  return found ? found[1] : code;
}
function hostOf(url) {
  try { return new URL(url).host; } catch { return url || "—"; }
}

// ---------- Local API ----------
async function api(path, options = {}, timeout = TIMEOUT_MS) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeout);
  let response;
  let body = null;
  try {
    response = await fetch(API + path, { ...options, signal: controller.signal });
    try { body = await response.json(); } catch (error) {
      if (error.name === "AbortError") throw error;
    }
  } catch (error) {
    if (error.name === "AbortError") throw new ScanError("Máy chủ phản hồi quá lâu", `Không có kết quả sau ${timeout / 1000} giây. Hãy thử lại.`);
    throw new ScanError("Chưa kết nối được máy chủ TrustGate", "Hãy chạy run_demo.bat trên máy này (máy chủ 127.0.0.1:8000) rồi thử lại.");
  } finally {
    clearTimeout(timer);
  }
  if (response.ok && body !== null) return body;
  const detail = body && body.detail;
  if (response.status === 422 && typeof detail === "string") {
    throw new ScanError("Không xử lý được ảnh QR", "Hãy chọn ảnh QR rõ nét hơn bằng liên kết bên dưới rồi quét lại.");
  }
  if (response.status === 422 && Array.isArray(detail)) {
    throw new ScanError("Dữ liệu chưa hợp lệ", detail.map((item) => item.msg).filter(Boolean).join("; "));
  }
  throw new ScanError(`Máy chủ gặp lỗi (${response.status})`, "Thử lại sau giây lát hoặc xem log của server.");
}

async function checkServer() {
  const dot = $("#server");
  try {
    await api("/api/health", {}, 2500);
    dot.className = "dot ok";
    dot.title = "Máy chủ TrustGate đang chạy";
  } catch {
    dot.className = "dot bad";
    dot.title = "Chưa kết nối được máy chủ TrustGate (127.0.0.1:8000)";
  }
}

// ---------- Images ----------
function blobToBase64(blob) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(",", 2)[1] || "");
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(blob);
  });
}

async function drawToPng(bitmap, sx, sy, sw, sh) {
  const factor = Math.min(1, MAX_SIDE / Math.max(sw, sh));
  const canvas = new OffscreenCanvas(Math.max(1, Math.round(sw * factor)), Math.max(1, Math.round(sh * factor)));
  const context = canvas.getContext("2d");
  context.fillStyle = "#ffffff";
  context.fillRect(0, 0, canvas.width, canvas.height);
  context.drawImage(bitmap, sx, sy, sw, sh, 0, 0, canvas.width, canvas.height);
  let blob = await canvas.convertToBlob({ type: "image/png" });
  if (blob.size > MAX_IMAGE_BYTES) blob = await canvas.convertToBlob({ type: "image/jpeg", quality: 0.92 });
  return blob;
}

async function prepareUpload(file) {
  if (!["image/png", "image/jpeg"].includes(file.type)) throw new Error("Chỉ hỗ trợ ảnh PNG hoặc JPEG.");
  const bitmap = await createImageBitmap(file).catch(() => { throw new Error("Không đọc được ảnh này."); });
  try {
    const { width, height } = bitmap;
    if (file.size <= MAX_IMAGE_BYTES && width * height <= MAX_PIXELS && Math.max(width, height) <= MAX_SIDE) {
      return blobToBase64(file);
    }
    const blob = await drawToPng(bitmap, 0, 0, width, height);
    if (blob.size > MAX_IMAGE_BYTES) throw new Error("Ảnh quá lớn. Hãy cắt sát vùng chứa mã QR.");
    return blobToBase64(blob);
  } finally {
    bitmap.close();
  }
}

// ---------- Scan ----------
async function readPage(tab) {
  try {
    const [injection] = await withTimeout(chrome.scripting.executeScript({
      target: { tabId: tab.id }, files: ["page-scope.js", "extractor.js"],
    }), 2500, "PAGE_READ_TIMEOUT");
    if (!injection?.result || !injection.documentId) throw new Error("empty result");
    return { page: injection.result, documentId: injection.documentId };
  } catch {
    throw new ScanError("Không đọc được trang này",
      "Trình duyệt không cho tiện ích đọc trang hệ thống (chrome://, Chrome Web Store, PDF…). Hãy mở trang đóng học phí rồi thử lại.");
  }
}

async function scan(manualQr) {
  if (scanning) return;
  scanning = true;
  lastResult = null;
  $("#details-error").hidden = true;
  let target;
  let offerUpload = Boolean(manualQr);
  $(".manual").hidden = true;
  $("#manual-note").hidden = true;
  show("scanning");
  step("Đang kiểm tra nội dung trang...");
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!tab || !/^https?:\/\//.test(tab.url || "")) {
      throw new ScanError("Không quét được trang này", "Chỉ quét được trang web bắt đầu bằng http:// hoặc https://.");
    }
    target = watchScanTarget(tab);
    const { page, documentId } = await readPage(tab);
    step("Đang tìm mã QR...");
    const qr = manualQr
      ? { note: `Đã dùng ảnh QR đã chọn: ${manualQr.name}` }
      : await acquireQr(tab, documentId, target, step, $("#qr-recovery").checked);
    offerUpload = !qr.raw;
    await target.check();

    const payload = { source: "extension" };
    if (page.url) payload.url = page.url;
    if (page.text) payload.page_text = page.text;
    if (manualQr) payload.qr_image_base64 = manualQr.base64;
    if (qr.raw) payload.qr_raw_payload = qr.raw;
    if (qr.status) payload.qr_scan_status = qr.status;
    if (qr.activity) payload.browser_qr_status = qr.activity;
    if (qr.candidates?.length) payload.qr_candidates = qr.candidates;
    if (JOURNEY_STEPS.has(page.journeyStep)) {
      const token = await getJourney(tab).catch(() => null);
      if (token) payload.journey = { token, step: page.journeyStep };
    }

    step(qr.raw ? "Đã phát hiện mã QR. Đang xác minh đích thanh toán..."
      : "Đang xác minh đích thanh toán...");
    const started = performance.now();
    scanLog("VERIFICATION_REQUEST_SENT", { qrInput: qr.raw ? "decoded" : manualQr ? "image" : qr.status ?? "none" });
    const data = await api("/api/scan", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }).catch((error) => {
      scanLog("VERIFICATION_REQUEST_FAILED", { elapsedMs: Math.round(performance.now() - started) });
      throw error;
    });
    scanLog("VERIFICATION_RESPONSE_RECEIVED", { status: data.status, qrStatus: data.qr?.status,
      qrType: data.qr?.type, elapsedMs: Math.round(performance.now() - started) });
    await target.check();
    lastResult = data;
    offerUpload = !qr.raw && (!manualQr || data.qr?.status !== "DECODED");
    renderResult(data, page, qr.note);
    show("result");
  } catch (error) {
    const changed = error.message === "SCAN_TARGET_CHANGED";
    $("#error-title").textContent = changed ? "Trang đã thay đổi trong lúc quét" : error.title || "Không quét được";
    $("#error-text").textContent = changed ? "Mở lại đúng tab rồi chọn Quét trang này."
      : error.text || "Hãy thử quét lại trang.";
    show("error");
  } finally {
    target?.stop();
    $(".manual").hidden = !offerUpload;
    scanning = false;
  }
}

function renderContextSummary(data) {
  const context = data.extracted || {};
  const qr = data.qr || {};
  const checks = Array.isArray(data.checks) ? data.checks : [];
  const methods = { VIETQR: "Quét mã VietQR", BANK_TRANSFER: "Chuyển khoản ngân hàng",
    PAYMENT_URL: "Mở cổng hoặc liên kết thanh toán" };
  const money = (value) => typeof value === "number"
    ? new Intl.NumberFormat("vi-VN").format(value) + " VND" : "Chưa xác định";
  const visibleValue = (value) => value === "[đã ẩn]" ? "Đã nhận diện · đã ẩn thông tin riêng tư"
    : value || "Chưa xác định";
  const extraction = data.extraction_source === "llm"
    ? "Đã phân tích bằng Gemini và đối chiếu dữ kiện với nội dung gốc."
    : data.extraction_source === "fallback"
      ? "Đã trích xuất thông tin bằng quy tắc cục bộ."
      : "Chưa có thông tin ngữ cảnh được trích xuất.";
  const analysis = data.harness?.ai_analysis;
  const modelAttempted = (analysis?.calls || data.harness?.llm_calls || 0) > 0 || (data.harness?.execution_trace || [])
    .some((event) => event.tool_name === "analyze_payment_context");
  const aiIssue = ({
    GEMINI_RATE_LIMIT: "Dịch vụ Gemini đang giới hạn lượt gọi. Bạn có thể quét lại sau.",
    GEMINI_AUTH: "Máy chủ chưa xác thực được cấu hình Gemini.",
    GEMINI_TIMEOUT: "Gemini phản hồi quá thời gian cho phép.",
    GEMINI_NETWORK: "Chưa kết nối được dịch vụ Gemini.",
    GEMINI_INVALID_RESPONSE: "Phản hồi Gemini chưa có cấu trúc hợp lệ.",
    GEMINI_INVALID_SCHEMA: "Phản hồi Gemini chứa dữ liệu ngoài cấu trúc cho phép.",
    GEMINI_HTTP: "Dịch vụ Gemini chưa xử lý được yêu cầu.",
    NO_GROUNDED_MODEL_CLAIMS: "Chưa tìm được dữ kiện do Gemini trích xuất có căn cứ trong nội dung gốc.",
    INSUFFICIENT_SCAN_BUDGET: "Lượt quét đã dùng hết ngân sách dành cho bước AI.",
  })[analysis?.reason];
  const binding = checks.find((check) => check.code === "PAYMENT_CONTEXT");
  const destination = checks.find((check) => check.code === "QR_DESTINATION" || check.code === "TEXT_DESTINATION");
  const destinationStatus = destination?.status === "PASS" ? "Khớp nguồn đối chứng về đích nhận."
    : destination?.status === "MISMATCH" ? "Mâu thuẫn với nguồn đối chứng về đích nhận."
      : "Chưa xác minh được đích nhận.";
  const fields = [
    ["Bên được nêu trong yêu cầu", visibleValue(context.university_name)],
    ["Khoản thu", context.purpose === "TUITION" ? "Học phí" : "Chưa xác định"],
    ["Hành động được yêu cầu", context.action === "PAY_TUITION" ? "Đóng học phí" : "Chưa xác định"],
    ["Số tiền được yêu cầu", money(context.amount)],
    ["Phương thức", methods[context.method] || "Chưa xác định"],
    ["Tài khoản ghi trong nội dung", visibleValue(context.account)],
    ["Ngân hàng ghi trong nội dung", context.bank || context.bank_bin || "Chưa xác định"],
    ["Người nhận ghi trong nội dung", visibleValue(context.recipient)],
  ];
  if (context.student_id) fields.push(["MSSV", visibleValue(context.student_id)]);
  if (context.invoice_reference) fields.push(["Hóa đơn", visibleValue(context.invoice_reference)]);
  if (context.payment_reference) fields.push(["Tham chiếu thanh toán", visibleValue(context.payment_reference)]);
  if (context.payment_flow === "DIRECT_OUTSIDE_PORTAL") {
    fields.push(["Luồng thanh toán được yêu cầu", "Chuyển khoản trực tiếp ngoài cổng sinh viên"]);
  }
  const missing = [
    !context.university_name && "bên yêu cầu",
    !context.action && "hành động thanh toán",
    !context.purpose && "khoản thu",
    context.amount == null && "số tiền",
    !context.method && "phương thức",
    !context.account && !qr.account && !qr.url && "đích nhận tiền",
  ].filter(Boolean);
  return el("section", { class: "context-summary card", "aria-label": "Kết quả phân tích ngữ cảnh" },
    el("h3", { text: "TrustGate AI đã phân tích được gì?" }),
    el("p", { class: "context-source", text: extraction }),
    analysis ? el("p", { class: "context-ai", text: ({
      USED: `Gemini đã bổ sung dữ kiện có căn cứ · ${analysis.calls} lượt gọi.`,
      NOT_CONFIGURED: "Gemini chưa được cấu hình. Đang dùng phân tích cục bộ.",
      FALLBACK: `Gemini chưa cung cấp được dữ kiện có căn cứ sau ${analysis.calls} lượt gọi. Đang dùng phân tích cục bộ.`,
      SKIPPED: analysis.reason === "LOCAL_CONTEXT_SUFFICIENT"
        ? "Đã đủ thông tin để đối chiếu bằng quy tắc cục bộ."
        : analysis.reason === "LLM_CALLS_DISABLED" ? "Cấu hình hiện tại đã tắt lượt gọi Gemini."
          : "Lượt quét này dùng các bước phân tích cục bộ.",
    })[analysis.status] || "Chưa xác định trạng thái phân tích Gemini." }) : null,
    aiIssue ? el("p", { text: aiIssue }) : null,
    !analysis && modelAttempted && data.extraction_source !== "llm" ? el("p", {
      text: "Gemini chưa bổ sung được dữ kiện có căn cứ. Kết quả dưới đây dùng thông tin trích xuất cục bộ.",
    }) : null,
    el("dl", {}, fields.map(([name, value]) => el("div", {},
      el("dt", { text: name }), el("dd", { text: value })))),
    el("p", { text: "Các dữ kiện trên được nhận diện từ nội dung trang hoặc thư." }),
    qr.status === "DECODED" ? el("div", { class: "context-destination" },
      el("b", { text: "Đích đọc từ mã QR" }),
      el("p", { text: qr.type === "VIETQR"
        ? `Tài khoản ${visibleValue(qr.account)} · BIN ${qr.bank_bin || "chưa xác định"} · Số tiền ${money(qr.amount)}`
        : qr.type === "URL" ? visibleValue(qr.url) : "Định dạng chưa hỗ trợ đối chiếu." }),
    ) : null,
    el("p", { text: binding?.status === "PASS" ? "Đã xác định QR liên quan tới khoản học phí đang xét."
      : "Chưa đủ căn cứ liên kết mã QR với khoản học phí đang xét." }),
    el("p", { text: destinationStatus }),
    missing.length ? el("p", { class: "context-missing",
      text: `Chưa nhận diện được ${missing.join(", ")}.` }) : null,
  );
}

function scanMessage(text) {
  const warning = "Hạn nộp công bố đã qua.";
  const start = text.indexOf(warning);
  if (start < 0) return text;
  return [
    text.slice(0, start),
    el("strong", { class: "official-payment-expired-text", text: warning }),
    text.slice(start + warning.length),
  ];
}

function renderResult(data, page, qrNote) {
  const verdict = VERDICT[data.status] || VERDICT.YELLOW;
  const checks = Array.isArray(data.checks) ? data.checks : [];
  const order = { MISMATCH: 0, UNKNOWN: 1, PASS: 2 };
  let shown = checks.filter((check) => check.status !== "PASS")
    .sort((a, b) => (order[a.status] ?? 3) - (order[b.status] ?? 3));
  if (!shown.length) shown = checks.filter((check) => KEY_PASSES.test(check.code));
  shown = shown.slice(0, 3);
  const passed = checks.filter((check) => check.status === "PASS").length;
  const activity = data.harness?.execution_trace || [];
  const journey = data.journey;

  $("#result").replaceChildren(
    el("div", { class: `verdict verdict-${data.status}` },
      el("div", { class: "verdict-status", text: verdict.status }),
      el("div", { class: "verdict-title", text: verdict.title }),
      data.summary ? el("p", { class: "verdict-summary" }, scanMessage(data.summary)) : null),
    renderContextSummary(data),
    globalThis.renderOfficialPayment?.(el, data.obligation_verification),
    shown.length ? el("ul", { class: "issues" }, shown.map((check) =>
      el("li", { class: `issue issue-${check.status}` },
        el("span", { class: "issue-icon", "aria-hidden": "true", text: ICON[check.status] || "•" }),
        el("div", {}, el("b", { text: label(check.code) }), el("span", {}, scanMessage(check.message || check.code)))))) : null,
    data.recommendation ? el("p", { class: "advice", text: `Khuyến nghị: ${data.recommendation}` }) : null,
    el("div", { class: "meta" },
      el("span", { text: `Trang: ${hostOf(page.url)}` }),
      data.data_mode === "demo" ? el("span", { text: "Dữ liệu mô phỏng · chỉ dùng để thử nghiệm" }) : null,
      el("span", { text: qrNote }),
      el("span", { text: `${passed}/${checks.length} kiểm tra khớp · ${data.processing_time_ms ?? "?"} ms` })),
    activity.length ? el("details", { class: "scan-history" }, el("summary", { text: "Hoạt động xác minh" }),
      el("ul", {}, activity.map((entry) => el("li", {
        text: `${entry.execution_status === "SUCCESS" ? "✓" : "!"} ${entry.result_summary}`,
      })))) : null,
    journey?.available ? el("p", { class: "meta", text: journey.consistency_status === "MISMATCH"
      ? "Hành trình thanh toán: thông tin khác với bước đã theo dõi."
      : journey.consistency_status === "MATCH" ? "Hành trình thanh toán: các trường đã đối chiếu khớp."
        : "Hành trình thanh toán: đã lưu bước quan sát tạm thời." }) : null,
  );
}

// ---------- Events ----------
$("#scan").addEventListener("click", () => scan());
$("#rescan").addEventListener("click", () => scan());
$("#retry").addEventListener("click", () => scan());

async function activePageTab() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab || !/^https?:\/\//.test(tab.url || "")) throw new Error("PAGE_UNAVAILABLE");
  return tab;
}

async function forgetJourney(tab) {
  const token = await getJourney(tab);
  await chrome.storage.session.remove(journeyKey(tab));
  if (token) await api("/api/journey/clear", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ token }),
  }, 1500);
}

$("#journey-start").addEventListener("click", async () => {
  const notice = $("#journey-notice");
  try {
    const tab = await activePageTab();
    await forgetJourney(tab).catch(() => {});
    await setJourney(tab);
    notice.textContent = "Đã bắt đầu hành trình. Quét trang học phí rồi quét trang QR trong cùng tab.";
  } catch {
    notice.textContent = "Chưa bắt đầu được hành trình. Hãy mở trang học phí rồi thử lại.";
  }
});

$("#journey-clear").addEventListener("click", async () => {
  const notice = $("#journey-notice");
  try {
    await forgetJourney(await activePageTab());
    notice.textContent = "Đã xóa hành trình của tab này.";
  } catch {
    notice.textContent = "Chưa xác nhận được việc xóa trên máy chủ. Bản ghi sẽ hết hạn tự động.";
  }
});

$("#guardian").addEventListener("change", async ({ target }) => {
  try {
    const tab = await activePageTab();
    await chrome.scripting.executeScript({ target: { tabId: tab.id }, func: updateGuardian, args: [target.checked] });
  } catch {
    target.checked = false;
    $("#journey-notice").textContent = "Trình duyệt chưa cấp quyền bật nhắc thanh toán trên trang này.";
  }
});

activePageTab().then(async (tab) => {
  const [state] = await chrome.scripting.executeScript({
    target: { tabId: tab.id }, func: () => Boolean(globalThis.trustgateStopGuardian),
  });
  $("#guardian").checked = Boolean(state?.result);
}).catch(() => {});
$("#details").addEventListener("click", async (event) => {
  if (!lastResult) return;
  const result = lastResult;
  const button = event.currentTarget;
  const error = $("#details-error");
  const url = `${API}/#extension-result`;
  let tab;
  let onUpdated;
  button.disabled = true;
  error.hidden = true;
  try {
    // Keep the popup open until the Web App has received the existing result.
    tab = await chrome.tabs.create({ url, active: false });
    await withTimeout(new Promise((resolve, reject) => {
      onUpdated = (id, change) => {
        if (id === tab.id && change.status === "complete") resolve();
      };
      chrome.tabs.onUpdated.addListener(onUpdated);
      chrome.tabs.get(tab.id).then((current) => {
        if (current.status === "complete" && current.url === url) resolve();
      }, reject);
    }), 5000, "DETAILS_LOAD_TIMEOUT");
    const [delivery] = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      args: [url, JSON.stringify(result)],
      func: (expectedUrl, json) => {
        if (location.href !== expectedUrl) return false;
        return !document.dispatchEvent(new CustomEvent("trustgate-extension-result", {
          detail: json, cancelable: true,
        }));
      },
    });
    if (!delivery?.result) throw new Error("DETAILS_UNAVAILABLE");
    await chrome.tabs.update(tab.id, { active: true });
  } catch {
    error.hidden = false;
    if (tab) {
      const current = await chrome.tabs.get(tab.id).catch(() => null);
      if (current?.url === url || current?.pendingUrl === url) await chrome.tabs.remove(tab.id).catch(() => {});
    }
  } finally {
    if (onUpdated) chrome.tabs.onUpdated.removeListener(onUpdated);
    button.disabled = false;
  }
});
$("#qr-file").addEventListener("change", async () => {
  const file = $("#qr-file").files && $("#qr-file").files[0];
  $("#qr-file").value = "";
  const note = $("#manual-note");
  if (!file) return;
  try {
    const base64 = await prepareUpload(file);
    await scan({ base64, name: file.name });
  } catch (error) {
    note.textContent = error.message;
    note.hidden = false;
  }
});

checkServer();
