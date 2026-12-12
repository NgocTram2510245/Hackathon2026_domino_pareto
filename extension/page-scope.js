/* Shared by the two on-demand content readers in the extension's isolated world. */
globalThis.trustgateMailScope = () => {
  if (location.hostname !== "mail.google.com") return { isMail: false, root: null };
  const bodies = [...document.querySelectorAll("[role='main'] .a3s")].filter((body) => {
    const rect = body.getBoundingClientRect();
    return rect.width > 0 && rect.height > 0 && rect.right > 0 && rect.bottom > 0
      && rect.left < innerWidth && rect.top < innerHeight
      && !body.closest("[aria-hidden='true'], [hidden], [contenteditable='true']")
      && (!body.checkVisibility || body.checkVisibility({ opacityProperty: true, visibilityProperty: true }));
  });
  return { isMail: true, root: bodies.length === 1 ? bodies[0] : null };
};
