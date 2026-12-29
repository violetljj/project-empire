// Two continuous foreground plates for the illuminated civilisations book.
// The sky, distant town and upper river are the original landscape paintings.
// Local details are cut once per plate; the figures and lanterns reuse them.
const ink = '#122735', deep = '#0c202c', sun = '#ffe3a2', brass = '#d99753';
const shade = '#15212ec4', earth = '#55403b', lake = '#295059';
const rep = (n, fn) => Array.from({ length:n }, (_,i) => fn(i)).join('');
const p = (d,c) => `<path d="${d}" fill="${c}"/>`;
const s = (d,c,w=1) => `<path d="${d}" fill="none" stroke="${c}" stroke-width="${w}"/>`;
const rect = (x,y,w,h,c) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${c}"/>`;
const oval = (x,y,w,h,c) => `<ellipse cx="${x}" cy="${y}" rx="${w}" ry="${h}" fill="${c}"/>`;
const place = (x,y,body,k=1,turn='') => `<g transform="translate(${x} ${y}) scale(${k}) ${turn}">${body}</g>`;
const move = (name,body) => `<g class="bw-${name}">${body}</g>`;
const ref = id => `url(#bw-${id})`;
const use = (name,x,y,k=1,tilt=0) =>
  `<use href="#bw-${name}" transform="translate(${x} ${y}) scale(${k}) rotate(${tilt})"/>`;
