import { bank, birds, cirrus, ridge } from './horizon.js';
import { mason } from './citadels.js';

// The distant patrol and the foreground khan share anatomy, but not
// gait, posture or equipment. Local coordinates: ground at y = 0.
export function horse(b, x, y, scale, ink, sun, cloth, gallop, standard = false) {
  const { at, path, line, oval, poly, wash } = b;
  at(x, y, scale, () => {
    oval(4, .5, 86, 3, '#42262c48');
    const near = gallop ? 'M-41 -52Q-59 -38 -78 -31L-105 -34L-114 -28L-91 -27L-76 -23Q-41 -31 -36 -38 M32 -45L67 -31L72 -19L99 -12L110 -12L104 -19L80 -26L71 -38L53 -58'
      : 'M-43 -59L-58 -38L-70 -22L-82 -21L-65 -15L-67 -20L-50 -34L-35 -40 M40 -39L60 -29L62 -6L55 -3L54 0H67L65 -30L37 -33Z';
    path(near, ink);
    path('M-47 -59L-67 -33L-59 -8L-64 -3L-56 0L-53 -7L-57 -30L-28 -46 M22 -47L27 -34L14 -23L-6 -6L-5 -1L8 -2L13 -13L40 -28L46 -39', ink);
    path('M-51 -67C-56 -61 -57 -53 -51 -46C-44 -34 -32 -43 -22 -41C-7 -38 4 -40 14 -43C20 -44 29 -38 38 -38C62 -38 63 -66 54 -77C46 -86 22 -76 14 -76L-9 -80C-32 -82 -43 -111 -65 -105L-76 -115L-74 -103L-83 -110L-79 -99L-87 -93L-93 -72L-98 -65L-92 -59L-84 -60L-70 -78L-62 -79Z',
      wash(-127, -39, sun, ink, ink));
    path('M-80 -103Q-49 -118 -20 -97L-32 -99Q-12 -86 13 -95L-3 -87Q22 -88 30 -91L-12 -75L-54 -97Z M45 -76C72 -90 93 -56 132 -67Q102 -53 89 -62Q112 -48 129 -52Q100 -42 75 -62L92 -42Q69 -48 60 -66L51 -69', ink);
    path('M-96 -68L-83 -94L-66 -103L-50 -103M-54 -68L-57 -56L-48 -48M31 -74L49 -78L55 -73', null, sun, 2.3);
    path('M-94 -70L-80 -68L-67 -100M-85 -67Q-62 -61 -25 -88', null, sun, 1.4);
    oval(-80, -88, 1.6, 1.6, sun);
    path('M-25 -78L27 -81L36 -57L-11 -54Z', cloth, sun, 1.6);
    path('M-11 -71L17 -74L21 -64L-7 -62Z', ink);
    path('M-15 -108Q11 -126 41 -110Q52 -103 68 -107Q56 -95 33 -95L45 -90L12 -91L-5 -81Z', cloth);
    path('M-6 -109Q20 -121 38 -110Q20 -116 14 -112Z', sun);
    path('M-14 -121L-19 -112L-25 -94L-38 -91L-39 -85L-18 -88L-13 -97L-24 -79L-5 -72L-10 -48L-19 -46L-17 -41L-2 -43L3 -66L17 -78L6 -103L1 -116Z', ink);
    path('M-19 -137Q-7 -147 0 -127L-3 -121L3 -112L-12 -113L-14 -119L-19 -120L-19 -124L-22 -125L-20 -129Z', ink);
    path('M-24 -131L-21 -134Q-20 -139 -13 -142L-11 -148L-9 -142Q-2 -140 0 -133L2 -131Z', ink, sun, 1);
    path('M-22 -130L-18 -122L-17 -121L-19 -129Z M-16 -119L-17 -111L-24 -97L-19 -105L-10 -113Z', sun);
    path('M-12 -146Q-3 -157 10 -151Q19 -144 23 -147Q21 -141 12 -142L19 -138Q11 -139 7 -146Q0 -151 -12 -145Z',cloth);
    path('M-11 -140L-13 -133M-17 -127L-12 -128M-9 -127L-9 -123L-5 -120', null, sun, 1.1);
    path('M-14 -116Q-2 -104 9 -105M-17 -112Q-9 -99 7 -101M-18 -107Q-9 -94 5 -96', null, '#efc88b8c', 1.2);
    if (standard) {
      line(-19, -62, -47, -233, ink, 4);
      line(-21, -63, -49, -233, sun, 1);
      poly([-53,-231,-50,-253,-42,-232,-47,-226], ink);
      path('M-46 -225C-7 -237 2 -198 64 -217Q86 -222 104 -209Q72 -215 44 -205L81 -198L55 -192Q26 -175 4 -183Q23 -174 55 -181Q27 -168 -1 -178Q-22 -194 -38 -183Z', cloth);
      path('M-46 -225C-7 -237 2 -198 64 -217Q10 -189 -10 -212Q-28 -224 -46 -222', '#ffe29966');
      if (gallop) {
        path('M-34 -192L-31 -207L-21 -212L-29 -220L-15 -215L0 -207L-19 -210L-29 -205L-15 -205L-5 -197L-15 -200L-24 -195L-14 -197L-4 -189Q-26 -189 -34 -192Z', '#f6cb81');
      } else {
        path('M-24 -214L-18 -202L-11 -210L-6 -204L-20 -197L-12 -191L-26 -188L-22 -197L-35 -207L-29 -212L-24 -203Z', '#f6cb81');
      }
      path('M-29 -175C-21 -171 -7 -153 -14 -150Q-39 -157 -35 -179Z',ink);
      path('M-44 -218Q-33 -217 -24 -220M-48 -228L-49 -218M-38 -185Q-18 -200 -4 -183',null,'#e59e63',1);
      path('M-35 -90L-36 -99L-29 -105L-23 -94L-25 -85Z',ink,sun,1.2);
      line(-26,-93,-13,-101,ink,7);
      path('M-33 -96L-28 -96M-32 -94L-28 -94',null,sun,.9);
      path('M-39 -184Q-25 -170 9 -166Q-12 -158 -39 -174 M-39 -179Q-29 -160 -34 -156L-42 -171', ink);
    } else {
      line(-21, -84, -60, -181, ink, 3);
      oval(1, -87, 16, 16, ink); oval(1, -87, 12, 12, cloth); oval(1, -87, 5, 5, sun);
    }
  });
}

