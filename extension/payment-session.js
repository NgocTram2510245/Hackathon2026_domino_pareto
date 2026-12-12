/* Retain only a per-tab capability in session storage. The browser page cannot read it. */
"use strict";

const JOURNEY_STEPS = new Set(["LOGIN_PAGE", "STUDENT_INFORMATION_PAGE", "TUITION_INFORMATION_PAGE",
  "PAYMENT_METHOD_SELECTION", "PAYMENT_GATEWAY_PAGE", "QR_PAYMENT_PAGE"]);
const EXT_JOURNEY_TTL = 15 * 60 * 1000;

function journeyKey(tab) {
  return `payment-journey-${tab.id}`;
}

async function getJourney(tab) {
  if (!chrome.storage?.session) return null;
  const key = journeyKey(tab);
  const row = (await chrome.storage.session.get(key))[key];
  if (!row) return null;
  if (row.expiresAt <= Date.now()) {
    await chrome.storage.session.remove(key);
    return null;
  }
  return row.token;
}

async function setJourney(tab) {
  const token = [...crypto.getRandomValues(new Uint8Array(32))]
    .map((byte) => byte.toString(16).padStart(2, "0")).join("");
  await chrome.storage.session.set({ [journeyKey(tab)]: { token, expiresAt: Date.now() + EXT_JOURNEY_TTL } });
}

function updateGuardian(enabled) {
  globalThis.trustgateStopGuardian?.();
  if (!enabled) return;

  let timer;
  let warning;
  function check() {
    if (warning?.isConnected) return;
    const root = document.querySelector("main, [role='main']");
    if (!root) return;
    const signals = root.querySelectorAll("button, [role='button'], img[alt], [data-trustgate-payment-step]");
    for (const node of Array.from(signals).slice(0, 120)) {
      if (node.checkVisibility && !node.checkVisibility()) continue;
      const words = (node.getAttribute("alt") || node.textContent || "").trim().slice(0, 100);
      if (!/thanh toán|đóng học phí|vnpay|vietqr/i.test(words)) continue;
      warning = document.createElement("aside");
      warning.setAttribute("role", "status");
      warning.style.cssText = "position:fixed;bottom:1rem;right:1rem;z-index:2147483647;max-width:20rem;"
        + "background:#fff7e2;color:#292114;border:1px solid #9f6f22;border-radius:8px;padding:12px;font:14px sans-serif";
      warning.textContent = "TrustGate AI: hãy quét trang bằng tiện ích trước khi xác nhận thanh toán.";
      root.after(warning);
      break;
    }
  }
  const observer = new MutationObserver(() => {
    if (!timer) timer = setTimeout(() => { timer = undefined; check(); }, 300);
  });
  observer.observe(document.body, { subtree: true, childList: true, attributes: true,
    attributeFilter: ["alt", "aria-hidden", "disabled", "hidden"] });
  check();
  globalThis.trustgateStopGuardian = () => {
    clearTimeout(timer);
    observer.disconnect();
    warning?.remove();
    delete globalThis.trustgateStopGuardian;
  };
}
