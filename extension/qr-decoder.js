/* Shared local pixel scanner for the isolated page script and screenshot worker. */
(() => {
  const MAX_PAYLOAD = 7089; // Maximum character capacity of a QR symbol (numeric mode).
  const MAX_TILE = 1000;
  const MIN_SIDE = 24;
  const CORNERS = ["topLeftCorner", "topRightCorner", "bottomRightCorner", "bottomLeftCorner"];

  function region(x, y, width, height) { return { x, y, width, height }; }

  function* tiles(width, height, size) {
    const w = Math.min(width, size);
    const h = Math.min(height, size);
    const cols = Math.ceil((width - w) / (w * 0.65)) + 1;
    const rows = Math.ceil((height - h) / (h * 0.65)) + 1;
    for (let row = 0; row < rows; row++) {
      for (let col = 0; col < cols; col++) {
        yield region(Math.round(col * (width - w) / Math.max(1, cols - 1)),
          Math.round(row * (height - h) / Math.max(1, rows - 1)), w, h);
      }
    }
  }

  function* regions(width, height, magnify) {
    yield region(0, 0, width, height);
    // Keep each large image available at native pixel pitch in overlapping tiles.
    // Smaller tiles also let the decoder isolate competing finder patterns.
    for (const size of [MAX_TILE, 580]) {
      if (Math.max(width, height) <= size) continue;
      yield* tiles(width, height, size);
    }
    // A mid-sized image can still hold several symbols or several competing
    // finder patterns. Scan partially overlapping quadrants as well.
    if (Math.max(width, height) > 320 && Math.max(width, height) <= 580) {
      const w = Math.ceil(width * 0.72);
      const h = Math.ceil(height * 0.72);
      for (const y of [0, height - h]) {
        for (const x of [0, width - w]) yield region(x, y, w, h);
      }
    }
    // Small rendered modules can be hard to sample at their original pixel pitch.
    if (magnify) {
      for (const tile of tiles(width, height, 500)) yield { ...tile, zoom: 2 };
    }
  }

  function finderCorners({ topLeft, topRight, bottomLeft }) {
    return [topLeft, topRight, bottomLeft, {
      x: topRight.x + bottomLeft.x - topLeft.x,
      y: topRight.y + bottomLeft.y - topLeft.y,
    }];
  }

  function bounds(points, area, canvas) {
    const xs = points.map(({ x }) => area.x + x * area.width / canvas.width);
    const ys = points.map(({ y }) => area.y + y * area.height / canvas.height);
    return region(Math.min(...xs), Math.min(...ys), Math.max(...xs) - Math.min(...xs),
      Math.max(...ys) - Math.min(...ys));
  }

  function overlaps(candidate, decoded) {
    const w = Math.max(0, Math.min(candidate.x + candidate.width, decoded.x + decoded.width) - Math.max(candidate.x, decoded.x));
    const h = Math.max(0, Math.min(candidate.y + candidate.height, decoded.y + decoded.height) - Math.max(candidate.y, decoded.y));
    return w * h >= 0.65 * Math.min(candidate.width * candidate.height, decoded.width * decoded.height);
  }

  function mask(context, corners) {
    const center = corners.reduce((sum, point) => ({
      x: sum.x + point.x / 4, y: sum.y + point.y / 4,
    }), { x: 0, y: 0 });
    context.beginPath();
    corners.forEach((point, index) => {
      const x = center.x + (point.x - center.x) * 1.06;
      const y = center.y + (point.y - center.y) * 1.06;
      if (index === 0) context.moveTo(x, y);
      else context.lineTo(x, y);
    });
    context.closePath();
    context.fill();
  }

  async function scan(image, width, height, deadline, magnify = false) {
    const codes = new Map();
    const unreadable = [];
    let limited = false;
    if (Math.min(width, height) < MIN_SIDE) return { codes: [], suspected: false, limited };
    const canvas = new OffscreenCanvas(1, 1);
    const context = canvas.getContext("2d", { willReadFrequently: true });
    for (const area of regions(width, height, magnify)) {
      if (performance.now() >= deadline) { limited = true; break; }
      const scale = Math.min(area.zoom || 1, MAX_TILE / Math.max(area.width, area.height));
      canvas.width = Math.max(8, Math.round(area.width * scale));
      canvas.height = Math.max(8, Math.round(area.height * scale));
      context.fillStyle = "#fff";
      context.imageSmoothingEnabled = scale <= 1;
      context.fillRect(0, 0, canvas.width, canvas.height);
      context.drawImage(image, area.x, area.y, area.width, area.height, 0, 0, canvas.width, canvas.height);
      for (let attempt = 0; attempt < 4; attempt++) {
        if (performance.now() >= deadline) { limited = true; break; }
        const { data } = context.getImageData(0, 0, canvas.width, canvas.height);
        let located;
        const result = globalThis.jsQR(data, canvas.width, canvas.height, {
          inversionAttempts: "attemptBoth",
          onLocate: (location) => { located = location; },
        });
        if (!result) {
          if (located) unreadable.push(bounds(finderCorners(located), area, canvas));
          break;
        }
        const corners = CORNERS.map((key) => result.location[key]);
        const unsupported = result.chunks.some((chunk) =>
          (chunk.type === "byte" && chunk.bytes.length && !chunk.text)
          || (chunk.type === "eci" && chunk.assignmentNumber !== 26)
          || (chunk.type === "kanji" && chunk.text.includes("\0")));
        if (unsupported || (result.data && result.data.length <= MAX_PAYLOAD)) {
          const raw = unsupported ? null : result.data;
          // Keep a local fingerprint for unsupported binary data to avoid selecting another code.
          const key = unsupported ? `binary:${result.binaryData.join(",")}` : `text:${raw}`;
          codes.set(key, {
            key, raw,
            box: bounds(corners, area, canvas),
          });
          if (codes.size >= 2) return { codes: [...codes.values()], suspected: false, limited };
        } else if (located) {
          // An empty decoder result can come from page graphics or text.
          // Require confirmed finder patterns before treating it as another QR.
          unreadable.push(bounds(finderCorners(located), area, canvas));
        }
        mask(context, corners);
      }
      // Let the page paint and pending operations finish between tiles.
      await new Promise((resolve) => setTimeout(resolve, 0));
    }
    const decoded = [...codes.values()];
    const suspected = unreadable.some((candidate) => !decoded.some(({ box }) => overlaps(candidate, box)));
    return { codes: decoded, suspected, limited };
  }

  globalThis.trustGateQrDecoder = { scan };
})();
