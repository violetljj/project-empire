// A print on a 1600 × 900 plate. All variation is local to a painting, not
// the simulation seed. The same skyline is drawn after every inspection.
function sequence(seed) {
  return (a = 0, b = 1) => {
    seed = seed * 48271 % 2147483647;
    return a + (b - a) * seed / 2147483647;
  };
}

// Cut the foliage plates once instead of drawing hundreds of individual
// leaves on every switch. Small trees only use the broad silhouette.
let foliage;
function leafPlate(i) {
  const rand = sequence(16981 + i * 5221);
  const face = new Path2D(), fine = new Path2D();
  for (let j = 0; j < 23; j++) {
    const radius = rand(.71, 1.17);
    const x = Math.cos(j * .273) * radius, y = Math.sin(j * .273) * radius;
    face.lineTo(x, y);
    for (let k = 0; k < 13; k++) {
      const w = rand(.07, .23);
      const u = x + w * Math.cos(k * .483), v = y + w * Math.sin(k * .483);
      if (k) fine.lineTo(u, v); else fine.moveTo(u, v);
    }
    fine.closePath();
  }
  fine.addPath(face);
  return { face, fine };
}

export function brush(c, seed) {
  const rand = sequence(seed);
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
    poly([tip, y - h, x - h * .024, y + h * .04, x + h * .024, y + h * .04], ink);
    for (const dir of [-1, 1]) {
      const pts = [tip, y - h], count = h > 60 ? 21 : 6;
      for (let i = 1; i <= count; i++) {
        const t = .88 * i / count;
        const mid = x * t + tip * (1 - t), w = dir * taper * h * (.06 + t) * rand(.43, 1);
        const yy = y - h * (1 - t - rand(-.02, .02));
        pts.push(mid + w * .61, yy - h * .04, mid + w, yy, mid + w * .64, yy - h * .01);
        if (count > 10) pts.push(mid + w * .79, yy + h * .013, mid + w * .4, yy + h * .004);
      }
      pts.push(x, y - h * .26);
      poly(pts, ink);
    }
  }
  function grove(x, y, h, ink) {
    foliage ??= Array.from({ length: 24 }, (_, i) => leafPlate(i));
    poly([x - h * .066,y, x + h * .033,y, x - 1,y - h * .59, x - h * .051,y - h * .23], ink);
    for (let i = 0; i < 9; i++) {
      const a = i * 2.4, d = rand(.08, .34) * h;
      const u = x + Math.cos(a) * d, v = y - h * .59 + Math.sin(a) * d, r = h * rand(.12, .25);
      if (i > 0 && h > 44) line(x - h * .019, y - h * .233, u, v, ink, h * .013);
      const plate = foliage[Math.floor(rand(0, foliage.length))];
      c.save(); c.translate(u, v); c.scale(r, r);
      c.fill(r > 14 ? plate.fine : plate.face);
      c.restore();
    }
  }
  function clip(shape, draw) {
    c.save(); c.clip(new Path2D(shape)); draw(); c.restore();
  }
  function sun(x, y, radius, ink = '#ffefc2') {
    glow(x, y, radius * 3, radius * 3, ink + 'd0', ink + '3b', ink + '00');
    oval(x, y, radius, radius, ink);
  }
  return { c, rand, at, box, oval, line, poly, path, wash, glow, contour, tree, grove, clip, sun };
}

// Tonal plates. A bank of cloud grows out of a few large connected lobes.
// Short broken strokes follow that silhouette instead of a uniform noise filter.
export function bank(b, x, y, w, h, body, light, angle = 0) {
  const { c, rand, poly, line, wash, at, contour } = b;
  at(x, y, 1, () => {
    c.rotate(angle);
    const top = [0, 0], base = [w, 0];
    for (let j = 1; j < 16; j++) {
      const t = j / 16;
      top.push(t * w, -Math.sin(t * Math.PI) * Math.pow(t, .32) * h * rand(.5, 1.17));
      base.push(w - t * w, Math.sin(t * Math.PI) * h * rand(.05, .28));
    }
    top.push(w, 0);
    const crest = contour(top, Math.min(.68, h / 80), 2);
    poly([...crest, ...base], wash(-h, h * .28, body, body, light + '22'));
    for (let i = 2; i < crest.length; i += 2) {
      const u = crest[i], v = crest[i + 1], before = crest[i - 1];
      if (v > before || rand() < .23) continue;
      const d = rand(2, Math.min(w * .16, h * .55));
      poly([crest[i - 2], before, u, v - 1, u + d, v + d * .08, u + d * .26, v + d * .12], light + '33');
    }
    for (let i = 0; i < 43; i++) {
      const u = rand(0, w * .85), v = rand(-.18, .19) * h;
      line(u, v, u + w * rand(.04, .22), v - h * rand(.01, .13), light + '1d', rand(.6, 3));
    }
  });
}

