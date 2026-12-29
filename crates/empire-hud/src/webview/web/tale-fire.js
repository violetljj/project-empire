// Ground planes and foreground actors for the two fire tales. These are ink
// drawings in the 1600 × 900 spread, not sprites or a second world camera.
const rows = (n, fn) => Array.from({ length: n }, (_, i) => fn(i)).join('');
const tint = key => 'url(#fr-' + key + ')';
const p = (d, fill, edge, w = 1) => '<path d="' + d + '" fill="' + fill + '"' +
  (edge ? ' stroke="' + edge + '" stroke-width="' + w + '"' : '') + '/>';
const pen = (d, c, w) => p(d, 'none', c, w);
const oval = (x,y,a,b,c) => '<ellipse cx="'+x+'" cy="'+y+'" rx="'+a+'" ry="'+b+'" fill="'+c+'"/>';
const rect = (x,y,w,h,c) => '<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="'+c+'"/>';
const g = (t, art) => '<g transform="'+t+'">'+art+'</g>';
const at = (x,y,art,s=1) => g('translate('+x+' '+y+') scale('+s+')',art);
const motion = (name, art) => '<g class="fr-'+name+'">'+art+'</g>';
function gradient(id, stops, radial=false) {
  const tag = radial ? 'radialGradient' : 'linearGradient';
  return '<'+tag+' id="fr-'+id+'"'+(radial?'':' x2="0" y2="1"')+'>'+
    stops.map((c,i)=>'<stop offset="'+(i/(stops.length-1))+'" stop-color="'+c+'"/>').join('')+'</'+tag+'>';
}
function tile(id,w,h,art) {
  return '<pattern id="fr-'+id+'" width="'+w+'" height="'+h+'" patternUnits="userSpaceOnUse">'+art+'</pattern>';
}
const dark='#0b1a27', iron='#211a26', tar='#31222a', amber='#d27840', gold='#ffd683', white='#fff5bb';
const jade='#176264', teal='#379086', obsidian='#172b33', clay='#b16842', crimson='#ac3e2d';
// Dry-brush flecks across the near plane. Keep the grain stationary while
// the figures move and leave the sky (already printed by the plate) alone.
function stipple(){
  const marks = n=>rows(160,i=>'M'+((37*i+n*29)%61)+' '+((i*i*7+n*17+i*11)%53)+'h'+(i%6?1:2));
  return '<defs>'+tile('tooth',61,53,pen(marks(1),'#ffebc714',.88)+pen(marks(2),'#170f2826',.74))+'</defs>'+
    p('M0 429Q386 256 700 368T1121 362T1600 314V786H0Z',tint('tooth'));
}
function lamps() {
  return gradient('flare',['#ffef97d4','#ff903846','#ff681500'],true)+
    gradient('heart',['#fffcc8','#ffcb4f','#f45420','#8b3326'])+
    gradient('pool',['#ffaf66a0','#ff9a375b','#fa752800'],true)+
    gradient('night',['#0a182200','#0c1b29ce','#091725']);
}
function firelight(x,y,s) {
  return at(x,y,oval(0,-12,43,49,tint('flare'))+motion('lick',
    p('M-15 1C-26 -12 -9 -21 -13 -32Q-6 -31 -5 -21Q6 -32 0 -51C22 -36 5 -19 11 -10L17 -22Q24 -11 14 1Z',tint('heart'))+
    p('M-8 1Q-1 -14 -5 -24Q5 -15 3 -8L9 -15L8 1Z',white))+
    motion('sparks',pen('M-7 -28l-1 -4M11 -36l2 -7M-1 -53l-2 -4M-16 -38l-2 -2',gold,1.8)),s);
}
function pine(x,y,s,shade) {
  const crown = rows(9,i=>at((i%3)-1,-92+i*9,p('M0 -15Q-7 -3 -20 1L-14 1L-23 6L-9 4L-14 8L2 4L14 8L11 4L24 7L17 2L21 2Q8 -4 5 -10Z',shade),.28+i*.121));
  return at(x,y,p('M-4 0L1 -113L4 0Z',shade)+crown,s);
}

