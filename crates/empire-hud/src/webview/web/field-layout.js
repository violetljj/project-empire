// Composition is in logical CSS pixels. Hit regions and marquee messages
// stay in physical pixels, regardless of the optional HUD magnification.
export function fieldMetrics(width, height, requestedScale) {
  if (!(width > 0 && height > 0)) return null;
  const scale = Math.min(width / 1600, height / 900) * requestedScale / 100;
  const available = width / scale;
  return {
    scale, compact: available < 1560, short: height / scale < 750,
    top: Math.min(1, available / 1352), bottom: Math.min(1, available / 1430),
  };
}

export function fieldLayout($) {
  let fieldScale = 1, requestedScale = 100;
  function fitField() {
    const m = fieldMetrics(innerWidth, innerHeight, requestedScale);
    if (!m) return;
    fieldScale = m.scale;
    $('hud').style.zoom = String(fieldScale);
    $('hud').style.setProperty('--field-height', (innerHeight / fieldScale) + 'px');
    $('hud').classList.toggle('compact-width', m.compact);
    $('hud').classList.toggle('compact-height', m.short);
    // Keep the counters and the whole selected / orders / minimap triptych
    // on screen at large text sizes. Overlays retain the player's zoom.
    $('top-bar').style.zoom = String(m.top);
    $('bottom-dock').style.zoom = String(m.bottom);
  }
  fitField();
  addEventListener('resize', fitField);

  function scaleField(value) {
    if (!Number.isFinite(value) || value < 80 || value > 140 || requestedScale === value) return false;
    requestedScale = value;
    fitField();
    return true;
  }

  // Keep the centre of a preview on the button even as its text changes.
  function placeAbove(panel, button, ...rows) {
    const anchor = button.getBoundingClientRect();
    const width = panel.offsetWidth;
    const x = (anchor.left + anchor.width / 2) / fieldScale - width / 2;
    const top = Math.min(...rows.filter(row => !row.hidden).map(row => row.getBoundingClientRect().top));
    const y = top / fieldScale - panel.offsetHeight - 10;
    panel.style.left = Math.max(8, Math.min(innerWidth / fieldScale - width - 8, x)) + 'px';
    panel.style.top = Math.max(8, y) + 'px';
  }

  // ── Drag-select: the host sends the box in physical pixels while the left button sweeps the field ────────
  function drawMarquee(rect) {
    let box = $('selection-box');
    if (!rect) { if (box) box.hidden = true; return; }
    if (!box) { box = document.createElement('div'); box.id = 'selection-box'; box.setAttribute('aria-hidden', 'true'); document.body.append(box); }
    const [l, t, r, b] = rect.map(v => v / devicePixelRatio);
    Object.assign(box.style, { left: `${l}px`, top: `${t}px`, width: `${r - l}px`, height: `${b - t}px` });
    box.hidden = false;
  }
  return { scaleField, placeAbove, drawMarquee };
}