function stubble(b, y, x0, x1, color, height) {
  for (let i = 0; i < (x1 - x0) * .62; i++) {
    const x = b.rand(x0, x1), base = y + b.rand(0, 90) + 16 * Math.sin(x / 106);
    const h = b.rand(2, height);
    b.poly([x,base, x+h*.56,base-h, x+h*.37,base-h*.32, x+2,base], color);
  }
}

export function steppe(b, archer = false) {
  const { at, c, line, box, oval, poly, path, rand, glow, wash } = b;
  const ink = '#202736', red = '#8c3126', sun = '#e9b67b';
  const { pennant } = mason(b, ink, '', '', '', red);
  box(0, 0, 1600, 900, wash(0, 457, '#1d3955', '#699198', '#efbf82', '#ffebaa'));
  glow(779, 356, 700, 373, '#ffefb2', '#ffd28482', '#edaf6900');
  // Long wind-driven tails and a bright cloud front run counter to
  // the horses, leaving a calm field of light around the standard.
  cirrus(b, 207, 186, '#ffe8bc', -.2);
  path('M0 78Q596 251 1505 -44Q835 278 0 157Z', '#ffe8c332');
  path('M0 144Q598 252 1508 -28Q924 203 407 204Z', '#ffdaa240');
  bank(b, -190, 231, 1004, 172, '#335269b8', '#f3d49e', -.05);
  bank(b, 298, 231, 660, 72, '#8e827978', '#ffdc9f', -.13);
  bank(b, 1003, 162, 839, 107, '#4d67729f', '#f1c086', -.19);
  if (archer) {
    glow(936,239,527,316,'#ffeebe','#ffdf955e','#ffbc7400');
    b.sun(923,242,141,'#ffedb9');
    path('M704 168L1023 137L940 154Z M740 298L987 265L1110 260L857 286Z','#ffdb9a81');
  } else b.sun(746, 387, 58, '#fff1c0');
  ridge(b, [0,259, 321,320, 563,352, 659,379, 815,397, 978,359, 1140,366, 1242,317, 1321,341, 1555,217, 1600,239],
    '#84726a', .41, '#fbc182', 0, '#d9ae89');
  glow(743, 383, 277, 109, '#ffe59d', '#ffca7a00');
  path('M0 326Q488 391 670 418Q1100 401 1600 275V683H0Z', wash(347, 478, '#514854', '#d99655'));
  path('M0 431Q471 369 753 423T1600 396V668H0Z', wash(375, 534, '#624945', '#f3bc77'));
  function camp(x, y, s) {
    at(x, y, s, () => {
      oval(9, 1, 52, 4, '#5038349c');
      path('M-42 0V-28L-10 -43V-47H10V-43L42 -28V0Z', '#d69c63');
      path('M-42 0V-28L-10 -43L-28 -28V0Z', '#ffdc92');
      path('M-7 -42L23 -28V0H42V-28L10 -43Z', '#86503e');
      box(-42,-31,84,4,red); box(-42,-13,84,3,red); box(-7,-25,15,25,ink);
      line(-43,-26, -49,1,ink); line(42,-26,48,1,ink);
    });
  }
  for (let j = 0; j < 25; j++) camp(rand(395, 935), rand(443, 464), rand(.21, .58));
  camp(644, 467, .82); pennant(649, 430, .61);
  camp(710, 471, .53);
  glow(790, 452, 333, 84, '#ffca796e', '#ffc36800');
  path('M0 445Q376 431 742 477Q1101 515 1600 417V900H0Z', wash(445, 660, '#9d643c', '#edb368', '#292736'));
  for (let j = 0; j < 240; j++) {
    const x = rand(0, 1560), y = rand(485, 588);
    poly([x,y, x+rand(25,260),y-rand(2,10), x+11,y+3], j % 2 ? '#623e382d' : '#ffdc9639');
  }
  for (let j = 0; j < 12; j++) {
    const x = 486 + j * 34;
    horse(b, x, 477 + .08 * (x - 486), rand(.13, .22), '#574039', sun, red, j%2);
  }
  if (!archer) {
    horse(b, 1396, 506, .83, '#574039', sun, red, false);
    horse(b, 858, 532, .61, '#513936', sun, '#943722', false);
    horse(b, 1287, 543, 1.17, '#453739', sun, red, true);
  }
  for (let i = 0; i < 39; i++) {
    const x = rand(682, 1530), y = rand(479, 565);
    glow(x, y, rand(63, 147), rand(16, 42), '#ffce8266', '#ffbd7500');
  }
  if (!archer) horse(b, 1103, 571, 1.74, ink, sun, red, true, true);
  for (let i = 0; i < 130; i++) {
    const x = rand(967, 1492), y = rand(541, 577), w = rand(.45, 3.7);
    line(x, y, x + w, y - w * .48, i % 2 ? '#f8bc6f' : '#704737', 1.7);
  }
  path('M0 491Q341 464 696 576Q1103 597 1600 512V900H0Z', wash(520, 662, '#94653c', ink));
  for (let j = 0; j < 175; j++) {
    const u = rand(974,1531), v = rand(548,579);
    line(u,v,u+rand(1,8),v-rand(1,4),'#df9f5885',1.2);
  }
  glow(1245,557,174,37,'#ffc06d75','#ffbf6b00');
  stubble(b, 594, 463, 1583, '#bb8653b3', 34);
  stubble(b, 645, 0, 1600, ink, 58);
  ridge(b, [0,374, 283,500, 542,609, 798,657, 1023,676, 1397,641, 1600,547], ink, .19);
  stubble(b, 647, 220, 660, ink, 100);
  stubble(b, 630, 1393, 1600, ink, 125);
  at(archer ? 1446 : 791, archer ? 177 : 279, archer ? .53 : .81, () => {
    c.rotate(-.21);
    path('M-68 -21Q-21 -18 -7 -6L6 -9L29 -32L70 -40L56 -30L69 -30L54 -24L59 -21L37 -19L14 -1L30 9L13 13L1 3L-11 6L-16 1L-11 -1L-38 -9L-64 -5L-51 -11L-68 -12L-53 -15Z', '#41383b');
  });
}

