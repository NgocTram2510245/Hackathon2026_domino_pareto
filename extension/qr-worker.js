/* The viewport bitmap remains inside this worker and is discarded after decoding. */
importScripts("vendor/jsQR.js", "qr-decoder.js");

self.onmessage = async ({ data }) => {
  let bitmap;
  let crop;
  try {
    bitmap = await createImageBitmap(await (await fetch(data.dataUrl)).blob());
    if (data.region) {
      const [left, top, right, bottom] = data.region;
      const x = Math.floor(left * bitmap.width);
      const y = Math.floor(top * bitmap.height);
      crop = await createImageBitmap(bitmap, x, y, Math.ceil(right * bitmap.width) - x, Math.ceil(bottom * bitmap.height) - y);
    }
    const image = crop || bitmap;
    const result = await self.trustGateQrDecoder.scan(image, image.width, image.height, performance.now() + 3000, true);
    self.postMessage(result);
  } catch {
    self.postMessage({ error: "SCREENSHOT_DECODE_ERROR" });
  } finally {
    bitmap?.close();
    crop?.close();
  }
};
