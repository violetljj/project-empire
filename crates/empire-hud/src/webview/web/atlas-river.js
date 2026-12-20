import { bank, cirrus, ridge } from './horizon.js';
import { mason } from './citadels.js';

// 长川王畿 · 远航。From the upper port the whole navigable reach is visible:
// the royal landing, the narrow bridge, the second capital and the pass.
const ivory = '#ffe2a0', tile = '#225270', deep = '#122f49';
function foothills(b) {
  const { at, line, box, poly, path, wash, rand, grove, glow } = b;
  box(0,0,1600,900,wash(0,249,'#133753','#497a98','#a8c5cc','#fff0c5'));
  glow(929,161,559,248,'#fffecbc9','#ffdc8400');
  cirrus(b,106,144,'#e5d3ad',-.14);
  bank(b,-187,123,849,93,'#264b67bb','#ffda9f',-.17);
  bank(b,658,157,571,86,'#f9dea7c8','#fff8d7',-.1);
  bank(b,374,96,437,32,'#ffe3abc7','#ffdfbe',-.07);
  for(let j = 0; j < 36; j++) {
    const x = rand(630,1225), w = rand(2,50);
    poly([x,0,x+w,0,x-350-w*2,444,x-391-w*3,444],'#ffedaa0b');
  }
  ridge(b,[0,135,152,92,317,166,414,144,499,168,575,95,609,136,628,125,683,173,721,149,764,179,821,148,878,178,1049,89,1222,130,1483,91,1600,134],
    '#91a7b9',.77,'#f2d5a1',0,'#ffe7b6');
  path('M527 145L575 95L607 137L577 115L570 125L565 118L538 151L546 135 M605 155L626 126L652 149L627 139L621 147L620 140Z','#fff5d6bf');
  ridge(b,[0,118,107,142,198,126,332,184,442,135,531,193,617,166,674,219,767,187,813,193,913,154,1001,179,1100,87,1405,149,1600,69],
    '#456788',.56,'#c6c9b6',0,'#f9db95');
  ridge(b,[0,130,165,154,236,149,442,207,488,187,567,202,669,233,782,226,808,213,920,233,1131,147,1205,177,1367,108,1600,159],
    '#346072',.25,'#94a488',11);
  glow(761,232,559,102,'#fff4c0da','#ffdd8000');
  box(0,234,1600,666,wash(234,764,'#ffe6a5','#72b6be','#347e98','#1e526f','#152d48'));
  // Two distant shoals below the royal bridge, separated by a sunlit bend.
  path('M0 216L537 224L764 235L646 246L736 254L391 279L0 293Z','#6d8e80');
  path('M1600 142L1309 179L938 226L751 248L823 250L729 265L1160 319L1600 280Z','#648995');
  path('M554 241L723 235L688 240L701 243 M774 247L882 229L975 238L831 244L852 251Z','#dbbb6a');
  const far = mason(b,'#586671','#b98d62','#ffe0a1','#536373');
  far.village(515,242,153,-5,25,.34);
  far.village(877,233,212,-25,27,.38);
  glow(723,234,340,47,'#ffeab0a1','#ffc87900');
  for (let j=0;j<2250;j++) {
    const y = 234 + 477*rand()**1.6, x = rand(-60,1630);
    line(x,y,x+rand(2,8)*(y-180)*.018,y,j%3 ? '#fff6c947' : '#20557455',rand(.52,1.96));
  }
  glow(827,375,181,207,'#fff7bd9b','#ffce8700');
  for (let j=0;j<429;j++) {
    const y = rand(258,625), x = 827 + (y-353)*.17 + rand(-1,1)*y*rand(.08,.49);
    line(x,y,x+rand(1,26),y,j%4 ? '#fffcdabe' : '#ffee948a',rand(.8,3.2));
  }
  // Stand the distant king's road in the mist. The reflection is drawn
  // under the bridge first so its arches remain open to the current.
  const bridge = mason(b,'#795c43','#b98451','#ffe5a1','#3f6472','#214b78');
  at(706,291,.81,() => { b.c.scale(1,-.38); bridge.span(-166,1,16,10,5); },.29);
  bridge.span(577,287,12.6,10,4);
  for (const x of [625,773]) {
    bridge.keep(x,287,.36,120,false);
    at(x,238,.4,()=>{ b.c.scale(-1,1); bridge.pennant(0,0); });
  }
  line(555,267,881,267,ivory,1.3);
  for(let j=0;j<11;j++) line(572+j*28,292,618+j*28,292,'#f7edafaa',2);
  b.clip('M910 0H1600V369L1030 294L909 292Z',()=>{
    ridge(b,[941,286,1042,229,1130,218,1190,142,1313,161,1418,96,1600,113],
      '#295470',.57,'#63817b',13,'#b4aa73');
  });
  path('M1104 229L880 256L777 287L879 301L717 312L822 330Q1090 363 1600 317V538Q1381 433 1260 427Q856 390 947 371L1128 348Q809 334 727 313L903 300L784 286L1600 195V321L1259 301Z','#24466055');
  path('M1600 165Q1351 187 1094 242L839 256L759 288L897 298L727 311L816 322Q1119 350 1350 315Q1188 332 980 365Q931 375 1118 394L1600 510Z','#386772');
  path('M1146 216L890 253L936 263L810 272L764 287L935 278L916 289L1145 290L1062 279L1146 275L1068 265L1233 264L1189 255L1326 243Z','#d79d54');
  path('M815 315Q879 293 1079 314L950 315L978 320L853 324 M1101 357Q1283 305 1600 333V396L1326 364L1278 359Z','#8a904e');
  for (let i=0; i<128; i++) {
    const x = rand(818,1383), y = 332 - .066*(x-770) + rand(-17,5);
    grove(x,y,rand(4,22),i%3 ? '#254c55' : '#4a6555');
  }
  const town = mason(b,'#354859','#ce9869','#ffe1a1','#355370','#245e7e');
  town.village(808,283,412,-51,65,.69);
  town.keep(944,273,.62,152,false); town.keep(904,278,.51,115,false);
  town.keep(1018,263,.45,67); town.keep(1051,266,.69,91,false);
  at(945,176,.69,()=>{b.c.scale(-1,1); town.pennant(0,0);});
  town.village(874,297,517,-36,55,.68);
  town.village(1038,329,399,-42,53,.79);
  path('M799 285L940 276L1228 237L1444 251L1600 232V362L1355 380L1253 356L1362 316L1221 333L860 324L912 307L818 296Z','#385f62');
  town.village(842,300,376,-44,48,.61);
  town.village(1085,316,300,-39,37,.89);
  town.keep(1160,283,.61,84);
  for (let j=0;j<28;j++){
    const x=rand(1041,1567);
    grove(x,332-.06*(x-1095),rand(28,57),j%2 ? '#254b53' : '#536452');
  }
  path('M846 304L1011 310L1196 317L1169 329L933 327L831 319Z','#806044');
  path('M817 312L954 303L1219 315L1213 319L959 309Z','#ffd68b');
  path('M985 372Q1091 355 1162 342L1313 313L1600 312V457L1271 412L1114 390Z','#284e59');
  town.village(1085,374,387,-49,40,1.02);
  path('M1044 363L1123 375L1209 354L1325 349L1406 330L1498 332L1600 274V493L1332 424Z','#34545a');
  path('M1021 382L1121 362L1179 374L1248 348L1301 355L1377 338L1457 357L1600 301V350L1295 414L1180 404Z','#647250');
  path('M1053 374L1241 365L1374 343L1438 344L1300 366L1244 369L1180 378Z','#d1a45b');
  for(let j=0;j<95;j++){
    const x=rand(995,1613);
    grove(x,386+.11*(x-989),rand(12,49),j%3 ? '#265051' : '#506348');
  }
  for(let j=0;j<24;j++){
    const x = rand(922,1375);
    grove(x,315+.03*(x-925),rand(8,31),'#285257');
  }
  for(let j=0;j<21;j++){
    const x=rand(1036,1436);
    grove(x,363-.068*(x-1040),rand(18,63),'#355352');
  }
  for (let j=0;j<96;j++) {
    const x=rand(917,1320), y=395+.17*(x-1034)+rand(0,34);
    box(x,y,rand(3,32),rand(1.2,3),j%4 ? '#2c507560' : '#ffe8a157');
  }
  glow(1063,284,331,127,'#e3c28e6d','#91a2a62e','#d7c29100');
  glow(1197,329,302,93,'#679ca066','#97acb100');
  path('M0 193L258 202L501 243L592 267L605 287L462 298L629 316L711 326Q500 322 572 367L0 460Z','#627c68');
  far.village(457,279,147,-10,29,.47);
  glow(727,273,429,124,'#ffedb485','#ffc58800');
}

