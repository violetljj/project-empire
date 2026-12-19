// Each realm is a continuous landscape: two passes of architecture sit
// between bands of ink, then the water reflects the actual near shore.
// No model cutouts or external paintings; redraw only the changed plate.
import { brush, lake, paper, ridge, sky } from './horizon.js';
import { mason } from './citadels.js';

// Civilisation identity and signature.
export const CIVS = {
  random: ['开战时随机选取一个文明', '随机'],
  aegis_kingdom: ['点燃烽火，集结骑士冲锋', '烽火'],
  steppe_khanate: ['收起营帐，随军迁徙', '迁营'],
  xuanyao_dynasty: ['连坊增产，派官收税', '坊区'],
  frostwolf_jarldom: ['沿岸突袭，以劫掠赢得名望', '长船登陆'],
  solaris_dominion: ['俘敌献祭，推进时代', '俘获'],
  crescent_sultanate: ['花费黄金，即刻募兵', '雇佣'],
  aurelian_empire: ['以黄金换取停战或策反敌军', '收买'],
  ironforge_guild: ['连接工坊，提升产能', '流水线'],
};

const editions = {
  aegis_kingdom: ['365771 91acb3 f5bc82 ffe5ac 827f83 425061 293848 162c40 973e30', 841, 283, 88],
  steppe_khanate: ['263f62 83a9b2 f3c98d ffe2ac 947b65 594945 303743 1c2532 973e2a', 1017, 249, 108],
  xuanyao_dynasty: ['284665 89a6ac f4b786 ffdda2 927f77 674744 254650 142934 af4c33', 906, 263, 106],
  crescent_sultanate: ['354b68 a88d8c e69c6c ffd288 9a6765 69474d 344b57 20283b 8b3726', 863, 229, 102],
  frostwolf_jarldom: ['20354c 749eac b5cfd5 fcf3ca 748b92 384d59 1f3444 132133 ae5734', 928, 255, 76],
  aurelian_empire: ['323858 8d87a1 e4a488 ffd092 967478 57445e 41475a 24233b 873345', 1288, 258, 103],
  solaris_dominion: ['204555 829d92 e9b663 ffdd94 717d71 505056 224244 142d36 a95127', 1080, 224, 141],
  ironforge_guild: ['23364a 8e8888 f09b60 ffc987 926660 634541 403739 212837 b4512c', 832, 311, 81],
  random: ['243c5b 7595a4 e8b686 fce1a9 878085 4f525c 344857 192a3a 993c2f', 1051, 275, 63],
};
function colors(id) {
  const [inks, ...sun] = editions[id] ?? editions.random;
  const [sky, mid, light, rim, far, wall, roof, ink, flag] = inks.split(' ').map(hex => '#' + hex);
  return { sky, mid, light, rim, far, wall, roof, ink, flag, sun };
}

function sail(b, p, x, y, s, north = false) {
  const { at, box, line, path } = b;
  at(x, y, s, () => {
    path('M-59 -25Q-52 -5 58 -23L42 -3L-38 -2Z', p.ink);
    line(-5, -12, -5, -115, p.ink, 3);
    line(-51, -18, -5, -102, p.ink, 1);
    if (north) {
      path('M-41 -101H27Q42 -71 26 -40H-42Q-30 -67 -41 -101Z', p.rim);
      for (let i = 0; i < 4; i++)path('M' + (-41 + i * 18) + ' -101h8q13 28 -1 61h-9q13 -30 2 -61Z', p.flag);
      path('M51 -19Q71 -27 62 -38Q57 -45 69 -46', null, p.ink, 4);
    } else {
      path('M-30 -91L11 -111Q42 -71 31 -38L-26 -30Q-13 -58 -30 -91Z', p.flag);
      for (let i = 0; i < 7; i++)line(-23, -89 + 9 * i, 12 + Math.min(i * 6, 20), -106 + i * 11, p.ink, 2);
      path('M-4 -108L-26 -112L-5 -115Z', p.flag);
    }
    box(-44, 1, 91, 2, p.ink);
    for (let i = 0; i < 12; i++) {
      const u = Math.sin(i * 4) * 21;
      box(u - 14, 4 + i * 3.5, 28, 2, i < 4 ? p.ink + '96' : p.flag + '99');
    }
    for (let i = 0; i < 9; i++)box(-38 + 8 * i, -15, 4, 2, p.light);
  });
}
function rider(b, p, x, y, s) {
  b.at(x, y, s, () => {
    b.path('M-23 -15Q-12 -30 4 -22L12 -37L22 -41L20 -36L29 -28L26 -24L17 -27L16 -12L25 0H20L10 -9L4 0H0L4 -12H-10L-9 0H-13L-17 -11L-24 -1H-28L-21 -14L-20 -19Q-27 -18 -31 -9Q-31 -25 -17 -23Z', p.ink);
    b.path('M-6 -39L1 -39L5 -29L14 -27L12 -25L4 -26L0 -16L5 -8L1 -8L-5 -17L-20 -19Z', p.ink);
    b.oval(-1, -42, 4, 5, p.ink); b.line(6, -15, -13, -66, p.ink, 1.6);
    b.poly([-11, -64, -33, -63, -7, -54], p.flag);
  });
}