function smithInks() {
  return gradient('soot',['#302637','#5b3031','#ba542c','#552634'])+
    gradient('burn',['#552633','#bc4624','#ff9c33','#ffe96c'])+
    gradient('slate',['#465363','#1d3449','#253343'])+
    gradient('creek',['#263d4b','#193042','#2e5360','#172835','#102232'])+
    gradient('rock',['#634242','#342731','#121e2f'])+
    gradient('fume',['#ff814741','#e4805552','#f6b45800'])+
    tile('brick',46,20,pen('M0 0H46M0 10H46M0 0V10M23 10V20','#2118288d',1.6)+
      pen('M2 2H19M26 12H34M41 2H45M6 12H13','#ffb47065',1.4)+rect(25,14,13,5,'#35183830'))+
    tile('slates',28,16,pen('M0 0H28M0 8H28M12 0l-2 8M25 8l-3 8','#101d2b',2)+
      pen('M0 2H21M5 10H24','#66909a70',1))+
    tile('plank',42,17,pen('M0 1H42M3 9Q17 7 25 9T42 10M7 13H28','#1917298f',1.3)+
      pen('M0 3H37M19 5H29','#f7a36666',1));
}
function stream() {
  return p('M0 377Q270 270 510 417L740 469Q821 442 932 446Q1094 439 1243 468L1470 409L1600 414V893H0Z',tint('creek'))+
    p('M0 416Q170 337 441 363L571 409L661 448L849 482L730 467L631 462L418 443L0 490Z','#1c3240')+
    rows(17,i=>pine(372+i*20,437+(i*5)%18,1.04+Math.sin(i*1.7)*.42,'#1a303e'))+
    p('M0 440Q380 374 593 422L720 455L809 496L592 533L0 555Z','#162637')+
    rows(11,i=>pine(459+i*26,489+(i*7)%15,.44+(i*17)%10*.116,'#101f2e'))+
    p('M684 487Q749 449 785 453T885 426L923 444L896 488Z','#253744')+
    pen('M716 487l81 -28l39 1l49 -28M547 492Q727 506 825 482','#90cbd042',2)+
    rows(77,i=>rect(483+(i*293)%1104,490+(i*157)%240,8+i*11%45,1+i%2,['#6bafbd6e','#d69a7450','#86a1b333'][i%3]));
}
function trestle(){
  const support = p('M-7 111L-5 0H7L11 110ZM3 90L73 5H84L9 107ZM4 16L76 111H65L0 29Z',tar,iron,2)+
    pen('M-3 86V20M9 85L67 14M13 28L68 105','#a8643d',1.8)+
    p('M-14 8H22L10 18H-11Z',iron)+oval(0,22,2,2,amber);
  return at(563,581,g('skewY(4)',rows(4,i=>at(80*i,0,support))+
    rect(-20,-7,360,25,tar)+rect(-20,-7,360,3,amber)+rect(-20,6,360,9,iron)+
    rows(19,i=>at(16*i,0,p('M0 0l4 -16h8L10 0Z','#ae7953')+rect(0,0,10,6,'#69413a')+oval(4,2,1.6,1.3,amber)))+
    pen('M-10 -17H310M-10 -5H310',iron,5)+pen('M-10 -20H310M-10 -8H310','#ffbc76',2)));
}
function oreCart(){
  const wheel = oval(0,0,11,11,iron)+oval(0,0,8,8,amber)+oval(0,0,6,6,tar)+oval(0,0,2,2,gold);
  const ore = p('M-39 -34L-32 -49L-16 -47L-3 -61L13 -55L21 -44L31 -47L38 -32Z','#253140')+
    p('M-30 -48L-17 -47L-23 -41L-35 -43ZM-13 -49L-3 -60L11 -54L3 -48ZM16 -50L25 -45L30 -46L37 -39L22 -41Z','#9d8690');
  const cart = motion('payload',ore)+p('M-45 -41H45L32 -11H-33Z','#955038',iron,4)+
    p('M25 -38L42 -38L31 -13H15Z','#603333')+
    pen('M-45 -42H45M-35 -24H32M-32 -9H35',amber,3)+
    pen('M-24 -41L-18 -14M19 -40L13 -14M-45 -36H44',iron,4)+
    rows(4,i=>oval(-37+i*24,-36,1.6,1.6,gold))+at(-21,-8,wheel)+at(21,-8,wheel);
  return at(665,578,motion('truck',cart));
}
function furnace(done){
  const cone = p('M-34 0L-15 -172H13L32 -6Z',tar)+
    p('M-34 0L-15 -172H13L32 -6Z',tint('brick'))+p('M-34 0L-15 -172H-4L-17 0Z','#a05836ae')+
    rows(5,i=>rect(-30+i*3,-31-i*29,55-5*i,6,iron))+
    rect(-23,-179,45,12,iron)+rect(-22,-179,43,3,'#fc9d55')+oval(0,-179,51,50,tint('pool'))+
    motion('plume',p('M-19 -177C-9 -200 -71 -204 -67 -244C-67 -263 -105 -278 -161 -292H-14C23 -246 -19 -201 14 -179Z',tint('fume')));
  const mouth = 'M-76 -12V-77A76 76 0 0 1 76 -77V-12Z';
  const arch=rows(19,i=>g('translate(0 -77) rotate('+(-85+i*9.4)+')',
    p('M-6 -77L-8 -101H8L6 -77Z',i%3?'#753834':'#944b34',iron,1)+pen('M-6 -79H6',gold,3)));
  const flame=motion('blaze',rows(15,i=>at(-63+i*9,-12,g(i%3?'scale(-1 1)':'scale(1)',
    p('M-10 0Q-16 -18 2 -34L-1 -47Q15 -33 8 -13L17 -18L10 0Z',i%3?'#ffbb4499':'#fff2acba')),.65+Math.sin(i*1.6)*.33+(done ? .68 : .13))));
  const shaft = 'M-147 0V-91L-118 -155L-64 -196H99L142 -163L172 -65V0Z';
  return at(982,608,at(-60,-134,cone,.91)+at(25,-118,cone,.76)+
    p(shaft,tint('soot'),iron,4)+p(shaft,tint('brick'))+
    p('M-150 -91L-117 -155L-64 -196L-98 -143L-119 -88V0H-149Z','#2d2333b0')+
    p('M108 -189L138 -163L171 -65V-1H131V-73Z','#25192a99')+
    p('M-116 -148L-71 -193H109L141 -164L131 -152L100 -179H-60Z',iron)+
    pen('M-106 -160L-69 -190H105L135 -163M-67 -177H89',amber,2)+
    rows(2,j=>at(j?115:-117,0,rect(-9,-150,18,152,iron)+rect(-7,-148,3,147,amber)+
      rows(3,i=>rect(-14,-148+i*61,28,9,tar)+oval(-1,-143+i*61,2,2,'#a15a3d'))))+
    p(mouth,tint('burn'),iron,6)+p(mouth,tint('brick'))+arch+
    rows(6,i=>rect(-93,-76+i*11,15,10,tar)+rect(77,-76+i*11,15,10,tar))+
    pen('M-76 -72V-14M76 -79V-15','#ff9248',4)+
    p('M-15 -187L16 -187L11 -150L0 -141L-10 -150Z','#653434',amber,3)+
    oval(0,-168,6,6,'#e7904c')+oval(0,-167,2,2,tar)+
    oval(0,-54,done?239:191,done?146:116,tint('flare'))+flame+
    rows(19,i=>at(-72+8*i,-10,p('M-9 3L-8 -8L-1 -13L8 -10L13 0Z','#54262a','#fe8948',1),.44+i*7%11/14))+
    p('M-140 -13L91 -13L139 8H-138Z',tint('burn'))+rect(-137,6,280,15,iron)+
    pen('M-137 7H144M-89 -13H78','#ffa653',3)+
    motion('sparks',rows(28,i=>pen('M'+(-66+i*31%135)+' '+(-29-i*7%84)+'l-2 -4',white,i%3+1))));
}