const def = (name,v) => `<g id="bw-${name}">${v}</g>`;
const stops = colors => colors.map((c,i)=>`<stop offset="${i/(colors.length-1)}" stop-color="${c}"/>`).join('');
const ramp = (name,...colors) => `<linearGradient id="bw-${name}" x2="0" y2="1">${stops(colors)}</linearGradient>`;
const light = (name,...colors) => `<radialGradient id="bw-${name}">${stops(colors)}</radialGradient>`;
const glow = (x,y,w,h) => oval(x,y,w,h,ref('glow'));
const floor = (x,y,w,h) => oval(x,y,w,h,ref('umbra'));
function roll(seed) {
  return (a,b) => Math.round(a+(b-a)*((seed=seed*48271%2147483647)/2147483647));
}
// A transparent wash, not a second horizon line. Larger strokes near our feet.
function strokes(seed,n,x1,y1,x2,y2,a,b,long=33) {
  const r=roll(seed);
  return [a,b].map((t,j)=>p(rep(n,()=>{
    const x=r(x1,x2),y=r(y1,y2),w=r(2,long),h=r(1,3);
    return `M${x} ${y}l${w} ${j?-h:h}l-${w-2} ${j?h+2:2-h}Z`;
  }),t)).join('');
}
function crown(jade) {
  const r=roll(405), tone=jade?['#122f38','#23494b','#345f58','#5e7c62','#c6a873']:['#21333a','#404936','#655e36','#978039','#edb956'];
  function spray(x,y,w,color) {
    const points=rep(42,i=>{
      const t=i*Math.PI/21,h=w*r(68,111)/100;
      return (i?'L':'M')+Math.round(x+Math.cos(t)*h)+' '+Math.round(y+Math.sin(t)*h*.68);
    });
    return p(points+'Z',color);
  }
  return p('M-5 2L-1 -27L-16 -51L0 -34L5 -74L5 -44L21 -63L6 -31L3 -18L6 1Z',ink)+
    s('M-4 -2L0 -29L-13 -47M1 -25L6 -37', '#c7985a95',1.8)+spray(0,-56,36,tone[0])+
    rep(14,i=>{
      const x=r(-30,29),y=r(-99+Math.abs(x),-43),w=r(12,23);
      return spray(x,y,w,tone[1+(i%2)])+spray(x-5,y-5,w*.7,tone[2+(i%2)])+
        p(rep(10,()=>`M${x+r(-16,7)} ${y+r(-14,1)}l4 -2l-1 3h-4Z`),tone[4]+'a1');
    })+s('M2 -18L5 -45L-5 -69M4 -42L21 -58M2 -32L-16 -43',tone[0],2);
}
function grove(seed,n,x1,y1,x2,y2,h) {
  const r=roll(seed);
  return rep(n,i=>use('tree',Math.round(x1+(x2-x1)*i/n)+r(-8,8),Math.round(y1+(y2-y1)*i/n)+r(-6,7),r(h/2,h)/100,r(-7,8)));
}
function traveler(jade) {
  const cloth=jade?'#b64e2e':'#405772';
  return floor(4,0,25,4)+p('M-3 -14L-7 -2L-10 -1L-8 1H-4L0 -8L4 -1L2 0L9 1L5 -12Z',ink)+
    p('M-6 -11L-4 -25L-2 -29L4 -28L6 -21L4 -18L7 -9L0 -8Z',cloth)+
    p('M-8 -8L-5 -23L0 -28L-3 -20L2 -14L-1 -10Z','#f3c683')+
    p('M-3 -26L-5 -29L-4 -35L3 -34L3 -29L0 -25Z','#bc7546')+
    p(jade?'M-11 -32L0 -39L11 -32L5 -31Z':'M-9 -32L-4 -36L2 -38L4 -34L8 -33L4 -31Z',sun)+
    s('M-3 -21L-7 -18L-12 -26M-18 -23L21 -31',ink,2.1)+
    s('M-17 -24L-22 -10M-17 -24L-11 -9M19 -30L13 -13M19 -30L24 -13',earth,1)+
    p('M-24 -13L-10 -14L-12 -4L-21 -4ZM11 -16L26 -19L24 -8L15 -6Z','#b77635')+
    s('M-24 -13L-10 -14M12 -16L26 -19M-22 -9L-13 -10M14 -12L24 -13',sun,1.8);
}
function visitor(jade) {
  const garb=jade?'#265162':'#963b29';
  const parasol=s('M8 -17L-7 -67',ink,2.4)+p('M-34 -48Q-27 -63 -6 -64Q15 -65 22 -61Q3 -50 -34 -48Z','#b0372b')+
    p('M-34 -48Q-27 -63 -6 -64L-21 -51ZM-6 -64Q1 -59 9 -55L-5 -52Z','#fbac57')+
    s('M-36 -47L24 -61M-6 -64L-24 -50',sun,1.5);
  return floor(6,0,31,5)+p('M-10 0L-5 -21L-8 -28L0 -35L8 -30L9 -17L6 -18L13 -3L5 -2L5 1H0Z',garb)+
    p('M-1 -32L2 -42L-5 -44L-6 -37L-3 -32Z',brass)+p('M-9 -42L-3 -47Q10 -49 7 -37L10 -27L1 -34L0 -42Z',ink)+
    p('M-9 -2L-6 -20L-9 -25L-2 -32L4 -27L-3 -24L-2 -21L3 -18L-2 -16L-4 -5Z','#f6c782')+
    s('M-6 -22L8 -21M-5 -30L2 -24','#cc7038',2)+
    (jade?parasol:p('M-9 -45Q5 -55 8 -41L16 -35L3 -40L-3 -45Z',sun));
}
function grainPattern() {
  return '<pattern id="bw-tooth" width="137" height="92" patternUnits="userSpaceOnUse">'+
    strokes(916,99,0,0,136,91,'#34243518','#ffe99011',9)+'</pattern>';
}
function support(jade) {
  return '<defs>'+
    ramp('dusk','#18263100','#11243160','#0c1a27f2','#0d1923')+
    ramp('slate','#607881','#2a445a','#182b42')+ramp('tiles','#30555b','#447475','#203e4b','#0b202e')+
    ramp('stone','#e7bb7b','#b68b66','#756157')+ramp('tilewall','#342831','#c47043','#663433')+
    ramp('loam','#695337','#b88646','#ddaa52','#946035','#303236')+
    ramp('straw','#fdec93','#e8aa41','#a95f2c')+
    ramp('bank','#27464d','#87694e','#bd956a','#6d5951','#304048')+
    ramp('street','#80573f','#dcac70','#f2cc88','#a67852')+
    light('glow','#ffdc81d6','#ffad4b66','#ffbc5900')+
    light('umbra','#0c1625e8','#1a1a27a3','#101b2900')+
    def('tree',crown(jade))+def('carrier',traveler(jade))+def('visitor',visitor(jade))+grainPattern()+
    def('sparks',p(rep(20,i=>`M${(i*29)%121} ${(i*i*29)%53}l3 -3l-1 4Z`),sun))+
    '</defs><style>@media (prefers-reduced-motion:no-preference){'+
    ':root:not([data-motion="reduced"]) .bw-lit{animation:bw-light 2s ease-in-out alternate 3}'+
    ':root:not([data-motion="reduced"]) .bw-haul{animation:bw-walk 4s ease-out}'+
    ':root:not([data-motion="reduced"]) .bw-rise{animation:bw-rise .68s ease-out}'+
    ':root:not([data-motion="reduced"]) .bw-wisp{animation:bw-wisp 3s ease-out 3}'+
    ':root:not([data-motion="reduced"]) .bw-banner{animation:bw-breeze 1.6s ease-in-out alternate 5}}'+
    '@keyframes bw-light{to{opacity:.62}}@keyframes bw-walk{from{transform:translate(148px,39px)}}'+
    '@keyframes bw-wisp{from{opacity:.18}35%{opacity:1}to{transform:translate(-25px,-35px);opacity:0}}'+
    '@keyframes bw-breeze{to{transform:skewY(-5deg)}}@keyframes bw-rise{from{opacity:.05;transform:translateY(20px)}}'+
    '</style>';
}
function embers(x,y,k=1) {
  return place(x,y,move('wisp',p('M-3 3C-33 -24 14 -25 -16 -44Q-51 -66 -34 -105Q-49 -98 -47 -77C-101 -126 -144 -96 -178 -134C-156 -85 -98 -95 -66 -64Q-58 -50 -29 -41C-5 -25 -32 -11 -3 3Z','#ffe3b166')+
    p('M-8 -4Q-16 -16 -5 -26Q-7 -45 -33 -56Q8 -41 0 -22Z','#ffefb78c')),k);
}
// Foreground meadow follows the bank in both scenes.
function edge(jade) {
  const r=roll(338);
  const verge=rep(590,()=>{
    const x=r(80,1604),y=r(706,746)-Math.round((x-1000)**2/4700),h=r(4,28);
    return `M${x} ${y}q-1 -16 ${r(-8,17)} ${-h}l-3 ${h}Z`;
  });
  const curve='M0 496Q517 695 882 697Q1319 744 1600 608V900H0Z';
  const shore=p('M0 612Q713 633 1024 655T1600 610V900H0Z',lake)+
    s('M523 622Q723 633 1024 655T1600 610','#c99e59',4)+strokes(124,105,577,658,1541,728,'#98c8b24e','#12283e77',54);
  return (jade?shore:'')+p('M0 434Q518 653 778 664T1342 650L1580 593L1600 572V900H0Z',ref('dusk'))+
    p(curve,ink)+(!jade?p(verge,ink):'')+p('M0 556Q612 660 886 649T1600 593V900H0Z',ref('dusk'))+
    p('M0 402Q780 453 1130 478L1600 406V753H0Z',ref('tooth'));
}

