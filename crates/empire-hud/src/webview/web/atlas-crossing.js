import { bank, birds, cirrus, lake, ridge } from './horizon.js';
import { mason } from './citadels.js';

// 双河渡口 · 黎明行军。The two rivers are separated by the long strip of
// cultivated land. A watch fire and a second crossing sit in the haze.
function valley(b) {
  const { box, path, poly, line, rand, sun, wash, glow, grove } = b;
  box(0,0,1600,900,wash(0,342,'#142c42','#496679','#c48668','#fbb976','#ffe8ac'));
  glow(564,219,719,294,'#fff1baee','#ffb45d87','#f48d6300');
  sun(574,208,63,'#fff2c0');
  cirrus(b,166,142,'#ffa265',-.13);
  bank(b,-152,197,654,178,'#1a3449da','#ffc88d',-.1);
  bank(b,673,143,1090,282,'#273d5190','#ffbd7d',-.17);
  bank(b,360,199,349,13,'#fcd29979','#ffeaa6',-.035);
  ridge(b,[0,100,204,193,298,179,376,221,428,209,563,264,698,182,805,227,901,174,987,193,1230,85,1600,166],
    '#995d55',.62,'#ffdd97',0,'#ffd895');
  ridge(b,[0,67,115,124,158,190,292,202,357,226,406,217,520,263,686,230,726,240,895,168,1064,222,1244,204,1600,94],
    '#454d5a',.35,'#da9c74',0,'#ffbd82');
  glow(560,248,319,119,'#ffd986b8','#ffc17700');
  birds(b,339,163,7,.55,'#503e3b');
  birds(b,594,134,4,.49,'#543d35');
  ridge(b,[0,130,168,226,238,227,292,258,483,275,732,254,812,278,1006,226,1205,163,1391,164,1600,211],
    '#414959',.23,'#c49776',12);
  const far = mason(b,'#705554','#97735b','#ffdf98','#604b49','#914437');
  far.village(435,277,350,-12,17,.39);
  far.keep(456,274,.31,83);
  far.keep(439,274,.42,75,false);
  far.pennant(438,235,.35);
  box(160,277,1186,73,wash(274,340,'#f5c484','#b28672','#3d5861'));
  glow(528,292,236,29,'#fff2bacb','#f8d39b00');
  for (let j = 0; j < 369; j++) {
    const x = rand(171,1211), y = rand(277,304);
    line(x,y,x + rand(2,24),y,j%3 ? '#6e645d68' : '#ffefb7a1',rand(.6,1.6));
  }
  far.span(643,289,7.4,7,4);
  line(630,294,765,294,'#ffea9e',2.4);
  ridge(b,[0,246,146,274,231,268,370,296,559,299,640,313,890,284,954,281,1181,224,1600,244],
    '#525b5d',.16,'#bb875b');
  path('M317 307L609 331L932 301L656 348H168Z','#cd995d');
  for (let i = 0; i < 39; i++) {
    const x = rand(123,1166);
    grove(x,322 + .06 * (x-618) + rand(-8,16),rand(6,23),'#535653');
  }
  ridge(b,[0,124,89,166,174,217,260,226,313,303,417,316,555,349,840,355,1059,258,1254,191,1600,142],
    '#293d4c',.21,'#766557',24);
  glow(530,284,343,85,'#ffe2999b','#ffc47500');
  glow(757,323,543,68,'#fdd79b9e','#fec99d00');
  lake(b,336,563,'#788e91','#1a3446','#ffc883',.85);
  glow(535,457,169,219,'#ffc476cf','#ffad6700');
  for (let i = 0; i < 370; i++) {
    const y = rand(344,669), x = 521 + rand(-1,1) * (.34 * y - 80) * rand();
    line(x,y,x + rand(1,42),y,rand() > .5 ? '#ffd18378' : '#fff5bbac',rand(.7,2.6));
  }
  path('M0 292Q381 313 438 381L255 401Q141 407 0 484Z','#243b46');
  for (let i = 0; i < 27; i++) {
    const x = rand(0,400);
    grove(x,312 + .17*x,rand(21,76),'#233948');
  }
}

// Each bay spans one unit of depth. Project the full arches, paving,
// parapets and the spacing of the procession with the same vanishing point.
const size = z => 1 / (1 + .48*z);
function project(z, down = 0, back = 0) {
  const s = size(z);
  return [-135 + (1460 + 78*back)*s, 185 + (355 + down - 26*back)*s];
}
const road = x => 185 + (x + 135) * 355 / 1460;