// Iron-bound half timbering. Left eaves are seated on the furnace ledge;
// the delivery bench crosses both thresholds, not the water beyond them.
function arsenal(){
  const blade = p('M-3 0L-7 -94L0 -116L7 -94L3 0Z','#9cabb1',iron,2)+
    p('M0 -112L6 -94L1 -4Z',white)+pen('M-13 -9H14M0 0V11',amber,5)+oval(0,13,4,4,gold);
  const rack = rows(6,i=>at(3+i*14,0,g('rotate(-5)',blade),.89+(i%3)*.04))+
    rect(-12,-25,104,9,iron)+rect(-12,-24,103,2,amber);
  const shield = p('M-32 -32L0 -43L32 -32L28 6L0 34L-28 6Z',jade,gold,4)+
    p('M0 -41L29 -31L26 4L0 31Z','#164354')+pen('M-21 -21L20 10M-21 10L21 -21',gold,5)+
    oval(0,-5,12,12,amber)+oval(0,-5,8,8,gold)+oval(-2,-8,3,3,white);
  const roof = 'M-210 -151L-70 -265L114 -248L220 -145L63 -133Z';
  return at(1311,612,
    p('M-176 8V-142L-62 -237L178 -158V4Z','#542a2b')+
    rect(-167,-136,350,139,tint('plank'))+rect(31,-137,151,141,'#1e1e2ac2')+
    p(roof,tint('slate'),dark,6)+p(roof,tint('slates'))+
    p('M-193 -149L-70 -255L46 -143Z',tar,iron,9)+
    pen('M-168 -146L-73 -239L-67 -239L32 -145M-146 -154L-78 -169L-2 -153M-70 -242V-159',amber,4)+
    pen('M-206 -146L-70 -265L65 -134L217 -145',iron,15)+
    pen('M-209 -155L-70 -273L67 -143L220 -154M-70 -272L113 -254L220 -154','#d88d55',3)+
    pen('M-113 -241L-70 -263L-27 -231M68 -148L211 -158','#a04b30',5)+
    rect(-185,-160,239,21,iron)+rect(-188,-159,244,3,amber)+
    rows(16,i=>oval(-169+i*14,-152,2,2,'#b37b51'))+
    rows(5,i=>at(-164+i*83,0,rect(-8,-148,16,151,iron)+rect(-8,-138,3,135,'#a06447')+
      pen('M-4 -90L35 -144',iron,9)+rect(-14,-32,28,37,'#19212a')+rect(-14,-32,28,3,'#aa7548')))+
    rows(2,i=>at(37+i*72,-52,
      rect(-17,-63,54,58,'#321e28')+rect(-13,-59,46,55,tint('burn'))+
      pen('M-2 -62V0M11 -62V0M23 -62V0M-16 -29H33M-20 0H40',iron,5)+
      oval(11,-29,61,68,tint('pool'))))+
    rect(-148,-114,141,116,iron)+
    at(-130,-17,rack)+at(-52,-13,shield,.79)+at(-89,-9,shield,.85)+
    at(-70,-184,g('rotate(-43)',at(0,40,blade))+g('rotate(43)',at(0,40,blade))+at(0,6,shield,.89))+
    rows(2,i=>at(-165+i*187,-130,pen('M0 0V17',tar,3)+rect(-8,18,16,22,amber)+
      rect(-5,19,10,19,white)+pen('M-10 16H10M-10 40H10',iron,4)+oval(0,31,41,54,tint('flare'))))+
    pen('M-175 4H195',amber,6));
}
function yard(){
  const plinth = 'M801 614L1141 541L1456 531L1607 630L1302 670L776 648Z';
  const crate = rect(0,0,77,58,'#8d5034')+rect(0,0,77,58,tint('plank'))+
    p('M77 0L102 -13V40L77 58Z',tar)+p('M0 0L21 -13H102L77 0Z',amber)+
    pen('M3 56V3H75V55H4L74 5',tar,6)+pen('M5 50L66 4M0 0H77','#d59457',1.7);
  return p('M781 615H1579L1660 653V785H782Z',tint('rock'))+
    p('M781 615H1579L1660 653V785H782Z',tint('brick'))+
    p(plinth,'#805039',tar,5)+p(plinth,tint('plank'))+
    pen('M777 648L1298 671L1600 630','#d79150',4)+
    pen('M802 633L1290 653L1555 617M880 650V722M1129 659V735M1416 654V735',tar,13)+
    at(1488,556,crate,.86)+at(1549,590,crate,.89);
}
function survey(){
  const post = p('M-6 2L-3 -50L0 -57L6 -49L6 4Z',tar)+pen('M-4 -51V0','#c39363',2)+
    pen('M-6 -37H6M-6 -33H6',gold,2)+p('M0 -48L-38 -45L-28 -36L-44 -31L0 -34Z','#ffd368');
  return at(1308,550,oval(0,0,199,113,tint('pool'))+
    p('M-164 -32L80 -49L193 38L-111 58Z','#4a2b30bc')+
    '<path d="M-157 -32L83 -51L189 38L-116 56Z" fill="none" stroke="#ffd579" stroke-width="3" stroke-dasharray="14 5"/>'+
    at(-157,-32,post,.8)+at(82,-50,post,.85)+at(188,38,post)+at(-115,57,post)+
    rows(4,i=>at(-55,64-i*9,p('M0 0L120 -8V-17L0 -9Z','#a7643c',tar,1.5)+pen('M0 -9L120 -17','#ebb06c',2)+rect(-10,-9,12,9,'#633b35'))));
}
function porter(done){
  const tool = done ? p('M-49 -69L-93 -133L-92 -150L-78 -141L-40 -73Z','#a2adb1',tar,2)+
    p('M-92 -148L-78 -141L-47 -86Z',white)+pen('M-62 -72L-40 -88',gold,5)
    : pen('M-52 -55L-43 -119','#b27942',5)+p('M-65 -117L-23 -110L-26 -94L-68 -101Z','#565662',iron,2)+pen('M-65 -115L-25 -108',gold,2);
  return at(1469,635,oval(4,3,67,10,'#1a192aa5')+
    p('M-22 -60L15 -65L28 -43L37 -8L34 0L9 1L11 -11L16 -14L1 -42L-12 -30L-20 -4L-40 -2L-46 -7L-34 -12L-34 -40Z','#19232f',iron,2)+
    pen('M-33 -13L-19 -12M12 -10L32 -13M-33 -31L-17 -27M13 -32L30 -36','#865037',4)+
    p('M-7 -116L11 -107L23 -84L14 -64L23 -43L1 -33L-29 -42L-24 -66L-32 -94Z','#814331',iron,2)+
    p('M-28 -93L-11 -101L13 -84L19 -64L-22 -61L-29 -52L-19 -95Z','#543032')+
    pen('M-20 -109L9 -83L15 -57M-25 -67L18 -62M-21 -57L-23 -42',amber,3)+
    oval(-9,-84,3,3,gold)+oval(-7,-64,3,3,gold)+
    p('M-29 -125L-5 -127L2 -113L-5 -102L-2 -93L-18 -94L-24 -105L-37 -110L-30 -116Z','#ac5b36',tar,2)+
    p('M-31 -110L-14 -111L-10 -105L-23 -90L-32 -96Z','#46262b')+
    p('M-35 -119L-26 -135L-6 -135L4 -124L8 -111L-5 -113L-9 -120Z','#354255',iron,2)+
    pen('M-35 -120L-12 -123L-1 -118M-30 -108L-25 -105',gold,2)+
    tool+p('M5 -97L10 -79L-6 -59L-42 -65L-49 -59L-56 -70L-51 -79L-45 -76L-15 -78L-10 -93Z','#995234',iron,2)+
    p('M-28 -81L-20 -61L-38 -64L-41 -79Z',tar)+pen('M-37 -81L-33 -64M-27 -79L-22 -63',amber,3)+
    p('M-12 -99Q-3 -111 8 -99L17 -84L-2 -74L-17 -76Z','#465066',iron,3)+
    pen('M-12 -98Q-1 -109 7 -97M-53 -77L-47 -72M-40 -78L-18 -78',gold,2));
}
function foundry(done){
  const boulder = p('M-76 -12L-63 -49L-25 -72L18 -61L50 -42L80 -10L43 0L-64 3Z','#221f2e')+
    p('M-76 -12L-63 -49L-25 -72L-19 -51L-29 -26L-59 -37ZM-18 -51L10 -63L43 -46L31 -18Z','#47505a')+
    p('M-28 -71L17 -62L-19 -52ZM55 -34L78 -14L43 -6L39 -23Z','#b66448')+
    pen('M-54 -54l23 -11l25 18l-17 12l11 17l-4 9M35 -49L47 -34L37 -14','#e39153',3);
  return '<defs>'+lamps()+smithInks()+'</defs>'+stream()+
    oval(967,644,254,107,tint('pool'))+trestle()+yard()+furnace(done)+
    (done?arsenal():survey())+
    p('M1024 591L1170 615L1233 605V626L1179 640L1024 607Z',iron)+
    pen('M1023 588L1171 613L1233 604','#d28045',4)+
    rows(12,i=>rect(1029+i*12,594+i*2,5,6,'#714037'))+
    (done?motion('steel',p('M1021 579L1059 586L1064 594L1025 588Z',white,gold,2)+oval(1042,588,34,16,tint('flare'))):'')+
    porter(done)+oreCart()+at(506,582,boulder,1.74)+at(556,604,boulder,.85)+at(454,579,boulder,1.42)+
    rows(3,i=>at(657+i*178,669+i*17,boulder,.43+i*.24))+
    rows(18,i=>rect(770+i*113%297,666+i*17%54,22+i%17,1.8,i%2?'#ec814666':'#8d9fa86e'))+
    p('M0 546L317 492L439 531L578 616L689 687L902 724L1292 748L1461 692L1600 615V900H0Z',dark)+
    pine(461,684,3.11,dark)+pine(510,723,2.07,dark)+pine(1587,705,2.24,dark)+pine(1542,711,1.42,dark)+
    rect(0,639,1600,163,tint('night'))+rect(0,802,1600,98,'#091725');
}