// Saint's manor. Window lancets are cut into masonry; the west gable and
// stone stair tower catch the low sun. A weather vane stands above the byre.
function lordship() {
  const lancet=p('M-6 0V-20Q-6 -27 0 -31Q6 -27 6 -20V0Z',ink)+
    p('M-3 -4V-20L0 -26L3 -20V-4Z','#eba752')+
    s('M0 -26V-3M-3 -16H3',earth,1.2)+s('M-8 1H8M-7 -17Q-9 -27 0 -32Q9 -26 7 -17',sun,1.6);
  const blazon=p('M-12 0H12V28L0 40L-12 28Z','#8f3029')+
    p('M-4 2H4V29L0 38L-4 25Z','#b44930')+
    s('M-11 0V27L0 38L11 27V0M-14 -2H14',brass,2)+
    p('M0 3L3 11L1 16L6 11L8 15L3 18L0 25L-3 18L-8 15L-6 11L-1 16L-3 11Z',sun);
  const shingles=rep(9,i=>s(`M${-48+i*4} ${-149+i*6}h112`,'#a3b6af47',1.3))+
    rep(13,i=>s(`M${-47+i*8} -151l44 58`,'#bbbaa83f',1))+
    rep(3,i=>place(-9+37*i,-104,p('M-13 0V-14L0 -30L13 -14V0Z','#9f7554')+
      s('M-18 -12L0 -31L18 -12',ink,6)+s('M-18 -14L0 -32L18 -14',sun,2)+place(0,0,lancet,.62),.82));
  const hall=p('M-101 0V-91L-61 -152L-12 -93V0Z',ref('stone'))+
    p('M-18 -94H107V-9L-18 0Z','#795744')+rect(-18,-88,123,18,shade)+
    p('M-61 -155L57 -155L115 -88L-14 -88Z',ref('slate'))+shingles+
    p('M-57 -154L-15 -88H8Z','#e7bf773b')+
    s('M-112 -85L-62 -156H57L116 -89M-62 -154L-15 -90L115 -90',ink,7)+
    s('M-114 -87L-62 -157H57M-60 -152L-14 -88L115 -88',sun,2.2)+
    s('M-99 -87H-20M-100 -56H98M-60 -146V-58M-93 -87L-61 -60L-29 -87M-98 -87V-2M-23 -90V-1',earth,5)+
    s('M-77 -110L-62 -89L-45 -110M-82 -116V-87M-39 -101V-86',earth,3)+
    place(-61,-90,lancet,.97)+place(-79,-63,lancet,.67)+place(-44,-63,lancet,.67)+
    rep(5,i=>place(i*23,-59,lancet,.74))+rep(5,i=>place(i*23,-19,lancet,.84))+
    rep(5,i=>rect(-13+i*23,-87,4,76,earth))+
    p('M-90 -1V-28Q-90 -46 -61 -55Q-33 -46 -33 -28V-1Z',earth)+
    p('M-82 0V-29Q-81 -43 -61 -48Q-41 -43 -41 -29V0Z',deep)+
    s('M-87 0V-28Q-87 -46 -61 -51Q-37 -46 -37 -28V0',sun,3)+
    s('M-72 -2V-37M-64 -2V-41M-56 -2V-40M-48 -2V-35M-79 -24H-44','#493c39',3)+
    p('M-81 -1V-34L-68 -41V-6Z','#87583a')+s('M-78 -32V-3M-77 -20L-69 -26',brass,1.5)+
    rep(4,i=>s(`M${-84-i*5} ${i*4}h${47+i*8}`,'#dfb67c',3))+
    place(8,-89,blazon,.96)+place(88,-89,blazon,.93);
  const tower=p('M-28 0L-25 -118L22 -119L33 -3Q8 11 -28 0Z',ref('stone'))+
    p('M-27 -97L-13 -112L-11 4L-29 1Z','#f3d698')+
    p('M1 -112L23 -118L33 -3L2 7Z','#715144')+strokes(456,17,-23,-90,17,-14,'#59443a54','#ffe6a459',10)+
    p('M-31 -99L-36 -118L36 -118L30 -97L6 -90Z',ink)+
    rect(-34,-131,68,25,ref('stone'))+rect(0,-132,34,27,'#664e46')+
    rep(7,i=>rect(-34+i*10,-111,6,9,'#a9825e')+rect(-34+i*10,-111,2,9,sun))+
    p('M-42 -128L-11 -178L0 -210L12 -177L44 -128Z',ref('slate'))+
    p('M-42 -128L-12 -177L0 -210L-8 -162L-23 -128Z','#cba569')+
    s('M-45 -127H44M-43 -129L-12 -179L0 -210M1 -206L7 -160L24 -126',sun,1.8)+
    s('M-41 -124H40M-32 -105H32',earth,4)+s('M-34 -106H33',brass,1.6)+
    place(-16,-57,lancet,.83)+place(12,-60,lancet,.77)+place(-6,-26,blazon,.83)+
    s('M0 -201V-261',ink,3)+oval(0,-262,3,5,sun)+
    place(0,-254,move('banner',p('M0 0C31 -11 38 14 76 8L53 16L73 27C34 31 30 10 0 21Z','#9c3029')+
      s('M1 0C35 -8 37 15 73 8',sun,1.8)+p('M12 11L25 5L33 14L24 12L18 17Z',sun)));
  return floor(2,4,232,27)+p('M-133 -4L122 -32L197 -9L296 31L174 23L136 30L-52 13Z','#332b3196')+
    rect(2,-171,14,49,earth)+rect(0,-176,19,8,brass)+embers(9,-173,.49)+
    hall+place(-108,-5,tower,.94);
}
function granary() {
  return floor(0,0,104,16)+p('M-57 0V-47L-26 -79L8 -45V0Z',ref('stone'))+
    rect(6,-46,60,46,'#5e433b')+p('M-26 -79H27L75 -42H4Z',ref('slate'))+
    s('M-65 -42L-26 -81H27M-25 -78L6 -42H75',sun,3)+
    s('M-54 -44H6M-26 -74V-45M-51 -44V-1M4 -45V-1M33 -45V-1',earth,5)+
    rect(-42,-35,32,35,ink)+rect(-28,-62,8,12,ink)+
    rep(2,i=>rect(17+i*29,-32,11,17,'#e6a557'));
}
function grain() {
  return s('M0 0Q-2 -15 3 -27M0 -5L-8 -17M-1 -6L8 -19','#865521',2)+
    p('M0 -11L-2 -18L1 -17L1 -23L3 -21L5 -31L7 -21L4 -17L8 -18L4 -13L1 -12Z',ref('straw'))+
    s('M-1 -1Q-2 -12 4 -26M0 -6L7 -16','#ffe498',.9);
}
function acres(full) {
  const r=roll(71);
  const rows=rep(13,i=>{
    const x=i*17;
    return s(`M${x-122} -45q26 15 ${i*9-65} 99`,'#4e352e85',9)+
      s(`M${x-127} -44q26 15 ${i*9-65} 98`,'#f3ba6278',3);
  });
  const kernels=full && rep(10,j=>{
    const y=-47+j*11, x=-116-j*8;
    return rep(21+Math.round(j*1.35),i=>use('grain',x+i*10+r(-4,4),y+r(-4,6),r(64,116)/100,r(-16,10)));
  });
  const stubble=p('M-128 -49L99 -46L145 57L-197 58Z','#7e5137')+rows+
    strokes(64,64,-121,-44,104,48,'#d4a35577','#66442866',18);
  return place(0,0,stubble+(full?p('M-119 -50H95L151 56L-202 57Z',ref('straw'))+kernels:''),1,'skewX(-7)');
}
function rail(n) {
  return s(`M0 -20l${n*32} 0M0 -10h${n*32}`,earth,4)+s(`M0 -22h${n*32}`,sun,1.3)+
    rep(n+1,i=>p(`M${i*32-3} 2v-28l3 -5l4 4v27Z`,'#493a34')+rect(i*32-3,-28,2,28,brass));
}
function wagon() {
  const wheel=oval(0,0,15,15,ink)+oval(0,0,12,12,earth)+
    rep(5,i=>place(0,0,s('M-12 0H12',brass,2),1,'rotate('+i*36+')'))+oval(0,0,4,4,sun);
  return floor(0,0,74,10)+p('M-38 -43H36L27 -17H-28Z','#89502f')+
    s('M-72 -18H29M-37 -41H36M-35 -33H32M-32 -25H29',brass,3)+
    rep(5,i=>use('grain',i*13-26,-42,1.2,i*17-37))+place(-19,-13,wheel)+place(21,-13,wheel);
}
function estate(done) {
  const zone='M585 552C585 480 736 444 936 445S1338 453 1352 542C1369 639 1242 661 1014 662C805 663 587 634 585 552Z';
  const boundary=p(zone,'#f7c05912')+`<path d="${zone}" fill="none" stroke="${done?'#ffe690':'#ffdc81d6'}" stroke-width="${done?3:2}" stroke-dasharray="${done?'none':'12 6'}"/>`;
  return '<defs>'+def('grain',grain())+def('shed',granary())+def('wheat',acres(true))+'</defs>'+
    p('M0 404Q358 355 684 403T1117 445Q1365 436 1600 373V900H0Z',ref('loam'))+
    grove(18,36,286,388,901,432,54)+grove(8,29,1188,444,1624,403,67)+
    p('M372 399Q650 369 862 439L721 455L530 436ZM1176 448Q1271 420 1600 373V419L1442 437Z','#464934')+
    p('M0 399Q574 395 925 458Q1208 481 1600 397V527L980 509L379 584L0 609Z','#6a6138')+
    p('M903 479Q1226 484 1600 404L1600 460Q1212 434 1158 535Z','#b98947')+
    p('M404 553Q889 553 1191 488Q1301 482 1600 503V632L927 691L414 622Z','#ca9342')+
    strokes(54,261,401,453,1586,692,'#512f2545','#fee38b59',43)+
    p('M1155 445Q1054 463 938 518C781 586 695 578 605 759L732 764Q710 671 848 601C956 546 1092 542 1100 515Q1095 494 1001 523Q1024 492 1168 445Z',ref('street'))+
    p('M780 602Q959 643 1202 648Q1493 651 1600 531V568Q1416 687 1202 683Q938 670 748 624Z',ref('street'))+
    boundary+use('shed',1120,478,.53)+use('shed',1452,462,.87)+use('shed',1543,451,.55)+
    use('wheat',1506,523,.67)+place(1412,572,rail(6),.82,'rotate(-3)')+
    place(641,498,granary(),.83)+grove(53,6,525,545,671,532,148)+place(849,552,lordship(),1.02)+
    place(572,582,rail(6),1,'rotate(-4)')+place(888,582,rail(3),1,'rotate(-9)')+
    place(1146,572,done?move('rise',use('wheat',0,0)):acres(false))+place(952,638,rail(11),.96,'rotate(-1)')+
    use('carrier',1020,510,.68)+use('visitor',719,590,.88)+
    (done?move('lit',glow(1157,550,254,68))+move('haul',use('carrier',781,562,1.05))+
      move('wisp',use('sparks',1099,554))+place(881,638,wagon(),.98):place(1348,591,wagon(),.78))+
    use('tree',1470,638,1.05)+use('tree',1570,622,1.92)+use('tree',573,632,1.49)+
    place(504,687,rail(7),1.33,'rotate(4)')+edge(false);
}

