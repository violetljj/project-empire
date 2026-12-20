import { bank, cirrus, ridge } from './horizon.js';
import { palm } from './citadels.js';

// 曦阳 · 悬日。The offsets between the courses expose the side faces.
// The central flight of steps widens towards the viewer, with its own
// cheek walls; it is not a stack of horizontal bands over a triangle.
function shrine(b, x, y, s, tiers, colour) {
  const { at, box, path, poly, line, rand, glow, wash } = b;
  const { sun, dark, stone, gold, red, shade, green } = colour;
  at(x, y, s, () => {
    const rise = tiers * 36;
    for (let i = 0; i < tiers; i++) {
      const base = -i * 36, width = 79 + (tiers - i) * 18;
      const a = -width - 10, h = base - 31, f = width * .55;
      poly([a,base, a+10,h, f-8,h, f,base], wash(h, base, stone, sun));
      poly([f,base, f-8,h, width+18,h+7, width+32,base+9], shade);
      for (let k = 0; k < width * .53; k++) {
        const u = rand(a + 12, f - 9), v = rand(h + 5, base - 3);
        box(u, v, rand(1.7, 5.3), rand(1.1, 2.5), rand() < .44 ? '#e1e4b453' : '#73453126');
      }
      for (let k = a + 13; k < f - 14; k += 19) {
        poly([k,base, k+6,h+7, k+8,h+7, k+2,base], '#8d533b48');
      }
      box(a+6, h, f-a-12, 4, '#704c43');
      box(a+5, h-6, f-a-10, 6, (i === 0 || i === tiers - 1) ? red : stone);
      box(a+5, h-6, f-a-10, 1.8, gold);
      poly([f-5,h-6, width+22,h+2, width+22,h+10, f-5,h+4], dark);
      line(f-4, h-6, width+21, h+2, stone, 1.5);
    }
    // Gateway, fretted parapet, two dark chambers and a painted entablature.
    at(-15, -rise, 1, () => {
      box(-61, -69, 100, 69, sun);
      poly([39,0, 39,-69, 95,-57, 95,9], shade);
      for (const u of [-44, 4]) {
        box(u,-47,23,47,dark);
        box(u+1,-47,4,47,'#855539');
      }
      for (let i = 0; i < 4; i++) box(46 + i * 12,-42 + i * 2,4,31,dark);
      box(-66, -73, 110, 19, red);
      box(-66, -73, 110, 3, gold);
      box(-66, -57, 110, 3, gold);
      box(-61, -53, 100, 3, shade);
      poly([44,-73, 99,-62, 99,-43, 44,-54], '#632f29');
      for (let j = -58; j < 43; j += 14) {
        poly([j,-63,j+5,-68,j+10,-63,j+5,-58], gold);
        box(j+4,-64.5,3,3,green);
      }
      box(-55,-84,89,11,shade);
      for (let j = -54; j < 34; j += 14) {
        box(j,-92,9,19,stone); box(j,-91,3,18,gold);
      }
      box(-56,-93,92,4,green); box(-56,-94,89,2,gold);
      path('M-33 -92V-104H-22V-111H0V-104H10V-92Z', green);
      path('M-18 -92V-105H-4V-92Z', gold);
      for (const u of [-73, 98]) {
        line(u,2,u,-58,dark,3);
        path(`M${u} -54q-17 -6 -25 6t-19 13q19 2 27 -6t17 -2Z`, red);
      }
    });
    const p = -21, lb = -127, rb = 38;
    poly([lb-7,14, p-37,-rise, p+37,-rise, rb+22,11], shade);
    poly([lb,6, p-32,-rise, p+20,-rise, rb,6], stone);
    for (let j = 0; j < tiers * 7; j++) {
      const t = j / (tiers * 7), v = -rise + (rise + 6) * t;
      const start = (1 - t) * (p - 32) + t * lb, end = (1 - t) * (p + 20) + t * rb;
      box(start, v, end - start, 3.1, j % 7 ? '#785645' : shade);
      box(start, v + 3, end - start, 1.7, sun);
    }
    for (const [u, tail] of [[p-34,lb+11], [p+21,rb-16]]) {
      poly([u,-rise, u+8,-rise, tail+15,11, tail,11], sun);
      line(u+8,-rise,tail+15,11,shade,4);
      box(tail-4,-18,27,31,shade);
      box(tail-4,-18,20,23,sun);
      box(tail-2,-16,18,9,green);
      box(tail,-12,13,2,gold);
    }
    if (s > .65) {
      for (const [u, v] of [[-61,-40], [-34,-121],[-40,-194],[-77,-90],[-99,-55]]) {
        at(u,v,.82,() => {
          box(-2,-11,4,11,dark);
          path('M-3 -3L-2 -13L3 -13L4 -2ZM-4 -20L1 -12L7 -17L4 -12L0 -10Z',red);
        });
      }
      glow(-121, -rise * .7, 161, rise, '#ffe78754', '#ffdc7e00');
    }
  });
}