// The pale pavement narrows towards the last flight of the far sanctuary.
// Two-sided gate stones face the same sun, even on opposite sides of the road.
function sunInks(){
  return '<g id="fr-agave">'+agave()+'</g>'+gradient('court',['#ffda8a','#d99d60','#b5774d','#613f3a'])+
    gradient('sunrise',['#fffbd469','#ffd99358','#ffc26900'],true)+
    gradient('canal',['#315656','#4e8171','#1c4a4b'])+
    gradient('leaf',['#356559','#183f39','#132f35'])+
    gradient('mantle',['#55b0a0','#225052','#172936'])+
    tile('limestone',54,29,pen('M0 1H54M0 15H54M20 1V15M46 15V29','#6a383345',1.5)+
      pen('M25 4H46M10 17H35M11 9H18M47 23H54','#fff1ab82',1.6))+
    tile('fret',36,17,rect(0,0,36,17,obsidian)+
      pen('M0 14H23V4H5V9H16M35 14H29V-1',gold,3));
}

function sunSeal(){
  return oval(0,0,32,32,obsidian)+oval(0,0,30,30,gold)+oval(0,0,27,27,jade)+
    rows(12,i=>g('rotate('+i*30+')',p('M-5 -15L0 -26L5 -15Z',gold)+rect(-1.4,-23,2.8,5,clay)))+
    oval(0,0,15,15,crimson)+oval(0,0,11,11,gold)+oval(-1,-1,8,8,'#df8e39')+oval(-3,-3,4,4,white);
}
function pillar(x,y,s){
  const face = 'M-42 -20L-32 -135H26L38 -15Z';
  const flag = p('M27 -149H70Q74 -75 96 -56L72 -61L59 -48Q41 -63 38 -105Z',crimson,'#6d3027',2)+
    pen('M36 -145Q46 -58 61 -60M64 -147Q68 -89 84 -64',gold,3)+
    p('M49 -124L63 -112L57 -99L45 -111Z',gold)+pen('M34 -136H68M39 -131H70',clay,1);
  return at(x,y,oval(5,3,93,15,'#3929314d')+
    pen('M12 -149H83',obsidian,6)+oval(82,-149,5,5,gold)+flag+
    p(face,'#dd9f56')+p(face,tint('limestone'))+
    p('M25 -139L62 -125L74 -16L37 -6Z','#6f4537')+
    p('M29 -137L37 -121L45 -16L38 -11Z',clay)+
    pen('M-30 -137L-40 -16H35M-35 -63L28 -62',gold,4)+
    p('M-27 -126H18L24 -55L-5 -36L-34 -54Z',jade,'#7c4531',3)+
    p('M-25 -115H18L15 -75L0 -56L-10 -62L-20 -72Z','#1b4145')+
    p('M-29 -104L-6 -91L20 -104L18 -77L7 -83L2 -70H-11L-16 -82L-24 -78Z',gold)+
    p('M-20 -95L-8 -90L-11 -85L-18 -88ZM14 -95L3 -90L6 -85L11 -88Z',obsidian)+
    pen('M-16 -59L-4 -51L9 -60M-18 -65L-4 -57L9 -66',gold,3)+
    rect(-44,-144,82,23,'#793b30')+rect(-43,-141,81,17,tint('fret'))+
    p('M38 -143L75 -133V-115L38 -121Z',tar)+
    p('M-51 -148H40L78 -137L45 -131H-51Z',jade)+pen('M-51 -145H43L78 -136',gold,4)+
    rect(-29,-161,58,14,obsidian)+rect(-34,-166,67,8,amber)+
    firelight(0,-167,.96)+at(-4,-122,sunSeal(),.61)+
    p('M-46 -35H42L77 -27V0H-46Z','#704339')+rect(-47,-34,92,33,clay)+
    rect(-47,-32,93,7,gold)+rect(-52,-15,101,14,tint('fret'))+rect(-55,0,113,7,'#f2b354'),s);
}
function frond(x,y,s,turn,color){
  const leaf = p('M0 0Q14 -68 -10 -118L-32 -146L-22 -125L-39 -140L-29 -123L-56 -146Q-53 -120 -31 -91L-45 -100L-29 -78L-42 -86Q-34 -40 0 0Z',color)+
    pen('M0 0Q-18 -100 -49 -138M-18 -66L-39 -82M-25 -87L-25 -110','#91b76749',2)+
    p('M0 -70L-11 -121L-31 -142Q-6 -105 0 -70Z','#e1d27f38');
  return at(x,y,g('rotate('+turn+')',leaf),s);
}
function agave(){
  return rows(9,i=>frond((i%2)*12,4,i%2 ? .71 : 1,-52+i*18,i%3?tint('leaf'):'#122e32'))+
    rows(5,i=>at(0,-9*i,p('M1 0L-17 -17L-3 -12L2 -8L18 -27L13 -9Z',i%2?'#d66935':'#ad412d')+
      pen('M-16 -16L-4 -10M16 -24L10 -11',gold,2),.74-i*.061));
}
function thicket(x,y,s){
  return at(x,y,g('rotate('+(x*11%43-19)+')','<use href="#fr-agave"/>'),s);
}
function avenue(){
  const road = 'M1121 392L1289 392L1407 498L1656 665L1451 797H222L413 608L873 501Z';
  return p('M0 370L489 353Q737 454 943 410L1152 440L1366 400L1600 336V751H0Z',tint('canal'))+
    rows(46,i=>rect(533+i*271%995,426+(i*103)%160,14+i%32,1.5,'#d2e7b455'))+
    rows(9,i=>thicket(405+i*57,453+i%4*9,.55+i*7%5*.14))+
    rows(6,i=>thicket(1354+i*56,425-i*13,.57+i%3*.15))+
    p('M347 593L899 485L1100 396H1306L1418 476L1600 541V800H360Z','#524139')+
    p(road,tint('court'))+p(road,tint('limestone'))+
    rows(7,i=>{
      const y=395+i*i*2,x=1121-i*i*4,w=164+i*i*7.12;
      return rect(x,y,w,i*1.65+2,'#936244')+rect(x,y,w,1+i*.4,white);
    })+
    p('M1104 400L1121 395L917 513L572 587H529L898 498ZM1295 393L1308 395L1456 493L1568 553L1429 507Z','#8e5b35')+
    pen('M1115 399L917 504L524 596M1297 396L1422 498L1582 568','#ffe690',6)+
    pen('M896 520L1432 517M814 546L1491 545M660 585L1550 581M561 639L1607 636','#7142379c',5)+
    pen('M905 524L1410 522M837 550L1489 550M677 591L1555 586M572 645L1569 643','#ffdd9185',3)+
    pen('M1153 498L934 694M1034 498L509 683M1233 499L1271 688M1335 497L1544 650','#77432f77',3)+
    rows(46,i=>rect(654+(i*143)%800,525+i*179%195,4+i%15,1.1,i%2?'#492e2940':'#ffdf94bb'))+
    pillar(1096,429,.32)+pillar(1341,438,.38)+pillar(1051,458,.48)+
    pillar(1373,463,.56)+pillar(989,506,.81)+pillar(1456,555,1.14)+
    oval(1177,422,303,182,tint('sunrise'))+
    '<g opacity=".47">'+g('translate(1248 620) scale(3.78 .97)',sunSeal())+'</g>'+
    p('M1172 362L1248 357L901 682L654 716ZM1250 362H1280L1163 617L1089 642Z','#ffd78c1a')+
    motion('sparks',rows(26,i=>oval(860+i*67%583,404+i*151%142,1.4,1.3,'#fff0bad9')));
}