function bridge(b) {
  const { poly, wash, line, rand, glow } = b;
  const dark = '#182939', stone = '#555057', edge = '#ea9c5a';
  const shape = (points, color) => poly(points.flat(),color);
  // A continuous wash normal to the deck keeps the five vaults on one
  // plane; separate vertical washes would leave a seam above every pier.
  const wall = b.c.createLinearGradient(337,300,278,542);
  wall.addColorStop(0,'#735959');
  wall.addColorStop(.5,'#474350');
  wall.addColorStop(1,'#243543');
  function arch(i,a,w,h) {
    return [i + .5 + w*Math.cos(a), 201 - h*Math.sin(a)];
  }
  function face(i,back) {
    const p = (z,y) => project(z,y,back);
    const outline = [p(i,0),p(i+1,0),p(i+1,305),p(i+.91,305)];
    for (let k = 0; k <= 36; k++) outline.push(p(...arch(i,k*Math.PI/36,.41,154)));
    outline.push(p(i+.09,305),p(i,305));
    shape(outline,back ? dark : wall);
    if (back) return;
    for(let h=27;h<183;h+=14) {
      const width = .5 - Math.sqrt(Math.max(0,1-((201-h)/172)**2))*.46;
      line(...p(i,h),...p(i+width,h),'#fae2aa2b',size(i));
      line(...p(i+1-width,h),...p(i+1,h),'#fae2aa2b',size(i));
    }
    for (let j = 0; j < 73; j++) {
      const t = rand(.016,.96), z = i + t, h = rand(4,188);
      if (h > 194 - Math.sqrt(Math.max(0,1-((t-.5)/.412)**2))*161) continue;
      line(...p(z,h),...p(z+rand(.01,.046),h),j%3 ? '#241e323b' : '#f1ab6f40',size(i)*rand(1,6));
    }
    for (let k = 0; k < 21; k++) {
      const a = k * Math.PI/21, u = (k+.93) * Math.PI/21;
      const inner = t => p(...arch(i,t,.41,154));
      const outer = t => p(...arch(i,t,k === 10 ? .49 : .46,k === 10 ? 185 : 172));
      shape([inner(a),outer(a),outer(u),inner(u)],k===10 ? edge : k%3 ? '#977367' : '#725c56');
      line(...inner(a),...inner(u),k<10 ? '#ffc47f' : '#473c43',size(i)*2.5);
      line(...outer(a),...outer(u),'#e9b28883',size(i)*1.9);
    }
    shape([p(i,11),p(i+1,11),p(i+1,19),p(i,19)],dark);
    shape([p(i,9),p(i+1,9),p(i+1,12),p(i,12)],edge);
  }
  function pier(i) {
    const s = size(i), p = z => project(i,z);
    const [x,y] = p(298);
    glow(x-25*s,y,103*s,15*s,'#0e2538d9','#12263500');
    for (let j = 0; j < 34; j++) {
      const u = x + rand(-125,58)*s, v = y + rand(2,58)*s;
      line(u,v,u+rand(7,57)*s,v, j%4 ? '#182836a4' : '#ffce856e',s*rand(.7,5));
    }
    b.at(x,y,s,() => {
      b.path('M-42 5L-30 -151L-8 -178L24 -159L51 7L-7 21Z','#26303d');
      b.path('M-42 5L-29 -151L-12 -138L-8 20Z',wash(-150,13,'#d59055','#624e49'));
      b.path('M-34 -146L-11 -186L31 -162L-10 -145Z','#766157');
      b.path('M-33 -150L-10 -142L29 -161L29 -153L-10 -133L-33 -142Z',dark);
      b.line(-33,-150,-11,-142,'#f9b762',3);
      b.line(-34,-150,-9,-184,'#e9a45d',3);
      for (let j=0;j<9;j++) b.line(-31-j,-130+15*j,-13,-124+15*j,'#2a303a62',1.5);
      b.path('M-85 19Q-58 10 -36 13L-12 18L59 11L14 20Z','#c0bbb488');
    });
  }
  // The shaded soffit and its reflection meet the longitudinal current
  // at the foot of each cutwater, not at a single flat horizon.
  for(let i=4;i>=0;i--) {
    const [x,y]=project(i,305), [u,v]=project(i+1,305);
    const s = size(i);
    shape([[x,y],[u,v],[u-91*s,v+103*s],[x-75*s,y+217*s],[x+109*s,y+157*s]],'#0b283d4a');
    shape([[x-27*s,y],[x+60*s,y-42*s],[x+107*s,y+54*s],[x+49*s,y+147*s],[x-44*s,y+94*s]],'#14283bb0');
  }
  for (let i=4;i>=0;i--) face(i,1);
  for (let i=4;i>=0;i--) face(i,0);
  for (let j=5;j>=0;j--) {
    pier(j);
    const [x,y]=project(j,305), s=size(j);
    for(let k=0;k<57;k++) {
      const u=x+rand(-101,172)*s, v=y+rand(-21,128)*s;
      line(u,v,u+rand(11,55)*s,v,k%4 ? '#28516b9c' : '#ffdda960',rand(1,4)*s);
    }
  }
  shape([project(5),project(0),project(0,0,1),project(5,0,1)],'#ad7754');
  for(let j=0;j<45;j++) {
    const t=j/9;
    line(...project(t),...project(t,0,1),stone,size(t)*1.7);
  }
  line(...project(5,0,1),...project(0,0,1),dark,5);
}

