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

  const root = document.querySelector("main, [role='main'], article") || document.body;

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
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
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

  // ---- QR candidates: visible, roughly square images in or near the viewport ----
  const HINT = /qr|vietqr|napas|thanh.?to[aá]n|payment|chuyen.?khoan|chuyển.?khoản/i;
  function describe(element) {
    return [element.getAttribute("alt"), element.getAttribute("src"), element.id, element.className && String(element.className),
      element.getAttribute("aria-label"), element.getAttribute("title")].filter(Boolean).join(" ");
  }
  function measure(element) {
    const rect = element.getBoundingClientRect();
    return { x: rect.left, y: rect.top, width: rect.width, height: rect.height };
  }
  function visibleFraction(rect) {
    const w = Math.max(0, Math.min(rect.x + rect.width, innerWidth) - Math.max(rect.x, 0));
    const h = Math.max(0, Math.min(rect.y + rect.height, innerHeight) - Math.max(rect.y, 0));
    return (w * h) / (rect.width * rect.height || 1);
  }
  const candidates = [];
  for (const element of document.querySelectorAll("img, canvas, svg")) {
    const tag = element.tagName.toLowerCase();
    if (tag === "svg" && element.parentElement && element.parentElement.closest("svg")) continue;
    if (tag === "img" && !(element.complete && element.naturalWidth)) continue;
    if (!isVisible(element) || element.closest(SENSITIVE_FORM)) continue;
    const rect = measure(element);
    if (rect.width < 64 || rect.height < 64) continue;
    const ratio = rect.width / rect.height;
    if (ratio < 0.75 || ratio > 1.33) continue;
    candidates.push({
      element,
      hint: HINT.test(describe(element)) ? 1 : 0,
      seen: visibleFraction(rect),
      area: rect.width * rect.height,
    });
  }
  candidates.sort((a, b) => b.hint - a.hint || (b.seen > 0) - (a.seen > 0) || b.area - a.area);
  const best = candidates[0];
  let qr = null;
  if (best) {
    if (visibleFraction(measure(best.element)) < 0.999) {
      best.element.scrollIntoView({ block: "center", inline: "center", behavior: "instant" });
    }
    qr = measure(best.element);
  }

  let url = location.origin + location.pathname + location.search;
  if (url.length > MAX_URL) url = location.origin + location.pathname;

  return {
    url: url.length <= MAX_URL ? url : null,
    title: document.title,
    text,
    qr,
    qrCandidates: candidates.length,
    viewport: { width: innerWidth, height: innerHeight },
  };
})();
