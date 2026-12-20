import { bank, birds, cirrus, lake, ridge } from './horizon.js';
import { mason } from './citadels.js';

// 玄曜 · 临江。The little roofs of the ward, the outer gate and the
// timber galleries use the same corner lift but different roof pitches.
export function xuanyao(b) {
  const { at, rand, box, oval, poly, line, path, glow, wash, grove, clip } = b;
  const ink = '#142d39', tile = '#204249', bronze = '#e5bc7c', lintel = '#894534';
  const { block, windows } = mason(b, ink, '#676261', '#ce9b72', tile);
  box(0, 0, 1600, 900, wash(0, 485, '#244058', '#86a7ab', '#f8d49d', '#aac7c4'));
  glow(824, 238, 710, 340, '#ffefbf', '#f9c78e92', '#ecc28d00');
  cirrus(b, 123, 171, '#ffe6ac', -.07);
  bank(b, 352, 199, 598, 50, '#7b869340', '#ffefc5');
  bank(b, 936, 87, 823, 71, '#52708073', '#fff3c8', .09);
  ridge(b, [0,115, 400,256, 556,178, 585,158, 624,264, 675,230, 727,278, 795,246, 852,319, 887,225, 930,211, 965,149, 993,148, 1018,235, 1090,164, 1150,251, 1253,186, 1490,219, 1600,126],
    '#818b91', .55, '#ffdda7', 0, '#f9e1c2');
  glow(841, 296, 494, 235, '#fff0c6f5', '#ffe3ad00');
  ridge(b, [0,291, 315,85, 440,200, 465,169, 485,201, 513,187, 541,150, 551,144, 570,136, 578,160, 587,254, 616,311, 638,287, 728,383, 875,390, 949,320, 1187,317, 1328,248, 1368,165, 1416,158, 1450,222, 1496,103, 1580,65, 1600,117],
    '#476270', .63, '#b6b7a6', -11, '#cee6d8');
  glow(632, 278, 223, 102, '#ffdea586', '#f5dba300');
  cirrus(b, 284, 39, '#efe9c6');
  glow(1143, 264, 383, 178, '#f6daa386', '#f6daa300');
  ridge(b, [0,225, 290,346, 500,293, 592,376, 699,409, 812,379, 874,390, 1248,279, 1364,313, 1474,254, 1583,245, 1600,194],
    '#2a4952', .43, '#89978b', -17);
  birds(b, 638, 223, 7, .7, '#4d5559');

  function roof(x, y, s, hip = 54) {
    at(x, y, s, () => {
      const curve = 'M-106 -18 Q-77 -3 -44 -27 L-38 -42 L38 -42 L44 -27 Q73 -3 106 -18 Q96 -1 62 0 L-62 0 Q-96 -1 -106 -18';
      path('M-106 -18Q-98 -2 -72 7L72 7Q98 -2 106 -18Z', ink);
      path(curve, wash(-42, 0, ink, '#26535a', tile, '#122b39'));
      poly([-102,-15, -78,-13, -48,-24, -37,-41, -65,-5], '#9cb09d60');
      clip(curve, () => {
        for (let i = -24; i <= 24; i++) {
          const x = i * 1.66;
          line(x, -42, i * 3.8, 1, i % 4 === 0 ? '#e6bf825d' : '#b7e6d229', 1.2);
        }
      });
      const ends = 'M-110 -26Q-106 -7 -65 -4L65 -4 Q106 -7 110 -26';
      path(ends, null, bronze, 1.8);
      for (const sign of [-1, 1]) {
        line(0, -43, sign * hip, -43, bronze, 2.8);
        line(sign * hip, -43, sign * (hip + 5), -48, bronze, 2.4);
        line(sign * 96, -8, sign * 96, 3, bronze, .9);
        oval(sign * 96, 3, 1.8, 2.6, bronze);
      }
    });
  }
  function gallery(x, y, s, h) {
    at(x, y, s, () => {
      box(-74, -h, 148, h, wash(-h, 0, ink, '#593d31', '#302e32'));
      for (let i = -6; i <= 6; i++) {
        box(i * 11 - 2, -h, 4.5, h, lintel);
        box(i * 11 - 2, -h, .9, h, bronze);
        if (i % 2 === 0 && i !== 6) {
          box(i * 11 + 3, -h * .7, 5.5, h * .51, rand() < .45 ? '#efab53' : ink);
          box(i * 11 + 5, -h * .7, 1, h * .5, ink);
        }
      }
      for (let i = -8; i <= 8; i++) box(i * 9 - 1, -8, 2, 8, '#c99564');
      box(-75, -6, 150, 1.4, bronze);
      box(-78, -1, 156, 2.3, bronze);
      box(-74, -h, 148, h * .27, '#0c202bad');
    });
  }

  // A single tapering tower on wooded high ground, behind the curtain wall.
  block(1284, 415, 119, 78);
  for (let i = 0; i < 6; i++) {
    const s = .63 - i * .044, base = 356 - i * 36;
    gallery(1284, base, s, 41 / s);
    roof(1284, base - 29, s, i === 5 ? 5 : 43);
  }
  path('M1239 142Q1274 135 1284 99Q1294 135 1329 142L1284 129Z', tile);
  line(1284, 111, 1284, 76, ink, 2);
  for (let j = 0; j < 5; j++) oval(1284, 105 - j * 5.3, 7 - j, 1.9, bronze);
  ridge(b, [565,428, 812,405, 978,433, 1074,375, 1198,355, 1284,351, 1370,319, 1430,371, 1541,269, 1600,273],
    '#243f43', .4, '#4e6865', -33);
  glow(1290, 240, 222, 185, '#fbd89833', '#f5dba300');
  glow(850, 387, 440, 149, '#ffdda7c0', '#f5dba300');
  function ward(x, y, s) {
    at(x, y, s, () => {
      box(-71, -45, 142, 58, '#c6a17a');
      box(-28, -45, 99, 58, '#786052');
      windows(-53, -28, 114, 16, 7, false, .13);
      roof(0, -45, .94, 46);
    });
  }
  for (let row = 0; row < 3; row++) {
    for (let x = 504; x < 1630; x += rand(33, 55)) {
      const y = 424 - Math.max(x - 870, 0) * .066 + row * 26;
      if (rand() < .32) grove(x, y, rand(40, 69), '#253e40');
      else ward(x, y + rand(-16, 16), rand(.25, .52) + row * .045);
    }
  }
  for (const x of [650, 747, 852, 1222, 1336, 1432]) {
    grove(x, 475, rand(38, 77), tile);
  }
  block(1260, 507, 672, 50);
  block(1049, 507, 275, 115);
  box(908, 391, 282, 9, ink);
  box(908, 391, 282, 3, bronze);
  box(899, 492, 545, 12, ink);
  for (let i = 0; i < 8; i++) {
    const y = 397 + 7 * i;
    line(912, y, 1183, y, '#36243347', 1);
  }
  gallery(1049, 391, 1.53, 42); roof(1049, 327, 1.62, 55);
  gallery(1049, 278, .88, 32); roof(1049, 250, 1.09, 48);
  path('M1010 468V445a39 39 0 0 1 78 0V468Z', ink, '#c4a06c', 5);
  path('M1015 468V445a34 34 0 0 1 68 0V468Z', wash(412, 468, '#122532', '#714233'));
  path('M1027 460V447a19 19 0 0 1 38 0V460Z', wash(431, 463, '#896048', '#ffd995'));
  for (let j = 0; j < 5; j++) box(1019 - j * 3, 456 + j * 3, 58 + j * 6, 1.5, bronze);
  for (const x of [980, 1118]) {
    line(x, 396, x, 420, ink, 2); oval(x, 419, 8, 11, '#ba492b');
    oval(x, 419, 4, 8, '#ffae4b'); glow(x, 419, 28, 33, '#ff994799', '#fc682000');
  }
  for (const x of [659, 1208, 1286, 1374, 1464, 1550]) {
    grove(x - 53, 487, rand(38, 69), ink);
    ward(x + rand(-13, 12), rand(481, 503), rand(.55, .79));
  }
  ridge(b, [433,490, 613,459, 740,473, 773,468, 863,462, 943,481], '#425b5c', .23, '#5d766c', -28);
  glow(769, 467, 215, 118, '#ffe5a8b0', '#ffe1ac00');
  // The crown and decks follow one smooth curve. The masonry is cut
  // through, so the distant bank can be seen through each arch.
  const deck = 'M469 464Q560 462 686 420Q775 386 866 420Q953 455 1020 465';
  const bridge = deck + 'L1020 498H1004C1004 436 910 436 910 498H879C879 393 667 393 667 498H636C636 436 542 436 542 498H469Z';
  path(bridge, wash(405, 499, '#897665', '#574e49', '#263942'));
  clip(bridge, () => {
    for (let k = 0; k < 800; k++) {
      box(rand(486, 1042), rand(411, 498), rand(3, 14), rand(1, 3), rand() > .5 ? '#ffc6882e' : '#11202f42');
    }
  });
  path('M1004 498C1004 436 910 436 910 498M879 498C879 393 667 393 667 498M636 498C636 436 542 436 542 498', null, '#c49e69', 3.5);
  path(deck, null, ink, 6);
  path(deck, null, bronze, 2.5);
  at(0, -12, 1, () => path(deck, null, ink, 2));
  for (let x = 488; x <= 1020; x += 16) {
    const d = x - 775, u = Math.abs(d);
    const y = u <= 90 ? 403 + d * d / 480 : 420 + (u - 90) * .38 - ((u - 90) ** 2) * (d > 0 ? .00055 : .00083);
    box(x - 2, y - 16, 4, 19, ink); box(x - 2, y - 15, 1, 15, bronze);
    oval(x, y - 17, 2.6, 2.6, ink);
  }
  // A stone landing joins the bridge to the city wall. Mooring steps
  // descend from the parapet to the water, not through the arch.
  box(1010, 466, 179, 39, '#303f42');
  box(1008, 465, 181, 6, '#917055');
  box(1008, 465, 148, 2, '#f3c887');
  for (let j = 0; j < 7; j++) {
    box(1017, 472 + j * 4, 73 - j * 6, 2, '#192d38');
    box(1009, 474 + j * 4, 6, 1, '#9c8264');
    box(1094 - j * 4, 471 + j * 4, 34 + j * 7, 2, '#bf9c73');
  }
  ridge(b, [369,499, 439,431, 485,466, 513,472, 545,504], '#233d43', .38, '#364e4e', -19);
  ridge(b, [1122,507, 1144,487, 1285,497, 1389,456, 1519,456, 1600,392], '#1a363b', .26, '#35565a', -24);
  lake(b, 499, 802, '#557f80', ink, '#f7d39d', .48);
  function junk(x, y, s, color) {
    at(x, y, s, () => {
      oval(0, 1, 95, 4, '#12293899');
      line(-13, -2, -13, -130, ink, 3);
      line(22, -4, 22, -86, ink, 2);
      line(-65, -13, -13, -119, ink); line(54, -5, 22, -79, ink);
      const sheet = 'M-42 -115 Q12 -125 18 -89L16 -41Q-20 -33 -50 -45Q-38 -67 -42 -115';
      path(sheet, color);
      clip(sheet, () => {
        for (let j = 0; j < 7; j++) {
          const y = -113 + j * 11;
          line(-56, y - 1, 24, y + j * 2 - 3, '#592d2c', 2);
          line(-56, y, 24, y + j * 2 - 2, '#f8c77e', 1);
        }
        box(-23, -121, 2, 93, '#532e25bf');
      });
      path('M22 -78Q46 -75 49 -62L50 -31L23 -29Z', '#e8b874');
      path('M-72 -27 Q-35 -12 65 -19L52 0H-43Z', ink);
      path('M-66 -24 Q-3 -11 65 -19', null, bronze, 1.6);
      box(-9, -33, 47, 16, '#593d32'); box(-14, -35, 57, 4, ink);
      windows(-6, -29, 43, 8, 5, false, .72);
      for (let i = 0; i < 45; i++) {
        const h = rand(3, 45), u = rand(-50, 22);
        line(u, h, u + rand(5, 32), h, h < 13 ? '#19293977' : '#a644294f', 1.5);
      }
    });
  }
  junk(627, 532, .32, '#b28652');
  junk(982, 631, .98, '#a94a2c');
  birds(b, 1111, 526, 5, .68, '#fff0c3');
  ridge(b, [0,388, 315,430, 492,505, 543,562, 802,698, 924,732, 1069,719, 1255,655, 1465,534, 1600,556], ink, .47, '#13242f', -40);
  // Near bank: a trailing willow, not a frame around the whole image.
  path('M1646 732Q1431 398 1554 260Q1494 207 1383 238Q1458 197 1559 237Q1570 208 1614 193V292Q1507 336 1653 493Z', ink);
  for (let i = 0; i < 44; i++) {
    const x = rand(1389, 1600), y = 208 + (x - 1451) ** 2 / 658;
    grove(x, y + 34, rand(42, 88), ink);
    const h = rand(32, 149);
    for (let j = 4; j < h; j += 6) {
      const u = x - Math.sin(j / 58) * 19;
      poly([u, y + j, u + rand(-7, 6), y + j + 4, u - 3, y + j + 12], ink);
    }
  }
}