function eagleHelm(){
  const crown = rows(12,i=>g('rotate('+(-88+i*8.7)+')',at(0,-15,
    p('M0 0Q-11 -12 -4 -34L0 -46Q6 -30 4 -13Z',i%3?'#16625c':crimson,'#142633',1)+
    pen('M-2 -31L0 -4',i%3?'#6cb296':'#ed9b43',1.4)+pen('M-3 -35L0 -44L2 -35',gold,1.6),.82+Math.sin(i*.27)*.42)));
  return crown+
    p('M-18 15L-21 -9L-11 -22L12 -19L17 -5L13 8L17 21L-5 22Z','#5e382b',obsidian,2)+
    p('M-3 -5L10 -9L17 1L21 7L16 8L12 15L6 14L7 23L-8 22Z','#ab623a')+
    p('M-22 -3Q-19 -30 11 -22L23 -13L34 -11L41 -3L39 8L31 -1L22 0L9 -6L0 -1L-9 13L-24 6Z',gold,obsidian,2.3)+
    p('M-20 -13L-4 -6L2 -18L21 -13L17 -6L7 -10L-2 -4L-12 6Z','#9c512b')+
    pen('M-18 -15L1 -22L19 -14L24 -13L33 -10',white,2.4)+
    oval(11,-13,5,4,obsidian)+oval(12,-14,2,2,white)+
    pen('M6 2L12 1M8 10H14',obsidian,2)+oval(-8,3,8,8,obsidian)+oval(-8,3,6,6,gold)+
    oval(-8,3,3,3,teal)+p('M-10 11L-17 28L-8 24L-4 11Z',gold);
}
function stride(prisoner){
  const leg = p('M-9 -10L10 -10L8 32L1 53L5 68L17 74L17 78L-6 79L-10 69L-9 53L-13 34Z','#8a4933',obsidian,2)+
    p('M-10 32L6 30L2 60L-8 63Z',prisoner?tar:jade)+
    pen('M-11 33L6 31M-11 39L5 37M-8 61L4 59',prisoner?amber:gold,3)+
    p('M-9 66L2 64L6 71L17 76L19 81H-10Z',obsidian)+pen('M-3 70L5 71M2 75L9 76',clay,1.7);
  return at(-9,-76,g('rotate(17)',motion('rear',leg)))+
    at(10,-76,g('rotate(-18)',motion('fore',leg)));
}
function hunter(escort = false){
  return stride(false)+
    p('M-16 -144Q-47 -143 -45 -112L-52 -61L-98 -53L-69 -50L-81 -39Q-24 -46 -7 -65L18 -91L16 -128Z','#16484c',obsidian,2)+
    pen('M-46 -102L-51 -65L-68 -54M-31 -122L-43 -64L-72 -48',teal,3)+
    p('M-18 -136L14 -137L30 -115L17 -91L32 -67L-22 -69L-13 -95L-31 -119Z',tint('mantle'),obsidian,2)+
    p('M-18 -94L13 -95L27 -52L15 -41L1 -50L-4 -81L-22 -71L-38 -64Z',crimson,obsidian,2)+
    pen('M2 -83L7 -54L17 -49L24 -56M-21 -90L16 -92',gold,3)+
    p('M-20 -137L3 -115L23 -132L27 -112L7 -101L-16 -118Z',gold,obsidian,2)+
    pen('M-15 -133L3 -121L18 -130',jade,3)+oval(5,-113,6,6,crimson)+
    p('M24 -127L34 -105L65 -105L74 -110L80 -103L71 -94L35 -90L24 -96L14 -113Z','#995333',obsidian,2)+
    p('M39 -106H60L58 -93L40 -92Z',jade)+pen('M41 -105L43 -93M55 -106L57 -94',gold,3)+
    at(0,-150,eagleHelm())+
    p('M-27 -127L-57 -90L-39 -78L-11 -97Z','#6f3c2e',obsidian,2)+
    pen('M-26 -119L-12 -106M-32 -110L-21 -100',gold,4)+
    at(-37,-82,sunSeal(),1.17)+
    g('translate(71 -103) rotate('+(escort?-66:-44)+') translate(-71 103)',
    pen('M-20 -52L121 -131',obsidian,6)+pen('M-19 -54L121 -132',gold,1.6)+
    p('M104 -132L147 -146L118 -119L112 -119Z',obsidian,gold,2)+
    p('M111 -129L141 -143L116 -125Z','#8db8b0')+
    p('M103 -125L74 -130L93 -121L79 -114L104 -119Z',crimson))+
    oval(71,-103,6,5,'#b6673c')+pen('M69 -108l4 6M72 -108l4 5','#edab6a',1.7);
}
function helm(){
  return p('M-15 -12L4 -14L15 -2L9 12L-4 22L-12 15L-16 4Z','#ac6346',iron,2)+
    p('M-21 -4Q-19 -30 9 -24L19 -12L18 8L10 19L6 -1L-18 3Z','#435465',obsidian,2)+
    p('M-23 -4L-18 -12Q-3 -17 20 -11L22 -5Z',crimson)+
    pen('M-20 -3L20 -6M-9 -22L-4 -8',gold,2)+
    p('M-11 8L1 11L8 8L4 21L-9 19L-14 14Z','#473034')+
    pen('M-11 5L-5 6',obsidian,2);
}
function fallen(){
  const coat = p('M-18 -30L-2 -76Q20 -90 37 -67L51 -33L30 -24L20 -37L3 -20Z','#673339',iron,2)+
    p('M0 -70L18 -84Q47 -80 63 -32L49 -38L55 -20L31 -37L21 -62L8 -56Z',crimson)+
    pen('M8 -74Q27 -85 45 -52L47 -47M18 -56L4 -29','#db7d49',3);
  return oval(5,0,90,13,'#3e2a284d')+
    p('M-46 0L-37 -31Q-36 -57 1 -48L29 -22L41 -13L65 -14V-5L20 0L3 -11L-21 -30L-26 -11L-25 -3Z','#303340',obsidian,2)+
    p('M-46 -16L-25 -12L-25 0H-57L-58 -7Z',tar)+coat+at(-9,-79,g('rotate(-22)',helm()))+
    p('M6 -62L-11 -36L-31 -22L-35 -15L-26 -13L-1 -25L21 -50Z','#614138',iron,2)+
    p('M-7 -64L2 -71L18 -70L25 -57L10 -49L-6 -52Z','#65707a',obsidian,2)+
    pen('M-28 -24L-20 -14M-14 -34L-4 -24',amber,3);
}
function shield(){
  return p('M-29 -49L0 -60L29 -51L24 -17L0 2L-25 -13Z','#812f2d',obsidian,4)+
    pen('M-24 -46L0 -55L24 -48L21 -20L0 -3L-20 -17Z',amber,3)+
    p('M-15 -37L-4 -33L2 -47L6 -34L17 -34L5 -25L1 -14L-5 -25Z',gold)+
    pen('M-20 -50L-9 -32L-16 -32L-3 -15M16 -46L10 -33',obsidian,2.5);
}
function escort(){
  const captive = stride(true)+
    p('M-19 -83L-26 -125L-11 -142L18 -136L26 -119L30 -70L18 -58L-29 -69Z','#78302f',iron,2)+
    p('M-23 -118L-9 -135L10 -128L8 -84L20 -70L-22 -73Z','#b14335')+
    at(7,-144,g('scale(-1 1) rotate(-23)',helm()))+
    p('M-15 -126L-53 -100L-24 -88L-15 -80L-9 -85L-10 -94L-26 -101L2 -115Z','#ac6848',iron,3)+
    pen('M-26 -99L-30 -87M-21 -96L-24 -85',gold,4)+pen('M-21 -77L22 -78',tar,7);
  return at(1138,557,motion('march',
    oval(2,0,122,10,'#58362e55')+
    at(-68,1,hunter(true),.82)+at(54,1,captive,.79)+
    pen('M-8 -83Q11 -54 38 -73','#4f3426',3)+pen('M-8 -85Q11 -56 38 -75',gold,1.5)));
}
function procession(done){
  const wound = rect(-43,-129,86,10,obsidian)+rect(-40,-126,12,4,'#ff4e2c')+
    pen('M-44 -130H44M-44 -118H44',gold,2)+p('M-48 -124l6 -7l5 7l-5 6ZM38 -124l6 -7l5 7l-5 6Z',gold);
  return '<defs>'+lamps()+sunInks()+'</defs>'+avenue()+
    p('M0 466L436 439L534 535Q599 666 687 687L1192 718L1397 657L1514 552L1600 532V900H0Z','#112e32')+
    thicket(528,589,1.24)+thicket(1576,612,.91)+
    (done?escort():oval(691,630,99,13,'#3e2c2e4c')+at(693,630,hunter(),1.13)+at(988,622,fallen()+wound,1.12))+
    pen('M896 640L1007 624',tar,6)+p('M895 633L855 646L900 644Z','#bfd3c5',obsidian,2)+
    at(1030,632,g('rotate(18)',shield()))+oval(987,638,103,9,'#4e292836')+
    rows(6,i=>thicket(394+i*59,678+i*24,1.3-i*.15))+
    rows(7,i=>thicket(1250+i*64,764-i*12,.48+i*.11))+
    rect(0,650,1600,152,tint('night'))+rect(0,802,1600,98,'#091725');
}