// 圣盾 · 晨祷。The lit road, the turning mill and the footbridge
// lead to the gate, with only the watchtower breaking the sky.
export function aegis(b, portrait = false) {
  const { c, at, path, poly, box, line, oval, rand, glow, wash, grove } = b;
  const ink = '#182c40', roof = '#324457', rim = '#ffe3a4', wall = '#b29172', red = '#952d27';
  const { block, windows, pennant, keep, village, span } = mason(b, ink, wall, rim, roof, red);
  box(0, 0, 1600, 900, wash(0, 489, '#254965', '#83a1a9', '#ffd79d', '#eed29a'));
  cirrus(b, 145, 137, '#ffdfb3', .07);
  bank(b, 286, 225, 854, 182, '#9d938684', '#ffeabc', -.07);
  bank(b, 638, 162, 891, 188, '#304b60cb', '#ffddb2', -.12);
  bank(b, -240, 118, 1077, 121, '#284159c1', '#ffdebf', .07);
  glow(803, 209, 472, 258, '#fff2cc', '#ffda9499', '#ffc67400');
  for (const [x, w] of [[450, 195], [725, 74], [828, 113], [1281, 245], [1503, 70]]) {
    poly([773,163, 827,164, x+w,532, x,532], wash(163, 532, '#ffedb54f', '#fff6ce06'));
  }
  ridge(b, [0,246, 262,353, 405,286, 536,343, 677,285, 729,291, 833,355, 966,286, 1087,352, 1274,280, 1378,199, 1494,256, 1600,181],
    '#68778a', .64, '#ebc299', 0, '#ffd6ab');
  ridge(b, [0,344, 328,309, 519,353, 603,340, 727,387, 838,408, 1087,337, 1249,358, 1388,294, 1540,258, 1600,278],
    '#3e5961', .34, '#cca778', -14);
  glow(744, 348, 423, 242, '#ffdf9bd9', '#ffca7d00');
  birds(b, 726, 237, 7, .56, '#3d4851');
  // The apse and steep central roof are seen between the towers.
  block(1214, 396, 214, 127);
  poly([1086,271, 1134,200, 1271,200, 1329,271], roof);
  poly([1086,271, 1134,200, 1182,271], rim);
  poly([1113,267, 1134,224, 1154,267], wall);
  box(1134, 200, 137, 3, rim);
  for (let x = 1151; x < 1265; x += 17) line(x, 205, x + 46, 270, '#e9bd803b', 2);
  windows(1146, 292, 146, 51, 8, true, 0);
  keep(1280, 337, .88, 126); pennant(1280, 151, .68);
  keep(1180, 326, 1.14, 112); pennant(1180, 95, .74);
  keep(1061, 387, .78, 116); pennant(1061, 229, .58);
  village(963, 417, 482, -42, 18, 1.4);
  block(1187, 420, 264, 84);
  windows(1067, 349, 239, 22, 16, true, .07);
  for (let i = 0; i < 25; i++) box(1054 + 10.8 * i, 328, 7, 12, i < 6 ? rim : wall);
  for (const x of [1130, 1240]) {
    at(x, 334, 1, () => {
      path('M-10 0V42L0 56L10 42V0Z', red, rim, 1);
      path('M-6 14L0 5L6 14L0 24Z', rim);
    });
  }
  keep(1332, 397, .92, 81, false); pennant(1332, 304, .81);
  keep(1037, 415, .69, 86, false);
  keep(1090, 420, .83, 83);
  keep(1302, 402, .79, 81);
  path('M1133 424V403Q1133 364 1187 343Q1241 364 1241 403V425Z', wall);
  path('M1159 429V395Q1160 378 1187 363Q1214 380 1214 395V429Z', ink, rim, 3);
  for (let j = 0; j < 7; j++) line(1169 + j * 6, 384, 1169 + j * 6, 399, '#c79b68', 1.5);
  village(1374, 399, 271, -69, 19, 1.3);
  ridge(b, [832,471, 998,421, 1058,411, 1126,414, 1182,423, 1264,400, 1338,395, 1435,381, 1600,311],
    '#34464a', .43, '#7e755d', -22, '#e9b470');
  path('M0 403Q537 456 841 430L984 449L1110 473L1600 462V900H0Z', wash(412, 657, '#887356', '#d19e59', '#413c37'));
  const water = 'M712 430Q801 432 925 450T1077 479Q967 493 1021 513Q1315 562 1354 706L752 714Q792 610 939 547Q1001 518 912 504Q790 478 976 467Q1056 453 819 447Z';
  path(water, wash(432, 686, '#fed597', '#769096', '#39475a'));
  glow(953, 482, 160, 89, '#ffcf7dab', '#ffe7ab00');
  b.clip(water, () => {
    for (let j = 0; j < 472; j++) {
      const u = rand(850, 1348), y = rand(449,658);
      line(u,y,u+rand(3,49),y, j%3 ? '#ffe6b45d' : '#59413945',rand(.5,1.5));
    }
    for (let j = 0; j < 5; j++) {
      const u = 892 + j*54, y = 482 - j*7;
      line(u,y,u-8,y+rand(16,39),'#5a453942',9);
      path(`M${u} ${y}q25 65 54 -7`,null,'#845f424f',6);
    }
  });
  at(917, 458, .78, () => {
    c.rotate(-.122); span(0, 0, 29, 5, 39);
    line(-36,-48,317,-48, ink, 2);
    for (let j = -34; j < 319; j += 14) box(j, -56, 3, 16, ink);
    pennant(186, -54, .71);
  });
  path('M1044 507L1162 405Q1352 380 1600 380V900H1469Q1300 528 1044 507Z', wash(411, 581, '#7b7956', '#343f42', ink));
  for (let j = 0; j < 411; j++) {
    const u = rand(1050,1450), h = rand(.38,1), v = 508 + .24*(u-1048) - rand(0,29);
    line(u,v,u+rand(3,16)*h,v-3, j%3 ? '#be895037' : '#6e4c466d',rand(.5,2));
  }
  for (let i = 0; i < 52; i++) {
    const x = rand(1100,1476);
    grove(x,478 + .28*(x-1116),rand(21,76),i%3 ? '#384741' : '#595947');
  }
  path('M1158 401Q1177 393 1209 405V421L1136 423Z','#bca177');
  for (let j = 0; j < 9; j++) box(1147 - j*1.6,403 + j * 2.7,60,1.4,'#8b694a');
  village(1244, 442, 288, 14, 18, 1.14);
  for (let i = 0; i < 31; i++) {
    const x = rand(1234, 1600);
    grove(x, 471 + .13 * (x - 1240), rand(29, 81), i % 2 ? '#283d40' : '#334444');
  }
  path('M0 329Q332 340 736 419Q788 409 888 424L932 499Q849 593 634 679H0Z', wash(393, 554, '#625237', '#d8aa65', '#526150'));
  village(458, 409, 246, 18, 15, .74);
  path('M888 424Q731 444 643 444Q675 444 736 473L626 559L668 562L770 467Q667 446 813 437L898 425Z','#f1c881');
  for (let j = 0; j < 35; j++) {
    const x = rand(644,852), y = 484 + (x - 680) * .2;
    line(x,y,x+rand(7,32),y+4,'#7b59383f',2);
  }
  for (let j = 0; j < 36; j++) {
    const x = rand(776,961);
    grove(x,414 + (x-775)*.5,rand(13,44),j%2 ? '#5a6144' : '#716a3e');
  }
  at(667, 423, .87, () => {
    poly([-26,0,-15,-78,14,-78,27,0], wall);
    poly([-26,0,-15,-78,-4,-78,-6,0], rim);
    box(-6,-21,13,21,ink);
    poly([-23,-72,0,-99,23,-72], roof);
    c.translate(0, -70); c.rotate(.52);
    for (let j = 0; j < 4; j++) {
      box(-1,-79,3,79,ink); box(-15,-76,13,59,'#967650');
      for (let k = 0; k < 7; k++) box(-14,-74 + k * 8,12,6,'#f9d494');
      c.rotate(Math.PI / 2);
    }
    oval(0,0,6,6,ink);
  });
  glow(777, 431, 246, 108, '#ffdf9596', '#ffc87200');
  path('M0 516Q284 466 701 530L953 563Q600 604 626 884H0Z', wash(481, 643, '#e9b965', '#524234'));
  stubble(b, 535, 345, 717, '#8f693c', 33);
  path('M0 462Q357 597 784 555Q1076 552 1268 751L1141 808H0Z', wash(532, 666, '#b4874d', ink));
  if (!portrait) {
    horse(b, 665, 577, .48, '#3d3940', rim, red, false);
    horse(b, 739, 574, .56, '#3d3940', rim, red, true);
    horse(b, 867, 578, .77, ink, '#f8c47e', red, false, true);
  }
  ridge(b, [0,314, 132,432, 442,515, 616,591, 822,583, 1000,617, 1217,641, 1447,551, 1600,479],
    '#132638', .29, ink, 0);
  stubble(b, 624, 415, 951, '#132638', 49);
  for (const x of [336,437,497,1422,1503,1580]) grove(x,591,rand(132,232),'#132638');
}