function royalPort(b) {
  const { at, box, line, oval, poly, path, rand, glow, wash, grove } = b;
  const gold = '#dea159', shade = '#7c6255', blue = '#124775';
  const { village } = mason(b,deep,'#b28662',ivory,tile);
  const paver = (x,y,w,h) => {
    box(x,y,w,h,wash(y,y+h,'#ffedb5','#e6ad68','#997257'));
    box(x,y,w,h*.1,'#92553771');
    box(x,y,w,3,ivory);
    for(let j=0;j<w*h/247;j++) {
      const u=x+rand(0,w-9), v=y+rand(2,h-3);
      box(u,v,rand(3,10),rand(.9,3),j%2 ? '#83504759' : '#ffefd27b');
    }
  };
  function gallery(x,y,n,width,h) {
    const w = width/n;
    for(let j = 0; j < n; j++) {
      const u = x + w*j;
      box(u+.14*w,y,w*.7,h,deep); oval(u+.49*w,y,w*.35,w*.35,deep);
      box(u+.19*w,y,.13*w,h,'#b87d47');
      box(u-.1*w,y+1,.32*w,2,ivory);
      box(u-.03*w,y+3,.15*w,h-2,ivory);
    }
  }
  function standard(x,y,s) {
    at(x,y,s,()=>{
      line(0,1,0,-77,'#523e30',3); oval(0,-77,3,4,ivory);
      path('M0 -73Q-26 -82 -48 -70T-108 -61Q-88 -46 -68 -50L-86 -36C-50 -30 -38 -63 0 -49Z',blue);
      path('M0 -72Q-24 -81 -46 -68L-64 -61Q-22 -72 0 -66Z',gold);
      path('M-10 -67L-18 -56L-27 -65L-24 -52L-13 -54Z',ivory);
    });
  }
  function pavilion(x,y,s) {
    at(x,y,s,()=>{
      paver(-39,-105,78,105);
      box(-40,-105,27,105,shade);
      box(-39,-105,5,105,'#af8861');
      box(-10,-97,45,3,ivory);
      gallery(-7,-73,3,39,49);
      box(-44,-113,87,11,gold); box(-44,-112,87,3,ivory); box(-44,-109,29,8,deep);
      for(let j=-40;j<43;j+=11) box(j,-105,5,5,j< -15 ? shade : gold);
      box(-30,-151,60,39,ivory);
      box(-30,-151,19,39,'#895f44'); box(-25,-145,7,28,deep);
      gallery(-6,-138,3,34,25);
      path('M-41 -149L-16 -178L15 -178L39 -149Z',tile);
      poly([-41,-149,-15,-179,-9,-149],deep);
      for(let j=0;j<5;j++) line(-14+j*7,-178,-10+j*10,-150,'#f4bc774d',1.6);
      box(-39,-151,77,4,gold); box(-9,-151,48,3,ivory);
      box(-15,-180,31,5,gold); box(-11,-187,21,9,tile);
      poly([-12,-185,0,-201,14,-185],ivory);
      path('M-8 -63L15 -63L15 5L3 19L-8 6Z',blue);
      path('M-5 -52L3 -40L12 -54L9 -37L-1 -37Z M-4 4L4 12L12 4L4 8Z',gold);
      box(-8,-63,1.5,68,gold);
    });
  }
  // Warm vertical slivers break up in the current below the quay.
  path('M0 426L673 395L610 447Q503 484 495 542L0 646Z','#163a50a1');
  for(let j=0;j<443;j++) {
    const x=rand(224,664), y=rand(402,501);
    if(x>691-(y-404)*1.46) continue;
    box(x,y,rand(1,32),rand(.7,4.7),j%4 ? '#f6c0715c' : '#ffdea18a');
  }
  path('M0 191L224 211L391 242L491 265L517 319L626 356L663 382L625 419L483 436L289 457L0 520Z','#325364');
  for (let i=0;i<44;i++) {
    const x=rand(21,525); grove(x,236+x*.13,rand(22,61),i%2 ? '#26525a' : '#466453');
  }
  village(0,264,333,-31,34,1);
  for(let j=0;j<21;j++){
    const x=rand(0,242);
    grove(x,284 + .15*x,rand(29,76),j%2 ? '#304e53' : '#3d604e');
  }
  pavilion(291,270,.72);
  pavilion(423,300,.86);
  pavilion(464,290,.65);
  paver(252,220,231,88);
  gallery(262,242,15,210,38);
  path('M248 220L291 192H452L491 220Z',tile);
  poly([245,220,291,192,339,220],deep);
  line(291,193,454,193,ivory,3);
  pavilion(368,255,.72);
  standard(368,116,.24);
  pavilion(275,290,.63);
  pavilion(475,303,.55);
  paver(214,273,302,62);
  gallery(231,291,23,272,39);
  box(212,270,303,4,ivory);
  for(const x of [271,307,346,394,444,479]) {
    path('M'+x+' 276h18v30l-9 11 -9 -11Z',blue);
    box(x+2,277,2,27,gold);
  }
  for (let i=0;i<25;i++) {
    const x=rand(192,557);
    grove(x,335+rand(-9,10),rand(14,55),i%3 ? '#526547' : '#203f43');
  }
  village(0,330,281,-12,24,1.26);
  village(146,353,423,6,34,1.12);
  path('M154 360L309 324L534 347L619 366L662 396L502 406L210 438Z','#6a6158');
  paver(298,348,271,47); gallery(300,362,19,267,33);
  pavilion(531,385,.69); standard(531,255,.50);
  pavilion(229,399,.91);
  paver(288,389,224,27);
  for(let j=0;j<6;j++) line(363-j*7,393+j*4,464+j*9,393+j*4,'#936143',2);
  path('M420 414L518 384H649L629 408L477 420Z',ivory);
  path('M465 416L664 391L655 403L597 416L474 421Z',shade);
  path('M459 416L664 391L620 396L605 390L484 401Z',gold);
  for(let j=0;j<9;j++) {
    const x=486+j*19, y=411-j*2;
    box(x,y-9,4,12,deep); line(x,y-9,x+4,y-9,ivory,1.5);
  }
  pavilion(627,396,.34);
  for (let k=0;k<21;k++) {
    const u=367+k*9;
    line(u,327,u+1,336,k%4 ? '#f8c988b0' : '#704d32',1.6);
  }
  path('M313 336L391 342L459 343L506 350L304 346Z','#dfb36d');
  glow(564,267,213,131,'#ffe29338','#ffd49100');
}

