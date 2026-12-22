// Markers are advisory coordinates, never a sighting. Draw above the map's
// fog without querying the units or terrain underneath.
const glyphs = {
  flag: new Path2D('M-3 5V-5H4L2-2L4 0H-3'),
  convoy: new Path2D('M-5-4h2l1 5H4l1-4H-3 M-1 4h.1M3 4h.1'),
};

export function beaconPoint({kind, x, y}, map) {
  if (!map || !Object.hasOwn(glyphs, kind) || !Number.isInteger(x) || !Number.isInteger(y)
      || x < 0 || y < 0 || x >= map.w || y >= map.h) return null;
  return {
    x: x + .5, y: y + .5, kind, at: performance.now(), life: 3200,
    still: document.documentElement.dataset.motion === 'reduced' ||
      matchMedia('(prefers-reduced-motion: reduce)').matches,
  };
}

export function drawBeacon(ctx, marker, scale, ink, t) {
  ctx.save();
  ctx.translate(marker.x * scale, marker.y * scale);
  // Undo the diamond chart's projection so the flag and cart stay upright.
  ctx.rotate(-Math.PI / 4);
  ctx.scale(1, 5 / 3);
  ctx.globalAlpha = Math.min(1, (1 - t) * 5);
  const edge = marker.kind === 'flag' ? ink('gold') : ink('ink');
  if (!marker.still && t < .58) {
    const wave = (t * 2 / .58) % 1;
    ctx.beginPath();
    ctx.arc(0, 0, 9 + 10 * wave, 0, 2 * Math.PI);
    ctx.strokeStyle = edge;
    ctx.lineWidth = 1.8 * (1 - wave);
    ctx.stroke();
  }
  ctx.beginPath();
  ctx.arc(0, 0, 8, 0, 2 * Math.PI);
  ctx.fillStyle = ink('map-umber', .98);
  ctx.fill();
  ctx.lineWidth = 1.3;
  ctx.strokeStyle = edge;
  ctx.stroke();
  ctx.lineJoin = 'round';
  ctx.lineCap = 'round';
  ctx.lineWidth = 1.8;
  ctx.stroke(glyphs[marker.kind]);
  ctx.restore();
}
