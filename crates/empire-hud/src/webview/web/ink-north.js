import { birds, cirrus, lake, ridge, stars } from './horizon.js';
import { mason } from './citadels.js';

// 霜狼 · 冬航。Thin sheaves of light share the wind's direction, but
// undulate at different heights. Their reflection falls behind the sail.
function aurora(b, x, y, w, amplitude, hue, phase) {
  const { rand, poly, wash, at } = b;
  for (let j = 0; j < w; j += 2) {
    const t = j / w, u = x + j, wave = Math.sin(t * 8 + phase);
    const foot = y + amplitude * (wave + .27 * Math.sin(t * 18 + phase) + .28 * Math.sin(t * 5));
    const h = (163 + 51 * wave) * rand(.9, 1.35);
    const angle = (u - 629) * .18;
    at(u, foot, 1, () => {
      poly([-2, 5, 3, 8, angle + 6, -h, angle - 6, -h],
        wash(-h, 9, '#b3a2db00', '#869bdf47', hue + '55', hue + 'bf', hue + '00'));
    }, rand(.12, .48) * Math.sin(Math.PI * t));
  }
}

function drakkar(b, x, y, size, ochre) {
  const { at, box, line, oval, poly, path, clip, wash, rand } = b;
  const ink = '#0f2030', trim = '#c99d6b';
  at(x, y, size, () => {
    oval(0, 1, 195, 9, '#0823309c');
    for (let i = 0; i < 112; i++) {
      const h = rand(2, 77), u = rand(-169 + h, 119 - h * .46);
      line(u, h, u + rand(3, 67), h, h > 25 && rand() > .55 ? '#bc654349' : '#0c1b2da1', rand(1, 3));
    }
    line(-2, -13, -2, -271, ink, 8);
    line(-5, -88, -5, -271, trim, 1);
    line(-152, -50, 0, -255, ink, 2);
    line(0, -255, 155, -57, ink, 2);
    path('M-2 -271 Q-14 -264 -31 -268 Q-56 -271 -77 -255 Q-50 -260 -30 -254 Q-13 -249 -2 -255Z', ochre);
    path('M-2 -267L-23 -261L-2 -258Z', '#edc38b');
    line(-119, -229, 103, -252, ink, 6);
    const sail = 'M-102 -230L90 -248Q140 -175 110 -83Q22 -104 -86 -73Q-53 -143 -102 -230Z';
    path(sail, wash(-248, -70, '#907256', '#f3deb1', '#cf9b68'));
    clip(sail, () => {
      for (let j = -4; j <= 4; j++) {
        const x0 = j * 47 - 9;
        at(x0, 0, 1, () => {
          path('M-14 -258 Q45 -156 10 -67L-13 -64 Q23 -155 -38 -255Z', ochre);
          path('M-15 -258 Q45 -156 10 -67', null, '#edd19c', 1.4);
        });
      }
      // A woven lozenge, not the UI shield superimposed on the scene.
      path('M15 -208L58 -164L15 -117L-27 -164Z', ink, trim, 3);
      path('M15 -199L15 -130L37 -166L15 -182M13 -149L-6 -178L-12 -171L13 -139', null, '#efcf9a', 4);
      box(-125, -267, 275, 204, wash(-250, -69, '#18163268', '#ffeccb19', '#13142b6d'));
    });
    path(sail, null, trim, 2);
    line(-86, -73, -104, -36, ink, 2); line(110, -83, 129, -46, ink, 2);
    for (let j = -6; j <= 6; j++) {
      const u = j * 18, v = -45 - j * j * .26 + rand(-3, 2);
      if (j % 3) line(u, v, u + 10, v - rand(23, 45), ink, 2);
      oval(u, v, 5.5, 6, ink);
      poly([u - 9, v + 22, u - 7, v + 4, u + 6, v + 2, u + 11, v + 20], ink);
      line(u - 5, v, u + 5, v - 1, trim, 1.3);
    }
    path('M-176 -99Q-166 -26 -11 -33Q148 -35 168 -93Q170 -122 197 -123L218 -112L211 -104L189 -107Q181 -75 159 -46Q138 -9 99 0H-111Q-176 -22 -176 -99Z', ink);
    path('M-171 -78Q-138 -12 78 -33Q164 -43 174 -96 Q178 -114 191 -118L211 -112', null, trim, 3);
    path('M-176 -70C-190 -107 -161 -112 -161 -97Q-161 -86 -171 -92', null, ink, 7);
    poly([178,-97, 170,-127, 182,-121, 184,-137, 195,-119], ink);
    oval(192, -115, 2, 2, '#ffd889');
    for (let i = -6; i <= 6; i++) {
      const x0 = i * 21, y0 = -23 - (i / 6) ** 2 * 16;
      line(x0, y0 + 2, x0 - 47, 11, '#0d1b2a', 3.5);
      line(x0 - 45, 10, x0 - 57, 10, '#cce5dc80', 2);
      oval(x0, y0, 10, 10, trim);
      oval(x0, y0, 8.2, 8.2, i % 2 ? ochre : '#2f4654');
      oval(x0, y0, 2, 2, '#e3c48d');
    }
    path('M106 0Q138 -3 174 -23Q157 -4 123 2L-35 7Z', '#cee8dfbb');
  });
}

