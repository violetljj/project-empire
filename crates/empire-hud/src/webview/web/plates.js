// A single pair of reusable back/front canvases per gallery, regardless of
// how many maps, room changes or civilisation previews have been inspected.
import { brush, paper } from './horizon.js';

function paint(canvas, id, compose) {
  const context = canvas.getContext('2d', { alpha: false });
  context.setTransform(canvas.width / 1600, 0, 0, canvas.height / 900, 0, 0);
  const seed = Array.from(id).reduce((n, ch) => (n * 31 + ch.charCodeAt(0)) % 2147483647, 117);
  const b = brush(context, seed);
  compose(b, id);
  paper(b);
}

export function landscape(stage, compose) {
  const pair = Array.from({ length: 2 }, () => {
    const canvas = document.createElement('canvas');
    canvas.width = 1920; canvas.height = 1080;
    stage.append(canvas); return canvas;
  });
  const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)');
  let front = 0, current, pending, fade;
  return (id, opening = false) => {
    cancelAnimationFrame(pending);
    if (opening || current === undefined) { opening = true; fade?.cancel(); }
    if (current === id) return;
    function show() {
      const previous = pair[front], next = pair[1 - front];
      const dissolve = !opening && !reduceMotion.matches;
      // The back layer may still be visible. Flatten just that interrupted
      // frame onto the old front before reusing the back canvas. Normal
      // previews never copy pixels or redraw on each frame of the fade.
      if (dissolve && fade?.playState === 'running') {
        const c = previous.getContext('2d');
        c.save();
        c.resetTransform();
        c.globalAlpha = 1 - (fade.effect.getComputedTiming().progress ?? 0);
        c.drawImage(next, 0, 0);
        c.restore();
        delete previous.dataset.realm;
      }
      fade?.cancel();
      if (next.dataset.realm !== id) {
        paint(next, id, compose);
        next.dataset.realm = id;
      }
      fade = dissolve ? next.animate({ opacity: [0, 1] }, { duration: 190, easing: 'ease-out' }) : null;
      next.classList.add('revealed');
      previous.classList.remove('revealed');
      front = 1 - front; current = id;
    }
    // Coalesce a sweep over the rail before painting the next scene.
    if (opening) show(); else pending = requestAnimationFrame(show);
  };
}