// The river ward. Carved ridge ends, layered tiles and the brackets under
// the eaves are separate cuts, so small roofs keep the same upturned corners.
function lantern() {
  return s('M0 -7V21',ink,1.7)+rect(-4,-2,8,5,earth)+
    p('M-5 1Q-13 8 -5 18H5Q13 8 5 1Z','#9d3024')+
    oval(-1,9,5.5,8,'#e95e31')+oval(-2,9,2.8,7,'#ffcf64')+
    s('M-6 0H6M-6 18H6M0 19V26',brass,2)+s('M-2 22V28M2 22V28','#bd4a27',1.6)+
    move('lit',glow(0,11,23,26));
}
function eaves() {
  const lips=p('M-57 -42L-69 -53L-67 -43L-79 -48Q-72 -35 -56 -39M-112 -32L-126 -44L-121 -29L-128 -32L-125 -25Q-123 -17 -111 -17Z',lake)+
    s('M-52 -43Q-73 -40 -72 -48M-95 -11Q-117 -16 -125 -32L-123 -39',brass,2.2)+
    s('M-111 -14V3M-116 -5Q-112 -10 -106 -5','#d3a66b',1.2)+oval(-111,4,2.6,4,brass);
  const roof='M-64 -40Q-91 -13 -122 -28Q-111 -7 -68 -6H68Q111 -7 122 -28Q91 -13 64 -40Z';
  const ribs=rep(39,i=>{
    const u=(i-19)/19,x0=Math.round(u*63),x1=Math.round(u*97),y=-7-Math.round(u**8*5);
    return `M${x0} -40Q${Math.round(x0*1.1)} -23 ${x1} ${y}`;
  });
  return p('M-123 -26Q-98 4 -65 4H65Q105 3 123 -26L44 -17H-59Z',deep)+
    rep(15,i=>place((i-7)*11,0,p('M-7 -6V0H-4V5H4V0H7V-7Z','#88513a')+rect(-3,-6,5,8,brass)))+
    p(roof,ref('tiles'))+s(ribs,'#c2c99b94',1.3)+
    p('M-59 -39Q-78 -25 -113 -22L-89 -13L-65 -22L-47 -39Z','#8fb79b6a')+
    s('M-123 -28Q-113 -7 -65 -6H65Q109 -6 123 -28M-64 -40H64',brass,3.2)+
    s('M-63 -42H63M-123 -30Q-111 -11 -68 -9H68Q106 -9 123 -30',sun,1.3)+
    p('M-39 -41L-20 -43L-10 -48L0 -46L10 -48L20 -43L39 -41Z','#b9814e')+
    lips+place(0,0,lips,1,'scale(-1 1)');
}
function lattice() {
  return rect(-15,-45,30,45,ink)+rect(-12,-41,24,30,'#bd7545')+
    rect(-11,-35,21,20,'#f7b369')+p('M-12 -42H12V-15L-12 -26Z','#54342b9f')+
    s('M-12 -33H12M-12 -18H12M-7 -41V-10M-2 -41V-10M5 -41V-10M11 -41V-10M-9 -26L0 -34L9 -26L0 -18Z',earth,1.9)+
    s('M-15 0V-45H15M-12 -8H13',brass,1.9);
}
function landing() {
  return rect(-91,-7,182,7,ink)+rect(-90,-10,180,3,brass)+
    rep(16,i=>rect(-90+i*12,-20,4,14,earth)+rect(-90+i*12,-21,1,10,brass))+
    s('M-91 -19H92M-93 -4H93',sun,1.6);
}
function homestead(done) {
  return floor(-10,6,175,20)+p('M-102 -4V-65H89V0L29 17Z','#684f42')+
    rect(-86,-71,166,69,ref('stone'))+rect(-83,-118,154,57,ref('tilewall'))+
    rep(4,i=>use('lattice',-64+i*39,-68,.96))+
    rep(4,i=>use('lattice',(-2+i+(i>1?1:0))*32,-5,.85))+
    rect(-23,-57,46,58,deep)+rect(-15,-50,28,41,'#61352d')+
    s('M-15 -48V-6M14 -48V-6M-77 -39V1M60 -40V0','#9f422c',6)+
    s('M-11 -48V-6M18 -48V-6M-79 -40V0M62 -42V-1',brass,2)+
    rep(4,i=>s(`M${-27-i*4} ${1+i*4}h${53+i*8}`,'#c99967',3))+
    place(-4,-61,landing(),.94)+use('eave',-5,-117,.86)+use('eave',0,-49,1.04)+
    use('lantern',-86,-44,1)+use('lantern',85,-44,1)+
    (done?glow(1,-23,55,42)+use('lantern',22,-43,.82):'');
}
function kiln() {
  const wheel=oval(0,0,37,37,earth)+oval(0,0,32,32,'#bb7442')+oval(0,0,29,29,ink)+
    rep(8,i=>place(0,0,s('M0 -32V32',brass,3)+rect(-2,-41,7,6,'#e5b56c')+rect(-2,34,7,6,'#e5b56c'),1,'rotate('+i*22.5+')'))+
    oval(0,0,10,10,earth)+oval(-2,-2,5,6,sun);
  return floor(7,0,157,26)+embers(62,-131,.76)+
    p('M46 -76L52 -136H74L82 -76Z','#68514c')+
    rect(49,-140,28,8,earth)+rect(49,-141,29,2,sun)+
    s('M53 -129L47 -86M63 -130L60 -95','#dca563',2.8)+
    rect(-85,-66,115,66,'#9f6341')+
    rep(4,i=>use('lattice',-69+i*30,-7,.86))+
    use('eave',-32,-58,.71)+use('lantern',-85,-53,.8)+
    p('M18 -3Q12 -78 46 -99H80Q118 -69 106 -2L74 8Z',ref('stone'))+
    p('M49 -97H75Q105 -76 101 -20L82 -35Q82 -73 49 -97Z','#754938')+
    strokes(319,25,37,-77,89,-22,'#ffd68666','#582a1a8a',10)+
    s('M45 -94L83 -94M27 -60L40 -63L99 -58M19 -16L107 -8','#473431',4)+
    p('M39 3V-33Q62 -75 86 -32V3Z',ink)+
    p('M43 2V-24Q51 -24 53 -39L64 -23L63 -45Q76 -38 79 -4Z','#ea5536')+
    p('M48 4V-13L56 -8L66 -31L68 -16L77 -8V3Z',sun)+
    move('lit',glow(59,-20,73,62))+
    p('M-72 8L6 9L28 19L-60 24Z','#654939')+
    s('M-69 10H9M-57 20H19M-45 16H22',brass,2.7)+place(-36,-4,wheel,.8);
}
function pot(x,y,k=1) {
  return place(x,y,p('M-8 -21H8L6 -17Q23 -12 10 0H-9Q-20 -13 -5 -16Z','#6a3b2f')+
    p('M-8 -20H0L-3 -15Q-11 -10 -5 -1L-10 -2Q-16 -11 -6 -16Z','#ddb475')+
    s('M-9 -20H9M-12 -11H13','#e09a5b',2),k);
}
function stall() {
  const r=roll(68);
  return floor(0,1,166,17)+rect(-97,-52,194,40,'#482e29')+
    p('M13 -24L17 -42L28 -46L39 -42L44 -26ZM57 -26L49 -42L60 -45L67 -35L75 -30Z',lake)+
    oval(26,-42,5,6,brass)+s('M20 -47L33 -48M17 -40L28 -34',sun,1.6)+
    rect(-104,-25,208,24,'#955234')+
    rep(9,i=>rect(-101+i*25,-27,3,26,brass)+rect(-98+i*25,-24,4,24,earth))+
    rep(4,i=>rect(-96+i*62,-68,5,60,ink)+rect(-91+i*62,-67,3,49,brass))+
    rect(-110,-24,220,4,'#e2a66a')+rep(43,i=>oval(r(-94,92),r(-34,-25),4,5,['#c04a2b','#ffb740','#6c935a',sun][i%4]))+
    rep(10,i=>place(-120+i*24,0,p(`M${40-i*8} -89h16L24 -56Q12 -40 0 -56Z`,i%2?'#ab3829':'#f9cc88')+
      p('M0 -56H24Q16 -39 2 -51Z','#74282970')))+s('M-121 -56H120',sun,2)+
    use('lantern',84,-44,.73)+pot(-111,1,1.31)+pot(-94,6,.92);
}
function bazaar() {
  return floor(7,7,226,28)+p('M-157 0L121 -9L163 16L25 38Z','#31263173')+
    rect(-87,-125,174,90,ref('tilewall'))+rep(5,i=>use('lattice',-67+i*33,-78,.9))+
    place(0,-77,landing(),1)+use('eave',0,-118,.94)+use('eave',0,-75,1.28)+
    place(0,3,stall(),1.01)+use('lantern',-134,-80,1.08)+use('lantern',136,-80,1.08)+
    use('lantern',-67,-115,.89)+use('lantern',66,-115,.89)+
    place(155,23,stall(),.53)+pot(87,10,.91)+pot(76,14,.73)+
    move('lit',glow(4,-29,127,48));
}
function festoons() {
  const curve=(x,y,dx,dy,h,n) => place(x,y,s(`M0 0Q${dx/2} ${dy/2+h} ${dx} ${dy}`,ink,2)+
    rep(n,i=>{
      const t=(i+.5)/n;
      return use('lantern',Math.round(t*dx),Math.round(dy*t+2*t*(1-t)*h),i%2?.69:.92);
    }));
  return curve(828,445,89,-27,59,3)+curve(1078,446,175,17,68,5)+curve(1384,464,154,-43,64,5);
}
function ward(done) {
  const base='M0 354Q378 386 680 440Q1059 519 1288 470L1600 380V898H0Z';
  return '<defs>'+def('lantern',lantern())+def('eave',eaves())+def('lattice',lattice())+'</defs>'+
    p(base,ref('bank'))+grove(57,17,432,487,833,489,121)+grove(50,17,1338,473,1600,417,109)+
    p('M128 464Q458 486 613 442L889 485Q962 515 1426 452Q1584 426 1600 441V576Q1494 570 1289 596Q939 628 328 555Z','#805f47')+
    p('M421 495Q657 439 982 503Q1101 550 1422 476L1600 583L1600 740L421 707Z',ref('bank'))+
    s('M860 470Q1071 531 1494 423',ink,9)+s('M860 467Q1071 528 1494 420',brass,2)+
    rep(16,i=>rect(1153+i*17,467-i*2-i*i*.072,4,21,ink))+
    s('M1148 475Q1294 454 1410 427',ink,3)+s('M1148 473Q1294 452 1410 425',brass)+
    p('M752 509Q1051 560 1488 481L1600 508Q1271 542 1093 564Q814 617 751 711L526 681Q855 559 954 557Q772 557 752 509Z',ref('street'))+
    p('M804 581Q1072 560 1600 621L1600 659Q1014 605 774 622Z',ref('street'))+
    strokes(163,201,488,506,1584,689,'#41272a5e','#ffe4ab54')+
    place(991,499,kiln(),.93)+pot(1086,512,.86)+pot(1069,518,.77)+
    place(749,558,homestead(done),1.09)+grove(653,6,533,556,635,573,110)+
    p('M1134 573L1186 516L1384 501L1452 567L1348 598L1226 593Z','#ac78457d')+
    p('M1144 569L1194 519L1379 507L1441 565L1345 591L1221 584Z','#ffdf9759')+
    s('M1152 557L1427 549M1181 535L1411 531M1170 575L1382 578M1233 518L1200 580M1310 512L1311 589M1360 509L1394 575M1262 514L1248 588','#9270528c',2)+
    s('M1149 554L1134 573L1172 580M1180 528L1190 515L1237 513M1364 506L1383 504L1401 523M1434 549L1449 568L1414 578',sun,3)+
    place(1511,521,homestead(false),.62)+pot(1449,578,1.17)+pot(1469,581,.83)+
    (done?move('rise',place(1294,575,bazaar(),1.08)+festoons())+move('haul',use('carrier',971,567,1.16))+
      use('visitor',1377,609,1.12)+use('carrier',1322,623,1.32)+use('visitor',1184,599,.91):'')+
    use('visitor',833,593,1.08)+use('carrier',1106,532,.76)+
    use('tree',1570,663,1.61)+use('tree',548,619,1.39)+edge(true)+
    place(1502,636,landing(),1.4,'rotate(-10)')+place(645,643,landing(),1.6,'rotate(4)');
}

export function borough(id, done) {
  const jade=id==='xuanyao_dynasty';
  if (!jade && id!=='aegis_kingdom') return '';
  return support(jade)+(jade?ward(done):estate(done));
}