function gate(b,x,y) {
  const { at, path, line, box, glow } = b;
  const ink = '#263042', gold = '#e8a862';
  const { keep, pennant, windows } = mason(b,ink,'#474351','#b77848','#233142','#a23726');
  at(x,y,1,() => {
    path('M-52 48V-58H60V41H31V-18Q15 -52 0 -18V51Z',ink);
    box(-47,-63,102,22,'#544653');
    windows(-43,-58,93,10,8,true,.41);
    line(-45,-63,50,-63,gold,2);
    line(-38,-40,53,-40,gold,2);
    path('M-6 0V-18Q14 -58 35 -18V0',null,'#e9a558',2.5);
    keep(-39,56,.69,181,false); keep(54,38,.63,170,false);
    pennant(-37,-76,.93); pennant(53,-80,.45);
    glow(6,-47,92,83,'#ffae5426','#ffb65e00');
  });
}

// The far column bunches into one shape; pikes and alternating footfalls
// read through the gaps. Near the standard the shields catch a sliver of sun.
function column(b,start,end) {
  const { at, rand, oval, path, line, poly } = b;
  for (let j = 0, x = start; x < end; j++) {
    const s = (x+135)/1460;
    const ink = j%3 ? '#172737' : '#282d39';
    at(x,road(x)-s*(j%2 ? 8 : 29),s*rand(.88,1.1),() => {
      const l = rand(-59,21), d = rand(-214,-152);
      line(-15,-65,l,d,ink,3);
      poly([l-4,d+2,l+(l-15)*.09,d-20,l+5,d+2,l,d+9],ink);
      line(l-4,d+2,l+(l-15)*.09,d-20,'#f2b15e',1.5);
      if(j%2) path('M-18 -48L-12 -26L-20 -4L-27 0H-11L-2 -24L7 -42L18 -16L9 -2H19L29 -17L16 -48Z',ink);
      else path('M-12 -51L-25 -18L-24 -6L-31 -1H-14L-15 -18L0 -29L10 -16L37 -2L39 -8L19 -23L10 -50Z',ink);
      path('M-14 -101L-26 -75L-34 -34H15L29 -37L13 -87L4 -103Z',ink);
      oval(-5,-105,11,14,ink);
      path('M-20 -108Q-7 -135 8 -110L12 -106H-23Z',ink);
      line(-20,-108,-11,-115,'#ffd18c',2);
      if (j%4===1) path('M-9 -116Q0 -134 18 -121L42 -116Q22 -111 16 -116Z','#a94a2c');
      if (j%3) {
        oval(-7,-69,22,24,'#8a6344');
        oval(-6,-68,20,23,ink);
        oval(-9,-69,4,4,'#c38a50');
      }
    });
    x += s*rand(29,54);
  }
}

