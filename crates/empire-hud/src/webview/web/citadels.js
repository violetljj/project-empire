// A common engraver's vocabulary at the scale of a window, a banner or
// a traveller. The larger landmarks are drawn in the local perspective
// of each plate. Measurements are relative to their footing, not the sky.
export function mason(b, ink, wall, rim, roof, flag) {
  const { c, at, box, oval, path, line, poly, rand, wash } = b;
  const light = '#ffdc91', shade = '#0a1b294f';
  function pennant(x, y, s = 1, color = flag) {
    at(x, y, s, () => {
      line(0, 3, 0, -63, ink, 2);
      oval(0, -64, 2.4, 2.4, light);
      path('M0 -60Q14 -64 23 -58T60 -56L43 -49L53 -42C26 -34 25 -51 0 -43Z', color);
      path('M0 -58Q13 -62 20 -57T50 -54Q36 -47 19 -55T1 -56', '#ffe29d54');
      path('M4 -57L10 -52L5 -47Z', light);
    });
  }
  function windows(x, y, w, h, n, arch = false, rate = .24) {
    const d = w / n;
    for (let i = 0; i < n; i++) {
      const col = rand() < rate ? light : ink;
      const u = x + d * (i + .34);
      box(u, y, d * .34, h, col);
      if (arch) oval(u + d * .17, y, d * .17, d * .21, col);
      box(u - .5, y + h, d * .34 + 1, 1.2, '#ffe8997a');
    }
  }
  function block(x, y, w, h) {
    box(x - w / 2, y - h, w, h, wash(y - h, y, wall, wall, ink));
    box(x - w / 2, y - h, w * .21, h, rim);
    box(x + w * .16, y - h, w * .34, h, shade);
    box(x - w / 2, y - h, w, h * .09, shade);
    for (let i = 0; i < w * h / 142; i++) {
      const u = rand(-.5, .36) * w;
      box(x + u, y - rand(1, h), rand(1, 7), rand(1, 3), u < -.3 * w ? shade : '#ffc47829');
    }
  }
  function keep(x, y, scale, h = 108, cap = true) {
    at(x, y, scale, () => {
      block(0, 0, 40, h);
      box(-23, -h - 12, 46, 12, wall);
      box(-23, -h - 12, 10, 12, rim);
      for (let j = 0; j < 7; j++) {
        const u = j * 7 - 23;
        box(u, -h, 4, 5, shade);
        box(u, -h - 18, 4, 6, j <= 1 ? rim : wall);
      }
      windows(-18, -h + 17, 36, 12, 4, true, .09);
      windows(-13, -h * .43, 26, 19, 2, true, .06);
      for (let j = 0; j < 2; j++) {
        const t = -h * (.39 + j * .28);
        box(-21, t, 42, 3, shade);
        box(-21, t, 39, 1.2, rim);
      }
      if (!cap) return;
      poly([-22, -h - 13, 0, -h - 93, 22, -h - 13], roof);
      poly([-22, -h - 13, 0, -h - 93, -10, -h - 13], '#efc5955b');
      poly([22, -h - 13, 0, -h - 93, 6, -h - 13], shade);
      line(-22, -h - 13, 0, -h - 93, light, 1.3);
      box(-15, -h - 45, 30, 2, ink);
      box(-11, -h - 46, 14, 1, rim);
      oval(0, -h - 91, 2.2, 2.2, light);
    });
  }
  function village(x, y, w, slope, count, s, flat = false) {
    for (let i = 0; i < count; i++) {
      const t = i / count;
      at(x + t * w, y + t * slope + rand(-4, 5) * s, rand(.63, 1.23) * s, () => {
        const h = rand(16, 39);
        box(-16, -h, 32, h + 7, wall);
        box(-16, -h, 10, h + 7, rim);
        box(-16, -h, 32, 3, shade);
        windows(-5, -h + 5, 20, 5, 3);
        if (flat) {
          box(-18, -h - 4, 35, 5, roof); box(-16, -h - 6, 32, 2, rim);
          box(-9, -h - 14, 8, 9, wall);
        } else {
          box(3, -h - 14, 4, 12, wall);
          poly([-20, -h, -9, -h - 12, 10, -h - 12, 19, -h], roof);
          poly([-20, -h, -9, -h - 12, -2, -h], rim);
          line(-9, -h - 12, 10, -h - 12, rim, 1.5);
        }
      });
    }
  }
  function span(x, y, radius, n, depth) {
    at(x, y, 1, () => {
      const step = radius * 2.42;
      for (let j = 0; j < n; j++) {
        at(j * step, 0, radius, () => {
          const h = depth / radius;
          c.beginPath();
          c.moveTo(-1.22, h); c.lineTo(-1.22, -1.3);
          c.lineTo(1.22, -1.3); c.lineTo(1.22, h); c.lineTo(1, h);
          c.arc(0, 0, 1, 0, Math.PI, true);
          c.lineTo(-1, h); c.fillStyle = wall; c.fill();
          path('M-1 0A1 1 0 0 1 1 0', null, ink, .09);
          path('M-.6 -.88A1.05 1.05 0 0 1 1.06 0', null, rim, .06);
          for (let k = 0; k < 13; k++) {
            c.save(); c.rotate(k * Math.PI / 13);
            box(-1.18, -.02, .1, .04, '#ffebc451');
            c.restore();
          }
          box(-1.22, -1.39, 2.44, .12, rim);
          box(-1.22, -1.5, 2.44, .11, wall);
          box(-1.22, -.52, .18, h + .52, rim);
          box(-1.24, -.59, .32, .1, ink);
        });
      }
    });
  }
  return { block, windows, pennant, keep, village, span };
}

export function palm(b, x, y, h, ink, lean = .16) {
  const { c, at, path, poly, rand } = b;
  at(x, y, h / 100, () => {
    c.rotate(lean);
    path('M-4 6Q-9 -42 -2 -96L2 -96Q-1 -62 4 6Z', ink);
    c.translate(0, -94);
    for (let i = 0; i < 13; i++) {
      c.save();
      c.scale((i % 2 ? -1 : 1) * rand(.68, 1.16), 1);
      const flex = i / 12;
      const apex = -rand(42,56) * (1 - flex), drop = rand(8,38) * flex;
      const w = 55 * Math.sin(.23 + 2.11 * flex);
      const pts = [0, 0];
      for (let j = 1; j <= 19; j++) {
        const t = j / 19, p = w * t, trough = t*t * drop + 2*t*(1-t) * apex;
        const l = Math.sin(Math.PI * t);
        pts.unshift(p, trough - rand(1, 4) * l);
        pts.push(p, trough, p + rand(1, 11) * l, trough + rand(5, 14) * l);
      }
      poly(pts, ink);
      c.restore();
    }
  });
}