function felucca(b,x,y,s,cloth) {
  const { at, path, line, box, rand } = b;
  at(x,y,s,()=>{
    for(let j=0;j<25;j++) box(rand(-58,27),rand(0,41),rand(7,28),2,j%3 ? cloth+'78' : '#163149');
    path('M-118 7L-48 -4L36 -1L86 8Q-9 0 -118 7Z','#fae4a1ae');
    path('M-68 -26Q-4 -9 55 -23L27 0H-39Z',deep);
    path('M-49 -17Q-10 -8 46 -17',null,ivory,2);
    path('M-21 -114Q14 -86 43 -28L-48 -33Q-17 -75 -21 -114Z',cloth);
    path('M-11 -104Q13 -84 42 -28L28 -31Q8 -81 -11 -104Z','#b7683c88');
    line(-6,-141,-6,-11,deep,3); line(-26,-122,52,-22,deep,3);
    path('M-8 -139Q-33 -148 -62 -132L-7 -129Z',tile);
  });
}

function flagship(b,x,y,s) {
  const { at, box, line, oval, path, poly, rand, wash } = b;
  const ink = '#0e2940', copper = '#d0894a', azure = '#225782';
  at(x,y,s,()=>{
    path('M-354 12Q-224 -19 -100 -8Q14 -18 121 -21L296 12L37 8L-7 21L-97 4Z','#fff3c0a9');
    path('M-229 28L-67 4L137 1L271 6L120 11L62 19L-27 21Z','#163b58b3');
    for(let j=0;j<184;j++) {
      const u=rand(-117,113), v=rand(1,111);
      box(u+rand(-9,11),v,rand(5,39),rand(1,3.6), v<27 ? ink : j%3 ? '#ffebac79' : '#103d65a2');
    }
    // Running rigging, shrouds and yards.
    line(-2,-44,-2,-301,ink,6); line(-5,-44,-5,-293,copper,1.8);
    line(-95,-54,-95,-222,ink,4);
    line(-2,-251,170,-75,ink,1.7); line(-95,-222,-2,-257,ink,1.8);
    line(-95,-199,-152,-75,ink,1.7);
    for (let j=0;j<6;j++) line(-3,-219,-101+j*26,-41,ink,1.4);
    path('M33 -204Q121 -151 145 -77Q93 -92 49 -73Q74 -128 33 -204Z',wash(-204,-70,'#f4b863','#fff2b4','#f2c379'));
    path('M39 -201Q109 -155 148 -76L121 -86Q104 -147 39 -201Z','#d48647');
    line(28,-214,153,-73,ink,2.1);
    path('M-157 -181L-52 -203Q-20 -138 -41 -83L-133 -101Q-113 -129 -157 -181Z',wash(-197,-92,'#d9a464','#fff4c7','#e8b269'));
    path('M-154 -181L-115 -189Q-83 -135 -99 -95L-125 -100Q-115 -139 -154 -181Z',azure);
    line(-167,-180,-53,-204,ink,3.4);
    path('M-96 -220Q-129 -206 -155 -217L-126 -216L-96 -227Z',azure);
    const silk = 'M-98 -246L39 -235Q109 -152 62 -75Q-1 -104 -79 -80Q-43 -151 -98 -246Z';
    path(silk,wash(-242,-78,'#d3964e','#fff4c1','#ffe3a2','#cf9853'));
    b.clip(silk,()=>{
      for(let j=0;j<7;j++) {
        at(-99+j*23,0,1,()=>{
          path('M-11 -255Q41 -169 7 -68L16 -77Q46 -172 -11 -255Z','#9e61442e');
          path('M-11 -255Q43 -169 7 -68',null,'#fff0b7ad',1.6);
        });
      }
      path('M-81 -246Q-30 -155 -70 -74M23 -241Q86 -156 46 -76',null,azure,11);
      path('M-96 -227L55 -215M-86 -93Q-5 -120 63 -88',null,copper,4);
      // A river bird woven into the sail.
      path('M-35 -184L-4 -171L-8 -184L7 -196L18 -185L10 -174L53 -198L44 -180L22 -170L47 -175L41 -164L17 -159L31 -145L11 -149L6 -126L-3 -147L-20 -146L-12 -158L-30 -162L-34 -170L-9 -167Z',azure);
      path('M0 -160L6 -171L11 -162L7 -152Z',ivory);
    });
    path(silk,null,'#ffe6a8',2);
    line(-109,-248,58,-235,ink,5);
    line(-2,-272,-96,-248,ink,1.4); line(-2,-272,41,-235,ink,1.4);
    path('M-2 -303Q-46 -299 -65 -285T-136 -281Q-94 -258 -45 -282L-1 -287Z',azure);
    line(62,-76,48,-43,ink,2); line(-77,-81,-65,-39,ink,2);
    // Rudder, stern gallery, carved prow and the helmsman leaning on the tiller.
    path('M-165 -97Q-60 -32 119 -67L154 -89Q146 -29 73 1H-83L-121 -20L-152 -16L-134 -30Z',ink);
    path('M-149 -81L-133 -46L-103 -39L-120 -74Z','#a96339');
    path('M-139 -70Q-54 -23 101 -52Q144 -61 149 -81M-117 -39Q2 -9 109 -37',null,copper,4);
    for (let j=0;j<16;j++) {
      const x=-105+j*13, y=-41+x*x*-.0018;
      box(x,y,4,9,ivory);
    }
    line(109,-68,199,-93,ink,4);
    path('M108 -35Q144 -78 144 -96L155 -104L163 -94L155 -96Q161 -72 140 -50Z',copper);
    path('M-133 -94L-108 -111L-85 -92L-74 -94L-80 -86L-142 -87Z',ink);
    line(-141,-88,-79,-87,copper,2);
    for(const u of [-133,-111,-88]) line(u,-89,u+4,-66,ink,4);
    for(const [u,v,d] of [[-56,-52,1],[22,-48,-1],[81,-59,1]]) at(u,v,1,()=>{
      b.c.scale(d,1);
      oval(0,-27,4,4,ink);
      path('M-3 -24L6 -23L10 -15L20 -18L19 -14L8 -11L4 -14L6 -7L15 -1L12 1L2 -3L-5 2L-10 1L-6 -10Z',ink);
      line(2,-23,7,-16,copper,1.5);
      line(17,-29,21,3,ink,2);
    });
    for(let j=0;j<7;j++){
      const x=-84+j*26;
      line(x,-25-x*x*.0017,x-46,16,ink,2.2);
      poly([x-35,2,x-53,16,x-49,21,x-32,5],ink);
      line(x-64,18,x-43,17,ivory,2);
    }
    path('M54 1Q106 -13 127 -38L112 -16L150 -22L138 -14L179 -18L153 -9L208 -12L172 -2L236 -5L185 2Z','#fff3c3d4');
  });
}

