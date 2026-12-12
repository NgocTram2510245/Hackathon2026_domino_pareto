/* Explicit popup scans only. The screenshot is passed to the local decoder worker. */
"use strict";

function scanLog(event, fields = {}) {
  console.debug("[TrustGate]", { event, ...fields });
}

async function withTimeout(promise, ms, code) {
  let timer;
  try {
    return await Promise.race([promise, new Promise((_, reject) => {
      timer = setTimeout(() => reject(new Error(code)), ms);
    })]);
  } finally {
    clearTimeout(timer);
  }
}

function decodeScreenshot(dataUrl) {
  const worker = new Worker("qr-worker.js");
  const decoded = new Promise((resolve, reject) => {
    worker.onmessage = ({ data }) => data.error ? reject(new Error(data.error)) : resolve(data);
    worker.onerror = () => reject(new Error("SCREENSHOT_WORKER_ERROR"));
    worker.postMessage(dataUrl);
  });
  return withTimeout(decoded, 4500, "SCREENSHOT_DECODE_TIMEOUT").finally(() => worker.terminate());
}

function watchScanTarget(tab) {
  let changed = false;
  function onActivated(info) {
    if (info.windowId === tab.windowId && info.tabId !== tab.id) changed = true;
  }
  function onUpdated(tabId, change) {
    if (tabId === tab.id && (change.url || change.status === "loading")) changed = true;
  }
  chrome.tabs.onActivated.addListener(onActivated);
  chrome.tabs.onUpdated.addListener(onUpdated);
  return {
    async check() {
      const [active] = await withTimeout(chrome.tabs.query({ active: true, windowId: tab.windowId }),
        800, "TARGET_QUERY_TIMEOUT");
      if (changed || active?.id !== tab.id || active.url !== tab.url) throw new Error("SCAN_TARGET_CHANGED");
    },
    stop() {
      chrome.tabs.onActivated.removeListener(onActivated);
      chrome.tabs.onUpdated.removeListener(onUpdated);
    },
  };
}

async function captureViewport(tab, target) {
  for (let attempt = 1; attempt <= 2; attempt++) {
    await target.check();
    let screenshot;
    try {
      screenshot = await withTimeout(chrome.tabs.captureVisibleTab(tab.windowId, { format: "png" }),
        1500, "SCREENSHOT_CAPTURE_TIMEOUT");
    } catch (error) {
      const timeout = error.message === "SCREENSHOT_CAPTURE_TIMEOUT";
      scanLog("SCREENSHOT_CAPTURE_FAILED", { attempt, code: timeout ? "TIMEOUT" : "CAPTURE_REJECTED" });
      if (timeout || attempt === 2) return null;
      await new Promise((resolve) => setTimeout(resolve, 550));
      continue;
    }
    await target.check();
    scanLog("SCREENSHOT_CAPTURE_SUCCESS", { attempt });
    return screenshot;
  }
  return null;
}

async function acquireQr(tab, documentId, target, progress) {
  const started = performance.now();
  scanLog("DOM_SCAN_STARTED");
  let dom;
  try {
    const [injection] = await withTimeout(chrome.scripting.executeScript({
      target: { tabId: tab.id, documentIds: [documentId] },
      files: ["vendor/jsQR.js", "qr-decoder.js", "dom-qr.js"],
    }), 3000, "DOM_TIMEOUT");
    dom = injection?.result;
  } catch {
    scanLog("DOM_IMAGE_ACCESS_FAILED", { code: "DOM_SCAN_UNAVAILABLE" });
  }
  if (dom) {
    scanLog("DOM_IMAGE_CANDIDATES_FOUND", { count: dom.count });
    if (dom.failures) scanLog("DOM_IMAGE_ACCESS_FAILED", { count: dom.failures, code: "PIXELS_UNAVAILABLE" });
  }
  const codes = new Map(dom?.codes.map(({ key, raw, kind }) => [key, { raw, source: kind }]));
  let screenshot;
  let failure;
  if (codes.size < 2 && (!codes.size || dom.failures || dom.incomplete || dom.suspected)) {
    progress("Đang quét vùng hiển thị...");
    scanLog("SCREENSHOT_FALLBACK_STARTED");
    const dataUrl = await captureViewport(tab, target);
    if (dataUrl) {
      try {
        screenshot = await decodeScreenshot(dataUrl);
        for (const { key, raw } of screenshot.codes) {
          if (!codes.has(key)) codes.set(key, { raw, source: "screenshot" });
        }
      } catch {
        failure = "SCREENSHOT_DECODE_ERROR";
        scanLog("QR_DECODE_FAILED", { source: "screenshot", code: failure });
      }
    } else {
      failure = "SCREENSHOT_CAPTURE_ERROR";
    }
  }
  const fields = { elapsedMs: Math.round(performance.now() - started) };
  if (codes.size > 1) {
    scanLog("QR_MULTIPLE_FOUND", { count: codes.size, ...fields });
    return { status: "MULTIPLE", note: "Có nhiều mã QR khác nhau. Hãy chọn ảnh chỉ chứa mã của khoản cần kiểm tra." };
  }
  if (codes.size === 1) {
    if (screenshot?.suspected || (!screenshot && dom?.suspected)) {
      scanLog("QR_DECODE_FAILED", { code: "UNRESOLVED_QR_CANDIDATE", ...fields });
      return { status: "UNREADABLE", note: "Có vùng nghi chứa mã QR chưa đọc được. Hãy chọn ảnh của khoản cần kiểm tra." };
    }
    const [{ raw, source }] = codes.values();
    scanLog("QR_DECODE_SUCCESS", { source, ...fields });
    if (raw === null) return { status: "UNSUPPORTED", note: "Đã đọc mã QR dùng định dạng dữ liệu chưa hỗ trợ." };
    return { raw, note: "Đã đọc mã QR. Kết quả bên trên cho biết mức độ xác minh." };
  }
  if (failure || screenshot?.limited) {
    if (screenshot?.limited) scanLog("QR_DECODE_FAILED", { source: "screenshot", code: "SCAN_LIMIT", ...fields });
    const note = failure === "SCREENSHOT_CAPTURE_ERROR" ? "Không chụp được vùng hiển thị."
      : "Chưa quét xong vùng hiển thị.";
    return { note: `${note} Hãy quét lại hoặc chọn ảnh QR.` };
  }
  if (dom?.suspected || screenshot?.suspected) {
    scanLog("QR_DECODE_FAILED", { code: "FINDER_PATTERNS_WITHOUT_PAYLOAD", ...fields });
    return { status: "UNREADABLE", note: "Có dấu hiệu mã QR nhưng chưa đọc được dữ liệu. Hãy thử ảnh rõ hơn." };
  }
  scanLog("QR_NOT_FOUND", { source: "screenshot", domAccessFailures: dom?.failures ?? 0, ...fields });
  return { note: "Không thấy mã QR trong vùng hiển thị. TrustGate đã kiểm tra tên miền và nội dung trang." };
}