function marshal(b,x,s,standard) {
  const { at, path, oval, box, line, poly, wash } = b;
  const ink = '#142738', shade = '#2c3841', gilt = '#e8ae66', red = '#ae3728';
  const rear = x>900;
  at(x,road(x)-19*s,s,() => {
    path('M-122 -24L-48 -1L85 26L141 18L70 6L28 -7L-71 -29Z','#192b397c');
    const legs = standard ? 'M-67 -90L-43 -71L-54 -36L-66 -22L-72 -5L-86 -3L-83 -11L-71 -38L-62 -53L-64 -73 M37 -100Q87 -98 81 -75L90 -43L116 -14L126 -9L115 -4L101 -21L81 -37L61 -69L41 -65'
      : 'M-59 -89L-41 -72L-34 -41L-28 -24L-12 -26L-12 -16L-33 -14L-44 -39L-64 -76 M42 -85L71 -67L54 -42L59 -19L41 -1L29 -2L43 -23L37 -48Z';
    path(legs,shade);
    path('M83 -100C126 -123 144 -54 188 -70Q169 -57 152 -61L170 -52Q142 -42 127 -64L113 -71L126 -54L108 -65L80 -91',ink);
    const hock = rear ? 'L95 -50L94 -42L74 -17L69 -3L54 2L56 -7L74 -32L77 -47L55 -62' :
      'L74 -56L73 -42L87 -21L97 -5L97 6H80L84 -7L55 -37L54 -58';
    const stride = standard ? 'L-91 -78L-104 -66L-112 -47L-126 -43L-120 -57L-108 -70L-102 -85L-96 -96L-78 -91' :
      rear ? 'L-73 -41L-81 -15L-94 -3L-77 -3L-65 -17L-60 -37L-48 -69L-71 -83'
        : 'L-82 -39L-107 -17L-118 -6L-108 -4L-80 -20L-61 -41L-46 -81L-72 -81';
    path('M-134 -108L-108 -160L-113 -181L-96 -165L-96 -176L-87 -165C-57 -156 -50 -133 -31 -122L25 -111Q83 -133 93 -99Q102 -74 84 -65'+hock+'L29 -76Q1 -62 -27 -69L-61 -64'+stride+'Q-73 -111 -85 -128L-101 -114L-122 -96L-135 -99Z',ink);
    path('M-86 -163Q-63 -167 -42 -151L-54 -151L-26 -132L-37 -134L-22 -119L-48 -122Z',ink);
    path('M-130 -106L-108 -159L-94 -164L-59 -132L-77 -149L-101 -148M-104 -145L-122 -99',null,gilt,2.7);
    line(-131,-114,-116,-105,gilt,4);
    oval(-108,-139,2.8,2.8,gilt);
    path('M-118 -106Q-78 -98 -54 -137L-46 -144 M-88 -126L-54 -83L-27 -87',null,'#d09956',2.6);
    path('M-33 -130Q12 -115 51 -125L73 -72L19 -84L-23 -97Z','#883228',gilt,2.3);
    if (standard) path('M-15 -165Q56 -196 89 -167Q112 -152 155 -157Q121 -133 91 -145L117 -134Q88 -121 65 -135Q43 -145 16 -127Z',red);
    path('M-16 -188L-38 -170L-28 -149L-48 -119L-17 -109L-40 -74L-53 -70L-53 -63H-26L-5 -97L31 -100L24 -135L8 -172L-4 -183Z',ink);
    path('M-24 -184L-29 -196L-26 -210L-9 -219L6 -207L8 -184L14 -169L-8 -173L-17 -181Z',ink);
    path('M-36 -203Q-13 -239 10 -205L16 -201L-43 -199Z',ink);
    path('M-36 -202L-16 -216L-11 -231L-7 -214L-13 -217 M-43 -200L-5 -202 M-27 -197L-18 -194 M-30 -189L-29 -201',null,gilt,2.7);
    if(!rear) path('M-14 -218Q-2 -246 31 -225Q54 -216 67 -222Q53 -209 33 -214L48 -204Q26 -199 9 -215Q-4 -227 -14 -218Z',standard ? red : ink);
    line(-27,-193,-19,-191,gilt,1.6);
    line(-18,-168,2,-178,gilt,1.6);
    path('M-10 -176Q-34 -169 -45 -151L-70 -145L-66 -133L-36 -137L-11 -150Z',ink);
    path('M-12 -180L-35 -168L-45 -153L-64 -148 M-14 -128L12 -136 M-35 -116L1 -105L-25 -72L-32 -68',null,gilt,2.5);
    for (let j=0;j<4;j++) {
      const h = -175 + j*9;
      path('M-23 '+h+'q12 15 37 9',null,'#9c8158',1.8);
    }
    if (!standard) {
      const u = rear ? -38 : -174;
      line(-49,-113,u,-311,ink,5);
      poly([u-4,-301,u+(u+49)*.13,-337,u+6,-302],ink);
      line(u-4,-301,u+(u+49)*.13,-337,gilt,1.5);
      if (rear) {
        path('M-39 -144L-11 -155L14 -143L9 -104L-17 -80L-40 -118Z',ink,'#ac8150',2.6);
        path('M-13 -139L-6 -124L-14 -105L-23 -125Z',gilt);
      }
      return;
    }
    // The split silk reverses twice, following the same wind as the smoke.
    line(-51,-91,-88,-389,ink,6);
    line(-54,-92,-91,-387,gilt,1.7);
    path('M-96 -382L-92 -421L-79 -384L-86 -370Z',ink);
    path('M-96 -382L-92 -421L-88 -392Z',gilt);
    box(-97,-381,19,5,gilt);
    path('M-85 -372C3 -402 42 -311 120 -328Q190 -344 237 -290Q173 -307 129 -269Q76 -241 19 -265Q-40 -296 -73 -266Z',
      wash(-376,-252,'#c74a2e','#902b26','#6f2421'));
    path('M-86 -366C6 -391 30 -311 119 -325Q188 -340 225 -296Q188 -322 149 -316C37 -290 -22 -371 -86 -359Z','#ed9960');
    path('M61 -336Q94 -277 48 -255Q89 -244 128 -269Q117 -318 161 -328Q112 -316 61 -336Z','#862023a3');
    path('M-75 -281Q-21 -311 27 -268Q72 -234 122 -257L172 -281Q146 -241 97 -231Q61 -218 15 -251Q-20 -278 -74 -264Z','#b03620');
    path('M-47 -348L-22 -331L-4 -327L-17 -321L-1 -309L31 -305L17 -299L-4 -301L-22 -305L-45 -294L-37 -308L-52 -304L-33 -316Z M-61 -330L-53 -335L-43 -325Z',gilt);
    path('M-82 -341L-76 -285L-71 -293Z M-58 -372L-47 -358L-51 -345L-62 -354Z','#ffcf75');
    oval(-57,-145,8,9,ink);
  });
}

