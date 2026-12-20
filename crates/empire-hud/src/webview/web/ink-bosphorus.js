import { bank, birds, cirrus, lake, ridge } from './horizon.js';
import { mason } from './citadels.js';

// 紫宸 · 内海。The indigo, marble and madder repeat from the apse's
// windows down to the sea gate and the imperial pennants.
function church(b, x, y, scale, colour) {
  const { at, box, oval, path, wash, clip, line, poly, rand } = b;
  const { ink, stone, rim, roof, gold } = colour;
  const { block, windows } = mason(b, ink, stone, rim, roof);
  function apse(x, y, s) {
    at(x,y,s,() => {
      block(0,0,185,134);
      windows(-84,-100,160,52,9,true,.14);
      for (let j = -80; j <= 81; j += 20) {
        box(j - 1,-111,4,74,stone); box(j-2,-112,1.4,77,rim);
        box(j-3,-113,7,4,rim); box(j-3,-39,7,3,rim);
      }
      box(-92,-45,184,3,rim);
      box(-92,-42,184,4,roof);
      box(-101,-134,202,15,roof);
      box(-101,-125,201,3,rim);
      box(-101,-134,202,2.5,gold);
      for (let j = -98; j < 100; j += 9) box(j,-131,3.5,4,gold);
      const vault = 'M-94 -135C-84 -232 84 -232 94 -135Z';
      path(vault,wash(-206,-135,'#d8935f','#ba5d42','#69404b'));
      clip(vault,() => {
        path('M-97 -133Q-87 -207 -5 -205Q-53 -201 -49 -132Z','#ffcf7bb3');
        path('M4 -205Q47 -198 54 -124H110L124 -210Z','#563f528a');
        for (let j = -82; j < 85; j += 14) {
          path(`M0 -207Q${j} -193 ${j} -134`,null,'#622f3e',2.3);
          path(`M0 -207Q${j-2} -192 ${j-2} -134`,null,'#ebac67',1.7);
        }
        for (let k = 0; k < 171; k++) {
          const u = rand(-94,93), v = rand(-203,-133);
          box(u,v,rand(1,5),rand(.6,2.7),'#fbb97631');
        }
      });
      path('M-94 -135C-87 -229 84 -232 94 -135',null,gold,2);
      box(-7,-213,14,7,stone); box(-5,-217,10,5,gold);
      box(-1.5,-247,3,32,'#7f523c'); box(-10,-238,20,3,'#7f523c');
      box(-2,-248,1.4,29,gold); box(-10,-239,21,1.8,gold);
      oval(0,-217,4,3,gold);
    });
  }
  at(x,y,scale,() => {
    apse(-99,-32,.68); apse(112,-23,.72);
    apse(6,-96,1.11);
    box(-112,-126,233,73,stone);
    poly([-151,-89,-87,-134,88,-134,147,-89],roof);
    line(-86,-134,89,-134,rim,4);
    apse(4,-17,.91);
    apse(-92,-8,.55); apse(87,-11,.61);
    for (const u of [-144,129]) {
      block(u,0,39,166);
      windows(u-18,-154,36,31,3,true,.2);
      box(u-23,-172,46,8,roof); box(u-21,-169,42,2,gold);
      path(`M${u-20} -172q2 -32 20 -39q19 9 20 39Z`,roof,gold,1.7);
      line(u,-210,u,-222,gold,2.4);
    }
  });
}

