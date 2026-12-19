// A print on a 1600 × 900 plate. All variation is local to a painting, not
// the simulation seed. The same skyline is drawn after every inspection.
export function brush(c, seed) {
  function rand(a = 0, b = 1) {
    seed = seed * 48271 % 2147483647;
    return a + (b - a) * seed / 2147483647;
  }
  function at(x, y, scale, draw, alpha = 1) {
    c.save(); c.translate(x, y); c.scale(scale, scale); c.globalAlpha *= alpha; draw(); c.restore();
  }
  const box = (x, y, w, h, color) => { c.fillStyle = color; c.fillRect(x, y, w, h); };
  function oval(x, y, rx, ry, ink) {
    c.fillStyle = ink; c.beginPath(); c.ellipse(x, y, rx, ry, 0, 0, 2 * Math.PI); c.fill();
  }
  function path(shape, ink, edge, width = 1) {
    const p = new Path2D(shape);
    if (ink) { c.fillStyle = ink; c.fill(p); }
    if (edge) { c.lineWidth = width; c.strokeStyle = edge; c.stroke(p); }
  }
  function line(x, y, u, v, ink, width = 1) {
    c.beginPath(); c.moveTo(x, y); c.lineTo(u, v);
    c.lineWidth = width; c.strokeStyle = ink; c.stroke();
  }
  function poly(points, ink) {
    c.beginPath();
    for (let i = 0; i < points.length; i += 2) c.lineTo(points[i], points[i + 1]);
    c.fillStyle = ink; c.fill();
  }
  function wash(top, bottom, ...colors) {
    const g = c.createLinearGradient(0, top, 0, bottom);
    colors.forEach((color, i) => g.addColorStop(i / (colors.length - 1), color));
    return g;
  }
  function glow(x, y, rx, ry, ...colors) {
    c.save(); c.translate(x, y); c.scale(rx, ry);
    const g = c.createRadialGradient(0, 0, 0, 0, 0, 1);
    colors.forEach((color, i) => g.addColorStop(i / (colors.length - 1), color));
    box(-1, -1, 2, 2, g); c.restore();
  }
  // Fractal subdivision: ridgelines and fog banks taper at their extremes.
  function contour(keys, roughness, step = 3) {
    const points = [keys[0], keys[1]];
    function split(x, y, u, v) {
      const span = u - x;
      if (span <= step) { points.push(u, v); return; }
      const middle = (u + x) / 2, rise = (v + y) / 2 + rand(-1, 1) * span ** .72 * roughness;
      split(x, y, middle, rise); split(middle, rise, u, v);
    }
    for (let i = 2; i < keys.length; i += 2) split(keys[i - 2], keys[i - 1], keys[i], keys[i + 1]);
    return points;
  }
  function tree(x, y, h, ink) {
    const taper = rand(.16, .26), tip = x + rand(-.05, .05) * h;
    const pts = [tip, y - h];
    for (let i = 1; i <= 7; i++) {
      const w = taper * h * (.2 + i / 10) * rand(.64, 1.2), yy = y - h * (1 - i * .13);
      pts.unshift(x - w, yy, x - w * .38, yy - h * .03);
      pts.push(x + w, yy + rand(-.06, .04) * h, x + w * .33, yy);
    }
    box(x - h * .024, y - h * .69, h * .048, h * .73, ink);
    poly(pts, ink);
  }
  function grove(x, y, h, ink) {
    line(x, y, x + 1, y - h * .65, ink, h * .055);
    for (let i = 0; i < 12; i++) {
      const a = i * 2.4, d = rand(.06, .35) * h;
      oval(x + Math.cos(a) * d, y - h * .62 + Math.sin(a) * d, h * rand(.09, .23), h * rand(.14, .27), ink);
    }
  }
  return { c, rand, at, box, oval, line, poly, path, wash, glow, contour, tree, grove };
}

