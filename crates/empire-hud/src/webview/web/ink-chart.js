import { bank, lake, ridge, stars } from './horizon.js';
import { mason } from './citadels.js';

// An undecided realm has no army or architecture of its own. A traveller
// stands above an unknown strait and consults the stars. The light is
// the north star of a partly faded celestial chart, not a ninth emblem.
function chart(b, x, y) {
  const { c, at, box, oval, path, line, glow } = b;
  const gold = '#ffe4ad';
  at(x,y,1,() => {
    const ring = (r,l,tint) => {
      c.beginPath(); c.arc(0,0,r,0,Math.PI*2); c.strokeStyle = tint;
      c.lineWidth = l; c.stroke();
    };
    ring(201,.9,'#ffeaad99');
    ring(206,1.2,'#ffe8a755'); ring(151,1.1,'#ffdc8b44');
    ring(45,.9,'#ffeab789');
    for (let j = 0; j < 120; j++) {
      const h = j%15 ? j%5 ? 6 : 14 : 23;
      box(-.7,-201,1.4,h,'#ffdf8a91');
      if (j%15 === 0) {
        path('M0 -211L4 -217L0 -224L-4 -217Z','#ffe5aebf');
        path('M0 -39L0 -159',null,'#ffefa95d',1.1);
      }
      c.rotate(Math.PI / 60);
    }
    c.save(); c.rotate(-.29);
    for (let j = 0; j < 8; j++) {
      path('M0 -21Q-53 -54 -94 -31T-168 1Q-41 -13 -32 13',null,'#f5df973c',1);
      c.rotate(Math.PI / 4);
    }
    c.restore();
    for (const led of [[-173,54,-97,77,-14,5,50,-83,147,-104,119,-154],
      [-146,-94,-89,-148,-69,-105,-124,-61,-146,-94], [169,43,115,104,123,136,58,158]]) {
      for (let j = 0; j < led.length; j += 2) {
        const u = led[j], v = led[j + 1];
        if (j) line(led[j-2],led[j-1],u,v,'#ffe8ad80',1);
        glow(u,v,14,14,'#ffec8f6b','#ffefa600');
        oval(u,v,j%4 ? 3 : 2,j%4 ? 3 : 2,gold);
      }
    }
    glow(0,0,138,138,'#fff9cecb','#ffdd8473','#ffffb300');
    for (let j = 0; j < 4; j++) {
      path('M0 2L-9 -10L0 -63L9 -10Z',gold);
      path('M0 4L0 -63L9 -10Z','#fffcd8');
      path('M0 -8L-27 -27L-8 0Z','#fffccf');
      c.rotate(Math.PI/2);
    }
    oval(0,0,9,9,'#ffffff');
  });
}

function traveller(b) {
  const { at, line, path, box, glow, oval } = b;
  const ink = '#111e31', edge = '#efbc72';
  at(1107,592,1.02,() => {
    path('M-17 -48L-26 -7L-36 -4L-38 1H-22L-1 -39L17 -29L24 0L39 2L42 -4L32 -8L29 -44L4 -83Z',ink);
    line(-26,-35,-32,-9,edge,2);
    line(-42,-7,-57,-106,ink,4);
    path('M-27 -100L-32 -72L-53 -80L-54 -90L-44 -85L-32 -112L-10 -120Z',ink);
    path('M-19 -112Q-30 -122 -26 -129L-12 -150Q16 -145 9 -116Q77 -96 91 -73L72 -80Q102 -42 140 -51Q124 -29 90 -26L103 -19Q73 -12 58 -21Q23 -43 -15 -32L-38 -41Q-12 -77 -19 -112',ink);
    path('M-34 -43Q-5 -86 -22 -119L-10 -140L-10 -98L-4 -111Q4 -84 -25 -43Z','#405269');
    path('M-21 -114Q36 -100 65 -67Q21 -88 -17 -97Z','#914338');
    path('M-24 -112Q11 -119 40 -98Q81 -67 107 -75Q88 -57 50 -82Q24 -107 -24 -109Z','#b15038');
    path('M-34 -43Q-7 -88 -28 -121Q-34 -127 -12 -150Q2 -149 10 -133M-48 -79L-42 -90L-21 -110',null,edge,2);
    line(-56,-111,-69,-95,ink,2); box(-76,-95,15,24,ink);
    box(-73,-92,9,15,'#ffd483');
    oval(-69,-96,7,3,ink);
    glow(-68,-84,33,38,'#ffb73ba4','#ff812300');
  });
}