function seawall(b, x, y, s, length, flag, colour) {
  const { at, box, path, line, poly, rand } = b;
  const { ink, stone, rim, roof, gold, cloth } = colour;
  const { block, windows } = mason(b,ink,stone,rim,roof);
  at(x,y,s,() => {
    const n = Math.round(length / 44);
    block(length*.5,0,length,79);
    for (let i = 0; i < n; i++) {
      const u = i*length/n;
      box(u,-82,20,10,stone);
      box(u,-86,19,5,rim);
      box(u,-102,19,16,stone); box(u,-104,19,3,rim);
      box(u+19,-82,15,7,roof);
      box(u+22,-87,11,8,stone);
      box(u+20,-92,15,5,rim);
      box(u+13,-61,4,17,ink);
      for (let j = 0; j < 4; j++) box(u+rand(-2,21), -rand(13,47),rand(3,12),2, '#ffde9b58');
    }
    box(0,-71,length,6,roof); box(0,-69,length,2.5,rim);
    box(0,-36,length,4,roof); box(0,-32,length,3,rim);
    for (const p of [-12,length]) {
      const h = 159;
      block(p,3,75,h);
      for (let j = 0; j < 5; j++) {
        const d = p + j*18 - 43;
        box(d,-178,14,21,stone); box(d,-180,14,4,rim);
        box(d,-165,18,7,roof); box(d,-158,15,13,ink);
        box(d,-158,11,13,stone); box(d,-156,5,9,rim);
      }
      windows(p-34,-127,65,20,5,true,.09);
      for (const v of [-100,-37]) {
        box(p-38,v,76,7,roof); box(p-38,v,67,3,rim);
      }
      poly([p-38,-33,p-53,0,p+50,0,p+38,-33],stone);
      poly([p-38,-33,p-53,0,p-28,0,p-23,-33],rim);
      if (!flag) continue;
      at(p, -99, 1, () => {
        line(-23,0,23,0,gold,4);
        path('M-18 1V64L0 78L18 64V1Z',cloth,gold,1.7);
        path('M0 15L12 36L0 57L-12 36ZM0 25L-6 36L0 47L6 36Z',gold);
        box(-4,33,8,7,gold);
      });
    }
  });
}

function lateen(b, x, y, s, mast) {
  const { at, line, path, box, oval } = b;
  at(x,y,s,() => {
    const dark = '#222437', trim = '#ecae62';
    oval(0,1,101,7,'#19274083');
    line(-73,-45,64,-168,dark,4);
    box(8,-134,4,128,dark);
    line(-66,-49,-78,-19,dark,1.5); line(61,-167,81,-26,dark,1.6);
    path('M-69 -42Q-15 -88 57 -156Q74 -101 50 -53Q26 -38 -69 -42Z','#e1c293');
    path('M-63 -42Q24 -78 57 -156Q62 -109 15 -65Q-9 -43 -63 -42', '#fff0bd');
    path('M-35 -69L-9 -89L14 -89Q13 -72 -12 -45L-35 -44Q-3 -79 -35 -69Z',mast);
    path('M64 -164q-15 -11 -51 -5q28 -20 53 -5Z',mast);
    path('M-98 -40Q-55 -22 93 -32L84 -7L57 0H-53Z',dark);
    path('M-90 -35Q-39 -18 93 -29M-64 -10L62 -10',null,trim,3);
    for (let j = -6; j <= 7; j++) line(j*10-5,-18,j*10+10,7,dark,1.4);
  });
}