function escort(b) {
  column(b,354,631);
  marshal(b,612,.475,false);
  column(b,1172,1356);
  marshal(b,1037,.79,false);
  marshal(b,797,.719,true);
  const { poly, line } = b;
  for (let j = 0; j < 45; j++) {
    const z = j/9, next = (j+1)/9;
    poly([...project(z,-15),...project(next,-15),...project(next,1),...project(z,1)],j%3 ? '#413a41' : '#52474a');
    line(...project(z,-15),...project(next,-15),'#dc9a5b',size(z)*3);
    if (!(j%3)) {
      poly([...project(z,-26),...project(z+.042,-26),...project(z+.042,-9),...project(z,-9)],'#232938');
      line(...project(z,-26),...project(z+.042,-26),'#e3a15f',size(z)*3);
    }
  }
}

export function crossing(b) {
  const { rand, glow, grove, path } = b;
  valley(b);
  bridge(b);
  gate(b,302,road(302));
  escort(b);
  glow(541,342,269,151,'#ffb44f73','#ffbc7300');
  glow(747,273,109,44,'#ffc67337','#fcab6d00');
  glow(532,493,599,56,'#ffe2b243','#f3bd7a00');
  glow(719,590,428,45,'#aebfc553','#a0bacc00');
  ridge(b,[1075,673,1172,610,1296,478,1378,457,1600,308],'#172a39',.33,'#102334',24);
  for (let j=0;j<27;j++) {
    const x = rand(1257,1601);
    grove(x,549-.31*(x-1257),rand(47,154),'#192b38');
  }
  const ink = '#0e202e';
  ridge(b,[0,277,115,369,252,393,347,432,480,559,643,703,861,738,1030,714,1310,611,1600,549],ink,.38,'#142637');
  for (const [x,y,h] of [[30,321,209],[126,399,158],[204,406,116],[279,435,92],[368,489,114]]) {
    grove(x,y,h,ink);
  }
  for(let j=0;j<173;j++) {
    const x=rand(289,624), y=425+.93*(x-302), h=rand(27,102);
    b.at(x,y,h/100,()=>{
      b.c.rotate(rand(-.19,.39));
      path('M-2 23Q1 -46 24 -97Q9 -44 5 2L-2 39Z M1 14Q-3 -33 -19 -48Q-6 -22 -6 15Z',ink);
      if(j%6===1) {
        path('M-2 27Q0 -53 18 -97',null,ink,2.8);
        path('M16 -91Q16 -106 29 -122Q32 -114 20 -90Z',ink);
      }
    });
  }
  path('M0 682Q541 584 729 773Q1255 626 1600 592V900H0Z',ink);
}
