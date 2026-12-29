// A single mouse-transparent caption outside zoomed scroll containers.
export function mountInkHints(hud) {
  const note = document.createElement('div');
  note.className = 'ink-note';
  note.setAttribute('aria-hidden','true');
  note.hidden = true;
  document.body.append(note);
  let current, panel, timer, frame;
  function hide() {
    clearTimeout(timer);
    cancelAnimationFrame(frame);
    note.hidden = true;
    current = panel = null;
  }
  function follow() {
    if (!current?.isConnected || !current.dataset.ink || !current.matches(':hover,:focus-visible')) return hide();
    const r = current.getBoundingClientRect();
    if (!r.width || !r.height || r.top >= innerHeight || r.bottom <= 0) return hide();
    if (note.textContent !== current.dataset.ink) note.textContent = current.dataset.ink;
    const w = note.offsetWidth, h = note.offsetHeight;
    let x = Math.max(8, Math.min(innerWidth - w - 8, (r.left + r.right - w) / 2));
    let y = r.top > h + 16 ? r.top - h - 8 : Math.min(innerHeight - h - 8, r.bottom + 8);
    // Long explanations sit beside the register, not on top of its tabs or meters.
    if (panel && (w > 180 || panel.matches('.roster, .terms, #picker'))) {
      const edge = panel.getBoundingClientRect();
      const right = edge.right + w + 20 <= innerWidth;
      if (right || edge.left >= w + 20) {
        x = right ? edge.right + 12 : edge.left - w - 12;
        y = Math.min(innerHeight - h - 8, (r.top + r.bottom - h) / 2);
      }
    }
    const xy = `translate(${Math.round(x)}px, ${Math.round(Math.max(8,y))}px)`;
    if (note.style.transform !== xy) note.style.transform = xy;
    frame = requestAnimationFrame(follow);
  }
  function show(event) {
    const el = event.target.closest?.('[data-ink]');
    if (el === current) return;
    hide();
    if (!el?.dataset.ink) return;
    current = el;
    panel = el.closest('.city-register, .city-quarters, .field-sheet, .roster, .terms, #picker');
    timer = setTimeout(() => {
      // A modal lives in the browser's top layer, above every body-level z-index.
      const layer = el.closest('dialog[open]') ?? document.body;
      if (note.parentElement !== layer) layer.append(note);
      const style = getComputedStyle(hud);
      const size = parseFloat(style.getPropertyValue('--fs-md')) || 15;
      note.style.setProperty('--ink-font', Math.max(13, size * (Number(style.zoom) || 1)) + 'px');
      note.hidden = false;
      follow();
    }, event.type === 'focusin' ? 0 : 170);
  }
  hud.addEventListener('pointerover', show);
  hud.addEventListener('focusin', show);
  hud.addEventListener('pointerdown', hide, true);
  hud.addEventListener('scroll', hide, true);
  window.addEventListener('blur', hide);
  window.addEventListener('keydown', hide, true);
}
