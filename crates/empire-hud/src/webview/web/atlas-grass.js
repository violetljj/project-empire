import { bank, birds, cirrus, ridge } from './horizon.js';
import { horse } from './ink-plains.js';

const ink = '#1d3037', cadet = '#224058', amber = '#f4ca7c';
function yurt(b, x, y, scale) {
  const { at, oval, line, path, box, wash, poly } = b;
  at(x,y,scale,()=>{
    oval(-32,1,183,12,'#211d3069');
    // The roof has its own cut of warm felt; the shadow of the eave
    // and the two belts describe the curve of the cylinder beneath.
    path('M-112 -73H112V-3Q13 9 -112 -2Z', '#ecce96');
    path('M-112 -73H32L24 6Q-25 9 -112 -2Z', wash(-73,4,'#ac7655','#c49e72'));
    path('M-112 -74H-36L-43 3L-112 -1Z', '#7c6761');
    path('M-112 -74H-93L-96 0L-112 -2Z', '#4d4a4d');
    for (const v of [-66,-19]) {
      path('M-112 '+v+'q112 11 224 0v10q-112 12 -224 0Z',cadet);
      path('M-112 '+(v+5)+'q112 11 224 0',null,amber,1.6);
    }
    for (let j=-5; j<=5; j++) {
      const u = 111*Math.sin(j*.288), h = 7*Math.cos(j*.288);
      line(u,-64+h,u, -22+h, '#40292780',2);
      line(u+2,-54+h,u+2, -31+h, '#ffedb976',1.3);
    }
    path('M-109 -61Q1 -39 110 -63L113 -82H-113Z', '#37293780');
    path('M-119 -70Q-95 -91 -23 -107L-19 -118H19L23 -107Q89 -96 119 -70Q0 -51 -119 -70Z', wash(-122,-61,'#e6bb82','#fff1bf'));
    path('M-118 -70Q-97 -92 -23 -107L-19 -118H0Q-41 -80 -37 -62Z', '#b98e64');
    path('M-118 -70Q-87 -90 -23 -107Q-55 -97 -79 -66Z', '#725f54');
    path('M-119 -70Q0 -51 119 -70L115 -75Q0 -56 -114 -75Z', cadet);
    for (let j=-3; j<=4; j++) {
      const wx = j*22;
      line(wx,-66-Math.abs(j)**2*.42,wx*.22,-108,'#78442575',1.32);
    }
    oval(0,-117,20,4,ink); box(-22,-111,44,4,cadet); box(-4,-120,8,5,'#e4ad5e');
    box(6,-50,48,57,cadet); box(12,-47,36,54,amber); box(16,-44,28,51,ink);
    path('M24 -44H44V-3L34 -22Z','#784e34'); box(21,-10,5,11,'#c5833f');
    for (const s of [-1,1]) {
      line(s*108,-70,s*139,4,ink,1.5); line(s*92,-65,s*120,4,ink,1.3);
      poly([s*137,-8,s*143,-8,s*141,5,s*138,5],ink);
    }
    path('M0 -49L30 -65L61 -49H55L30 -58L5 -49Z',cadet);
  });
}

function colours(b,x,y,scale) {
  const { at, path, box, oval, line, wash } = b;
  at(x,y,scale,()=>{
    box(-4,-315,9,315,ink); box(3,-307,2,296,amber);
    line(-5,-4,-35,12,ink,4);
    path('M1 -342L9 -318L1 -308L-7 -318Z',amber,ink,1.5);
    oval(1,-305,6,6,cadet); oval(0,-303,4,4,amber);
    // A forked tail repeats the line of the long, low clouds. The bright
    // top seam changes sides across the fold, as on the felt roof.
    path('M0 -296C74 -321 87 -247 183 -266Q230 -275 271 -256Q204 -261 144 -226Q200 -233 244 -210Q195 -212 160 -195Q106 -173 64 -191Q89 -174 148 -180C83 -144 51 -214 0 -187Z',
      wash(-311,-170,'#1e3e56','#365779','#122b42'),ink,1.3);
    path('M83 -281Q100 -240 71 -186Q94 -186 102 -178Q130 -208 118 -265Z', '#0e203470');
    path('M1 -290C72 -309 85 -245 176 -262Q216 -271 255 -259M0 -194C47 -219 74 -163 128 -179',null,amber,2);
    path('M4 -282Q26 -291 50 -281L37 -280L62 -268L40 -272L27 -278L20 -277Z M12 -210Q27 -215 56 -203L34 -216L20 -216Z', '#9d7648');
    path('M16 -264L36 -245L40 -255L38 -262L47 -262L56 -255L47 -254L50 -244L76 -253L63 -240L53 -237L70 -238L55 -230L44 -233L53 -217L34 -223L39 -232L28 -233L14 -245L29 -241L18 -250L32 -244Z',amber);
    path('M0 -177Q87 -132 130 -164Q70 -122 7 -158Q66 -119 96 -137Q43 -107 0 -153Z', cadet);
    for (let n=0;n<3;n++) box(-7,-300+n*54,15,5,amber);
  });
}