const breeze = `<style>
@media (prefers-reduced-motion: no-preference) {
  :root:not([data-motion="reduced"]) .fr-truck {animation:fr-cart 5.2s ease-in-out infinite}
  :root:not([data-motion="reduced"]) .fr-payload {animation:fr-load 5.2s ease-in-out infinite}
  :root:not([data-motion="reduced"]) .fr-plume {animation:fr-haze 7s ease-in-out alternate infinite}
  :root:not([data-motion="reduced"]) .fr-sparks {animation:fr-ember 2.6s ease-out infinite}
  :root:not([data-motion="reduced"]) .fr-blaze,
  :root:not([data-motion="reduced"]) .fr-lick {animation:fr-light .91s ease-in-out alternate infinite}
  :root:not([data-motion="reduced"]) .fr-steel {animation:fr-bar 3s ease-in-out infinite}
  :root:not([data-motion="reduced"]) .fr-march {animation:fr-road 2.1s ease-out both}
  :root:not([data-motion="reduced"]) .fr-march .fr-fore {animation:fr-walk .69s ease-in-out 3}
  :root:not([data-motion="reduced"]) .fr-march .fr-rear {animation:fr-walk-back .69s ease-in-out 3}
}
@keyframes fr-road {from{transform:translate(-309px,82px) scale(1.18)}to{transform:translate(0,0)}}
@keyframes fr-walk {0%,100%{transform:rotate(0deg)}50%{transform:rotate(32deg)}}
@keyframes fr-walk-back {0%,100%{transform:rotate(0deg)}50%{transform:rotate(-32deg)}}
@keyframes fr-cart {0%,100%{transform:translate(0,0)}44%,58%{transform:translate(148px,10px)}}
@keyframes fr-load {0%,45%,100%{opacity:1}55%,94%{opacity:0}}
@keyframes fr-ember {0%{transform:translate(0,0);opacity:.8}64%{opacity:.88}100%{transform:translate(-18px,-43px);opacity:0}}
@keyframes fr-light {0%{transform:scaleY(.82)}32%{transform:scaleY(1.09)}69%{transform:scaleY(.93)}100%{transform:scaleY(1.16)}}
@keyframes fr-haze {0%{transform:skewX(-2deg);opacity:.7}100%{transform:skewX(2deg);opacity:1}}
@keyframes fr-bar {0%{transform:translate(0,0);opacity:.2}8%,80%{opacity:1}100%{transform:translate(144px,24px);opacity:0}}
</style>`;
export function fire(id, done) {
  if (id === 'ironforge_guild') return breeze+foundry(done)+stipple();
  if (id === 'solaris_dominion') return breeze+procession(done)+stipple();
  return '';
}