function highlands(b, p, id) {
  const { rand, glow } = b;
  const polar = id === 'frostwolf_jarldom', flat = id === 'steppe_khanate';
  const peaks = id === 'crescent_sultanate' ? [0, 372, 365, 324, 981, 474, 1295, 335, 1470, 354, 1600, 303]
    : id === 'solaris_dominion' ? [0, 310, 437, 285, 819, 395, 1024, 290, 1300, 451, 1600, 176]
      : id === 'aurelian_empire' ? [0, 297, 714, 215, 1203, 397, 1600, 285]
        : flat ? [0, 318, 270, 351, 580, 320, 890, 423, 1250, 366, 1600, 311]
          : polar ? [0, 205, 490, 315, 680, 158, 956, 380, 1390, 125, 1600, 268]
            : [0, 260, 177, 196, 369, 310, 553, 240, 781, 368, 946, 396, 1228, 294, 1450, 170, 1600, 245];
  ridge(b, peaks, p.far, flat ? .28 : .88, p.light, 0, polar);
  glow(907, 395, 970, 155, p.rim + 'a8', p.light + '00');
  const middle = [0, 247, 320, 298, 555, 380, 766, rand(296, 358), 971, 460, 1238, 388, 1600, 258];
  if (!flat && id !== 'crescent_sultanate') ridge(b, middle, p.roof, .75, p.light, 8);
  ridge(b, [0, 305, 300, 375, 490, 315, 788, 458, 950, 500, 1420, 408, 1600, 315], p.ink, flat ? .22 : .48, p.far, flat ? 0 : 13);
  glow(999, 492, 900, 132, p.rim + 'b0', p.light + '00');
}
function grasslands(b, p, m) {
  const { at, rand, line, poly, glow, wash, box } = b;
  for (let i = 0; i < 30; i++)m.yurt(rand(730, 1570), rand(437, 480), rand(.18, .45));
  ridge(b, [0, 510, 712, 476, 1055, 447, 1320, 414, 1600, 388], p.wall, .13, p.light);
  box(0, 460, 1600, 308, wash(460, 768, p.light, p.wall, p.ink));
  for (let i = 0; i < 84; i++) {
    const x = rand(0, 1600), y = rand(462, 616);
    poly([x, y, x + rand(42, 300), y - 6, x + rand(4, 67), y + 6], p.rim + '50');
  }
  for (let i = 0; i < 9; i++)m.yurt(622 + i * 116, 503 + i % 3 * 9, rand(.6, 1));
  m.pennant(1262, 395, 2.2);
  m.yurt(1280, 531, 2.11); m.yurt(1498, 533, 1.44); m.yurt(1091, 536, 1.05);
  m.pennant(1102, 503, 1.33); m.pennant(1463, 513, 1.55);
  for (let i = 0; i < 16; i++)rider(b, p, 770 - i * 22, 502 + i % 4 * 3, .42);
  glow(825, 531, 461, 93, p.rim + 'af', p.rim + '00');
  ridge(b, [0, 496, 358, 533, 928, 610, 1200, 564, 1600, 552], p.roof, .13, p.ink);
  for (let i = 0; i < 7; i++) {
    const x = 716 + i * 54, y = 583 - Math.abs(3 - i) * 5;
    rider(b, p, x, y, i === 4 ? 1.63 : rand(.84, 1.28));
    glow(x - 13, y, 53, 12, p.light + '5c', p.light + '00');
  }
  for (let i = 0; i < 540; i++) {
    const x = rand(400, 1600), y = rand(603, 724);
    line(x, y, x + rand(3, 16), y - rand(1, 11), p.rim + '36');
  }
  at(928, 518, 1.4, () => m.pennant(0, 0, 1.2));
}
// Different economies leave different marks on the near shore.
function farms(b, p, m, terraced) {
  const { rand, poly, box, wash, path, grove, tree } = b;
  box(0, 540, 1600, 188, wash(540, 699, p.light, p.far, p.wall));
  if (terraced) {
    for (let i = 0; i < 12; i++) {
      const x = 1070 + i * 38, y = 541 + i * 11;
      path('M0 ' + y + ' Q' + (x - 284) + ' ' + (y + 21) + ' ' + x + ' ' + (y - 5) + ' L1600 ' + (y + 4) + ' V746H0Z', i % 2 ? p.wall : p.rim + 'a8');
    }
    for (let i = 0; i < 54; i++) {
      const x = rand(440, 1125);
      grove(x, 576 + Math.cos(x / 164) * 26, rand(21, 66), p.roof);
    }
  } else {
    for (let i = -12; i < 14; i++) {
      const u = 908 + i * 48, v = 822 + i * 165;
      poly([u, 541, u + 40, 541, v + 153, 706, v, 706], i % 3 ? p.rim + '55' : p.ink + '33');
    }
    path('M1026 540Q1230 559 939 595Q682 629 912 712H784Q621 616 923 588Q1208 562 1019 540Z', p.rim);
    for (let i = 0; i < 24; i++)tree(1151 + rand(-38, 163), 578 + rand(-8, 16), rand(24, 87), p.roof);
    for (let i = 0; i < 8; i++)rider(b, p, 747 + i * 30, 619 - i * 5, .92 - i * .066);
    m.pennant(778, 581, 1.33);
  }
}
function bazaar(b, p) {
  const { at, rand, oval, path, line, wash } = b;
  function palm(x, y, h) {
    at(x, y, h, () => {
      path('M-5 0Q5 -50 -7 -90Q13 -44 5 0Z', p.roof);
      for (const d of [-1, 1]) {
        for (let i = 0; i < 4; i++) {
          const u = rand(28, 56) * d, v = rand(-130, -47);
          path('M-5 -88Q' + (u * .48) + ' ' + (v - 36) + ' ' + u + ' ' + v + 'Q' + (u * .6) + ' ' + (v - 17) + ' -5 -82', p.roof);
        }
      }
    });
  }
  path('M0 471Q722 612 1128 536T1600 485V810H0Z', wash(524, 666, p.rim, p.far, p.wall));
  for (let i = 0; i < 13; i++)palm(rand(1175, 1513), rand(539, 559), rand(.4, 1.38));
  palm(763, 555, .78); palm(805, 550, .5);
  path('M0 490 Q651 505 1301 627L1600 571V781H0Z', wash(529, 699, p.light, p.wall));
  path('M0 634Q901 657 1293 543L1600 526V786H0Z', wash(541, 705, p.far, p.ink));
  for (let i = 0; i < 9; i++) {
    const x = 1111 - i * 48, y = 589 + i * 5.2;
    line(x - 50, y - 18, x, y - 16, p.ink, 1);
    at(x, y, 1.05 - i * .044, () => {
      path('M-16 -2L-14 -18Q-21 -23 -10 -28Q-5 -41 3 -30Q13 -20 15 -43L21 -43L25 -39L18 -38Q20 -18 8 -16L10 0H8L3 -16H-8L-14 0Z', p.ink);
      path('M-10 -19L-3 -2L-6 0L-12 -12M7 -17L0 -4L2 -2L11 -18', p.ink);
      oval(-1, -45, 3, 3, p.ink); line(-1, -43, -3, -31, p.ink, 6);
      path('M-13 -27H6V-20H-14Z', p.flag);
    });
  }
}
function voyage(b, p) {
  const { at, c, path, line, glow } = b;
  const [x, y] = p.sun;
  at(x, y, 1, () => {
    for (const r of [148, 156, 183]) {
      c.beginPath(); c.arc(0, 0, r, 0, Math.PI * 2); c.strokeStyle = p.rim + 'ac'; c.lineWidth = 1.3; c.stroke();
    }
    for (let i = 0; i < 72; i++) {
      c.rotate(Math.PI / 36);
      line(0, 157, 0, i % 3 ? 161 : 173, p.rim, 1.5);
      if (i % 9 === 0) {
        const d = i % 18 ? 124 : 207;
        path('M0 ' + d + 'L-14 72L0 30Z', p.rim);
        path('M0 ' + d + 'L14 72L0 30Z', p.wall + 'aa');
      }
    }
  });
  glow(x, y, 94, 94, '#fff8d9', '#fff4d600');
  lake(b, p, 494);
  sail(b, p, 932, 623, 1.34);
  sail(b, p, 1178, 547, .64); sail(b, p, 1096, 559, .53); sail(b, p, 767, 568, .34);
}
function cities(b, p, id) {
  const m = mason(b, p);
  const { at, tree, grove, rand, glow, box, wash } = b;
  const east = id === 'xuanyao_dynasty';
  const north = id === 'frostwolf_jarldom';
  const arabia = id === 'crescent_sultanate';
  if (!Object.hasOwn(editions, id) || id === 'random') { voyage(b, p); return }
  if (id === 'steppe_khanate') { grasslands(b, p, m); return }
  at(0, 0, 1, () => {
    m.roofs(427, 477, 48, .68, east);
    if (east) {
      m.pagoda(729, 436, .52, 4); m.pagoda(802, 472, .39); m.pagoda(1435, 384, .48, 4);
    } else if (arabia || id === 'aurelian_empire') {
      m.dome(777, 466, .59, arabia); m.needle(832, 462, .48); m.dome(1437, 454, .6, true);
    } else if (id === 'solaris_dominion') m.temple(766, 476, .51);
    else if (north) m.hall(693, 458, .48);
    else if (id === 'ironforge_guild') m.mill(1400, 415, .53);
    else m.castle(697, 452, .5);
  }, .49);
  ridge(b, [0, 379, 520, 418, 762, 433, 936, 499, 1137, 414, 1422, 351, 1600, 363], p.roof, .36, p.far, 17);
  glow(922, 471, 657, 89, p.light + 'bc', p.light + '00');
  if (east) {
    at(0, 0, 1, () => { m.pagoda(1293, 387, .49, 5); m.pagoda(987, 441, .38, 2); }, .72);
    m.pagoda(1138, 450, .95, 6);
    m.roofs(953, 454, 14, .93, true);
    m.rampart(939, 479, .87, 10);
    m.pagoda(939, 482, .57, 2); m.pagoda(1347, 454, .71, 2);
  } else if (arabia) {
    for (const x of [991, 1181, 1344]) m.needle(x, 470, x === 1181 ? 1.31 : 1.1);
    m.dome(1087, 464, 1.13, true); m.dome(947, 497, .68, true); m.dome(1250, 470, .76, true);
    m.roofs(860, 510, 19, 1); m.dome(1385, 516, 1.19, true);
  } else if (north) {
    m.hall(1267, 388, .89); m.hall(1116, 432, .52);
    ridge(b, [0, 523, 823, 506, 960, 463, 1240, 378, 1600, 402], p.ink, .31, p.wall, 26);
    m.hall(1342, 485, 1.05); m.hall(1047, 491, .68);
    m.pennant(1414, 358, 1.38);
  } else if (id === 'aurelian_empire') {
    m.dome(1112, 435, 1.47); m.dome(938, 439, .84); m.dome(1277, 427, .9);
    m.dome(1017, 465, .86); m.dome(1203, 465, .84);
    m.bridge(737, 502, 1.26, 8);
    for (let i = 0; i < 6; i++)m.spire(802 + 142 * i, 517, .68, 96, false);
  } else if (id === 'solaris_dominion') {
    m.temple(1290, 442, .69); m.temple(1080, 467, 1.07); m.temple(888, 511, .54);
    m.temple(1330, 523, .89); m.temple(1103, 533, .42);
  } else if (id === 'ironforge_guild') {
    m.castle(1292, 394, .69); m.mill(1085, 444, 1.1);
    m.bridge(720, 519, 1.57, 6); m.mill(1374, 514, .9); m.mill(1064, 521, .61);
  } else {
    m.castle(1125, 430, .86); m.castle(1324, 411, .53);
    m.roofs(924, 451, 16, 1.06);
    m.spire(1362, 465, .88, 187, true); m.spire(935, 461, .72, 158, true);
    m.bridge(965, 484, 1.09, 5); m.spire(1113, 473, .87, 137, false);
  }
  const bank = [0, 398, 311, 459, 652, 536, 852, 506, 966, 481, 1091, 427, 1302, 405, 1600, 445];
  if (!arabia && !north && id !== 'solaris_dominion') ridge(b, bank, p.ink, .24, p.wall, 12);
  glow(913, 507, 556, 82, p.rim + '60', p.rim + '00');
  if (id !== 'solaris_dominion') m.roofs(852, 542, 26, 1.13, east);
  for (let i = 0; i < 44; i++) {
    const x = rand(841, 1600);
    (east || arabia || id === 'solaris_dominion' ? grove : tree)(x, 536, rand(15, 61), p.roof);
  }
  ridge(b, [0, 455, 340, 510, 635, 566, 871, 527, 1123, 522, 1450, 498, 1600, 468], p.ink, .21, p.roof, 7);
  if (east) {
    m.rampart(906, 551, .72, 13); m.pagoda(1208, 551, .75, 2);
    m.bridge(553, 562, .93, 4); m.pagoda(693, 521, .32, 1);
    for (let i = 0; i < 48; i++)grove(rand(1273, 1442), 555, rand(8, 58), p.ink);
  }
  if (id === 'aurelian_empire') m.bridge(1007, 561, .88, 8);
  if (id === 'aegis_kingdom' || id === 'solaris_dominion') { farms(b, p, m, id === 'solaris_dominion'); return }
  if (arabia) { bazaar(b, p); return }
  box(0, 527, 1600, 39, wash(527, 566, p.light + '00', p.light + '78'));
  lake(b, p, 557);
  sail(b, p, north ? 968 : 882, 634, north ? 1.28 : .79, north);
  sail(b, p, 666, 587, .46, north); sail(b, p, 1063, 583, .32, north);
}