export function cirrus(b, y, spread, ink, angle = 0) {
  const { c, rand, at, poly, contour } = b;
  for (let i = 0; i < 48; i++) {
    const w = rand(65, 640), h = rand(5, 42);
    at(rand(-450, 1550), y + spread * rand(-1, 1), 1, () => {
      c.rotate(rand(-.025, .025) + angle);
      const arc = contour([0, 0, w * .55, -h, w * .81, -h * .7, w, -h * .83], .15);
      poly([...arc, w * .68, -h * .25, w * .21, -h * .08], ink);
    }, rand(.03, .17));
  }
}

export function ridge(b, keys, ink, rough, haze, woods = 0, facet = '') {
  const { c, rand, poly, wash, contour, tree, grove } = b;
  const heights = keys.filter((_, i) => i % 2), top = Math.min(...heights);
  const points = contour(keys, rough, 2);
  poly([...points, points.at(-2), 925, points[0], 925], haze ? wash(top, Math.max(...heights) + 60, ink, haze) : ink);
  if (facet) {
    c.save(); c.clip();
    const span = Math.max(...heights) - top;
    for (let i = points.length - 2; i >= 4; i -= 2) {
      const x = points[i], y = points[i + 1];
      if (points[i - 3] < y || rand() < .42) continue;
      const len = rand(.11, .68) * (top + span - y + 15), dx = len * rand(.24, 1.1);
      const foot = x - dx;
      const rib = contour([foot, y + len, foot + dx * .57, y + len * rand(.23, .62), x, y], .37);
      c.globalAlpha = rand(.07, .29);
      poly([...rib, x - rand(2, 15), y + rand(-5, 7), foot + dx * .34, y + len * .54], facet);
    }
    c.restore();
  }
  if (woods) {
    const plant = woods > 0 ? tree : grove;
    for (let i = 0; i < points.length - 2; i += 2) {
      if (rand() < (woods > 0 ? .18 : .46)) continue;
      const size = Math.abs(woods) * rand(.26, 1);
      if (woods < 0 && i % 4) continue;
      plant(points[i], points[i + 1] + size * .18 + 1, size, ink);
    }
  }
}

// One reflection pass. The different waterlines and tints belong to the
// places themselves; their glints always track the light on that shore.
export function lake(b, y, x, tint, ink, light, scale = .54) {
  const { c, box, line, glow, rand, wash } = b;
  c.save(); c.beginPath(); c.rect(0, y, 1600, 900 - y); c.clip();
  c.translate(0, y); c.scale(1, -scale);
  c.drawImage(c.canvas, 0, -y, 1600, 900);
  c.restore();
  box(0, y, 1600, 900 - y, wash(y, y + 250, tint + '65', tint + 'bb', ink));
  glow(x, y + 52, 236, 154, light + '9f', light + '00');
  for (let i = 0; i < 1950; i++) {
    const u = rand(-30, 1600), h = rand() ** 2 * 230;
    line(u, y + h, u + rand(3, 30) * (1 + h / 121), y + h, rand() > .52 ? light + '45' : ink + '38', rand(.6, 1.9));
  }
  for (let i = 0; i < 165; i++) {
    const h = rand(0, 184), u = x + rand(-1, 1) * (40 + h * .72) * rand();
    line(u, y + h, u + rand(2, 34), y + h, light + 'c4', rand(.5, 2));
  }
}

export function birds(b, x, y, n, size, color) {
  for (let i = 0; i < n; i++) {
    b.at(x, y + b.rand(-16, 16) * size, size * b.rand(.47, 1.12), () => {
      b.c.rotate(b.rand(-.42, .39));
      b.path('M-19 -8 Q-7 -7 0 -1 Q5 -8 18 -7 Q6 -5 0 4 Q-5 -3 -19 -8', color);
    }, b.rand(.55, .95));
    x += b.rand(15, 48) * size;
    y += b.rand(-15, 6) * size;
  }
}

export function stars(b, x, y, count, ink) {
  const { rand, at, oval, line } = b;
  for (let i = 0; i < count; i++) {
    at(rand(0, x), rand(0, y), rand(.32, 1.6), () => {
      oval(0, 0, .8, .8, ink);
      if (i % 21 === 1) {
        line(-4, 0, 4, 0, ink, .65);
        line(0, -5, 0, 5, ink, .8);
      }
    }, rand(.16, .88));
  }
}

let grain;
export function paper(b) {
  // A small dither tile breaks the smooth gradients without applying a
  // full-screen SVG filter. Use the same paper beneath every illustration:
  // no new speckle or noise allocation while dissolving between plates.
  grain ??= paperTile();
  b.box(0, 0, 1600, 900, b.c.createPattern(grain, 'repeat'));
}

function paperTile() {
  const rand = sequence(97027);
  const tile = document.createElement('canvas');
  tile.width = 251; tile.height = 227;
  const pen = tile.getContext('2d'), dots = pen.createImageData(tile.width, tile.height);
  for (let i = 0; i < dots.data.length; i += 4) {
    const v = rand() > .46 ? 255 : 0;
    dots.data[i] = dots.data[i + 1] = dots.data[i + 2] = v;
    dots.data[i + 3] = rand(0, 17);
  }
  pen.putImageData(dots, 0, 0);
  return tile;
}