export function frostwolf(b, portrait = false) {
  const { at, box, line, poly, path, rand, glow, wash, tree } = b;
  const ink = '#0f2433', snow = '#bae2e1';
  const { windows } = mason(b, ink);
  box(0, 0, 1600, 900, wash(0, 495, '#0a182e', '#244266', '#53899b', '#f1bc8a'));
  glow(890, 342, 536, 303, '#aadfcccf', '#80cab600');
  aurora(b, 84, 198, 1410, 103, '#74ffbf', 1.56);
  aurora(b, 297, 148, 1408, 66, '#71e5d9', -3.88);
  aurora(b, 595, 229, 1000, 50, '#a6ffcf', .9);
  stars(b, 1600, 317, 648, '#ecfbff');
  cirrus(b, 366, 32, '#fdd5ab');
  ridge(b, [0,225, 436,193, 546,298, 617,248, 703,311, 765,264, 854,353, 913,291, 956,312, 982,271, 1033,309, 1127,235, 1188,284, 1262,181, 1307,215, 1388,131, 1483,232, 1600,95],
    '#334f69', .91, '#8aaab3', 0, '#eafbf3');
  // Fields of snow sit on the shaded faces, not on every ridge.
  path('M1020 358L1127 235L1151 260L1123 252L1116 274L1104 272L1077 306L1062 307Z M1160 305L1262 181L1307 215L1268 202L1256 230L1239 227L1213 269L1214 236Z M1292 256L1388 131L1429 177L1381 150L1375 172L1361 170L1367 182L1337 192L1323 224Z',
    '#e9f7eeae');
  glow(832, 361, 341, 144, '#f7dcaaab', '#fbdaae00');
  ridge(b, [0,109, 228,167, 314,107, 387,145, 421,117, 478,213, 519,195, 651,338, 761,401, 948,453, 1049,426, 1288,348, 1420,267, 1548,252, 1600,187],
    '#173148', .9, '#608697', 0, snow);
  ridge(b, [0,154, 315,254, 459,305, 534,341, 608,412, 820,469, 934,465, 1035,480, 1250,432, 1322,402, 1478,290, 1600,198],
    '#152e42', .43, '#325263', 36);
  function lodge(x, y, s) {
    at(x, y, s, () => {
      box(-39, -40, 92, 44, '#263645');
      box(-38, -39, 47, 41, '#724531');
      poly([-56,-29, -18,-76, 52,-76, 82,-29], ink);
      poly([-43,-38, -17,-69, 13,-38], '#5c3f33');
      path('M-56 -29L-18 -76L52 -76L65 -54L41 -63L4 -61L21 -32L-19 -66Z', '#b7d3d4');
      line(-29, -86, 10, -38, ink, 3);
      line(-7, -86, -54, -31, ink, 3);
      windows(-36, -28, 44, 14, 3, false, .91);
      windows(12, -27, 40, 8, 4, false, .62);
      glow(-16, -21, 46, 33, '#ff984898', '#ff7c2a00');
    });
  }
  for (let i = 0; i < 13; i++) lodge(460 + 23 * i, 447 + i * 2, rand(.19, .43));
  for (let i = 0; i < 9; i++) lodge(1161 + 49 * i, 471 - i * 6, rand(.32, .71));
  lodge(1379, 409, 1.11);
  lodge(1326, 453, .8);
  for (let i = 0; i < 20; i++) {
    const x = rand(1186, 1650);
    tree(x, 478, 28 + (x - 1186) * rand(.03, .32), ink);
  }
  ridge(b, [0,397, 433,417, 577,457, 729,478, 845,486, 1143,494, 1236,464, 1327,453, 1491,416, 1600,435],
    ink, .16, '#2c465a', 0, snow);
  lake(b, 478, 898, '#366677', ink, '#b8ead0', .78);
  for (const x of [596, 1201, 1344, 1418]) {
    glow(x, 502, 52, 36, '#ffa43b73', '#ffa63e00');
    for (let j = 0; j < 53; j++) {
      const u = x + rand(-24, 15), y = rand(485, 547);
      line(u, y, u + rand(1, 16), y, '#ffbb5599', 1.4);
    }
  }
  drakkar(b, 691, 532, .32, '#813934');
  if (!portrait) drakkar(b, 968, 603, 1.09, '#983d31');
  birds(b, 589, 311, 5, .52, ink);
  ridge(b, [0,314, 168,337, 353,513, 549,570, 643,616, 889,723, 1151,721, 1474,578, 1600,542],
    '#0b1d2d', .39, ink, 48);
  for (const x of [460, 492, 562, 1491, 1571, 1594]) tree(x, 631, rand(144, 251), '#0b1d2d');
}