function shore(b, p, id) {
  const { tree, grove, line, poly, rand, box, wash } = b;
  const plain = id === 'steppe_khanate';
  ridge(b, [0, 345, 199, 471, 411, 584, 689, 695, 1091, 737, 1312, 636, 1600, 490], p.ink, .41, null, plain ? 0 : 26);
  if (!plain) {
    const canopy = id === 'solaris_dominion' || id === 'xuanyao_dynasty' ? grove : tree;
    for (let i = 0; i < 95; i++) {
      const x = rand(1310, 1620); canopy(x, 638 - (x - 1310) * .44, rand(.07, 1) * (x - 1190) * .52, p.ink);
    }
    for (let i = 0; i < 52; i++) {
      const x = rand(15, 580); tree(x, 445 + x * .4, rand(35, 126), p.ink);
    }
  }
  for (let i = 0; i < 940; i++) {
    const x = rand(0, 1600), y = rand(726, 794) - Math.min(112, Math.abs(x - 922) * .16);
    line(x, y, x + rand(-5, 14), y - rand(12, 75), p.ink);
    if (i % 8 === 0) poly([x, y - 31, x + 5, y - 76, x + 9, y - 67], p.ink);
  }
  box(0, 548, 1600, 365, wash(548, 858, '#0e192300', '#0d1a24b2', '#0d1923'));
}

function paint(canvas, id) {
  const p = colors(id);
  const context = canvas.getContext('2d', { alpha: false });
  context.setTransform(canvas.width / 1600, 0, 0, canvas.height / 900, 0, 0);
  const seed = Array.from(id).reduce((n, ch) => (n * 31 + ch.charCodeAt(0)) % 2147483647, 117);
  const b = brush(context, seed);
  sky(b, p);
  highlands(b, p, id);
  cities(b, p, id);
  shore(b, p, id);
  paper(b);
}

export function stageRealms(stage) {
  const pair = Array.from({ length: 2 }, () => {
    const canvas = document.createElement('canvas');
    canvas.width = 1920; canvas.height = 1080;
    stage.append(canvas); return canvas;
  });
  let front = 0, current, timer;
  return (id, opening = false) => {
    clearTimeout(timer);
    if (current === id) return;
    function show() {
      const next = pair[1 - front];
      if (next.dataset.realm !== id) {
        paint(next, id);
        next.dataset.realm = id;
      }
      next.classList.add('revealed');
      pair[front].classList.remove('revealed');
      front = 1 - front; current = id;
    }
    if (opening) show(); else timer = setTimeout(show, 65);
  };
}
