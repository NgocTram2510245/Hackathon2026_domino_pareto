/* TrustGate AI — Web App (vanilla JS).
 * Sends URL + page text + QR image to POST /api/scan and renders the verdict.
 * Every value from the API or the user is rendered with textContent (never innerHTML).
 * The verdict always comes from the API; this file only presents it. */
"use strict";

(() => {
  const API_BASE = location.protocol === "file:" ? "http://127.0.0.1:8000" : "";
  const TIMEOUT_MS = 25000;
  const MAX_TEXT = 10000;
  const MAX_IMAGE_BYTES = 3 * 1024 * 1024;
  const MAX_PIXELS = 8000000;
  const MAX_SIDE = 8192;
  const RESIZE_SIDE = 2400;

  // ---------- Labels ----------
  const VERDICT = {
    RED: { icon: "!", status: "RED · NGUY HIỂM", title: "Phát hiện mâu thuẫn — dừng thanh toán" },
    YELLOW: { icon: "?", status: "YELLOW · CẦN XÁC MINH", title: "Chưa đủ bằng chứng để xác nhận" },
    GREEN: { icon: "✓", status: "GREEN · KHỚP ĐỐI CHỨNG", title: "Thông tin khớp nguồn đối chứng" },
  };
  const CHECK_STATUS = { PASS: "Khớp", MISMATCH: "Mâu thuẫn", UNKNOWN: "Chưa đủ dữ liệu", NONE: "Không áp dụng" };
  const CHECK_ICON = { PASS: "✓", MISMATCH: "×", UNKNOWN: "?" };
  const CHECK_LABELS = [
    [/^PAGE_AMOUNT$/, "Số tiền cần đối chiếu"],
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
    [/^QR_INVOICE_REFERENCE$/, "Mã hóa đơn trong QR"],
    [/^QR_PAYMENT_REFERENCE$/, "Mã tham chiếu trong QR"],
    [/^QR_DESCRIPTION$/, "Nội dung chuyển khoản"],
    [/^BANK_NAME$/, "Tên ngân hàng"],
    [/^ACCOUNT_POLICY$/, "Chính sách tài khoản nhận học phí"],
    [/^QR_DESTINATION$/, "Tài khoản nhận đã xác minh"],
    [/^TEXT_DESTINATION$/, "Tài khoản ghi trong nội dung"],
    [/^PAYMENT_JOURNEY_MISMATCH$/, "Thông tin giữa các bước thanh toán"],
  ];
  const LAYERS = [
    { num: "LỚP 1", name: "Xác minh tên miền", match: /^(PAGE_DOMAIN|PAGE_URL_LOOKALIKE)$/ },
    { num: "LỚP 2", name: "Trích xuất ngữ cảnh AI", match: /^(UNIVERSITY|PAYMENT_CONTEXT|PAYMENT_METHOD)$/ },
    { num: "LỚP 3", name: "Phân tích mã QR", match: /^(QR_READ|QR_URL|URL_PAYMENT_DETAILS|QR_(ACCOUNT|BANK|AMOUNT)_.+|QR_STUDENT_ID|QR_INVOICE_REFERENCE|QR_PAYMENT_REFERENCE|QR_DESCRIPTION)$/ },
    { num: "LỚP 4", name: "Đối chứng bằng chứng", match: null }, // everything else
  ];
  const SOURCE_LABELS = {
    WEBSITE_TEXT: "Nội dung trang",
    PAGE_URL: "Địa chỉ trang",
    QR_DECODER: "Bộ giải mã QR",
    KNOWLEDGE_BASE: "Danh mục đối chứng",
    BANK_DIRECTORY: "Danh bạ ngân hàng",
    OFFICIAL_DOCUMENT: "Tài liệu chính thức",
    PAYMENT_JOURNEY: "Các bước đã quét trong hành trình",
  };
  const QR_STATUS = {
    DECODED: "Đã giải mã",
    UNREADABLE: "Không đọc được mã QR trong ảnh",
    INVALID_IMAGE: "Ảnh không hợp lệ",
    UNSUPPORTED: "Mã QR không được hỗ trợ",
    NOT_PROVIDED: "Chưa có ảnh QR",
  };
  const FIELD_LABELS = { url: "Đường dẫn", page_text: "Nội dung", qr_image_base64: "Ảnh QR",
    qr_raw_payload: "Dữ liệu QR", qr_scan_status: "Trạng thái quét QR", source: "Nguồn" };

  // ---------- Demo scenarios (same content as the pages under /demo) ----------
  const port = location.protocol !== "file:" && location.port ? `:${location.port}` : "";
  const demoUrl = (host, page) => `http://${host}.localhost${port}/demo/${page}`;
  const schoolText = (account) => [
    "Thông báo đóng học phí học kỳ 2 năm học 2026–2027",
    "Phòng Kế hoạch – Tài chính, Trường Đại học Demo thông báo: sinh viên vui lòng đóng học phí 12.500.000 VND bằng VietQR trước ngày 30/12/2026.",
    `Tài khoản ${account}, BIN 000000.`,
    "Quét mã QR bên dưới bằng ứng dụng thanh toán và kiểm tra lại số tài khoản trước khi xác nhận.",
  ].join("\n\n");
  const DEMO_CASES = {
    valid: { url: demoUrl("school", "valid.html"), text: schoolText("000DEMOA"), qr: "account-a.png" },
    fake: { url: demoUrl("impostor", "fake-domain.html"), text: schoolText("000DEMOB"), qr: "account-b.png" },
    wow: { url: demoUrl("school", "qr-mismatch.html"), text: schoolText("000DEMOA"), qr: "account-b.png" },
    unknown: {
      url: demoUrl("unknown", "unknown.html"),
      text: [
        "Cổng thu hộ học phí trực tuyến",
        "Đơn vị thu hộ cho Trường Đại học Demo: vui lòng đóng học phí qua cổng thanh toán bằng cách quét mã QR bên dưới.",
        "Số tiền 12.500.000 VND. Hạn chót 30/12/2026.",
      ].join("\n\n"),
      qr: "unknown.png",
    },
  };

  // ---------- DOM helpers ----------
  const $ = (selector) => document.querySelector(selector);
  function el(tag, props, ...children) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(props || {})) {
      if (value === null || value === undefined || value === false) continue;
      if (key === "class") node.className = value;
      else if (key === "text") node.textContent = value;
      else if (key === "dataset") Object.assign(node.dataset, value);
      else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
      else node.setAttribute(key, value === true ? "" : value);
    }
    for (const child of children.flat()) {
      if (child === null || child === undefined || child === false) continue;
      node.append(child instanceof Node ? child : document.createTextNode(String(child)));
    }
    return node;
  }

  const form = $("#scan-form");
  const urlInput = $("#url");
  const textInput = $("#page-text");
  const fileInput = $("#qr-file");
  const dropzone = $("#dropzone");
  const resultBox = $("#result");
  const submitButton = $("#scan-submit");
  let qrImage = null; // { base64, objectUrl, name, width, height, bytes, resized }
  let inFlight = null;

  // ---------- Formatting ----------
  const vnd = new Intl.NumberFormat("vi-VN");
  // Same marker as backend/scan_privacy.py: the API hides personal identifiers after comparing them.
  const REDACTED = "[đã ẩn]";
  function isEmpty(value) {
    return value === null || value === undefined || value === "" || (Array.isArray(value) && value.length === 0);
  }
  function formatValue(value, { amount = false } = {}) {
    if (isEmpty(value)) return "—";
    if (typeof value === "number") return amount ? `${vnd.format(value)} ₫` : String(value);
    if (typeof value === "boolean") return value ? "có" : "không";
    if (Array.isArray(value)) return value.map((item) => formatValue(item, { amount })).join(", ");
    if (typeof value === "object") {
      if ("account" in value && "bank_bin" in value) return `BIN ${value.bank_bin ?? "?"} · TK ${value.account ?? "?"}`;
      return Object.entries(value)
        .filter(([, v]) => !isEmpty(v) && typeof v !== "object")
        .map(([k, v]) => `${k}: ${formatValue(v, { amount: k === "amount" })}`)
        .concat(Object.entries(value)
          .filter(([, v]) => v && typeof v === "object" && !isEmpty(v))
          .map(([k, v]) => `${k}: ${formatValue(v)}`))
        .join(" · ");
    }
    return String(value);
  }
  function checkLabel(code) {
    const found = CHECK_LABELS.find(([pattern]) => pattern.test(code));
    return found ? found[1] : code;
  }
  function hostOf(url) {
    try { return new URL(url).host; } catch { return null; }
  }
  function safeHref(url) {
    try {
      const parsed = new URL(url);
      return parsed.protocol === "https:" || parsed.protocol === "http:" ? parsed.href : null;
    } catch { return null; }
  }
  function formatBytes(bytes) {
    return bytes >= 1024 * 1024 ? `${(bytes / 1024 / 1024).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`;
  }

  // ---------- API ----------
  class ApiError extends Error {
    constructor(kind, status, body) {
      super(kind);
      this.kind = kind;
      this.status = status;
      this.body = body;
    }
  }

  async function request(path, options = {}, timeout = TIMEOUT_MS) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeout);
    try {
      const response = await fetch(API_BASE + path, { ...options, signal: controller.signal });
      let body = null;
      try { body = await response.json(); } catch { body = null; }
      if (!response.ok) throw new ApiError("http", response.status, body);
      return body;
    } catch (error) {
      if (error instanceof ApiError) throw error;
      if (error.name === "AbortError") throw new ApiError("timeout");
      throw new ApiError("offline");
    } finally {
      clearTimeout(timer);
    }
  }

  async function checkHealth() {
    const pill = $("#api-status");
    try {
      await request("/api/health", {}, 4000);
      const schools = await request("/api/universities", {}, 4000).catch(() => []);
      const demo = Array.isArray(schools) && schools.some((school) => school.id === "DEMO");
      pill.className = "pill pill-ok";
      pill.textContent = demo ? "Máy chủ sẵn sàng · registry demo" : "Máy chủ sẵn sàng · registry chính thức";
      pill.title = demo ? "TRUSTGATE_DATA_MODE=demo" : "TRUSTGATE_DATA_MODE=official — các trang demo sẽ ra YELLOW";
    } catch {
      pill.className = "pill pill-bad";
      pill.textContent = "Mất kết nối máy chủ";
      pill.title = "Chạy run_demo.bat rồi tải lại trang";
    }
  }

  // ---------- Form: URL ----------
  function validateUrl() {
    const value = urlInput.value.trim();
    const error = $("#url-error");
    let message = "";
    if (value) {
      let parsed = null;
      try { parsed = new URL(value); } catch { parsed = null; }
      if (!parsed || !/^https?:$/.test(parsed.protocol)) message = "Đường dẫn cần bắt đầu bằng http:// hoặc https://";
      else if (parsed.username || parsed.password) message = "Đường dẫn không được chứa tên đăng nhập hoặc mật khẩu.";
      else if (value.length > 2048) message = "Đường dẫn dài quá 2048 ký tự.";
    }
    error.textContent = message;
    error.hidden = !message;
    urlInput.setAttribute("aria-invalid", message ? "true" : "false");
    return !message;
  }
  urlInput.addEventListener("blur", validateUrl);
  urlInput.addEventListener("input", () => { if (urlInput.getAttribute("aria-invalid") === "true") validateUrl(); });

  // ---------- Form: text ----------
  function updateCounter() {
    const counter = $("#text-count");
    const length = textInput.value.length;
    counter.textContent = `${vnd.format(length)}/${vnd.format(MAX_TEXT)}`;
    counter.classList.toggle("over", length >= MAX_TEXT);
  }
  textInput.addEventListener("input", updateCounter);

  // ---------- Form: QR image ----------
  function showQrError(message) {
    const error = $("#qr-error");
    error.textContent = message || "";
    error.hidden = !message;
  }

  function blobToBase64(blob) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result).split(",", 2)[1] || "");
      reader.onerror = () => reject(reader.error);
      reader.readAsDataURL(blob);
    });
  }

  function canvasToBlob(canvas, type, quality) {
    return new Promise((resolve) => canvas.toBlob(resolve, type, quality));
  }

  // Keep the image inside the API limits (3 MiB, 8M pixels, 8192 px per side), downscaling if needed.
  async function prepareImage(blob) {
    if (!["image/png", "image/jpeg"].includes(blob.type)) throw new Error("Chỉ hỗ trợ ảnh PNG hoặc JPEG.");
    let bitmap;
    try { bitmap = await createImageBitmap(blob); } catch { throw new Error("Không đọc được ảnh này. Hãy thử ảnh PNG/JPEG khác."); }
    const { width, height } = bitmap;
    const fits = blob.size <= MAX_IMAGE_BYTES && width * height <= MAX_PIXELS && Math.max(width, height) <= MAX_SIDE;
    if (fits) {
      bitmap.close();
      return { blob, width, height, resized: false };
    }
    const scale = Math.min(1, RESIZE_SIDE / Math.max(width, height), Math.sqrt(MAX_PIXELS / (width * height)));
    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1, Math.round(width * scale));
    canvas.height = Math.max(1, Math.round(height * scale));
    const context = canvas.getContext("2d");
    context.imageSmoothingQuality = "high";
    context.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    bitmap.close();
    let output = await canvasToBlob(canvas, "image/png");
    if (!output || output.size > MAX_IMAGE_BYTES) output = await canvasToBlob(canvas, "image/jpeg", 0.92);
    if (!output || output.size > MAX_IMAGE_BYTES) throw new Error("Ảnh quá lớn kể cả sau khi thu nhỏ. Hãy cắt vùng chứa mã QR.");
    return { blob: output, width: canvas.width, height: canvas.height, resized: true };
  }

  async function setQrImage(blob, name) {
    showQrError("");
    try {
      const prepared = await prepareImage(blob);
      const base64 = await blobToBase64(prepared.blob);
      clearQrImage();
      qrImage = {
        base64,
        objectUrl: URL.createObjectURL(prepared.blob),
        name: name || "ảnh-qr",
        width: prepared.width,
        height: prepared.height,
        bytes: prepared.blob.size,
        resized: prepared.resized,
      };
      $("#qr-image").src = qrImage.objectUrl;
      $("#qr-image").hidden = false;
      $("#qr-remove").textContent = "Bỏ ảnh";
      $("#qr-name").textContent = qrImage.name;
      $("#qr-meta").textContent = `${qrImage.width}×${qrImage.height}px · ${formatBytes(qrImage.bytes)}${qrImage.resized ? " · đã thu nhỏ cho vừa giới hạn" : ""}`;
      $("#qr-preview").hidden = false;
      dropzone.hidden = true;
    } catch (error) {
      showQrError(error.message);
    }
  }

  function clearQrImage() {
    if (qrImage && qrImage.objectUrl) URL.revokeObjectURL(qrImage.objectUrl);
    qrImage = null;
    fileInput.value = "";
    $("#qr-image").removeAttribute("src");
    $("#qr-preview").hidden = true;
    dropzone.hidden = false;
  }

  fileInput.addEventListener("change", () => {
    const file = fileInput.files && fileInput.files[0];
    if (file) setQrImage(file, file.name);
  });
  $("#qr-remove").addEventListener("click", () => { clearQrImage(); showQrError(""); });
  ["dragenter", "dragover"].forEach((type) => dropzone.addEventListener(type, (event) => {
    event.preventDefault();
    dropzone.classList.add("dragover");
  }));
  ["dragleave", "drop"].forEach((type) => dropzone.addEventListener(type, () => dropzone.classList.remove("dragover")));
  dropzone.addEventListener("drop", (event) => {
    event.preventDefault();
    const file = event.dataTransfer && event.dataTransfer.files[0];
    if (file) setQrImage(file, file.name);
  });
  document.addEventListener("paste", (event) => {
    const items = Array.from((event.clipboardData && event.clipboardData.items) || []);
    const image = items.find((item) => item.kind === "file" && /^image\/(png|jpeg)$/.test(item.type));
    if (!image) return;
    event.preventDefault();
    setQrImage(image.getAsFile(), "ảnh-dán-từ-clipboard.png");
  });

  // ---------- Demo scenarios ----------
  async function loadDemo(name) {
    const demo = DEMO_CASES[name];
    document.querySelectorAll(".chip[data-case]").forEach((chip) => chip.setAttribute("aria-pressed", String(chip.dataset.case === name)));
    urlInput.value = demo.url;
    textInput.value = demo.text;
    validateUrl();
    updateCounter();
    try {
      const response = await fetch(`${API_BASE}/demo/assets/${demo.qr}`);
      if (!response.ok) throw new Error();
      await setQrImage(await response.blob(), demo.qr);
    } catch {
      clearQrImage();
      showQrError("Không tải được ảnh QR demo (máy chủ chưa chạy?).");
    }
    runScan();
  }
  document.querySelectorAll(".chip[data-case]").forEach((chip) => {
    chip.setAttribute("aria-pressed", "false");
    chip.addEventListener("click", () => loadDemo(chip.dataset.case));
  });

  // ---------- Scan ----------
  function buildPayload() {
    const payload = { source: "web" };
    const url = urlInput.value.trim();
    const text = textInput.value.trim();
    if (url) payload.url = url;
    if (text) payload.page_text = text.slice(0, MAX_TEXT);
    if (qrImage) payload.qr_image_base64 = qrImage.base64;
    return payload;
  }

  async function runScan() {
    if (!validateUrl()) { urlInput.focus(); return; }
    const payload = buildPayload();
    if (!payload.url && !payload.page_text && !payload.qr_image_base64) {
      renderError({ title: "Chưa có gì để kiểm tra", lines: ["Nhập ít nhất một thông tin: đường dẫn, nội dung hoặc ảnh mã QR."] });
      return;
    }
    const token = Symbol("scan");
    inFlight = token;
    submitButton.disabled = true;
    submitButton.textContent = "Đang kiểm tra…";
    renderLoading();
    try {
      const data = await request("/api/scan", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (inFlight === token) renderResult(data);
    } catch (error) {
      if (inFlight === token) renderError(describeError(error));
    } finally {
      if (inFlight === token) {
        submitButton.disabled = false;
        submitButton.textContent = "Kiểm tra thanh toán";
        inFlight = null;
      }
    }
  }

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    runScan();
  });
  $("#clear-form").addEventListener("click", () => {
    form.reset();
    clearQrImage();
    showQrError("");
    validateUrl();
    updateCounter();
    inFlight = null;
    submitButton.disabled = false;
    submitButton.textContent = "Kiểm tra thanh toán";
    document.querySelectorAll(".chip[data-case]").forEach((chip) => chip.setAttribute("aria-pressed", "false"));
    renderEmpty();
  });

  function describeError(error) {
    if (error.kind === "offline") {
      return {
        title: "Không kết nối được máy chủ TrustGate",
        lines: ["Hãy chạy run_demo.bat (hoặc: python -m uvicorn backend.main:app --port 8000) rồi thử lại."],
      };
    }
    if (error.kind === "timeout") {
      return { title: "Máy chủ phản hồi quá lâu", lines: [`Không có kết quả sau ${TIMEOUT_MS / 1000} giây. Hãy thử lại.`] };
    }
    const detail = error.body && error.body.detail;
    if (error.status === 422 && typeof detail === "string") {
      return {
        title: "Không xử lý được ảnh QR",
        lines: ["Hãy dùng ảnh PNG/JPEG rõ nét, dưới 3 MB, hoặc cắt sát vùng chứa mã QR."],
      };
    }
    if (error.status === 422 && Array.isArray(detail)) {
      return {
        title: "Dữ liệu gửi đi chưa hợp lệ",
        lines: detail.map((item) => {
          const field = Array.isArray(item.loc) ? item.loc[item.loc.length - 1] : "";
          return `${FIELD_LABELS[field] || field || "Dữ liệu"}: ${item.msg || "không hợp lệ"}`;
        }),
      };
    }
    return { title: `Máy chủ gặp lỗi (${error.status || "?"})`, lines: ["Thử lại sau giây lát hoặc xem log của server."] };
  }

  // ---------- Rendering ----------
  function renderEmpty() {
    resultBox.replaceChildren(el("div", { class: "card empty-state" },
      el("h3", { text: "Kết quả sẽ hiển thị ở đây" }),
      el("p", { text: "Chọn một kịch bản demo hoặc nhập thông tin rồi bấm “Kiểm tra thanh toán”." })));
  }

  function renderLoading() {
    resultBox.replaceChildren(el("div", { class: "card loading", role: "status" },
      el("div", { class: "spinner", "aria-hidden": "true" }),
      el("div", {},
        el("b", { text: "Đang đối chiếu…" }),
        el("p", { class: "hint", text: "Kiểm tra tên miền → trích xuất yêu cầu → giải mã QR → so với nguồn đối chứng." }))));
  }

  function renderError({ title, lines }) {
    resultBox.replaceChildren(el("div", { class: "card error-card", role: "alert" },
      el("h3", { text: title }),
      lines.length > 1 ? el("ul", {}, lines.map((line) => el("li", { text: line }))) : el("p", { text: lines[0] || "" })));
    if (title.startsWith("Không kết nối")) checkHealth();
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

  function renderResult(data, fromExtension = false) {
    const verdict = VERDICT[data.status] || VERDICT.YELLOW;
    const checks = Array.isArray(data.checks) ? data.checks : [];
    const evidence = Array.isArray(data.evidence) ? data.evidence : [];
    resultBox.replaceChildren(
      renderVerdict(data, verdict, fromExtension),
      renderContextSummary(data),
      globalThis.renderOfficialPayment?.(el, data.obligation_verification),
      renderLayers(data, checks),
      renderComparison(data, checks, evidence),
      renderChecks(checks),
      renderHarness(data),
      renderEvidence(evidence),
      el("details", { class: "card raw" },
        el("summary", { text: "Xem JSON gốc từ API" }),
        el("pre", { text: JSON.stringify(data, null, 2) })),
    );
    resultBox.firstElementChild.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  function renderHarness(data) {
    if (!data.harness) return null;
    const trace = data.harness.execution_trace || [];
    const qrStatus = {
      QR_NOT_FOUND: "Không tìm thấy mã QR trong vùng được quét.",
      QR_DECODE_FAILED: "Đã thấy dấu hiệu mã QR nhưng chưa đọc được.",
      QR_RECOVERY_SUCCESS: "Đã đọc mã bằng cách quét vùng hiển thị.",
      QR_RECOVERY_FAILED: "Chưa giải mã được bằng cách quét vùng hiển thị.",
      QR_CAPTURE_UNAVAILABLE: "Trình duyệt chưa chụp được vùng hiển thị.",
      QR_UNSUPPORTED_FORMAT: "Mã dùng định dạng chưa hỗ trợ.",
      QR_MULTIPLE: "Phát hiện nhiều mã QR.",
    }[data.harness.browser_qr_status];
    const binding = {
      BOUND: "Mã QR đã được liên kết với yêu cầu thanh toán.",
      UNBOUND: "Chưa đủ căn cứ liên kết mã với khoản cần thanh toán.",
      AMBIGUOUS: "Hãy chọn ảnh chỉ chứa mã của khoản cần kiểm tra.",
      EXPLICITLY_UNRELATED: "Loại mã có chú thích minh họa hoặc thuộc khoản khác.",
    }[data.harness.qr_binding];
    const fields = { amount: "Số tiền", student_id: "MSSV", invoice_reference: "Mã hóa đơn",
      payment_reference: "Mã tham chiếu" };
    const steps = { LOGIN_PAGE: "Đăng nhập", STUDENT_INFORMATION_PAGE: "Thông tin sinh viên",
      TUITION_INFORMATION_PAGE: "Thông tin học phí", PAYMENT_METHOD_SELECTION: "Chọn phương thức",
      PAYMENT_GATEWAY_PAGE: "Cổng thanh toán", QR_PAYMENT_PAGE: "Trang mã QR" };
    const journey = data.journey;
    return el("section", { class: "card harness-activity" },
      el("h3", { text: "Hoạt động xác minh" }),
      qrStatus ? el("p", { text: qrStatus }) : null,
      binding ? el("p", { text: binding }) : null,
      data.harness.beneficiary_name_verified ? null : el("p", {
        text: data.harness.beneficiary_name_from_page || data.harness.beneficiary_name_from_qr
          ? "Tên người nhận được ghi trên trang hoặc trong mã, chưa được xác minh độc lập."
          : "Chưa thấy tên người nhận. Kết quả về đích nhận dựa trên bằng chứng BIN và tài khoản hiện có.",
      }),
      trace.length ? el("ol", {}, trace.map((entry) => el("li", {}, el("b", {
        text: entry.execution_status === "SUCCESS" ? "Hoàn tất · " : "Chưa hoàn tất · ",
      }), entry.result_summary, ` (${entry.duration_ms} ms)`,
      entry.fallback_used ? " · Đã dùng phương án thay thế" : ""))) : null,
      journey?.available ? el("details", { open: true },
        el("summary", { text: "Hành trình thanh toán" }),
        el("p", { text: journey.steps.map((step) => steps[step] || step).join(" → ") }),
        el("p", { text: journey.consistency_status === "MISMATCH"
          ? `Thông tin thay đổi: ${journey.mismatches.map((field) => fields[field] || field).join(", ")}.`
          : journey.consistency_status === "MATCH" ? "Các trường được đối chiếu khớp giữa các bước."
            : "Đã quan sát bước này. Hãy quét bước tiếp theo trong cùng tab." })) : null,
    );
  }

  function renderVerdict(data, verdict, fromExtension) {
    const tags = [];
    if (data.university) tags.push(el("span", { class: "tag" }, "Trường: ", el("b", { text: data.university })));
    tags.push(el("span", { class: "tag" }, "Dữ liệu: ", el("b", { text: data.data_mode === "demo" ? "demo (mô phỏng)" : "chính thức" })));
    const extraction = { llm: "AI Gemini", fallback: "quy tắc dự phòng" }[data.extraction_source] || "không có nội dung";
    tags.push(el("span", { class: "tag" }, "Trích xuất: ", el("b", { text: extraction })));
    if (typeof data.processing_time_ms === "number") tags.push(el("span", { class: "tag" }, "Thời gian: ", el("b", { text: `${data.processing_time_ms} ms` })));
    if (fromExtension) tags.push(el("span", { class: "tag" }, el("b", { text: "Kết quả từ Chrome Extension" })));
    return el("div", { class: `card verdict verdict-${data.status}` },
      el("div", { class: "verdict-head" },
        el("div", { class: "verdict-icon", "aria-hidden": "true", text: verdict.icon }),
        el("div", {},
          el("div", { class: "verdict-status", text: verdict.status }),
          el("h3", { class: "verdict-title", text: verdict.title }))),
      data.summary ? el("p", { class: "verdict-summary", text: data.summary }) : null,
      data.recommendation ? el("p", { class: "verdict-advice", text: `Khuyến nghị: ${data.recommendation}` }) : null,
      el("div", { class: "meta-row" }, tags));
  }

  function aggregate(checks) {
    if (!checks.length) return "NONE";
    if (checks.some((check) => check.status === "MISMATCH")) return "MISMATCH";
    if (checks.every((check) => check.status === "PASS")) return "PASS";
    return "UNKNOWN";
  }

  function layerDetail(index, data, layerChecks) {
    const mismatch = layerChecks.find((check) => check.status === "MISMATCH");
    if (mismatch && mismatch.message) return mismatch.message;
    const domain = data.domain || {};
    const qr = data.qr || {};
    const extracted = data.extracted || {};
    if (index === 0) {
      if (!domain.hostname) return "Không có đường dẫn để kiểm tra.";
      const label = { MATCH: "khớp danh mục", MISMATCH: "mạo danh", UNKNOWN: "chưa có trong danh mục" }[domain.status] || "";
      return `${domain.hostname} — ${label}`;
    }
    if (index === 1) {
      if (!data.extraction_source) return "Không có nội dung để trích xuất.";
      const parts = [];
      if (extracted.university_name) parts.push(extracted.university_name);
      if (extracted.amount) parts.push(formatValue(extracted.amount, { amount: true }));
      if (extracted.account) parts.push(`TK ${extracted.account}`);
      return parts.length ? parts.join(" · ") : "Chưa nhận diện được yêu cầu học phí.";
    }
    if (index === 2) {
      const label = QR_STATUS[qr.status] || qr.status || "—";
      if (qr.status !== "DECODED") return qr.reason ? `${label} (${qr.reason})` : label;
      if (qr.type === "VIETQR") return `VietQR · TK ${qr.account || "?"} · BIN ${qr.bank_bin || "?"}`;
      if (qr.type === "URL") return `Liên kết: ${hostOf(qr.url) || qr.url}`;
      return `${label} (${qr.type || "?"})`;
    }
    const unknown = layerChecks.find((check) => check.status === "UNKNOWN");
    if (unknown && unknown.message) return unknown.message;
    return layerChecks.length ? "Khớp nguồn đối chứng." : "Không có nguồn đối chứng áp dụng.";
  }

  function renderLayers(data, checks) {
    const assigned = new Set();
    const groups = LAYERS.map((layer) => {
      const members = layer.match ? checks.filter((check) => layer.match.test(check.code)) : [];
      members.forEach((check) => assigned.add(check));
      return members;
    });
    groups[3] = checks.filter((check) => !assigned.has(check));
    return el("div", { class: "card section" },
      el("h3", { class: "section-title" }, "4 lớp kiểm tra", el("span", { class: "hint", text: "tổng hợp từ các check của API" })),
      el("div", { class: "layers" }, LAYERS.map((layer, index) => {
        const status = aggregate(groups[index]);
        return el("div", { class: `layer layer-${status}` },
          el("div", { class: "layer-num", text: layer.num }),
          el("div", { class: "layer-name", text: layer.name }),
          el("span", { class: `badge badge-${status}`, text: CHECK_STATUS[status] }),
          el("p", { class: "layer-detail", text: layerDetail(index, data, groups[index]) }));
      })));
  }

  function officialAccounts(checks, evidence) {
    const seen = new Map();
    const collect = (value) => {
      if (!value) return;
      if (Array.isArray(value)) { value.forEach(collect); return; }
      if (typeof value === "object" && value.account) seen.set(`${value.bank_bin}|${value.account}`, value);
    };
    checks.filter((check) => /^(ACCOUNT_POLICY|QR_DESTINATION)$/.test(check.code)).forEach((check) => collect(check.expected));
    evidence.filter((item) => item.source === "KNOWLEDGE_BASE" && item.value && typeof item.value === "object")
      .forEach((item) => collect(item.value.accounts));
    return Array.from(seen.values());
  }

  function renderComparison(data, checks, evidence) {
    const extracted = data.extracted || {};
    const qr = data.qr || {};
    const status = (pattern) => {
      const found = checks.filter((check) => pattern.test(check.code));
      return found.length ? aggregate(found) : null;
    };
    const accounts = officialAccounts(checks, evidence);
    const domainStatus = (data.domain || {}).status;
    const accountQrStatus = [status(/^QR_ACCOUNT_/), status(/^ACCOUNT_POLICY$/)].includes("MISMATCH") ? "MISMATCH" : status(/^QR_ACCOUNT_/);
    const rows = [
      {
        label: "Trường",
        web: extracted.university_name,
        official: data.university,
      },
      {
        label: "Tên miền",
        web: (data.domain || {}).hostname,
        webStatus: domainStatus === "MATCH" ? "PASS" : domainStatus === "MISMATCH" ? "MISMATCH" : null,
        qr: qr.type === "URL" ? hostOf(qr.url) : null,
        qrStatus: status(/^QR_URL$/),
        official: { MATCH: "Khớp tên miền đã công bố", MISMATCH: "Tên miền mạo danh đã ghi nhận", UNKNOWN: (data.domain || {}).hostname ? "Không có trong danh mục" : null }[domainStatus],
      },
      { label: "Số tiền", web: extracted.amount, qr: qr.amount, qrStatus: status(/^QR_AMOUNT_/), amount: true },
      {
        label: "Số tài khoản",
        web: extracted.account,
        qr: qr.account,
        qrStatus: accountQrStatus,
        official: accounts.length ? Array.from(new Set(accounts.map((item) => item.account))).join(", ") : null,
      },
      {
        label: "Ngân hàng (BIN)",
        web: extracted.bank_bin || extracted.bank,
        qr: qr.bank_bin,
        qrStatus: status(/^QR_BANK_/),
        official: accounts.length ? Array.from(new Set(accounts.map((item) => item.bank_bin))).join(", ") : null,
      },
      { label: "Nội dung chuyển khoản", web: extracted.description, qr: qr.description },
      {
        label: "MSSV / mã tham chiếu",
        web: extracted.student_id || extracted.payment_reference || extracted.invoice_reference,
        qr: qr.student_id || qr.payment_reference || qr.invoice_reference,
        qrStatus: status(/^QR_(STUDENT_ID|PAYMENT_REFERENCE|INVOICE_REFERENCE)$/),
      },
    ].filter((row) => {
      // A row that only holds hidden values is noise unless a check compared them.
      const values = [row.web, row.qr, row.official];
      return values.some((value) => !isEmpty(value) && value !== REDACTED)
        || (values.some((value) => !isEmpty(value)) && Boolean(row.qrStatus || row.webStatus));
    });

    const cell = (value, cellStatus, amount) => {
      if (isEmpty(value)) return el("td", { class: "empty", text: "—" });
      const classes = cellStatus === "MISMATCH" || cellStatus === "PASS" ? `cell-${cellStatus}` : "";
      const shown = value === REDACTED
        ? el("span", { class: "redacted", title: "TrustGate ẩn thông tin định danh khỏi kết quả. Việc đối chiếu vẫn được thực hiện.", text: "Đã ẩn" })
        : formatValue(value, { amount });
      return el("td", { class: classes || null },
        shown,
        cellStatus === "MISMATCH" ? el("span", { class: "cell-note", text: "không khớp" }) : null);
    };
    return el("div", { class: "card section" },
      el("h3", { class: "section-title" }, "Đối chiếu thanh toán", el("span", { class: "hint", text: "Trang web · Mã QR · Nguồn đối chứng" })),
      el("div", { class: "table-wrap" },
        el("table", { class: "compare" },
          el("thead", {}, el("tr", {},
            el("th", { scope: "col", text: "Thông tin" }),
            el("th", { scope: "col", text: "Trang web" }),
            el("th", { scope: "col", text: "Mã QR" }),
            el("th", { scope: "col", text: "Nguồn đối chứng" }))),
          el("tbody", {}, rows.map((row) => el("tr", {},
            el("th", { scope: "row", text: row.label }),
            cell(row.web, row.webStatus, row.amount),
            cell(row.qr, row.qrStatus, row.amount),
            cell(row.official, null, row.amount)))))));
  }

  function flashEvidence(id) {
    const target = document.getElementById(`ev-${id}`);
    if (!target) return;
    target.scrollIntoView({ behavior: "smooth", block: "center" });
    target.classList.add("flash");
    setTimeout(() => target.classList.remove("flash"), 1600);
  }

  function renderChecks(checks) {
    const order = { MISMATCH: 0, UNKNOWN: 1, PASS: 2 };
    const sorted = checks.map((check, index) => ({ check, index }))
      .sort((a, b) => (order[a.check.status] ?? 3) - (order[b.check.status] ?? 3) || a.index - b.index)
      .map(({ check }) => check);
    const counts = sorted.reduce((acc, check) => ({ ...acc, [check.status]: (acc[check.status] || 0) + 1 }), {});
    const summary = ["MISMATCH", "UNKNOWN", "PASS"].filter((key) => counts[key]).map((key) => `${counts[key]} ${CHECK_STATUS[key].toLowerCase()}`).join(" · ");
    return el("div", { class: "card section" },
      el("h3", { class: "section-title" }, "Chi tiết kiểm tra", el("span", { class: "hint", text: summary })),
      sorted.length ? el("ul", { class: "checks" }, sorted.map((check) => {
        const amount = /AMOUNT/.test(check.code);
        const values = [];
        if (!isEmpty(check.expected)) values.push(el("div", {}, el("span", { text: "Kỳ vọng: " }), el("code", { text: formatValue(check.expected, { amount }) })));
        if (!isEmpty(check.actual)) values.push(el("div", {}, el("span", { text: "Thực tế: " }), el("code", { text: formatValue(check.actual, { amount }) })));
        return el("li", { class: `check check-${check.status}` },
          el("div", { class: `check-icon check-icon-${check.status}`, "aria-hidden": "true", text: CHECK_ICON[check.status] || "•" }),
          el("div", {},
            el("div", { class: "check-head" },
              el("span", { class: "check-name", text: checkLabel(check.code) }),
              el("span", { class: `badge badge-${check.status}`, text: CHECK_STATUS[check.status] || check.status }),
              el("span", { class: "check-code", text: check.code })),
            check.message ? el("p", { class: "check-msg", text: check.message }) : null,
            values.length ? el("div", { class: "check-values" }, values) : null,
            (check.evidence_ids || []).length ? el("div", { class: "ev-chips" }, check.evidence_ids.map((id) =>
              el("button", { type: "button", class: "ev-chip", title: "Xem bằng chứng", text: id, onclick: () => flashEvidence(id) }))) : null));
      })) : el("p", { class: "hint", text: "API không trả về check nào." }));
  }

  function renderEvidence(evidence) {
    return el("div", { class: "card section" },
      el("h3", { class: "section-title" }, "Bằng chứng", el("span", { class: "hint", text: `${evidence.length} mục · nguồn của từng kết luận` })),
      evidence.length ? el("div", { class: "evidence-list" }, evidence.map((item) => {
        const href = item.source_url ? safeHref(item.source_url) : null;
        const meta = [];
        if (item.synthetic) meta.push(el("span", { class: "flag-synthetic", text: "Dữ liệu mô phỏng" }));
        if (item.verified_at) meta.push(el("span", { text: `Xác minh: ${item.verified_at}` }));
        if (item.retrieved_at) meta.push(el("span", { text: `Truy xuất: ${item.retrieved_at}` }));
        if (item.valid_until) meta.push(el("span", { text: `Hiệu lực đến: ${item.valid_until}` }));
        if (item.crc_valid === true) meta.push(el("span", { text: "CRC hợp lệ" }));
        if (href) meta.push(el("a", { href, target: "_blank", rel: "noopener noreferrer", text: "Mở nguồn" }));
        const showNote = item.note && item.note !== item.value;
        return el("div", { class: "evidence", id: `ev-${item.id}` },
          el("div", { class: "evidence-head" },
            el("span", { class: "evidence-id", text: item.id }),
            el("span", { class: "evidence-source", text: SOURCE_LABELS[item.source] || item.source }),
            item.field ? el("span", { class: "evidence-field", text: item.field }) : null),
          !isEmpty(item.value) ? el("div", { class: "evidence-value", text: formatValue(item.value, { amount: item.field === "amount" }) }) : null,
          item.quote ? el("blockquote", { class: "evidence-quote", text: `“${item.quote}”` }) : null,
          showNote ? el("p", { class: "evidence-note", text: item.note }) : null,
          meta.length ? el("div", { class: "evidence-meta" }, meta) : null);
      })) : el("p", { class: "hint", text: "Không có bằng chứng nào được trả về." }));
  }

  // The extension delivers the existing API response into the new Web App tab.
  if (location.hash === "#extension-result") {
    document.addEventListener("trustgate-extension-result", (event) => {
      const result = JSON.parse(event.detail);
      if (!result || !Object.hasOwn(VERDICT, result.status) || !Array.isArray(result.checks)) return;
      renderResult(result, true);
      history.replaceState(null, "", location.pathname + location.search);
      event.preventDefault();
    }, { once: true });
  } else if (location.hash.startsWith("#scan=")) {
    history.replaceState(null, "", location.pathname + location.search);
    renderError({ title: "Liên kết chi tiết đã cũ", lines: ["Tải lại tiện ích TrustGate và mở chi tiết từ kết quả mới."] });
  }

  updateCounter();
  checkHealth();
})();