// The great curved tears in broad leaves read even in a small picker.
function canopy(b, x, y, size, ink) {
  const { c, rand, at, path, poly } = b;
  at(x, y, size, () => {
    for (let j = -3; j <= 3; j++) {
      c.save(); c.rotate(.4 * j + rand(-.2,.2)); c.scale(.8,rand(.7,1.18));
      const points = [-1,0, -7,-40, -27,-90];
      for (let i = 0; i < 6; i++) {
        const u = -32 + i*i*.73, v = -103 - i * 14;
        points.push(u,v, u+rand(2,20),v+rand(1,10), u+rand(-2,4),v-3);
      }
      poly([...points, 5,-214, 16,-188, 23,-159,9,-151,25,-153,24,-135,6,-111,24,-129,4,-45], ink);
      path('M0 0L-5 -109L-2 -192L0 -105Z','#d6edb11d');
      c.restore();
    }
  });
}

export function solaris(b) {
  const { at, path, box, poly, line, c, glow, rand, grove, wash, sun } = b;
  const ink = '#112b35', light = '#ffebad';
  box(0,0,1600,900,wash(0,446,'#143d4d','#4f8a8c','#eec578','#ffefb1'));
  glow(982,275,752,543,'#ffefb9','#ffc465b9','#ffac6000');
  cirrus(b,224,155,'#fff5c7',-.045);
  bank(b,1247,233,493,113,'#34475b92','#ffc18b');
  bank(b,-190,142,971,151,'#264356b9','#ffd9a3');
  bank(b,80,181,659,77,'#434e55b5','#ffc080',.07);
  const sx = 1022, sy = 251;
  at(sx, sy, 1, () => {
    for (let j = 0; j < 74; j++) {
      const w = rand(1.4,6), d = rand(183,488);
      poly([164,-w, d,-w*4, d,w, 164,w], '#fff6aa16');
      c.rotate(Math.PI/37);
    }
  });
  sun(sx,sy,161,'#fff1b7');
  // Backlit highlands; the sun sits behind the high sanctuary.
  ridge(b, [0,217,238,245,472,339,571,279,631,246,677,210,703,219,806,310,956,388,1187,378,1368,201,1419,187,1467,221,1502,173,1600,89],
    '#5c7a74', .59, '#f5c481',0,'#ffe194');
  glow(936,310,443,213,'#ffde86ee','#ffaf6100');
  ridge(b, [0,275,228,262,423,322,486,298,564,351,609,329,778,406,835,402,1072,425,1292,324,1361,353,1432,305,1600,248],
    '#355955',.4,'#b49d68',-18);
  glow(743,389,489,171,'#f4c27dbc','#ffe7a500');
  const clay = { sun: '#fbd07d', gold: '#ffde86', dark: '#222d32', red: '#a4472c', green: '#316364',
    stone: '#d4975e', shade: '#584644' };
  at(0,0,1, () => {
    shrine(b,645,410,.37,4,clay);
    shrine(b,1370,410,.48,6,clay);
  },.68);
  ridge(b, [0,299,343,394,395,393,604,412,739,423,875,411,1003,437,1414,396,1600,320],
    '#34564a',.18,'#879459',-23);
  for (let i = 0; i < 4; i++) {
    const v = 423 + i*16;
    path(`M140 ${v}Q397 ${v-37} 610 ${v}T1160 ${v-9}L1178 ${v+35}H140Z`, '#777749');
    path(`M140 ${v+3}Q399 ${v-27} 610 ${v+4}T1160 ${v+2}`, null,'#c3af55',5);
    path(`M200 ${v+10}Q412 ${v-13} 610 ${v+10}T1160 ${v+10}`, null,'#515b40',4);
  }
  glow(720,451,189,84,'#ffe3a795','#ffd58400');
  for (let j = 0; j < 55; j++) {
    const x = rand(424,1648);
    grove(x,498,rand(21,94),'#20443f');
  }
  shrine(b,1138,524,1,8,clay);
  for (let j = 0; j < 159; j++) {
    const x = rand(503,1634);
    if (Math.abs(x - 1094) < 108) continue;
    grove(x,rand(548,585),41 + rand(6,70) * Math.min(1, Math.abs(x-1095)/359), j%3 ? '#1d423d' : '#355445');
  }
  path('M899 532L1170 532L1481 649H817Z',wash(528,649,'#e6b467','#776246',ink));
  for (let j = 0; j < 8; j++) {
    const v = 534 + j**1.5 * 3;
    box(912,v,352,1.8,'#ffdaa26a');
  }
  path('M1009 527L1048 527L902 670L736 622Z M1133 529H1149L1277 607L1196 652Z', '#66583f');
  for (let j = 0; j < 4; j++) {
    const h = 20 + 14*j, y = 550 + j*j*6;
    for (const side of [-1,1]) {
      const x = 1087 + side * (106 + j * 37), w = .18 * h;
      box(x-w,y-h,w*2.2,h,'#273b35');
      box(x-w,y-h,w*.58,h,'#9c7e4a');
      box(x-w-3,y-h,w*2.2+6,h*.14,'#335756');
      box(x-w-3,y-h,w*2.2+6,2,'#ecac5c');
    }
  }
  ridge(b, [558,533,739,497,875,518,975,569,1065,591,1131,602,1154,526,1231,537,1384,458,1600,421],
    '#203c3c',.26,'#304d40',-25);
  palm(b,819,623,183,'#1b3837',-.41); palm(b,860,605,238,'#1b3837',-.05);
  palm(b,1467,526,229,'#18373b',.16);
  for (let j = 0; j < 37; j++) {
    const x = rand(555,1420), y = 609 - Math.abs(x - 1061) * .2 + rand(-18,9);
    grove(x,y,rand(17,63),j%3 ? '#193939' : '#335449');
  }
  glow(733,394,302,182,'#e5be6444','#e8a73b00');
  ridge(b, [0,258,236,370,463,472,712,556,828,586,1075,626,1328,562,1429,508,1600,404],
    '#132e35',.37,'#162b32',-48);
  for (const [x,y,s] of [[617,590,.56],[118,552,.92],[1339,632,.86],[1284,642,.66],[1513,576,1.34]]) {
    canopy(b,x,y,s,ink);
  }
  // A scarlet macaw dives away from the temple into reflected light.
  at(724,226,.93,() => {
    c.rotate(.14);
    path('M-25 -5L-68 -46L-28 -30L-4 -9L32 -40L70 -53L54 -27L14 1L29 22L18 21L-3 5L-27 11L-79 61L-64 31L-25 1Z', '#8b3c30');
    path('M-2 -3Q23 -47 80 -54L57 -43L71 -41L48 -35L64 -33L32 -26L23 -18L0 0M-4 -4L-21 -20L-67 -46L-46 -24L-37 -26L-27 -14Z', '#2b5153');
    path('M-6 1L-30 12L-81 65L-52 45L-36 26L-18 16L1 5L14 5L15 0L8 -2Z', '#a5442c');
    path('M11 1Q26 -3 23 9L19 5L14 8Z',ink);
  });
}