function grasses(b, x0, x1, horizon, count, colors, spread) {
  const { rand, poly, line } = b;
  for (let i=0;i<count;i++) {
    const x=rand(x0,x1), y=horizon(x)+rand(0,spread*.77);
    const bend=rand(.22,.91), h=rand(.21,1)*spread, w=h*bend;
    const color=colors[i%colors.length];
    poly([x,y, x+w*.12,y-h*.34, x+w*.43,y-h*.72, x+w,y-h,
      x+w*.53,y-h*.64, x+w*.21,y-h*.3, x+h*.046,y], color);
    if (h>35 && i%4===0) {
      line(x+w*.79,y-h*.9,x+w*1.23,y-h*1.13,color,h*.037);
      for(let j=1;j<6;j++) {
        const f=j*.053;
        line(x+w*(.75+f),y-h*(.88+f*.55),x+w*(.98+f),y-h*(.98+f*.55),color,h*.019);
      }
    }
  }
}

export function grass(b) {
  const { box, wash, glow, path, rand, line, poly, oval } = b;
  box(0,0,1600,900,wash(0,440,'#134766','#5c97ad','#c5dacc','#f7e5ab'));
  glow(543,263,695,264,'#fdf3c789','#eaf5d200');
  cirrus(b,187,163,'#ffffef',-.16);
  bank(b,-227,224,927,153,'#e7e3c6af','#fff8d2',-.052);
  bank(b,152,201,511,65,'#fff4cfcb','#ffffff',-.068);
  bank(b,740,219,774,127,'#f7ebceac','#fff5c5',-.15);
  path('M0 136Q558 210 1393 -79Q752 187 0 167Z', '#fff2ce33');
  path('M0 144Q558 222 1413 -79Q673 207 0 157Z', '#fffff03b');
  birds(b,310,246,7,.79,'#21404b');
  ridge(b,[0,235, 125,263, 242,315, 304,288, 497,341, 628,314, 774,342, 945,278, 1138,291, 1247,248, 1442,260, 1600,183],
    '#62888f',.36,'#e1c88e',0,'#ffebad');
  path('M0 325Q240 329 661 363Q970 287 1600 310V900H0Z',wash(306,450,'#526e6f','#c2b167','#696438'));
  path('M0 377Q336 340 613 380T1600 321V626H0Z',wash(342,435,'#6e7143','#f9ce73'));
  path('M0 407Q450 349 929 392Q1274 378 1600 343V671H0Z',wash(371,479,'#8c853f','#dfb85d','#ffe29b'));
  for(let j=0;j<54;j++){
    const x=rand(78,1070), y=rand(368,410);
    if (x>406&&x<786) continue;
    b.grove(x,y,rand(4,16),'#405c4f');
  }
  for(let i=0;i<268;i++){
    const x=rand(-89,1600),v=rand(397,573);
    poly([x,v,x+rand(21,152),v-rand(3,11),x+rand(3,41),v+3],i%3?'#ffd4753d':'#56553543');
  }
  for (let i=0;i<12;i++) {
    const x=rand(229,444);
    yurt(b,x,426-(x-260)*.057,rand(.07,.19));
  }
  colours(b,347,417,.28);
  glow(436,371,346,127,'#fbd18479','#ffeda300');
  path('M0 459Q409 398 791 438T1600 347V900H0Z',wash(413,646,'#7c874b','#e3bc62','#705d34'));
  for (let i=0;i<360;i++) {
    const x=rand(-90,1366),y=rand(465,598);
    line(x,y,x+rand(11,57),y-rand(-3,5),i%3?'#ffd97462':'#393b3059',rand(.8,2.2));
  }
  for(const [x,y,s] of [[336,447,.12],[390,440,.16],[439,443,.15],[473,442,.105]]) {
    horse(b,x,y,s,'#44372e','#ffeaaa','#aa492b',true);
  }
  glow(342,442,180,34,'#fce1a649','#f9b86400');
  for(let j=0;j<14;j++){
    const u=rand(840,989), v=rand(425,454);
    oval(u,v,6,2.8,'#ffdfb1'); oval(u-6,v+2,2,2,'#675046');
    line(u-3,v,u-2,v+6,ink); line(u+3,v,u+2,v+6,ink);
  }
  yurt(b,834,477,.48);
  yurt(b,524,478,.60);
  yurt(b,660,499,1.12);
  oval(786,531,98,4,'#32292570');
  colours(b,810,516,1.04);
  grasses(b,384,1036,x=>506+11*Math.cos(x*.025),644,['#7550219e','#ffdc848b','#998336'],25);
  path('M0 350Q395 558 592 569T1107 502L1600 406V900H0Z',wash(456,671,'#7e7c41','#a57534','#292b32'));
  const crest=x=>633-111*Math.cos((x+75)/205);
  for(let i=0;i<8;i++){
    const x=1000+i*46+rand(-8,10), y=512-i*10;
    b.grove(x,y,rand(52,112),ink);
  }
  grasses(b,0,1600,x=>546+28*Math.sin((x-307)/166),1444,['#3a3828','#c99142','#644424','#f8c469'],68);
  path('M0 470Q546 676 742 632Q1191 524 1600 344V900H0Z',wash(449,728,'#535037','#122934'));
  grasses(b,20,1476,x=>576+64*Math.sin((x-225)/207),1211,['#d4a451','#604a2a','#453e28','#a77739'],85);
  path('M0 488Q604 791 941 621Q1329 442 1600 374V900H0Z',ink);
  grasses(b,0,1401,crest,580,['#1b3032','#132735','#2a3026'],98);
}