function foreground(b) {
  const { at, path, rand, grove, wash } = b;
  const ink = '#10283c';
  for(let j=0;j<50;j++) {
    const x=rand(-24,456);
    grove(x,444+.18*x,rand(52,139),j%3 ? '#163a46' : '#2d534c');
  }
  path('M0 405Q211 352 396 497L506 590L457 615L741 794L1261 631L1600 491V900H0Z',ink);
  for (const [x,y,h] of [[20,425,262],[62,446,292],[118,431,204],[238,469,177],[314,469,134],[346,498,102],[458,552,151]]) {
    at(x,y,h/100,()=>{
      path('M0 15L-9 -26L-5 -78L0 -105L5 -76L11 -29L6 0Z',ink);
      for(let j=1;j<19;j++) {
        const y = j*-5;
        grove(0,y,rand(9,26)*(1-j*.036),ink);
      }
    });
  }
  path('M0 570L126 506L429 568L799 794L655 830L0 767Z',wash(552,757,'#183449','#10253a'));
  path('M0 602L460 528L513 546L562 607L682 651L751 747L919 724L1174 612L1390 524L1600 405V900H0Z',ink);
  for(let j=0;j<58;j++) {
    const x=rand(359,746), y=517+.62*(x-380)+rand(0,47);
    grove(x,y,rand(29,92),ink);
  }
  path('M789 788L1014 646L1361 520L1600 410V900H698Z',ink);
  for(let j=0;j<61;j++){
    const x=rand(913,1623);
    grove(x,735-.33*(x-913),rand(33,118),j%4 ? ink : '#183846');
  }
}

export function river(b) {
  const { at, path, line, rand } = b;
  foothills(b);
  royalPort(b);
  for (const [x,y,s] of [[655,319,.16],[800,343,.23],[879,397,.41],[569,464,.33],[931,435,.46],[968,471,.25],[554,514,.47]]) {
    felucca(b,x,y,s,rand()>.37 ? '#ffe9a9' : '#c3733d');
  }
  flagship(b,752,562,.816);
  for(const [x,y,a,s] of [[615,175,-.23,.44],[701,123,-.07,.68],[628,95,.3,.29],[523,443,.1,.36],[587,480,-.2,.79],[942,348,-.3,.45]]) {
    at(x,y,s,()=>{
      b.c.rotate(a);
      path('M-52 -6Q-30 -25 3 -3Q12 -19 43 -6Q20 -13 4 6L1 15L-4 4Q-26 -21 -52 -6Z','#fff5cc');
      line(-14,-5,5,5,'#475170',2);
    });
  }
  foreground(b);
}
