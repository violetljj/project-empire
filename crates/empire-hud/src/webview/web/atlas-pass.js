import { bank, birds, cirrus, ridge } from './horizon.js';
import { mason } from './citadels.js';
import { horse } from './ink-plains.js';

const iron = '#192b36', brass = '#f0c282', ash = '#665d59', ochre = '#c09268', port = '#8c3929';

function watch(b, x, y, scale, left) {
  const { at, box, oval, path, poly, line, wash, rand } = b;
  const { pennant } = mason(b, iron, ash, ochre, iron, port);
  at(x, y, scale, () => {
    // Batter at the foot, narrower lantern room and a timber hoarding.
    path('M-49 17L-36 -39V-169H36V-39L47 17Z', wash(-177, 1, '#1b2931', ash, '#34383b', iron));
    path('M-37 -169H-20V-44L-33 16H-49L-37 -39Z', wash(-169, 0, ash, ochre, '#664a3e'));
    path('M34 -165H18V-39L25 5H43L34 -46Z', '#13232c85');
    for (let i = 0; i < 102; i++) {
      const u = rand(-36, 29);
      box(u, -6 - 4 * Math.floor(rand(0, 39)), rand(2, 8), 3, u < -21 ? '#5a2d1f5e' : '#f1c48829');
    }
    for (const v of [-122, -55]) {
      box(-39, v, 78, 4, '#22272b'); box(-39, v, 59, 1.2, ochre);
      for (let u = -24; u <= 24; u += 24) {
        box(u - 2, v - 22, 5, 13, iron);
        box(u + 2, v - 22, 1.5, 13, u === 0 ? brass : ochre);
      }
    }
    box(-42, -195, 84, 32, iron);
    for (let u = -40; u < 40; u += 8) {
      box(u, -191, 5, 34, u < -9 ? '#775042' : '#3c3231');
      box(u, -189, 1.3, 33, u < -9 ? brass : ochre);
      box(u + 1, -186, 2.5, 10, rand() < .33 ? '#ffc274' : iron);
    }
    box(-45, -174, 90, 8, ash); box(-45, -174, 74, 1.4, brass);
    box(-45, -168, 90, 2, iron);
    // Multiple overlapping planes of slate, each finished with a rubbed gold ridge.
    const h = left ? 263 : 254;
    if (left) pennant(0, -h, .87);
    else { line(0, -h, 0, -h - 31, iron, 2); oval(0, -h - 28, 3.5, 3.5, brass); }
    poly([-53,-192, -31,-209, 0,-h, 30,-209, 53,-192], '#263342');
    poly([-53,-192, -31,-209, 0,-h, -15,-205, -31,-192], '#697073');
    poly([1,-h, 32,-207, 53,-192, 23,-192], '#0f202d');
    for (let u = -50; u < 51; u += 8) {
      path('M0 -'+ h +'L'+(u * .58)+' -208L'+u+' -192', null, u <= 0 ? '#ffdd975e' : '#82898b53', 1);
    }
    line(-32, -208, 32, -208, iron, 3); line(-32, -209, 12, -209, ochre);
    line(-54, -192, 54, -192, ochre, 1.8); line(-31, -209, 0, -h, brass, 1.7);
    oval(0, -h, 3, 4, brass);
    path('M-13 -166V-81L0 -89L13 -81V-166Z', wash(-165, -81, '#461d1d', '#a94526', '#70231c'), ochre, 1.1);
    path('M-9 -95V-162H9V-95L0 -101Z', null, '#ffc47d94', 1);
    path('M0 -145L9 -131L0 -104L-9 -131ZM0 -137L-5 -129L0 -116L5 -129Z', brass);
  });
}

