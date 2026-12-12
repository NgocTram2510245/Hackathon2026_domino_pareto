/* The viewport bitmap remains inside this worker and is discarded after decoding. */
importScripts("vendor/jsQR.js", "qr-decoder.js");

self.onmessage = async ({ data }) => {
  let bitmap;
  try {
    bitmap = await createImageBitmap(await (await fetch(data)).blob());
    // Search in captured bitmap pixels; no CSS-coordinate crop or DPR estimate.
    const result = await self.trustGateQrDecoder.scan(bitmap, bitmap.width, bitmap.height, performance.now() + 3000, true);
    self.postMessage(result);
  } catch {
    self.postMessage({ error: "SCREENSHOT_DECODE_ERROR" });
  } finally {
    bitmap?.close();
  }
};
