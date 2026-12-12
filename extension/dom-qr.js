/* Last file in the on-demand injection. Return decoded text and counts only. */
(async () => {
  const deadline = performance.now() + 2000;
  const MAX_CANDIDATES = 32;
  const MIN_SIDE = 32;
  const SENSITIVE = "form:has(input[type='password'], input[autocomplete='one-time-code'], input[name*='otp' i])";
  const decoder = globalThis.trustGateQrDecoder;
  const mail = globalThis.trustgateMailScope?.() || {};
  if (mail.isMail && !mail.root) return { codes: [], count: 0, mailScopeUnavailable: true };
  const codes = new Map();
  const seen = new Map();
  let failures = 0;
  let suspected = false;
  let incomplete = false;

  function visible(element, view) {
    const rect = element.getBoundingClientRect();
    if (rect.width < MIN_SIDE || rect.height < MIN_SIDE || rect.right <= 0 || rect.bottom <= 0
        || rect.left >= view.innerWidth || rect.top >= view.innerHeight || element.closest(SENSITIVE)
        || (element.checkVisibility && !element.checkVisibility({ opacityProperty: true, visibilityProperty: true }))) return false;
    // Use the rendered viewport for clipped content, including scrollable mail panes.
    for (let parent = element.parentElement; parent; parent = parent.parentElement) {
      const style = view.getComputedStyle(parent);
      if (style.overflowX === "visible" && style.overflowY === "visible") continue;
      const clip = parent.getBoundingClientRect();
      if ((style.overflowX !== "visible" && (rect.left < clip.left - 1 || rect.right > clip.right + 1))
          || (style.overflowY !== "visible" && (rect.top < clip.top - 1 || rect.bottom > clip.bottom + 1))) {
        incomplete = true;
        return false;
      }
    }
    if (rect.left < -1 || rect.top < -1 || rect.right > view.innerWidth + 1 || rect.bottom > view.innerHeight + 1) {
      incomplete = true;
      return false;
    }
    const top = element.ownerDocument.elementFromPoint(rect.left + rect.width / 2, rect.top + rect.height / 2);
    if (top && !element.contains(top)) { incomplete = true; return false; }
    return true;
  }

  function discover(doc, depth = 0) {
    const view = doc.defaultView;
    if (!view || performance.now() >= deadline) return [];
    const candidates = [];
    const scope = depth === 0 && mail.root ? mail.root : doc;
    for (const element of scope.querySelectorAll("img, canvas, svg, iframe")) {
      if (performance.now() >= deadline) { incomplete = true; break; }
      if (!visible(element, view)) continue;
      const tag = element.localName;
      if (tag === "iframe") {
        if (depth < 3 && element.contentDocument) candidates.push(...discover(element.contentDocument, depth + 1));
        else incomplete = true;
      } else if (tag === "img" && (!element.complete || !element.naturalWidth || !element.naturalHeight)) {
        incomplete = true;
      } else if (tag !== "svg" || !element.parentElement?.closest("svg")) {
        candidates.push({ element, kind: tag, key: tag === "img" ? element.currentSrc : tag });
      }
    }
    // Keep the broad CSS search bounded independently of img/canvas discovery.
    const walker = doc.createTreeWalker(scope === doc ? doc.body || doc.documentElement : scope, NodeFilter.SHOW_ELEMENT);
    for (let count = 0, element; (element = walker.nextNode()); count++) {
      if (count >= 3500 || performance.now() >= deadline) { incomplete = true; break; }
      const style = view.getComputedStyle(element);
      if (style.backgroundImage === "none") continue;
      const layers = [...style.backgroundImage.matchAll(/url\("([^"]+)"\)/g)];
      if (!layers.length || !visible(element, view)) continue;
      // Multiple layers can obscure each other; the rendered fallback can read them.
      if (layers.length !== 1 || layers[0][0] !== style.backgroundImage) { incomplete = true; continue; }
      candidates.push({ element, kind: "background", key: layers[0][1] });
    }
    return candidates;
  }

  function loadImage(url, credentials) {
    return new Promise((resolve, reject) => {
      const image = new Image();
      const stop = setTimeout(() => {
        image.removeAttribute("src");
        reject(new Error("IMAGE_TIMEOUT"));
      }, Math.max(1, Math.min(300, deadline - performance.now())));
      if (credentials) image.crossOrigin = "anonymous";
      image.onload = () => { clearTimeout(stop); resolve(image); };
      image.onerror = () => { clearTimeout(stop); reject(new Error("IMAGE_ACCESS")); };
      image.src = url;
    });
  }

  async function read({ element, kind, key }) {
    const view = element.ownerDocument.defaultView;
    const style = view.getComputedStyle(element);
    if (kind === "svg") {
      const copy = element.cloneNode(true);
      const rect = element.getBoundingClientRect();
      copy.setAttribute("width", rect.width);
      copy.setAttribute("height", rect.height);
      const svg = new XMLSerializer().serializeToString(copy);
      return loadImage(`data:image/svg+xml,${encodeURIComponent(svg)}`, false);
    }
    if (kind === "background") {
      const url = new URL(key, element.baseURI);
      if (!["http:", "https:", "data:", "blob:"].includes(url.protocol)) return null;
      const image = await loadImage(url.href, /^https?:$/.test(url.protocol));
      const size = style.backgroundSize;
      const rendered = element.getBoundingClientRect();
      const naturalRatio = image.naturalWidth / image.naturalHeight;
      if (size === "100% 100%" || size === "contain"
          || (size === "cover" && Math.abs(rendered.width / rendered.height / naturalRatio - 1) < 0.01)
          || (size === "auto" && style.backgroundPosition === "0% 0%"
            && image.naturalWidth <= rendered.width && image.naturalHeight <= rendered.height)) return image;
      return null;
    }
    if (kind === "img" && ["cover", "none"].includes(style.objectFit)) return null;
    return element;
  }

  async function inspect(candidate) {
    let image = await read(candidate);
    if (!image) { incomplete = true; return; }
    const sample = (target) => decoder.scan(target, target.naturalWidth || target.width,
      target.naturalHeight || target.height, Math.min(deadline, performance.now() + 350));
    let result;
    try {
      result = await sample(image);
    } catch (error) {
      // Reading an already rendered cross-origin image can taint the canvas even
      // when the server supports CORS. Retry in anonymous CORS mode, if permitted.
      if (error.name !== "SecurityError" || candidate.kind !== "img"
          || !/^https?:\/\//.test(candidate.key)) throw error;
      image = await loadImage(candidate.key, true);
      result = await sample(image);
    }
    const caption = candidate.element.closest("figure")?.querySelector("figcaption");
    const labels = [
      candidate.element.getAttribute("alt"),
      caption && (!caption.checkVisibility || caption.checkVisibility()) ? caption.innerText : null,
    ].filter(Boolean);
    const nearbyText = result.codes.length === 1 ? labels.join(" ").replace(/\s+/g, " ").slice(0, 400) : "";
    for (const code of result.codes) {
      const prior = codes.get(code.key);
      codes.set(code.key, { ...code, kind: candidate.kind,
        nearbyText: prior && prior.nearbyText !== nearbyText ? "" : nearbyText });
    }
    suspected ||= result.suspected;
    incomplete ||= result.limited;
  }

  let count = 0;
  for (let pass = 0; pass < 2; pass++) {
    if (pass && (codes.size || performance.now() >= deadline)) break;
    if (pass) await new Promise((resolve) => setTimeout(resolve, 250));
    const candidates = discover(document);
    for (const candidate of candidates) {
      if (codes.size >= 5) { incomplete = true; break; }
      if (count >= MAX_CANDIDATES || performance.now() >= deadline) { incomplete = true; break; }
      const { element, key, kind } = candidate;
      if (!seen.has(element)) seen.set(element, new Map());
      if (seen.get(element).get(kind) === key && !["canvas", "svg"].includes(kind)) continue;
      seen.get(element).set(kind, key);
      count++;
      try { await inspect(candidate); } catch { failures++; }
    }
  }
  let mailRegion;
  if (mail.root) {
    const rect = mail.root.getBoundingClientRect();
    mailRegion = [Math.max(0, rect.left) / innerWidth, Math.max(0, rect.top) / innerHeight,
      Math.min(innerWidth, rect.right) / innerWidth, Math.min(innerHeight, rect.bottom) / innerHeight];
  }
  return { codes: [...codes.values()], count, failures, suspected, incomplete, mailRegion };
})();