export function voyage(b) {
  const { box, glow, poly, wash, at, path, rand, line, tree } = b;
  const ink = '#142337', glowInk = '#ffcd81';
  const { keep } = mason(b,ink,'#54405b','#b0827a','#23304b');
  box(0,0,1600,900,wash(0,442,'#081730','#143256','#405475','#a3717d','#ffbe76'));
  glow(931,443,645,332,'#ffd48d9e','#bd6b7e63','#aa5d8400');
  for (let j = 0; j < 157; j++) {
    const u = rand(36,1298), v = 456 - u*.4 + rand(-125,125);
    glow(u,v,rand(29,113),rand(17,86),'#c3cff20d','#b4c2f000');
  }
  stars(b,1600,402,1007,'#fff8dc');
  chart(b,933,248);
  bank(b,-90,269,788,205,'#173158c4','#ffdb98',.1);
  bank(b,1108,327,691,151,'#252c4ccf','#e3c690',-.13);
  bank(b,549,380,419,44,'#7e5377aa','#ffc981',.04);
  ridge(b,[0,237,187,307,282,298,458,371,566,344,612,312,648,340,672,321,831,430,899,401,1109,443,1210,363,1248,368,1361,291,1406,349,1457,252,1600,186],
    '#3f4062',.63,'#e4a275',0,'#ffae84');
  ridge(b,[0,217,364,331,610,445,711,454,849,477,913,494,1082,456,1171,385,1230,403,1312,299,1456,244,1600,180],
    '#202e4b',.34,'#523a50',16);
  glow(850,453,340,107,'#ffbe7bad','#ff947100');
  // A distant watch fire and scattered harbour lights.
  keep(634,460,.4,121);
  glow(634,407,42,58,'#ffbd729c','#ff9a4b00');
  for (let j = 0; j < 153; j++) {
    const u = rand(507,727), v = rand(450,456) - (u-661)**2*.0008;
    box(u,v,rand(1,4),rand(.6,3),j%5 ? '#ffbc70bb' : ink);
  }
  lake(b,458,914,'#41516f',ink,'#fec27e',.61);
  for (const [x,y,s] of [[715,502,.35],[769,481,.19],[998,498,.23],[951,542,.56]]) {
    at(x,y,s,() => {
      path('M-52 -20Q0 -4 47 -22L22 1H-21Z',ink);
      path('M-1 -99Q17 -75 36 -26L-1 -27Z M-8 -89Q-40 -68 -37 -30L-8 -25Z','#ffe6ac');
      box(-6,-101,4,92,ink);
      path('M-3 -101Q6 -107 29 -100L-3 -96Z','#863e3a');
      for (let j = 0; j < 21; j++) {
        const u = rand(-28,23), v = rand(3,49);
        line(u,v,u+rand(4,16),v,j%4 ? '#ffe8ae6d' : ink,2);
      }
    });
  }
  path('M1600 407L1300 504L1217 552L1061 594L1007 595L1000 627L1049 641L967 653L1028 688L1225 775L1600 792Z',ink);
  poly([1004,606,1198,556,1229,562,1087,587,1059,620,1044,600], '#854840');
  traveller(b);
  for (const [x,h] of [[422,244],[535,197],[646,131],[1371,212],[1487,359],[1576,416]]) tree(x,641,h,ink);
  ridge(b,[0,332,211,456,416,463,468,517,620,583,768,640,1011,700,1289,566,1486,451,1600,386],ink,.4,'#16293b',34);
  glow(1058,592,56,24,glowInk+'33',glowInk+'00');
}
