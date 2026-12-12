/* Remove the tab's browser-side capability when its tab closes. Server data expires by TTL. */
chrome.tabs.onRemoved.addListener((tabId) => {
  chrome.storage.session.remove(`payment-journey-${tabId}`).catch(() => {});
});