function portcullis(b) {
  const { at, path, line, box, oval, glow, wash, rand } = b;
  const { block, windows } = mason(b, iron, ash, ochre, iron, port);
  // The last light from the far side is visible through the gate.
  path('M609 250L662 206L716 250Z', iron, ochre, 2);
  path('M628 242L662 215L695 242Z', ash);
  oval(662, 237, 13, 13, iron);
  oval(662, 237, 10, 10, ochre);
  path('M662 226L669 237L662 247L655 237Z', iron);
  block(658, 417, 564, 86);
  for (let x = 378; x < 943; x += 14) {
    box(x, 321, 8, 12, ash); box(x, 321, 7, 1.5, brass);
    box(x, 335, 6, 6, iron);
  }
  windows(409, 352, 504, 9, 28, true);
  block(660, 440, 203, 161);
  box(558, 257, 205, 26, iron);
  windows(591, 266, 138, 11, 11, true, .42);
  for (let x = 557; x < 764; x += 16) {
    box(x, 243, 10, 14, '#4c4848'); box(x, 243, 8, 2, brass);
    box(x, 257, 6, 27, ash); box(x, 257, 1.6, 27, ochre);
  }
  box(554, 256, 217, 2, ochre); box(556, 282, 215, 3, ochre);
  at(660, 434, 1, () => {
    path('M-56 4V-62Q-56 -102 0 -129Q56 -102 56 -62V4Z', iron, ochre, 4);
    path('M-46 2V-61Q-46 -97 0 -118Q46 -96 46 -61V2Z', '#422e2b', '#100f16', 5);
    path('M-33 3V-52Q-32 -84 4 -101Q41 -84 42 -52V3Z', wash(-99, 3, '#261d24', '#ad5b36', '#ffdf93'));
    for (let x = -39; x < 40; x += 8) {
      const h = -83 + Math.abs(x) * .46 + rand(0, 9);
      line(x, h - 18, x, h, '#231d23', 3);
    }
    path('M-9 -130L0 -139L9 -130L5 -117H-5Z', brass);
    box(-62, -64, 17, 5, ochre); box(45, -64, 17, 5, ochre);
    for (const x of [-72, 72]) {
      line(x, -32, x, -78, iron, 5);
      box(x - 7, -77, 14, 7, iron);
      oval(x, -82, 4, 8, '#f7a13b');
      glow(x, -85, 39, 52, '#ffc75dc4', '#ff631c32', '#fd421100');
      oval(x + 1, -81, 2.5, 5.5, '#fff3b5');
    }
    glow(1, -3, 97, 68, '#ffcb72a8', '#ff803300');
  });
  watch(b, 554, 438, 1.06, false);
  watch(b, 769, 439, 1.14, true);
}

function road(b) {
  const { at, path, box, wash, glow, line, poly, rand, tree } = b;
  const apron = wash(417, 434, '#362932', '#785a41');
  box(0, 417, 500, 17, apron); box(811, 417, 789, 17, apron);
  box(0, 433, 1600, 467, wash(433, 724, '#695446', '#7c684e', '#1c303c'));
  const track = 'M628 433H701C706 450 411 457 713 478S1085 566 821 727L301 695C1005 542 747 539 579 498S676 448 628 433Z';
  path(track, wash(433, 725, '#f9c578', '#a97a53', '#453d37'));
  b.clip(track, () => {
    for (let i = 0; i < 850; i++) {
      const h = rand() ** 2 * 246, x = rand(370, 987);
      box(x, h + 435, rand(3, 48), rand(.4, 2.4), rand() < .66 ? '#ffedbd35' : '#4033353e');
    }
  });
  glow(666, 431, 130, 49, '#ffd6877a', '#fcb75a00');
  // Broken patches of heather follow the inside bank and the stone apron.
  for (let i = 0; i < 230; i++) {
    const x = rand(680, 862), y = 435 + (x - 680) * .15 + rand(0, 22);
    const h = rand(1, 8);
    poly([x,y, x+rand(1,6),y-h, x+3,y], i%2 ? '#5a5036b5' : '#ffcf7980');
  }
  // Diminishing posts mark the road on both slopes.
  for (const [x,y,s] of [[606,440,.38], [526,455,.57], [744,442,.45], [700,461,.61], [848,492,.83], [907,520,1.1], [517,475,.79]]) {
    at(x, y, s, () => {
      poly([0,0,7,0,72,22], '#2b24276b');
      box(-3,-51,6,51,iron); box(-3,-51,1,43,brass);
      box(-8,-43,23,3,iron); line(0,-28,12,-41,iron,2);
      box(8,-39,6,13,brass); box(7,-27,8,2,iron);
      glow(11,-34,18,17,'#ffd068a6','#ff961600');
    });
  }
  const escarpment = b.contour([0,241, 169,321, 294,360, 396,410, 472,428, 501,451, 529,484, 644,525, 699,542, 701,558], .22);
  poly([...escarpment, 451,646, 0,719], wash(352, 620, '#223741', '#34403c', '#182a35'));
  for (let i = 0; i < 135; i++) {
    const x = rand(-100, 526), v = rand(0, 42);
    tree(x, 268 + x * .35 + v, (567 - x) * rand(.07, .5), v < 20 ? '#182f37' : '#21303a');
  }
  poly([...b.contour([810,445, 876,415, 933,382, 1087,351, 1196,221, 1314,245, 1600,99], .38),1600,790, 1093,585, 1035,530, 930,508], wash(232, 527, '#243b3b', '#1a303c'));
  for (let i = 0; i < 109; i++) {
    const x = rand(860, 1520), v = rand(0, 66);
    tree(x, 907 - x * .55 + v, (x - 818) * rand(.08,.71), v < 34 ? '#24393a' : '#1d3038');
  }
  for (let i = 0; i < 260; i++) {
    const x = rand(442, 1001), y = rand(467, 640), w = rand(3, 32) * (y - 403) / 195;
    poly([x,y, x+w*.5,y-w*.1, x+w,y+w*.04, x+w*.72,y+w*.1], '#111c2547');
  }
  for (let j = 0; j < escarpment.length - 1; j += 2) {
    const x=escarpment[j], y=escarpment[j+1];
    if (x < 506) continue;
    const h=rand(5,17);
    poly([x-4,y+4, x+1,y-h, x+2,y-h*.16, x+6,y-h*.66, x+4,y+10], '#344035');
    if (rand()<.4) line(x,y-2,x+5,y-h,'#e8b16f88',1.3);
  }
  poly([714,587,773,581,833,589,949,636,823,609,778,607], '#29233373');
  poly([855,527,901,524,972,549,919,542], '#29233373');
  glow(745, 539, 192, 120, '#ffce826b', '#ebae6700');
  for (const [x,y,s] of [[646,449,.107], [584,459,.138], [608,482,.195]]) {
    horse(b, x, y, s, '#453336', '#fcda92', '#9b3321', false);
  }
  // The riders stay in the lit bend, with space around the standard.
  horse(b, 895, 528, .40, '#3b2e2d', '#ffcc8c', '#90432b', false);
  horse(b, 754, 595, .88, '#1b2630', '#f3c98c', '#983c26', false, true);
  for (const side of [-1,1]) {
    const dx = side < 0 ? 30 : 1320;
    for (let i = 0; i < 32; i++) {
      const x = dx + rand(-289, 256), h = rand(121, 473);
      tree(x, 561 + rand(0, 160), h, '#0f212a');
    }
  }
  const verge = b.contour([0,370, 176,482, 368,492, 442,559, 629,638, 701,720, 851,693, 978,595, 1121,494, 1466,438,1600,393], .44);
  poly([...verge,1600,900,0,900], wash(402, 786, '#0d202a', '#152530'));
  for (let j = 0; j < verge.length - 1; j += 2) {
    const x = verge[j], y = verge[j+1];
    if (rand() < .08 && (x < 560 || x > 962)) tree(x, y + 11, rand(37,153), '#0f242e');
    for (let k = 0; k < 3; k++) poly([x, y+4, x+rand(1,14), y-rand(2,24), x+3,y+5], '#13232c');
  }
  glow(596, 497, 429, 181, '#ffcd7d22', '#ef9d4c00');
}

