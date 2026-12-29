import { bank, lake, ridge, stars } from './horizon.js';
import { mason } from './citadels.js';

// 赤铁 · 夜作。A water-driven bellows, a mason's kiln and timber sheds.
// The open hearth and its sparks are the only bright light in the valley.
function wheel(b, x, y) {
  const { at, c, path, line, box, oval, rand } = b;
  const wood = '#3a2729', edge = '#c37c47';
  at(x,y,1,() => {
    const hoop = (r,w,tint) => {
      c.beginPath(); c.arc(0,0,r,0,Math.PI*2);
      c.strokeStyle = tint; c.lineWidth = w; c.stroke();
    };
    function spokes(ink) {
      hoop(109,13,ink); hoop(105,2,edge);
      for (let j = 0; j < 16; j++) {
        box(-5,-111,11,115,ink); box(-5,-111,2,115,edge);
        oval(0,-107,2.6,2.6,edge);
        c.rotate(Math.PI/8);
      }
      hoop(58,7,ink); hoop(59,1,edge);
      box(-12,-12,24,24,ink);
    }
    at(29,-5,1,() => spokes('#271e25'));
    for (let j = 0; j < 36; j++) {
      c.save(); c.rotate(Math.PI * j / 18);
      const u = 29*Math.cos(j*Math.PI/18), v = -29*Math.sin(j*Math.PI/18);
      path(`M-3 -124l${u+7} ${v-5}v13l${-u-7} ${5-v}Z`,wood,edge,.8);
      c.restore();
    }
    spokes('#251d24');
    oval(0,0,22,22,'#80513d'); oval(0,0,17,17,wood);
    oval(0,0,8,8,edge);
    path('M-74 143L-12 10H7L67 140H46L-5 29L-55 145Z',wood);
    line(-9,18,-65,139,edge,2); line(8,12,60,137,edge,2);
    box(-47,87,89,7,wood);
    box(-24,12,52,4,edge);
    for (let k = 0; k < 100; k++) {
      const x = rand(-159,126), y = 123 - rand(0,54) * Math.abs(x) / 140;
      line(x,y,x+4,y+rand(1,6),'#e8edec85',1.6);
    }
  });
}

function smith(b, x, y) {
  const { at, path, line, oval, box, glow, rand } = b;
  const ink = '#241d27', edge = '#ffcb68';
  at(x,y,1,() => {
    // The billet, hammer and anvil are grounded at the same height.
    path('M-87 -2L-84 -38L-38 -39L-34 1Z','#37202a');
    path('M-119 -74H-37L-26 -65Q-47 -62 -50 -51L-42 -43H-25V-35H-94V-41L-81 -45L-77 -59Q-99 -57 -119 -74Z',ink);
    line(-111,-72,-37,-72,edge,2);
    box(-73,-78,43,5,'#ffd45e');
    line(-57,-78,2,-93,ink,3); line(-57,-78,-4,-88,ink,2);
    path('M4 -108L-11 -94L-10 -84L13 -84L5 -54L-2 -20L-12 -4L4 -4L13 -9L28 -40L45 -58L62 -46L74 -14L67 -6L88 -5L86 -22L76 -61L57 -82L50 -112Q47 -134 25 -136L10 -133Q1 -125 4 -108Z',ink);
    path('M13 -98Q0 -83 -34 -86L-40 -94L-34 -101L-29 -98L-9 -103L5 -123M29 -112Q53 -122 45 -151Q38 -165 3 -174L-6 -187L-14 -182L-12 -168L-1 -165L32 -148L23 -122Z',ink);
    path('M4 -130L-4 -138L-2 -145L-10 -143L0 -156Q13 -161 20 -145L17 -134L30 -129Z',ink);
    path('M-4 -145L-6 -133L2 -126L4 -133',ink);
    path('M-9 -143L1 -156L10 -153M-34 -98L-11 -101L1 -112M-12 -174L-8 -168L23 -153',null,edge,2);
    path('M5 -114L12 -109L32 -120L25 -99L39 -79L32 -64L39 -84L24 -88L5 -75Z','#693527');
    path('M28 -127Q28 -114 9 -114M3 -83L35 -90L53 -88',null,'#c1763c',2.5);
    line(2,-166,-46,-218,ink,6);
    path('M-66 -207L-42 -232L-26 -217L-49 -193Z',ink);
    line(-65,-206,-42,-229,edge,1.7);
    line(-52,-99,-14,-100,'#f6ab53',1.5);
    glow(-66,-78,71,49,'#ffb22d8f','#ff641100');
    for (let j = 0; j < 49; j++) {
      const v = rand(-1,1), d = rand(6,65);
      const x = -63 + d * v, y = -78 - rand(.3,1.5)*d;
      line(x,y,x-5*v,y+rand(1,8),'#fff5ba',rand(1,2.2));
    }
    oval(-60,-78,12,4,'#fff7a8');
  });
}