export function sky(b, p) {
  const { at, box, oval, line, path, poly, glow, wash, rand, contour } = b;
  const [x, y, r] = p.sun;
  box(0, 0, 1600, 900, wash(0, 590, p.sky, p.mid, p.light, p.rim));
  glow(x, y, 770, 570, p.rim + 'fa', p.light + '80', p.light + '00');
  for (let i = 0; i < 86; i++) {
    const a = rand(-520, 1600), top = rand(2, 475);
    const length = rand(60, 840) * (1 - top / 740), h = rand(4, 45);
    const bottom = top + h, dir = rand(-9, 12);
    const points = contour([a, top, a + length * .26, top - h * .36, a + length * .54, top - h, a + length, top + dir], .34);
    poly([...points, a + length * .58, bottom + dir, a + length * .32, bottom], wash(top - h, top + h, p.sky + '33', p.mid + '08'));
  }
  glow(x, y, r * 3.8, r * 3.8, '#fffbd9bf', '#ffe4b735', '#ffdfad00');
  oval(x, y, r, r, '#fff7d7');
  // High wisps cross the low sun.
  for (let i = 0; i < 220; i++) {
    const a = rand(-300, 1600), top = rand(82, 515), len = rand(40, 390);
    const t = rand(1, 6);
    poly([a, top, a + len * .43, top - t, a + len, top + rand(-6, 3), a + len * .6, top + 1], p.rim + '44');
  }
  for (let i = 0; i < 10; i++) {
    const u = rand(-142, 122), v = Math.abs(u) * .26 + rand(-22, 35);
    at(x - 170 + u, y - 51 + v, rand(.23, .84), () => {
      path('M-13 -4Q-5 -6 0 0Q3 -7 13 -8Q4 -5 1 3L-1 4Q-3 -2 -13 -4Z', p.ink);
    }, rand(.52, .87));
  }
  for (let i = 0; i < 80; i++) {
    const a = rand(0, 1600), v = rand(30, 240);
    line(a, v, a + rand(3, 66), v - .4, '#fff8db29', rand(.35, .9));
  }
}

export function ridge(b, keys, ink, rough, haze, forest = 0, snow = false) {
  const { rand, poly, wash, line, contour, tree } = b;
  const heights = keys.filter((_, i) => i % 2), top = Math.min(...heights);
  const points = contour(keys, rough);
  poly([...points, 1680, 935, -50, 935], haze ? wash(top, Math.max(...heights) + 82, ink, haze) : ink);
  for (let i = 0; i < points.length - 2; i += 2) {
    const x = points[i], y = points[i + 1], dy = points[i + 3] - y;
    if (rough > .5 && dy < 0) {
      const d = rand(6, 105), w = rand(4, 18);
      poly([x, y, x + 2, y + dy, x - d * .38, y + d * .42, x - d * .65 - w, y + d], snow && y < top + 80 ? '#fff4da92' : '#ffe6bf21');
      line(x, y, x - d * .5, y + d * .72, '#ffe6bf26', .7);
    }
    if (forest && rand() > .26) tree(x, y + 2, rand(.19, 1.09) * forest, ink);
  }
}

export function lake(b, p, y) {
  const { c, box, line, glow, rand, wash } = b;
  const [sun] = p.sun;
  c.save(); c.beginPath(); c.rect(0, y, 1600, 900 - y); c.clip();
  c.translate(0, y); c.scale(1, -.53);
  c.drawImage(c.canvas, 0, -y, 1600, 900);
  c.restore();
  box(0, y, 1600, 900 - y, wash(y, y + 204, p.mid + '88', p.far + 'c5', p.ink));
  glow(sun, y + 54, 265, 144, p.light + 'ca', p.light + '00');
  for (let i = 0; i < 1700; i++) {
    const x = rand(-30, 1600), h = rand() ** 2 * 185;
    line(x, y + h, x + rand(2, 28) * (1 + h / 124), y + h, rand() > .52 ? p.light + '44' : p.ink + '33', rand(.5, 1.7));
  }
  for (let i = 0; i < 184; i++) {
    const h = rand(0, 155), x = sun + rand(-1, 1) * (48 + h * .58) * rand();
    line(x, y + h, x + rand(2, 38), y + h, '#fff6cea8', rand(.4, 2.1));
  }
}

export function paper(b) {
  // A small dither tile breaks the smooth gradients without applying a
  // full-screen SVG filter every time the WebView composites the page.
  const tile = document.createElement('canvas');
  tile.width = 251; tile.height = 227;
  const pen = tile.getContext('2d'), dots = pen.createImageData(tile.width, tile.height);
  for (let i = 0; i < dots.data.length; i += 4) {
    const v = b.rand() > .46 ? 255 : 0;
    dots.data[i] = dots.data[i + 1] = dots.data[i + 2] = v;
    dots.data[i + 3] = b.rand(0, 17);
  }
  pen.putImageData(dots, 0, 0);
  b.box(0, 0, 1600, 900, b.c.createPattern(tile, 'repeat'));
}