export function aurelian(b) {
  const { at, box, path, poly, line, wash, glow, rand, grove, oval } = b;
  const colour = { ink:'#252838', stone:'#bf886c', rim:'#ffe1a8', roof:'#95493e', gold:'#ffc668', cloth:'#6e3041' };
  const { ink, stone, rim, roof, cloth } = colour;
  const { village, pennant } = mason(b,ink,stone,rim,roof,cloth);
  box(0,0,1600,900,wash(0,424,'#3c4d71','#a6b1c2','#eed1b9','#ffdc9d'));
  cirrus(b,104,97,'#f6d3c3',.11);
  bank(b,925,132,908,146,'#514760ab','#fff4cb',-.06);
  bank(b,-96,217,984,204,'#626683d7','#ffdeab',-.086);
  glow(837,182,433,248,'#fff4c6e5','#fff1bf00');
  ridge(b,[0,172,143,220,325,243,467,211,599,305,733,328,882,258,1010,353,1330,196,1495,168,1600,91],
    '#716376',.78,'#e6a887',0,'#fee7c3');
  ridge(b,[0,244,178,285,363,302,492,328,591,322,718,369,1001,308,1229,314,1381,250,1600,213],
    '#634d65',.37,'#e69e6a',-12);
  birds(b,601,248,9,.81,'#654554');
  glow(781,322,275,175,'#fff3ccbf','#ffefbe00');
  village(492,382,626,-19,47,.71);
  seawall(b,626,400,.46,797,false,colour);
  lake(b,399,714,'#467782','#253c53','#ffefc6',.4);
  for (const [x,y,s] of [[588,447,.34],[749,421,.23],[704,517,.82]]) lateen(b,x,y,s,cloth);
  for (let i = 0; i < 55; i++) {
    const x = rand(631,799), v = rand(518,593);
    line(x,v,x+rand(7,43),v,'#3423394c',1.5);
  }
  // A hillside suburb and olives instead of a mirrored second church.
  ridge(b,[1283,395,1350,283,1520,223,1600,182],'#6d5552',.4,'#59444a',-14);
  village(876,387,785,-152,49,1.06);
  village(1322,341,402,-119,23,1.08);
  for (let i = 0; i < 43; i++) {
    const x = rand(1325,1617);
    const y = 310 + rand(-16,26) - (x - 1330)*.2;
    grove(x,y,rand(18,45),i%2 ? '#50504a' : '#655745');
  }
  glow(1450,286,225,150,'#ffba643f','#fdbd7500');
  church(b,1124,380,.92,colour);
  village(934,378,646,-27,39,1.18);
  seawall(b,893,431,.69,521,false,colour);
  pennant(885,310,.86); pennant(1251,312,.79);
  ridge(b,[803,484,846,425,966,412,1155,425,1204,417,1339,376,1559,355,1600,367],
    '#38354a',.22,'#514045',-12);
  for (const [x,h] of [[904,93],[961,74],[989,107],[1027,86],[1084,70],[1148,58],[1183,86],[1489,107],[1548,118]]) {
    oval(x,423 - h*.55, h*.098,h*.6, '#344144');
  }
  seawall(b,1048,526,1.06,419,true,colour);
  at(1286,509,1,() => {
    box(-90,-122,180,127,stone);
    box(-91,-146,182,31,ink); box(-89,-144,178,26,rim);
    for (let j = -8; j < 9; j++) {
      const u = j*10;
      box(u-3,-142,6,18,cloth);
      poly([u-5,-133,u,-139,u+5,-133,u,-127],rim);
    }
    path('M-74 20V-44A74 74 0 0 1 74 -44V20Z',ink,rim,7);
    path('M-54 20V-43A54 54 0 0 1 54 -43V20Z','#60434a','#884431',11);
    path('M-49 17V-42A49 49 0 0 1 49 -42V17Z',wash(-77,12,'#30283b','#ffb468'));
    for (let i = 0; i < 14; i++) {
      const a = Math.PI*i/13;
      line(Math.cos(a)*57,-44-Math.sin(a)*57,Math.cos(a)*69,-44-Math.sin(a)*69,rim,2.8);
    }
    glow(2,-12,59,76,'#ffd18266','#ffbe6f00');
  });
  pennant(1035,345,1.14); pennant(1491,345,1.14);
  path('M812 509L983 466L1038 544L1212 529L1459 515L1600 511V863H635Z',wash(496,704,'#9e6444','#5c4951',ink));
  ridge(b,[739,619,785,562,830,529,929,512,1051,543,1188,521,1250,579,1389,536,1600,499],
    '#454540',.42,'#453f42',-13);
  path('M1245 516L1330 516Q1218 585 1504 658H796Q1124 593 1245 516Z',wash(506,652,'#f1ad68','#5d4242'));
  for (let i = 0; i < 73; i++) {
    const x = rand(1078,1404), y = rand(536,637);
    box(x,y,rand(3,31),rand(.56,2.8),'#ffd59538');
  }
  for (const [x,y,h] of [[834,538,144],[955,538,191],[911,558,103],[1424,576,123],[1585,573,231]]) {
    oval(x,y-h*.54,h*.084,h*.54,ink);
    line(x,y,x,y-h,ink,4);
  }
  for (let i = 0; i < 107; i++) {
    const x = rand(796,1600);
    if (1124 < x && x < 1365) continue;
    const y = 501 + Math.abs(x-993)*.23 + rand(-12,37);
    grove(x,y,rand(29,94),i%4 ? '#2c3440' : '#525143');
  }
  birds(b,768,359,5,1.19,'#fff0c8');
  // A couple of approaching merchants for scale beneath the vault.
  at(1270,529,1,() => {
    for (const [u,v,s] of [[0,0,1],[13,-6,.85],[-30,9,1.24]]) {
      at(u,v,s,() => {
        oval(0,-20,3.5,4,ink);
        poly([-4,-17,3,-17,7,-2,-7,-2],ink);
        line(-2,-4,-4,0,ink,2); line(2,-4,5,0,ink,2);
        box(-4,-16,1,7,rim);
        poly([-6,0,4,0,-18,17], '#60444783');
      });
    }
  });
  ridge(b,[0,319,232,328,373,307,432,328,508,414,605,519,744,589],ink,.25,'#242c3b',-21);
  ridge(b,[0,288,146,348,342,482,639,561,790,614,1131,685,1404,638,1600,530],ink,.27,'#212d39',-48);
}