export function ironforge(b, portrait = false) {
  const { at, c, path, poly, oval, glow, clip, line, box, rand, tree, wash } = b;
  const ink = '#142638', slate = '#273546', wood = '#31222b', coal = '#472b2b', edge = '#b36136';
  const { village, windows } = mason(b,ink,'#403542','#945646','#172437');
  box(0,0,1600,900,wash(0,429,'#0e2035','#25425b','#906270','#ed9760'));
  stars(b,1600,312,317,'#e6ecd7');
  bank(b,-146,179,825,124,'#28374d','#e8afa4',.032);
  ridge(b,[0,210,372,265,453,198,509,221,631,161,703,109,866,223,1020,171,1124,230,1600,83],
    '#334464',1.01,'#c68668',0,'#a0b6ba');
  glow(846,317,414,141,'#f7987357','#f4945400');
  ridge(b,[0,145,286,81,440,206,555,244,630,324,785,363,886,351,948,284,1165,276,1300,141,1600,67],
    '#1b2f46',.48,'#8c5250',28);
  ridge(b,[0,170,343,278,549,339,683,410,828,423,919,364,1167,341,1324,318,1600,228],
    ink,.44,'#38354a',37);
  village(448,441,506,-14,23,1.17);
  for (let j = 0; j < 44; j++) tree(rand(433,740),473,rand(19,92),ink);
  glow(632,439,155,83,'#ff8e4059','#ef5b3100');
  function mill(x,y,s) {
    at(x,y,s,() => {
      box(-65,-90,161,89,'#8c4c36');
      box(-64,-90,87,89,'#b3623f');
      poly([-72,-93,-22,-160,121,-160,177,-93],slate);
      poly([-70,-91,-22,-152,28,-91],'#844636');
      for (let i=-43;i<115;i+=49) {
        box(i,-91,8,89,wood);
        line(i,-85,i+49,-50,wood,4);
        line(i,-15,i+49,-50,wood,4);
      }
      box(-64,-51,160,8,wood);
      line(-79,-81,-23,-162,ink,9); line(-27,-164,33,-87,ink,9);
      line(-21,-159,121,-159,'#e99050',2);
      for (let i=-162;i<-88;i+=8) {
        const u = (i + 162)*.76;
        line(-18 + u,i,121 + u,i,'#172c40',2);
      }
      windows(-45,-79,110,17,8,false,.86);
      windows(-46,-28,86,29,6,true,.75);
      glow(-26,-51,121,78,'#fd742d57','#ff720000');
      box(68,-205,26,58,wood); box(68,-205,7,58,'#a34d2c');
      box(63,-206,36,8,ink);
    });
  }
  mill(641,429,.57); mill(877,464,1.11);
  for (let j = 0; j < 2; j++) {
    const u = 713 + j*94;
    poly([u-35,397,u-13,196+j*27,u+13,196+j*27,u+36,397],ink);
    poly([u-35,397,u-13,196+j*27,u-7,196+j*27,u-18,397],'#97543e');
    for (let k = 0; k < 79; k++) {
      const h = rand(204+j*27,343);
      box(u+rand(-11,8),h,rand(3,10),rand(1,4),'#d0876451');
    }
    box(u-17,193+j*27,36,9,ink);
    box(u-16,197+j*27,35,2,edge);
    glow(u,193+j*27,56,88,'#ff743990','#f5562c00');
    for (let k = 0; k < 23; k++) {
      const v = k*6;
      oval(u - .71*v + rand(-10,7), 194+j*27-v,13+k*2,12+k,'#2d293321');
    }
  }
  mill(941,462,.72);
  // Head race and the roofed cut-out through the smithy.
  path('M309 400L928 319V340L309 420Z',wood);
  path('M309 400L928 319',null,'#97c4c2',3);
  for (const u of [490,554,602,656,727,802,912]) {
    const v = 393 - (u-523)*.13;
    box(u,v,7,520-v,wood); line(u,v+46,u+49,v-9,wood,5);
  }
  path('M927 493V278L1174 129L1449 91L1600 161V637Z',wood);
  for (let i=0;i<20;i++) {
    const x = 1278+i*17;
    box(x,211,1.6,350,'#95573864');
    box(x+3,244,5.6,270,'#17192d75');
    line(x,259,x+rand(-4,6),380,'#8d583445',1.2);
  }
  poly([895,267,1165,106,1432,60,1597,63,1377,203],slate);
  poly([898,263,1168,111,1301,254],'#82422e');
  for (let j = 0; j < 10; j++) box(942+36*j,235,4,240,wood);
  poly([1166,98,1432,60,1600,212,1310,244],slate);
  for (let i=0; i<18; i++) {
    const t = i/18;
    line(1166+144*t,98+146*t,1432+168*t,60+152*t,ink,2);
    line(1166+144*t,100+146*t,1432+168*t,62+152*t,'#b2734c6d',1);
  }
  path('M874 278L1166 98L1310 244L1600 218',null,ink,23);
  path('M867 269L1165 89L1318 232L1600 211',null,'#97543b',4);
  line(1165,112,1165,273,wood,13);
  line(950,237,1361,237,wood,14);
  line(1094,153,1176,233,wood,8);
  line(1246,185,1213,235,wood,8);
  box(1121,164,87,59,ink); windows(1123,179,81,33,5,true,.89);
  box(1112,220,109,6,wood);
  box(1112,221,111,2,edge);
  glow(1169,197,117,76,'#ff7c2c85','#ff611800');

  const kiln = 'M1002 560V366L1101 294H1330L1440 366V569Z';
  path(kiln,wash(294,504,'#371e2a','#793023','#f26926'));
  clip(kiln,() => {
    for (let j = 0; j < 690; j++) {
      const x = rand(990,1440), v = Math.floor(rand(299,566)/11)*11;
      box(x,v,rand(5,25),rand(6,10),j%4 ? '#63252264' : '#ff813c41');
    }
  });
  path('M1099 508V436A113 113 0 0 1 1325 436V508Z',wash(311,510,'#612b28','#e14f21','#ffaf3c'),edge,9);
  for (let j=0;j<27;j++) {
    const a = Math.PI*j/26;
    const dx = Math.cos(a), dy = Math.sin(a);
    line(1212+117*dx,436-117*dy,1212+142*dx,436-142*dy,j%3 ? '#a44428' : '#9e3722',9);
  }
  glow(1209,442,288,198,'#ffef98','#fe7429a3','#ff5e1700');
  for (let j = 0; j < 53; j++) {
    const x = rand(1101,1323), v = 500 - rand(5,87)*(1-Math.abs(x-1211)/111);
    poly([x-7,510,x,v,x+17,510],j%3 ? '#ffcb4c8b' : '#fff0a784');
  }
  path('M976 507L1387 499L1599 576V681L835 642Z',wash(498,600,'#ea752c','#7e3d27',wood));
  for (const x of [996,1391,1555]) {
    box(x-17,244,32,337,ink); box(x-11,244,24,315,wood);
    line(x,284,x + (x>1300?-81:88),242,wood,18);
    box(x-17,476,33,9,ink); box(x-23,514,47,41,ink);
    line(x-16,273,x-16,512,'#ce572b',2);
  }
  path('M1153 266H1304L1348 231H1364L1316 285H1045L992 236H1019L1051 266Z',wood);
  box(966,257,639,11,ink); box(966,267,624,2,edge);
  for (let i=0;i<28;i++) {
    const x=rand(1008,1567);
    box(x,rand(259,265),rand(3,27),1.2,'#ad573a73');
  }
  for (const [x,y] of [[1056,286],[1135,278],[1301,266],[1352,270]]) {
    for (let v=y;v<y+rand(19,87);v+=8) {
      oval(x,v,3,6,ink); oval(x,v,1.3,2.9,coal);
    }
  }
  // The mill stream gathers the light from the workshops above.
  c.save(); c.beginPath(); c.rect(0,0,1002,900); c.clip();
  lake(b,506,828,'#3e5061',ink,'#e59960',.86);
  c.restore();
  path('M789 334Q717 360 709 476L723 547H805V342',wash(334,531,'#c5d8c960','#75949629','#b6d1cd85'));
  for (let i=0;i<23;i++) {
    const u=rand(0,71);
    path(`M${797+u} 334q-78 40 -74 ${rand(136,223)}`,null,'#c1e3d73d',rand(.7,2));
  }
  wheel(b,858,446);
  path('M568 562L955 555L963 591L648 635Z',wash(555,597,'#22394a00','#384654e6','#2235484f'));
  for (let i=0;i<143;i++) {
    const x=rand(718,964), v=rand(557,613);
    line(x,v,x+rand(3,44),v,i%2 ? '#d4e5db66' : '#30607861',rand(.7,2.8));
  }
  path('M932 568L1600 552V707L936 677L874 608Z',wood);
  line(926,569,1600,553,edge,5); line(926,579,1600,563,'#985231',3);
  if (!portrait) smith(b,1244,562);
  for (const x of [1473,1490,1516,1561,1579]) {
    const u = rand(-19,23);
    line(x-u*.64,562,x+u,223,ink,4);
    line(x-u*.64,562,x+u,223,edge,.9);
    path(`M${x+u} 192l6 29 -5 17 -8 -17Z`,ink,edge,1.3);
  }
  box(1432,427,162,18,wood);box(1432,429,161,2,edge);
  for (const u of [1439,1574]) {
    box(u,423,13,153,ink);box(u,423,2,133,edge);
    oval(u+5,436,3,3,edge);
  }
  glow(1201,494,93,68,'#ff9f3c49','#ffba3b00');
  ridge(b,[0,277,186,325,397,274,494,340,531,434,593,543,726,615],ink,.31,'#203443',37);
  ridge(b,[0,332,192,398,463,502,665,577,776,643,966,657,1105,609,1233,647,1429,582,1600,523],ink,.37,'#171d29',0);
  for (const [x,h] of [[449,235],[498,153],[558,139],[608,128]]) tree(x,586,h,ink);
}
