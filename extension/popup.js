/* TrustGate AI — popup. Manual scan only: nothing runs until the user clicks "Quét trang này".
 * Flow: read the page (extractor.js) → capture the visible tab and crop the QR →
 * POST /api/scan on the local server → show a compact verdict. All API values are
 * rendered with textContent. */
"use strict";

const API = "http://127.0.0.1:8000";
const TIMEOUT_MS = 25000;
const QUIET_ZONE = 16;           // CSS px kept around the QR when cropping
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

let lastPayload = null;
let manualQr = null; // { base64, name }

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
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

// ---------- Local API ----------
async function api(path, options = {}, timeout = TIMEOUT_MS) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeout);
  let response;
  try {
    response = await fetch(API + path, { ...options, signal: controller.signal });
  } catch (error) {
    if (error.name === "AbortError") throw new ScanError("Máy chủ phản hồi quá lâu", `Không có kết quả sau ${timeout / 1000} giây. Hãy thử lại.`);
    throw new ScanError("Chưa kết nối được máy chủ TrustGate", "Hãy chạy run_demo.bat trên máy này (máy chủ 127.0.0.1:8000) rồi thử lại.");
  } finally {
    clearTimeout(timer);
  }
  let body = null;
  try { body = await response.json(); } catch { body = null; }
  if (response.ok) return body;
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

// Crop the QR (plus a quiet zone) out of a visible-tab screenshot.
async function cropQr(screenshotDataUrl, rect, viewport) {
  const bitmap = await createImageBitmap(await (await fetch(screenshotDataUrl)).blob());
  try {
    const scale = bitmap.width / viewport.width; // device pixels per CSS pixel, zoom included
    const sx = Math.max(0, Math.floor((rect.x - QUIET_ZONE) * scale));
    const sy = Math.max(0, Math.floor((rect.y - QUIET_ZONE) * scale));
    const sw = Math.min(bitmap.width - sx, Math.ceil((rect.width + 2 * QUIET_ZONE) * scale));
    const sh = Math.min(bitmap.height - sy, Math.ceil((rect.height + 2 * QUIET_ZONE) * scale));
    if (sw < 32 || sh < 32) return null;
    return blobToBase64(await drawToPng(bitmap, sx, sy, sw, sh));
  } finally {
    bitmap.close();
  }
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
    const [injection] = await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ["extractor.js"] });
    if (!injection || !injection.result) throw new Error("empty result");
    return injection.result;
  } catch {
    throw new ScanError("Không đọc được trang này",
      "Trình duyệt không cho tiện ích đọc trang hệ thống (chrome://, Chrome Web Store, PDF…). Hãy mở trang đóng học phí rồi thử lại.");
  }
}

async function captureQr(tab, page) {
  if (!page.qr) return null;
  await sleep(150); // let the page repaint if the extractor scrolled the QR into view
  const screenshot = await chrome.tabs.captureVisibleTab(tab.windowId, { format: "png" });
  return cropQr(screenshot, page.qr, page.viewport);
}

async function scan() {
  show("scanning");
  step("Đang đọc nội dung trang…");
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!tab || !/^https?:\/\//.test(tab.url || "")) {
      throw new ScanError("Không quét được trang này", "Chỉ quét được trang web bắt đầu bằng http:// hoặc https://.");
    }
    const page = await readPage(tab);

    let qrBase64 = manualQr ? manualQr.base64 : null;
    let qrNote = manualQr ? `Dùng ảnh QR đã chọn: ${manualQr.name}` : "";
    if (!qrBase64) {
      step("Đang chụp vùng mã QR…");
      try { qrBase64 = await captureQr(tab, page); } catch { qrBase64 = null; }
      qrNote = qrBase64
        ? "Đã tự cắt mã QR từ màn hình."
        : "Không thấy mã QR trên màn hình: chỉ kiểm tra tên miền và nội dung.";
    }

    const payload = { source: "extension" };
    if (page.url) payload.url = page.url;
    if (page.text) payload.page_text = page.text;
    if (qrBase64) payload.qr_image_base64 = qrBase64;

    step("Đang đối chiếu với nguồn đối chứng…");
    const data = await api("/api/scan", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    lastPayload = payload;
    renderResult(data, page, qrNote);
    show("result");
  } catch (error) {
    $("#error-title").textContent = error.title || "Không quét được";
    $("#error-text").textContent = error.text || String(error.message || error);
    show("error");
  }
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

  $("#result").replaceChildren(
    el("div", { class: `verdict verdict-${data.status}` },
      el("div", { class: "verdict-status", text: verdict.status }),
      el("div", { class: "verdict-title", text: verdict.title }),
      data.summary ? el("p", { class: "verdict-summary", text: data.summary }) : null),
    shown.length ? el("ul", { class: "issues" }, shown.map((check) =>
      el("li", { class: `issue issue-${check.status}` },
        el("span", { class: "issue-icon", "aria-hidden": "true", text: ICON[check.status] || "•" }),
        el("div", {}, el("b", { text: label(check.code) }), el("span", { text: check.message || check.code }))))) : null,
    data.recommendation ? el("p", { class: "advice", text: `Khuyến nghị: ${data.recommendation}` }) : null,
    el("div", { class: "meta" },
      el("span", { text: `Trang: ${hostOf(page.url)}` }),
      el("span", { text: qrNote }),
      el("span", { text: `${passed}/${checks.length} kiểm tra khớp · ${data.processing_time_ms ?? "?"} ms` })),
  );
}

// ---------- Events ----------
$("#scan").addEventListener("click", scan);
$("#rescan").addEventListener("click", scan);
$("#retry").addEventListener("click", scan);
$("#details").addEventListener("click", () => {
  if (!lastPayload) return;
  // The payload travels in the URL fragment, which the browser never sends to a server.
  chrome.tabs.create({ url: `${API}/#scan=${encodeURIComponent(JSON.stringify(lastPayload))}` });
});
$("#qr-file").addEventListener("change", async () => {
  const file = $("#qr-file").files && $("#qr-file").files[0];
  const note = $("#manual-note");
  if (!file) return;
  try {
    manualQr = { base64: await prepareUpload(file), name: file.name };
    note.textContent = `Sẽ dùng ảnh: ${file.name}`;
    note.hidden = false;
    scan();
  } catch (error) {
    note.textContent = error.message;
    note.hidden = false;
  }
});

checkServer();
