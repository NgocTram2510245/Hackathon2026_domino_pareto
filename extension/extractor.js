/* TrustGate AI — page reader, injected on demand into the active tab by popup.js
 * (chrome.scripting.executeScript, only after the user clicks "Quét trang này").
 *
 * Reads only what the user can see in the page's main content. It never reads form
 * field values, password/OTP forms, cookies or storage. The value of the last
 * expression below is what the popup receives. */
(() => {
  const MAX_TEXT = 10000;
  const MAX_URL = 2048;
  // Login and OTP forms are skipped entirely, labels and images included.
  const SENSITIVE_FORM = "form:has(input[type='password'], input[autocomplete='one-time-code'], input[name*='otp' i])";
  const SKIP = [
    "nav", "header", "footer", "aside", "button", "input", "textarea", "select", "option",
    "script", "style", "noscript", "template", "iframe", "svg", "canvas", "dialog",
    "[hidden]", "[aria-hidden='true']", "[contenteditable='true']", SENSITIVE_FORM,
  ].join(",");

  const mail = globalThis.trustgateMailScope?.() || {};
  const root = mail.isMail ? mail.root : document.querySelector("main, [role='main'], article") || document.body;
  if (!root) return { url: location.origin, text: "", mailScopeUnavailable: true };

  const visibility = new Map();
  function isVisible(element) {
    if (!visibility.has(element)) {
      let visible;
      if (typeof element.checkVisibility === "function") {
        visible = element.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true });
      } else {
        const style = getComputedStyle(element);
        visible = style.display !== "none" && style.visibility !== "hidden" && element.getClientRects().length > 0;
      }
      visibility.set(element, visible);
    }
    return visibility.get(element);
  }

  function isSkipped(element) {
    const hit = element.closest(SKIP);
    // A wrapper around the whole content (e.g. an ASP.NET page-wide <form>) does not count.
    return Boolean(hit && hit !== root && root.contains(hit));
  }

  const blocks = new Map();
  function blockOf(element) {
    if (blocks.has(element)) return blocks.get(element);
    let node = element;
    let block = root;
    while (node && node !== root) {
      if (node.matches("td, th")) { block = node.closest("tr") || node; break; }
      const display = getComputedStyle(node).display;
      if (!display.startsWith("inline") && display !== "contents") { block = node; break; }
      node = node.parentElement;
    }
    blocks.set(element, block);
    return block;
  }

  // ---- Visible text, one block per paragraph, separated by a blank line ----
  const parts = [];
  let currentBlock = null;
  const simulationSummary = ["demo-ute.localhost", "demo-ute-hocphi.localhost"].includes(location.hostname)
    ? root.querySelector("[data-trustgate-tuition-summary]") : null;
  const walker = document.createTreeWalker(simulationSummary || root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    if (node.nodeType === Node.ELEMENT_NODE) {
      if (node.tagName === "BR" && parts.length) parts[parts.length - 1] += " ";
      continue;
    }
    if (!node.nodeValue || !node.nodeValue.trim()) {
      if (parts.length && node.nodeValue) parts[parts.length - 1] += " ";
      continue;
    }
    const parent = node.parentElement;
    if (!parent || isSkipped(parent) || !isVisible(parent)) continue;
    const block = blockOf(parent);
    if (block === currentBlock && parts.length) parts[parts.length - 1] += node.nodeValue;
    else { parts.push(node.nodeValue); currentBlock = block; }
  }
  const paragraphs = [];
  for (const part of parts) {
    const text = part.replace(/\s+/g, " ").trim();
    if (text && text !== paragraphs[paragraphs.length - 1]) paragraphs.push(text);
  }
  let text = "";
  for (const paragraph of paragraphs) {
    const next = text ? `${text}\n\n${paragraph}` : paragraph;
    if (next.length > MAX_TEXT) { if (!text) text = paragraph.slice(0, MAX_TEXT); break; }
    text = next;
  }

  let url = location.origin + location.pathname + location.search;
  if (url.length > MAX_URL) url = location.origin + location.pathname;

  return {
    url: url.length <= MAX_URL ? url : null,
    title: document.title,
    text,
    journeyStep: root.dataset.trustgatePaymentStep || (
      /\b(?:vietqr|qr)\b/i.test(text) && /học phí/i.test(text) ? "QR_PAYMENT_PAGE" : null
    ),
  };
})();
