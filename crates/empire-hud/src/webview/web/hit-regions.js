export function observeHitRegions(send) {
  // ── Hit regions: the top bar and the order dock, whatever their current size ───────────────────────
  // Capture strips are created and removed during play. Keep a live collection,
  // not a snapshot of the controls present before the session UI was mounted.
  const hitAreas = document.getElementsByClassName('hit');
  let regionFrame = null, lastRegions, lastDismiss;
  const layer = ['#tech-index', '#age-chooser', '#age-ledger', '.field-sheet', '.order-fan']
    .map(selector => selector + ':not([hidden])').join(',');
  function publish() {
    const rects = [], scale = devicePixelRatio;
    for (const element of hitAreas) {
      const r = element.getBoundingClientRect();
      if (r.width > 0 && r.height > 0) rects.push([
        Math.round(r.left * scale), Math.round(r.top * scale),
        Math.round(r.right * scale), Math.round(r.bottom * scale),
      ]);
    }
    // Claim Cancel separately from modal focus. A tactical fan must not
    // freeze the camera, swallow orders or clear the selection on Escape.
    const dismiss = !!document.querySelector(layer);
    if (lastDismiss === dismiss && lastRegions?.length === rects.length &&
        rects.every((rect, i) => rect.every((edge, j) => edge === lastRegions[i][j]))) return;
    lastRegions = rects;
    lastDismiss = dismiss;
    send({ type: 'regions', rects, dismiss });
  }
  function scheduleRegions() {
    if (regionFrame !== null) return;
    regionFrame = requestAnimationFrame(() => {
      regionFrame = null;
      publish();
    });
  }
  function refreshRegions() {
    lastRegions = undefined;
    scheduleRegions();
  }

  // Mount after all panels have registered their controls.
  queueMicrotask(() => {
    // ResizeObserver already runs after layout and before paint. A single vector
    // of entries also covers hover-only expansions (speed chooser, idle units).
    const hitObserver = new ResizeObserver(publish);
    hitObserver.observe(document.body);
    for (const el of hitAreas) hitObserver.observe(el);
    // A sibling may displace a button without changing the button's own size.
    // Watch the moving anchors instead of measuring every box on every game tick.
    for (const el of document.querySelectorAll('#orders-dock, #hud-alert-stack, #capture-strips, #top-bar > *, #top-bar .citizens')) {
      hitObserver.observe(el);
    }
    document.addEventListener('animationend', e => {
      if (e.target.classList?.contains('hit')) scheduleRegions();
    });
  });
  addEventListener('resize', refreshRegions);
  addEventListener('pageshow', refreshRegions);
  return { scheduleRegions, refreshRegions };
}