export function pass(b) {
  const { box, wash, glow, tree, rand, poly } = b;
  box(0, 0, 1600, 900, wash(0, 347, '#385775', '#e4b88e', '#fff2c2'));
  glow(467, 232, 627, 340, '#fffbd7', '#ffc87587', '#fac78a00');
  cirrus(b, 130, 112, '#fff6d2', -.045);
  bank(b, 638, 105, 678, 107, '#3d57739e', '#ffdc9e', -.12);
  ridge(b, [0,227, 117,172, 253,222, 420,130, 474,203, 585,149, 619,211, 844,184, 971,82, 1028,74, 1340,236, 1515,142, 1600,226], '#8e7a71', .94, '#efdca9', 0, '#fff8cd');
  b.sun(431, 221, 44);
  ridge(b, [0,82, 85,145, 156,118, 291,279, 419,265, 556,317, 746,302, 891,245, 1112,186, 1263,89, 1600,23],
    '#435364', .49, '#a49a83', 14, '#f5c587');
  ridge(b, [0,276, 202,293, 287,327, 388,296, 557,364, 652,315, 802,338, 920,293, 1015,250, 1224,158, 1600,37],
    '#344654', .42, '#87836b', 31);
  glow(404, 254, 526, 282, '#ffdb9b96', '#ffe5ab00');
  for (let i = 0; i < 13; i++) {
    const x = rand(300, 532);
    poly([x,187, x+rand(8,32),184, x+327,504, x+225,497], wash(190, 471, '#fff8c226', '#fffed200'));
  }
  for (let i = 0; i < 141; i++) {
    const x = rand(80, 1370);
    tree(x, 412 - Math.abs(x - 667) * .17, rand(31, 83), '#3a4b4a');
  }
  birds(b, 298, 169, 6, .62, '#352f35');
  portcullis(b);
  road(b);
}
