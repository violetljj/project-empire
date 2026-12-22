export function observeDensity(host, refresh) {
  // The composition controller may report a new display before its page.
  // Wait for the corresponding backing scale. Never poll in steady play.
  let request;
  host?.addEventListener('message', ({data}) => {
    if (data?.type !== 'display_scale') return;
    cancelAnimationFrame(request);
    let attempts = 0;
    const update = () => {
      if (Math.abs(devicePixelRatio - data.ratio) < .01 || ++attempts >= 12) refresh();
      else request = requestAnimationFrame(update);
    };
    request = requestAnimationFrame(update);
  });
  const watch = () => {
    matchMedia(`(resolution: ${devicePixelRatio}dppx)`).addEventListener('change', () => {
      watch();
      refresh();
    }, { once: true });
  };
  watch();
}

export function observeHitRegions(send, host) {
  // ── Hit regions: the top bar and the order dock, whatever their current size ───────────────────────
  // Capture strips are created and removed during play. Keep a live collection,
  // not a snapshot of the controls present before the session UI was mounted.
  const hitAreas = document.getElementsByClassName('hit');
  let regionFrame = null, lastRegions, lastDismiss;
  const layer = ['#tech-index', '#age-chooser', '#age-ledger', '#map-register', '.field-sheet', '.order-fan', '.city-register[open]', '#event-ticker.history-open']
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
    const dismiss = !!document.querySelector(layer + ',#terms-card:not([hidden]) details[open]');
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
  observeDensity(host, refreshRegions);
  document.fonts?.addEventListener('loadingdone', scheduleRegions);
  return { scheduleRegions, refreshRegions };
}
