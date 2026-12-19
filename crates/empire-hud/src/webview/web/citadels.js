// Cut-stone silhouettes in elevation. Local origin is the footing of each
// structure. Keep the sun-facing edges distinct from the unlit masonry.
export function mason(b, palette) {
  const { c, at, box, oval, path, line, poly, rand, wash } = b;
  const { ink, wall, roof, rim, flag } = palette;
  const light = '#ffdc91', shade = '#0a1b293b';
  function pennant(x, y, s = 1) {
    at(x, y, s, () => {
      line(0, 3, 0, -63, ink, 2);
      oval(0, -64, 2.4, 2.4, light);
      path('M0 -60Q14 -64 23 -58T60 -56L43 -49L53 -42C26 -34 25 -51 0 -43Z', flag);
      path('M4 -57L10 -52L5 -47Z', light);
    });
  }
  function windows(x, y, w, h, n, arch = false) {
    const d = w / n;
    for (let i = 0; i < n; i++) {
      const col = rand() > .75 ? light : ink;
      box(x + d * (i + .32), y, d * .36, h, col);
      if (arch) oval(x + d * (i + .5), y, d * .18, d * .22, col);
    }
  }
  function block(x, y, w, h) {
    box(x - w / 2, y - h, w, h, wall);
    box(x - w / 2, y - h, w * .18, h, rim);
    box(x + w * .14, y - h, w * .36, h, shade);
    box(x - w / 2, y - h, w, h * .1, ink);
    for (let i = 0; i < w * h / 270; i++) {
      const u = rand(-.48, .36) * w;
      box(x + u, y - rand(1, h), rand(1, 6), 1.5, u < -.32 * w ? shade : '#ffc47829');
    }
  }
  function eave(x, y, s) {
    at(x, y, s, () => {
      path('M-112 -14Q-76 -4 -37 -46L36 -46Q60 -14 109 -12L117 -21L114 -6Q57 9 0 7Q-69 8 -114 -5L-119 -22Z', roof);
      path('M-120 -22Q-103 1 -38 -46L-48 -57L-32 -50H33L46 -57L37 -45H-31Q-70 -7 -114 -9Z', rim);
      for (let i = -5; i <= 5; i++)line(i * 5, -44, i * 14, 0, '#efce892e', 1.5);
      path('M-114 -8Q-7 16 114 -8L102 1L72 6L67 14L-68 14L-75 6L-101 1Z', ink);
      path('M-112 -8Q0 15 112 -8', null, rim, 1.8);
      for (const side of [-1, 1]) {
        line(side * 95, 1, side * 95, 15, ink, 1.8); oval(side * 95, 14, 3, 5, light);
        line(side * 95, 19, side * 95, 27, flag, 1.4);
      }
    });
  }
  function pagoda(x, y, scale, levels = 3) {
    at(x, y, scale, () => {
      block(0, 0, 177, 40);
      path('M-23 0V-11A23 22 0 0 1 23 -11V0Z', ink);
      let y = -40;
      for (let i = 0; i < levels; i++) {
        const k = 1 - i * .103;
        at(0, y, k, () => {
          box(-69, -60, 138, 60, wall);
          box(-62, -51, 124, 50, ink);
          box(-69, -5, 138, 5, rim);
          for (let j = -3; j <= 3; j++) {
            box(j * 21 - 2, -46, 4, 45, flag);
            if (j < 3) box(j * 21 + 2, -29, 16, 17, rand() > .34 ? light : wall);
            line(j * 21 + 10, -29, j * 21 + 10, -11, ink, 2);
          }
          for (const h of [-14, -21, -30]) box(-65, h, 130, 2, ink);
          for (let j = -8; j <= 8; j++)box(j * 9, -12, 2, 15, roof);
          box(-78, -14, 156, 2, rim);
          eave(0, -56, 1);
        });
        y -= k * 68;
      }
      const k = 1 - (levels - 1) * .103;
      at(0, y, k, () => {
        path('M-42 -34L-12 -44L0 -80L12 -44L42 -34Z', roof);
        line(0, -39, 0, -105, ink, 2.5);
        for (let i = 0; i < 5; i++)oval(0, -65 - i * 7, 8 - i, 2, rim);
      });
    });
  }
  function rampart(x, y, s, n) {
    at(x, y, s, () => {
      for (let i = 0; i < n; i++) {
        const u = i * 70;
        block(u, 0, 70, 42);
        for (let j = -3; j <= 3; j++)box(u + j * 10 - 3, -51, 6, 10, roof);
        line(u - 35, -42, u + 35, -42, rim, 1.6);
        if (i % 3 === 0) {
          box(u - 28, -84, 56, 43, ink);
          for (let j = -2; j <= 2; j++)box(u + 9 * j - 2, -70, 4, 21, light);
          eave(u, -81, .52);
        }
      }
    });
  }
  function bridge(x, y, s, n) {
    at(x, y, s, () => {
      for (let i = 0; i < n; i++)at(86 * i, 0, 1, () => {
        path('M0 1V-50H86V1H79V-8A36 33 0 0 0 7 -8V1Z', wall);
        path('M4 -4A39 39 0 0 1 82 -4', null, rim, 2);
        box(0, -51, 87, 4, roof);
        for (let j = 0; j < 6; j++)box(14 * j, -63, 3, 13, ink);
        box(0, -60, 87, 2, ink);
      });
    });
  }
  function spire(x, y, s, h, cone) {
    at(x, y, s, () => {
      block(0, 0, 51, h);
      windows(-24, 18 - h, 48, 16, 4, true);
      for (let j = 50; j < h - 20; j += 42)windows(-20, j - h, 44, 16, 3);
      box(-30, -h - 9, 60, 13, roof);
      if (cone) {
        poly([-33, -h - 8, 0, -h - 105, 34, -h - 8], roof);
        poly([-33, -h - 8, 0, -h - 105, -19, -h - 8], rim);
        box(-14, -h - 52, 28, 5, ink);
        pennant(0, -h - 98, .54);
      } else {
        for (let j = -3; j <= 3; j++)box(j * 9 - 3, -h - 18, 6, 11, roof);
        pennant(0, -h - 10, .76);
      }
      path('M-6 -7h12v-27h-12Z', flag);
    });
  }
  function castle(x, y, s) {
    at(x, y, s, () => {
      spire(-46, 0, 1.02, 169, true); spire(52, 0, .94, 162, true);
      spire(0, 0, 1.16, 224, true);
      block(0, 0, 158, 121);
      poly([-95, -112, -47, -170, 40, -170, 92, -112], roof);
      windows(-69, -98, 140, 27, 8, true);
      spire(-96, 0, .82, 123, false); spire(98, 0, .84, 138, true);
      spire(30, 0, .68, 138, false);
      block(0, 0, 252, 46);
      for (let i = -9; i <= 9; i++)box(13 * i - 4, -53, 8, 9, ink);
      path('M-12 0V-25L0 -36L12 -25V0Z', ink);
      for (let i = 0; i < 4; i++) line(-115 + i * 64, -47, -115 + i * 64, -17, flag, 8);
    });
  }
  function dome(x, y, s, point) {
    at(x, y, s, () => {
      block(0, 0, 128, 112); windows(-60, -76, 120, 46, 6, true);
      block(0, -96, 100, 38); windows(-44, -119, 90, 17, 8, true);
      if (point) path('M-46 -134C-76 -182 -12 -199 0 -216C8 -192 70 -183 46 -134Z', roof);
      else path('M-56 -133A56 53 0 0 1 56 -133Z', roof);
      path('M-51 -141Q-48 -177 -4 -187Q-29 -177 -31 -141Z', rim);
      box(-55, -137, 110, 6, ink); box(-55, -139, 110, 2, rim);
      const y = point ? -216 : -186;
      line(0, y + 12, 0, y - 26, ink, 3); oval(0, y - 8, 4, 4, rim);
      if (point) path('M-5 -247A9 9 0 1 0 6 -247A7 7 0 1 1 -5 -247Z', rim);
      else line(-7, y - 17, 7, y - 17, ink, 3);
    });
  }
  function needle(x, y, s) {
    at(x, y, s, () => {
      block(0, 0, 21, 218);
      for (const z of [-152, -208]) {
        box(-17, z, 34, 7, roof); box(-18, z - 3, 36, 3, rim);
        windows(-8, z + 10, 16, 21, 2);
      }
      poly([-15, -218, 0, -265, 15, -218], roof); line(0, -244, 0, -277, ink, 2);
    });
  }
  function temple(x, y, s) {
    at(x, y, s, () => {
      block(0, -142, 112, 78);
      box(-68, -221, 136, 11, ink); box(-58, -232, 116, 10, rim);
      box(-22, -194, 44, 48, ink); box(-9, -186, 18, 40, light);
      for (let j = -2; j <= 2; j++)box(j * 19 - 6, -245, 12, 14, roof);
      for (let j = 0; j < 7; j++) {
        const w = 184 - j * 16;
        box(-w, -22 * j - 22, w * 2, 24, wall);
        box(-w, -22 * j - 22, w * 2, 5, roof);
        box(-w, -22 * j - 22, w * 2, 2, rim);
        poly([-w, -22 * j, -w, -22 * j - 22, -w * .54, -22 * j - 22, -w * .54 - 10, -22 * j], rim);
      }
      poly([-56, 0, -27, -154, 27, -154, 56, 0], ink);
      for (let j = 0; j < 30; j++)line(-39 + j, -j * 5, 39 - j, -j * 5, rim, 1.7);
      pennant(-83, -154, 1); pennant(83, -154, 1);
    });
  }
  function yurt(x, y, s) {
    at(x, y, s, () => {
      box(-57, -38, 114, 38, rim); box(22, -38, 35, 38, wall);
      path('M-68 -37Q-49 -59 -10 -65H10Q50 -60 68 -37Z', rim);
      poly([0, -64, 10, -65, 49, -55, 68, -37, 25, -37], wall);
      for (const a of [-39, -28, -6]) box(-57, a, 114, 4, flag);
      for (let j = -4; j <= 4; j++)path('M' + (j * 12) + ' -23l5 6 -5 6 -5 -6Z', null, wall, 2);
      box(-8, -32, 17, 32, ink); box(-12, -67, 24, 6, ink);
    });
  }
  function hall(x, y, s) {
    at(x, y, s, () => {
      block(0, 0, 251, 103);
      windows(-36, -74, 157, 58, 11);
      for (let i = 0; i < 7; i++)box(i * 22 - 24, -104, 5, 100, ink);
      for (let n = 0; n < 3; n++) {
        const h = n * 63, w = 142 - n * 37;
        at(0, -h, 1, () => {
          const tip = -w * .46;
          poly([-w, -89, tip, -167, w * .58, -167, w, -89], roof);
          for (let i = 0; i < 18; i++) {
            const u = i / 18;
            line(tip + u * w, -165, 7 + u * w * .91, -91, shade, 3);
          }
          poly([-w, -89, tip, -167, 6, -89], wall);
          for (const d of [-1, 1]) path('M' + tip + ' -165q' + (d * 32) + ' -13 ' + (d * 18) + ' -35', null, ink, 5);
          line(-w, -89, tip, -167, rim, 3); line(tip, -167, 6, -89, rim, 2); line(6, -89, w, -89, rim, 2);
          oval(tip, -117, 13, 13, ink); oval(tip, -117, 6, 6, light);
          if (n > 0) windows(tip, -80, w * 1.23, 11, 7);
        });
      }
      path('M-102 0V-45L-64 -77L-29 -45V0Z', ink);
      box(-79, -39, 29, 39, light);
      line(-64, -43, -64, 0, roof, 2);
    });
  }
  function mill(x, y, s) {
    at(x, y, s, () => {
      for (const [u, h] of [[-85, 139], [-27, 224], [5, 206], [91, 169]]) {
        for (let i = 0; i < 44; i++) {
          const r = rand(8, 22) + i * .45;
          oval(u + i * 3 + rand(-8, 8), -h - i * 2 + Math.sin(i * .18) * 6, r, r * .82, '#342c2a1a');
        }
        poly([u - 19, 0, u - 10, -h, u + 10, -h, u + 19, 0], wall);
        box(u - 14, -h - 2, 28, 8, ink); line(u - 9, -h, u - 17, 0, rim, 3);
        for (let j = 1; j < 6; j++)box(u - 13, j * 23 - h, 26, 5, roof);
      }
      block(0, 0, 235, 84);
      for (let i = 0; i < 5; i++)poly([-118 + i * 47, -84, -71 + i * 47, -113, -71 + i * 47, -84], roof);
      windows(-110, -59, 212, 36, 9, true);
      at(-119, -38, 1.12, () => {
        for (let i = 0; i < 14; i++) { c.rotate(Math.PI / 7); box(-2, 0, 4, 59, ink); box(-8, 50, 16, 9, ink) }
        oval(0, 0, 10, 10, rim);
        for (const r of [44, 52]) { c.beginPath(); c.arc(0, 0, r, 0, Math.PI * 2); c.strokeStyle = ink; c.lineWidth = 5; c.stroke() }
      });
    });
  }
  function roofs(x, y, n, s, east = false) {
    for (let i = 0; i < n; i++) {
      const width = rand(24, 62) * s, h = rand(10, 48) * s;
      block(x, y, width, h); windows(x - width * .42, y - h * .71, width * .82, h * .43, 4);
      if (east) eave(x, y - h, width / 153);
      else poly([x - width * .61, y - h, x - width * .33, y - h - width * .38, x + width * .3, y - h - width * .38, x + width * .6, y - h], roof);
      x += width * .86;
    }
  }
  return { pennant, eave, pagoda, rampart, bridge, spire, castle, dome, needle, temple, yurt, hall, mill, roofs };
}
