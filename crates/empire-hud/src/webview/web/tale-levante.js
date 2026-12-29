// Two continuous streets, painted in front of the Bosphorus and Dunes
// plates. Coordinates are in the gallery's 1600 × 900 stage, not map tiles.
const gold = '#f3bb65', ivory = '#fff0b8', ink = '#201d31', wine = '#922e35', plum = '#46263e';
const rep = (n, draw) => Array.from({ length:n }, (_,i) => draw(i)).join('');
const ref = id => `url(#lv-${id})`;
const p = (d, fill, edge, w=1) => `<path d="${d}" fill="${fill}"${edge ? ` stroke="${edge}" stroke-width="${w}"` : ''}/>`;
const l = (d, edge, w=1) => p(d,'none',edge,w);
const o = (x,y,rx,ry,c) => `<ellipse cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" fill="${c}"/>`;
const r = (x,y,w,h,c) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${c}"/>`;
const group = (attrs,art) => `<g ${attrs}>${art}</g>`;
const at = (x,y,s,art) => group(`transform="translate(${x} ${y}) scale(${s})"`,art);
const use = (id,x=0,y=0) => `<use href="#lv-${id}" x="${x}" y="${y}"/>`;
const fig = (id,art) => group(`id="lv-${id}"`,art);
const anim = (name,art) => group(`class="lv-${name}"`,art);
function paint(id, stops, type='v') {
  const tag = type === 'glow' ? 'radialGradient' : 'linearGradient';
  return `<${tag} id="lv-${id}" ${type === 'v' ? 'x2="0" y2="1"' : ''}>` +
    rep(stops.length,i => `<stop offset="${i/(stops.length-1)}" stop-color="${stops[i]}"/>`) + `</${tag}>`;
}
function pattern(id,w,h,art) {
  return `<pattern id="lv-${id}" width="${w}" height="${h}" patternUnits="userSpaceOnUse">`+art+'</pattern>';
}

const defs = `<style>
 @media (prefers-reduced-motion:no-preference) {
   :root:not([data-motion="reduced"]) .lv-breeze { animation:lv-wave 3.8s ease-in-out infinite alternate }
   :root:not([data-motion="reduced"]) .lv-lamp { animation:lv-flame 2.9s ease-in-out infinite alternate }
   :root:not([data-motion="reduced"]) .lv-join { animation:lv-step .78s cubic-bezier(.2,.7,.3,1) backwards }
   :root:not([data-motion="reduced"]) .lv-fall { animation:lv-gold .84s ease-out backwards }
   :root:not([data-motion="reduced"]) .lv-return { animation:lv-rally 1.2s ease-in-out backwards }
   :root:not([data-motion="reduced"]) :is(.lv-return,.lv-join) .lv-boot {
       transform-origin:0 -33px; animation:lv-stride .4s ease-in-out var(--lv-delay) 2 }
   :root:not([data-motion="reduced"]) .lv-return .lv-boot { animation-iteration-count:3 }
   :root:not([data-motion="reduced"]) :is(.lv-return,.lv-join) .lv-back .lv-boot { animation-name:lv-other }
   :root:not([data-motion="reduced"]) .lv-return .lv-lift { animation:lv-up 1.2s ease-out var(--lv-delay) backwards }
   :root:not([data-motion="reduced"]) .lv-return .lv-crest { animation:lv-recover 1.2s ease-out var(--lv-delay) backwards }
 }
 @keyframes lv-stride { 0%,100% {transform:rotate(0deg)} 38% {transform:rotate(-42deg)}
    62% {transform:translateY(-8px) rotate(-24deg)} 82% {transform:rotate(8deg)} }
 @keyframes lv-other { 0%,100% {transform:rotate(0deg)} 18% {transform:translateY(-7px) rotate(-27deg)}
    42% {transform:rotate(-56deg)} 82% {transform:rotate(7deg)} }
 @keyframes lv-up { 0%,32% {transform:rotate(-45deg)} 83% {transform:rotate(7deg)} }
 @keyframes lv-recover { 0%,38% {opacity:0} 74% {opacity:1} }
 @keyframes lv-wave { from {transform:skewY(-3deg)} to {transform:skewY(4deg)} }
 @keyframes lv-flame { 0%,59% {opacity:.62} 83% {opacity:.83} 100% {opacity:1} }
 @keyframes lv-step { 0% {transform:translate(56px,-36px) scale(.74);opacity:0}
   50% {transform:translate(19px,-18px) scale(.91)} }
 @keyframes lv-rally { 0% {transform:translateX(370px)} 25% {transform:translate(315px,-7px)}
   48% {transform:translate(191px,0)} 74% {transform:translate(55px,-6px)} }
 @keyframes lv-gold { 0% {transform:translate(-338px,36px);opacity:1}
   48% {transform:translate(-173px,-109px);opacity:1} 93% {opacity:1} 100% {opacity:0} }
</style>` +
  paint('fire',['#fff6adac','#ffad404d','#fc813100'],'glow')+
  paint('brass',['#764035','#e09642',ivory,'#edaf53','#c27631','#744035'],'h')+
  paint('cloth',['#fba952','#bf4435','#702235','#361e32'])+
  paint('iron',['#d2b99a','#827282','#3b3850','#29243f'],'h')+
  paint('teal',['#4d9992','#326875','#233952','#1e2032'])+
  paint('violet',['#b85a66','#783359','#422046','#201d35'])+
  paint('silk',['#ffdfa1','#df9152','#903f39'])+
  paint('shadow',['#35182dbe','#22162d00'],'glow')+
  pattern('paper',97,89,grain(0,0,97,89,84,'#ffc89216','#30112e18'))+
  pattern('weave',22,20,l('M0 10L11 0L22 10L11 20ZM4 10L11 5L18 10L11 15Z','#ffce735f',1.2)+o(11,10,1.6,1.6,gold))+
  fig('star',p('M0 -9L2 -5L7 -7L5 -2L10 0L5 2L7 7L2 5L0 9L-2 5L-7 7L-5 2L-10 0L-5 -2L-7 -7L-2 -5Z',gold)+o(0,0,2.6,2.6,wine))+
  fig('moon',p('M4 -10A10.6 10.6 0 1 0 8 7A9.1 9.1 0 0 1 4 -10Z',ivory)+at(6,-2,.4,use('star')))+
  fig('lamp',anim('lamp',o(0,1,53,59,ref('fire')))+
    p('M0 -22L11 -9L9 12L3 16L0 24L-3 16L-9 12L-11 -9Z',ink,gold,1.3)+
    p('M-7 -7H7L6 10H-6Z','#fc902e')+p('M-1 -7H4V9H-1Z','#fffba4')+
    l('M-10 -10H10M-10 12H10M0 -9V10M-6 1L0 -5L6 1L0 6Z',plum,1.4)+
    l('M-10 -9H10M-9 12H9M-3 18H3',gold,1.6)+o(0,23,2,3,ivory))+
  fig('shrub',p('M-55 0L-58 -12L-50 -9L-49 -18L-39 -16L-44 -26L-30 -22L-28 -34L-21 -28L-18 -40L-12 -37L-10 -48L-6 -43L4 -52L12 -40L23 -38L19 -35L31 -29L25 -24L38 -24L41 -16L45 -21L49 -6L54 -10L50 0Z','#292538')+
    p('M-45 -17L-38 -17L-38 -25L-29 -21L-21 -31L-16 -26L-12 -41L9 -45L-2 -39L-8 -30L-12 -32L-11 -20L-25 -21L-31 -14Z','#6f4246')+
    l('M-42 -25L-35 -23M-32 -20L-28 -28M-23 -29L-19 -32M-14 -35L-13 -41M-4 -44L-1 -47M-2 -30L1 -34M17 -24L22 -23M11 -41L15 -38',gold,1.5))+
  fig('watchfire',o(-14,1,54,7,ref('shadow'))+r(-16,-82,33,79,ref('iron'))+r(-26,-11,54,11,ref('brass'))+
    r(-19,-26,38,8,ref('brass'))+r(-14,-76,28,44,ref('weave'))+
    p('M-12 -73L-28 -93L-31 -103H31L28 -93L12 -73Z',ref('iron'),gold,2)+
    p('M-21 -103Q-33 -125 -17 -139L-18 -118Q4 -134 -4 -165Q22 -148 14 -118L25 -129L22 -103Z','#c94426')+
    anim('lamp',o(0,-117,86,88,ref('fire'))+p('M-13 -103L-14 -125L-8 -116Q4 -134 1 -141Q13 -124 10 -116L16 -119L11 -103Z',ivory))+
    l('M-32 -104H32M-29 -95H29M-18 -79H18M-23 -94L-14 -83L-7 -94L1 -84L9 -94L17 -82L23 -94',gold,3))+
  fig('leaf',p('M0 0Q13 -14 2 -37Q-10 -20 0 0ZM-1 0Q-4 -20 -21 -23Q-17 -6 -1 0ZM1 -1Q10 -22 25 -19Q17 -4 1 -1Z','#45403e')+
    l('M-20 -22L-2 -4M2 -36L0 -7M23 -18L7 -8','#df995b',1.3));

// Keep each brush mark stable when the scene changes state.
function grain(x,y,w,h,n,light='#ffd18048',shade='#381d394c') {
  let state = 37243;
  const pick = m => ((state = state * 16807 % 2147483647) % m);
  const marks = () => rep(n, () => `M${x+pick(w)} ${y+pick(h)}l${1+pick(14)} -${pick(3)}`);
  return l(marks(),light,1.6)+l(marks(),shade,1.4);
}

function verge(x,y,w,h,count) {
  return rep(count,j=>at(Math.round(x+j*w/count),Math.round(y+j*h/count)+(j*7%13),.41+(j*7%17)*.053,
    j%4===0?use('leaf'):use('shrub')));
}

function brassPole(y,h) {
  return r(-4,y,8,h,ink)+r(-3,y,5,h,ref('brass'))+
    p(`M0 ${y-19}q-14 19 0 20q14 -1 0 -20Z`,ref('brass'))+
    rep(4,i=>r(-6,y+i*5,12,2,gold)+r(-5,y+h-i*5,10,2,'#c8854a'));
}
function standard(roman) {
  const cloth = 'M0 0C34 -13 60 20 101 1L77 23L97 42C43 55 36 22 0 39Z';
  return anim('breeze',p(cloth,ref(roman?'violet':'cloth'),gold,1.5)+
    p('M10 1Q31 -4 46 9L35 39Q55 18 65 38Q50 -1 10 1Z','#ef927037')+
    l('M2 5Q23 -2 45 9T89 9M2 32Q24 27 51 37T87 40',gold,1.4)+
    at(24,19,1.15,use(roman?'cross':'moon')));
}

function spear(sultan, lower) {
  return group(`transform="rotate(${lower?-49:sultan?7:-5})"`,
    p('M-3 66V-107H2V66Z',ink)+l('M-1 64V-104','#e5a065',1.8)+
    p('M0 -138L8 -114L1 -102L-7 -114Z',ref('iron'),ivory,1.2)+
    p('M-6 -114L0 -137V-107Z',ivory)+rep(4,j=>r(-4,-106+3*j,8,2,gold))+
    at(0,-96,.5,anim('breeze',p('M0 0Q21 12 62 4Q38 21 5 17L1 32L-4 25Z',sultan?wine:'#72254e',gold,2))));
}

function helm(turban) {
  return p('M-12 -7L-13 2L-16 5L-12 7L-10 12L0 14L7 9L11 -7Z','#d98852')+
    p('M-10 -5L6 -6L4 5L-3 9L-12 6L-10 13L-4 17L11 13L14 -7Z','#392335')+
    p('M-9 -3L-2 -2L-6 5L-14 4Z','#ffbd76')+l('M-11 8L-7 8','#ad5b46',1.2)+
    l('M-12 0L-6 -1M-10 6L-5 6',ink,2)+l('M-12 1L-9 1',ivory,1.5)+
    (turban ?
      p('M-15 -6Q-20 -16 -5 -17Q8 -26 17 -10Q23 -1 10 4L12 12L23 21L5 13L2 -5Z','#c18766',gold)+
      p('M-15 -5Q1 -6 15 -14L7 -19Q5 -12 -15 -11L-4 -18Q-22 -13 -15 -5Z',ivory)+
      p('M-10 -6Q7 -6 17 -13Q20 -5 14 -4L16 -7L9 -3Z','#ffdca0')+
      o(-2,-8,3,4,'#c04935')+o(-3,-9,1,2,ivory) :
      p('M-3 -17C5 -33 24 -28 31 -12L18 -18L25 -9L5 -14Z',ref('violet'),wine)+
      p('M-16 -6Q-16 -16 -3 -18L1 -23L5 -17Q17 -15 15 4L6 16L1 9L4 -4Z',ref('iron'),gold,1.4)+
      p('M-14 -7Q-12 -15 -3 -16L-7 -6Z','#ffe3a9')+
      l('M-16 -5L12 -8M-3 -17L-6 -6M6 -8L3 7L5 11',gold,2)+
      l('M13 -6L8 10M9 -14L10 -7',ink,2));
}

function shield(sultan, low) {
  if (sultan) return o(0,0,26,28,ink)+o(0,0,24,26,ref('brass'))+o(0,0,21,23,ref('teal'))+
    rep(12,j=>o((22*Math.sin(j*.5236)).toFixed(1),(24*Math.cos(j*.5236)).toFixed(1),1,1,ivory))+
    at(0,0,1.45,use('moon'))+l('M-24 2Q-24 -21 -5 -25',ivory,2);
  return p('M-24 -7Q-25 -29 0 -31Q23 -31 22 -8Q17 22 0 38Q-18 26 -24 -7Z',ref('iron'),ink,3)+
    p('M-21 -6Q-23 -27 0 -28Q21 -27 19 -9Q16 13 0 33Q-17 18 -21 -6Z',ref(low?'iron':'violet'),low?'#d49469':gold,2.3)+
    p('M-19 -7Q-18 -25 -2 -26L-3 27L-12 13Z','#deb58545')+
    at(0,-6,1.12,use('cross'))+l('M-1 -23V21',gold,2)+o(0,-6,6,6,ink)+o(-1,-7,5,5,ref('brass'))+
    rep(4,j=>o(-16+3*j,1+6*j,1.1,1.1,ivory)+o(15-3*j,1+6*j,1.1,1.1,ivory));
}

function guard(sultan,low,j) {
  const mantle = ref(sultan?'teal':'violet');
  const boots = anim('boot',p('M-17 -41L-19 -5L-30 1L-30 4L-9 3L-5 -34Z',ink)+
      l('M-19 -5L-18 -22M-26 0L-19 -4','#b9714f',3)+l('M-18 -19L-8 -17M-18 -13L-9 -10',gold,2))+
    group('class="lv-back" transform="scale(-1 1)"',anim('boot',p('M-4 -38L-18 -5L-11 2L-30 2L-19 -37Z',ink)+
      l('M-11 -23L-18 -6','#b9714f',3)+l('M-15 -16L-23 -18',gold,2)));
  const body = p('M-4 -86Q23 -97 27 -72Q28 -50 46 -39L34 -40L47 -25Q23 -26 3 -44Z',sultan?ref('cloth'):mantle,ink,2)+
    p('M-12 -86Q-25 -86 -21 -70L-14 -58L-27 -27L11 -20L29 -31L16 -54L22 -72Q15 -88 4 -86Z',mantle,ink,2.3)+
    p('M-16 -82Q0 -91 14 -78L10 -59L-11 -55Z',ref('iron'),gold,1.3)+
    rep(5,i=>l(`M-14 ${-79+i*4}q5 5 10 2t11 2`,i%2?gold:'#bd8373',1.8))+
    p('M-15 -60L12 -56L12 -50L-17 -54Z',wine)+r(-13,-59,6,7,gold)+
    l('M-21 -33L-11 -51M-8 -31L-3 -52M-25 -28L3 -23L25 -30',gold,2)+
    p('M-14 -84L-22 -79L-34 -67L-42 -71L-45 -63L-33 -55L-13 -67Z',ref('iron'),ink,2)+
    l('M-25 -77L-18 -67M-30 -72L-24 -63M-37 -67L-39 -58',gold,2.2)+
    at(-2,-94,1,group(`transform="rotate(${[0,9,-9,3][j]})"`,helm(sultan)))+at(-38,-65,1,anim('lift',spear(sultan,low)))+
    p('M-43 -69L-36 -70L-32 -65L-37 -60L-43 -62Z','#ce7349',ink,1.5)+l('M-42 -67L-35 -67',ivory,1.5)+
    at(9,low?-41:-59,1,group(`transform="rotate(${low?-27:j%2?-7:7})"`,
      !low && !sultan ? shield(false,true)+anim('crest',shield(false,false)) : shield(sultan,low)));
  return o(0,0,64,10,ref('shadow'))+p('M-29 0L-66 16L-19 7L27 1Z','#512e476e')+
    boots+group(`transform="rotate(${low?-13:j%2?-3:2} 0 -50)"`,body);
}

function company(sultan,done) {
  const places = sultan ? [[1135,592,.96],[1321,594,1.05],[1229,624,1.22]]
    : [[825,575,.83],[978,582,.92],[884,605,1.05],[1048,627,1.19]];
  return places.map(([x,y,s],i)=>{
    const shift = !done && !sultan ? 370 : 0;
    const actor = at(0,0,s,guard(sultan,!done,i));
    return at(x+shift,y,1,done ? group(`class="lv-${sultan?'join':'return'}" style="--lv-delay:${i*67}ms;animation-delay:var(--lv-delay)"`,actor)
      : group('opacity=".86"',actor));
  }).join('');
}

function fronds(x,y,s) {
  const palms = rep(9,i=>group(`transform="rotate(${i*26-105})"`,
    p('M0 2Q-13 -35 13 -75Q7 -43 15 -21L8 -26L15 -12L2 0Z','#242035')+
    l('M1 0Q-7 -35 13 -74','#ab5246',1.3)+
    rep(6,j=>l(`M${j-1} ${-j*8-8}l${j%2?9:-9} -13`,'#251c2f',3))));
  return at(x,y,s,p('M-14 0Q10 -99 -37 -164L-33 -168Q18 -92 9 0Z','#262035')+
    l('M-13 0Q8 -101 -37 -164','#b85e46',3)+at(-36,-165,1,palms));
}

// Caravanserai: the copper awning and the darker recruiters' pavilion
// are stitched from the same wedge. The front poles carry the textile.
function canopy(bazaar) {
  const fabric = i=>ref(bazaar ? i%2?'silk':'cloth' : i%3?'teal':'cloth');
  const valance = (x)=>Math.round(-154+(bazaar?21:-6)*(1-(x/175)**2));
  return (bazaar?at(0,0,1,brassPole(-277,100)+at(1,-302,1.3,use('moon'))):at(0,0,1,brassPole(-260,83)))+
    rep(10,i=>{
      const x = -175+i*35, y=valance(x), h=valance(x+35);
      const stroke = (a,b)=>`M0 -251Q${a*(bazaar ? .25 : .56)} -185 ${a} ${b}`;
      return p(stroke(x,y)+`L${x+35} ${h}Q${(x+35)*(bazaar ? .25 : .56)} -185 0 -251Z`,fabric(i),gold,1.2)+
        p(stroke(x,y)+`L${x+11} ${h}Q${(x+11)*(bazaar ? .25 : .56)} -185 0 -251Z`,'#46233749')+
        l(stroke(x+30,h),'#ffe19a84',2.5)+
        p(`M${x} ${y}L${x+35} ${h}v9q-17 29 -35 ${y-h}Z`,fabric(i),gold,1.4)+
        at(x+17,y+10,.65,use('star'))+l(`M${x} ${y+8}v18`,gold,1.7)+
        p(`M${x} ${y+22}l-4 12h8Z`,'#dd7e42');
    })+
    p('M0 -256Q-16 -216 -58 -199Q-8 -211 46 -200Q13 -229 0 -256Z',ref('brass'),gold)+
    l('M-40 -207Q-4 -219 32 -207M-31 -215Q-5 -226 23 -216','#873541',2.3)+
    rep(5,j=>at(-22+j*10,-217+(j-2)**2*1.3,.39,use('star')))+
    (bazaar?l('M-174 -157Q-32 -112 175 -157M-151 -165Q-30 -126 151 -164',gold,2.4)+
    l('M-173 -150Q-43 -108 175 -151','#772434',3.8):
    l('M-176 -159Q0 -175 175 -159M-151 -169Q1 -183 152 -170',gold,2.4))+
    l('M-175 -154L-200 -6M174 -154L196 -9','#cc7949',1.2)+
    rep(2,i=>at(i?152:-152,0,1,brassPole(-154,151)));
}

function pavilion(bazaar) {
  const eave=bazaar?-180:-149;
  const wall=`M-166 ${eave}Q-167 -86 -194 -6L-84 -19H111L188 -7Q169 -37 165 ${eave}Q30 -202 -166 ${eave}Z`;
  return o(0,0,262,32,ref('shadow'))+p(wall,ref(bazaar?'violet':'teal'))+p(wall,ref('weave'))+
    p('M-134 -146Q-125 -47 -156 -13L-60 -8H141Q120 -35 135 -145Z',ink)+
    p('M-108 -123L-131 -37L-101 -17H126L103 -112Z',ref('shadow'))+
    [-1,1].map(dir=>group(`transform="scale(${dir} 1)"`,
      p('M166 -153Q90 -104 128 -57L87 -3L170 -13L143 -56L177 -94Z',ref(bazaar?'cloth':'teal'),gold,1.3)+
      p('M109 -143Q98 -84 142 -53L118 -7L97 -5L128 -57Q50 -104 59 -151Z','#341d3e99')+
      l('M81 -138Q95 -73 143 -54L119 -13M118 -133Q115 -100 144 -58L156 -14',gold,2)+
      l('M123 -53L149 -62M127 -49L152 -57',gold,3)+
      l('M165 -154Q182 -61 210 -4',gold,2)+p('M205 -14L213 -3L208 3L199 -12Z',ink)+
      l('M44 -140Q117 -44 167 -141M88 -94V-75',gold,1.6)+at(88,-72,.83,use('lamp')))).join('')+
    at(0,bazaar?-36:0,1,canopy(bazaar));
}
function carpet(x,y,w,h,teal=false) {
  return at(x,y,1,r(0,0,w,h,ref(teal?'teal':'cloth'))+r(3,3,w-6,h-6,ref('weave'))+
    l(`M5 1v${h-7}h${w-10}V0M1 ${h-3}h${w-2}`,gold,2)+
    rep(Math.floor(w/5),j=>r(j*5+1,h,2,4+j%3,gold))+at(w/2,h/2,1.6,use('star')));
}
function jug(x,y,s) {
  return at(x,y,s,o(2,0,27,5,ref('shadow'))+
    l('M-11 -38C-44 -44 -16 -8 -11 -18M11 -38C44 -44 16 -8 11 -18','#bb6d45',5)+
    p('M-11 -50H11L8 -38Q32 -28 12 -2H-12Q-32 -28 -8 -38Z',ref('cloth'),ink,1.4)+
    p('M-9 -35Q-21 -29 -12 -10Q-12 -28 -6 -36Z','#ffb868')+
    l('M-13 -50H13M-15 -32Q0 -28 15 -32M-18 -26Q0 -21 18 -26M-11 -3H11',gold,2.7));
}
function coins(x,y,n) {
  return at(x,y,1,o(0,0,21,5,ink)+rep(n,i=>
    at(i%2,-i*5,1,r(-14,-4,28,5,ref('brass'))+o(0,-4,14,3,'#f5b239')+
      l('M-14 -4Q0 -1 14 -4M-14 -4Q0 -10 14 -4',ivory,1.55))));
}
function merchant(done) {
  return at(739,577,1,pavilion(true)+
    carpet(-121,-128,43,89,true)+carpet(-79,-134,55,87)+
    at(-11,-63,1.09,
      p('M-25 7Q-34 -43 10 -42Q28 -40 36 -26L62 -37L67 -31L32 -9L12 -19L19 2Z',ref('teal'),ink,2)+
      p('M-11 -37Q-1 -19 16 1L25 1L12 -38Z',ref('silk'))+
      l('M-15 -35L2 -3M14 -37L27 -7M47 -28L53 -20M51 -32L58 -23',gold,2.4)+
      p('M56 -34L61 -44L64 -39L82 -42L77 -37L64 -30Z','#e08c50')+
      group('transform="translate(3 -50) scale(-1 1)"',helm(true))+
      p('M-2 -46L6 -38L12 -41Q8 -31 0 -29Z',ink))+
    p('M-119 -60L-86 -76L105 -72L125 -57V-5H-119Z',ref('brass'),ink,3)+
    p('M-121 -55L-119 -6H119V-57Z','#49253c')+
    carpet(-115,-59,77,58,true)+carpet(-27,-60,69,74)+carpet(50,-58,61,51,true)+
    coins(-79,-65,done?3:6)+coins(-47,-62,done?2:4)+coins(57,-64,done?3:6)+
    (done?'':coins(88,-62,4))+
    o(5,-64,22,20,ink)+o(2,-65,19,19,ref('brass'))+o(1,-66,15,15,'#c17b2a')+
    at(1,-66,1.27,use('moon'))+anim('lamp',o(5,-75,129,61,ref('fire')))+
    jug(-147,9,1.2)+jug(-115,30,.86)+jug(145,10,1.27)+jug(117,23,.87));
}
function square() {
  return p('M758 452Q1065 471 1326 439L1374 514Q1005 496 810 487Z',ref('teal'))+
    p('M736 464Q1105 489 1251 452V514Q1009 498 779 500Z',ref('masonry'))+
    l('M812 464Q1047 483 1250 454','#ffc373',4)+
    grain(886,469,312,36,48)+
    rep(6,i=>at(945+i*32,493-i%3,.41+i%3*.17,use('leaf')))+
    at(959,529,.85,brassPole(-94,94)+at(0,-118,1.19,use('lamp'))+o(-2,0,24,4,ref('shadow')))+
    at(1088,534,.8,brassPole(-84,84)+at(0,-101,1.12,use('lamp')))+
    rep(4,i=>at(521+i*24,541+i%2*9,.7+i%3*.2,use('shrub')))+
    rep(6,i=>at(1466+i*34,509+i%2*12,.53+i%3*.24,use('shrub')))+
    p('M1464 504L1188 511L968 539L1412 575L1590 541Z','#51263884')+
    p('M589 521L736 525L886 515L1069 572L672 585Z','#51263889')+
    l('M932 550L993 562M1032 505L1090 503M927 527L981 533M992 629L1159 615M1236 645L1347 633','#efa35e',1.8)+
    rep(15,i=>at(974+9*i,607-i*6,.9+i%3*.26,
      p('M-4 0Q-1 -4 6 -2L3 0Z',i%3?'#885044a3':gold)));
}
function crescent(done) {
  const road = 'M297 376Q532 325 799 405Q965 457 1097 438T1344 420Q1491 373 1609 346V905H0V436Z';
  const cloth = 'M668 585L814 577L961 708L576 686Z';
  return paintScene(p(road,ref('street'))+
    p('M391 392Q716 426 914 464T1600 373V543Q1458 480 1232 557T224 497Z','#512e43')+
    p('M215 577Q484 412 871 503Q1134 570 1561 458L1600 613L1532 699L10 672Z',ref('sunway'))+
    p('M729 581Q1065 535 1191 526Q1419 504 1645 588L1642 706L860 640Z','#ecc17940')+
    grain(489,475,1102,197,214)+square()+fronds(1512,516,1.11)+fronds(1589,532,.8)+
    fronds(510,525,1.24)+fronds(541,527,.81)+
    at(1319,558,.87,pavilion(false)+at(17,-93,1.76,use('moon')))+
    at(1475,552,1,brassPole(-227,230)+at(0,-216,.95,standard(false)))+
    p(cloth,ref('cloth'),gold,2)+p(cloth,ref('weave'))+
    l('M684 589L618 688M790 588L922 698',gold,5)+merchant(done)+
    (done ? company(true,true)+rep(3,i=>at(1158+i*17,512,1,
      group(`class="lv-fall" opacity="0" style="animation-delay:${45*i}ms"`,o(0,0,13,13,ink)+o(0,0,12,12,ref('brass'))+o(0,0,10,10,'#de9236')+use('moon')))) :
      at(1310,574,.8,rep(3,j=>at(j*49-44,-63,1,spear(true,false)))+
        r(-80,-56,156,11,ref('brass'))+rep(3,j=>at(j*49-44,-32,1,shield(true,false)))))+
    jug(1417,601,1.15)+jug(1469,621,1.72)+jug(1510,625,.97)+
    p('M0 532Q420 506 681 653T1310 689Q1503 670 1600 564V910H0Z',ref('fringe'))+
    verge(1361,725,307,-135,24)+verge(445,528,236,146,19),false);
}

// Outpost of the straits. Bands of brick, cut marble and an alternating
// arch repeat the sea gate, here seen close enough to pick out its voussoirs.
const imperialDefs = paint('marble',['#ac6553','#ffda98','#f7ac72','#c16c55','#925360','#502d46'],'h')+
  paint('alley',['#301c35','#502e48','#aa5850','#ffe3a1'])+
  pattern('ashlar',65,33,
    p('M0 1H32V15H0ZM35 1H65V15H35ZM14 18H49V33H14Z','#ffde9e17')+
    l('M0 0H65M0 16H65M33 0V16M13 16V33M50 16V33','#752f4285',1.35)+
    l('M2 2H27M37 2H55M17 19H44M0 18H10M55 18H62','#ffdf9e83',1.2))+
  fig('cross',p('M-4 -15H4L2 -3L14 -5V4L2 2L4 14H-4L-2 2L-14 4V-5L-2 -3Z',gold)+
    p('M0 -5L5 0L0 5L-5 0Z',ivory))+
  fig('slit',p('M-7 19V-8Q-7 -18 0 -20Q7 -18 7 -8V19Z',ink,'#f2b873',2)+
    p('M-5 17V-10Q-4 -13 0 -14V17Z',ref('alley'))+r(-8,18,16,3,'#ffdf9f'))+
  fig('cony',p('M-8 0H8V-10L14 -16V-22H-14V-16L-8 -10Z',ref('marble'),'#894448')+
    l('M-10 -10H9M-13 -18H12M-4 -12V-3',ivory,1.4))+
  fig('pennant',p('M-27 -4H27V59L0 83L-27 59Z',ref('violet'),ink,1.8)+
    l('M-23 0V56L0 76L23 56V0M-18 2V53L0 70L18 53V2',gold,1.9)+
    p('M-18 34L0 8L18 34L0 61Z',wine,gold,1.5)+at(0,34,.9,use('cross'))+
    r(-32,-5,64,4,ref('brass'))+o(0,83,3,6,gold));

function tower(y,h,w,banner) {
  const shape = `M${-w/2+9} ${-h}V-40L${-w/2} -3Q0 9 ${w/2} -3L${w/2-9} -40V${-h}Z`;
  return at(0,y,1,p(shape,ref('marble'),ink,1.8)+p(shape,ref('ashlar'))+
    rep(3,i=>at(0,-h+27+i*55,1,l(`M${9-w/2} 1q${w/2-9} 8 ${w-18} 0`,'#723041b0',11)+
      l(`M${9-w/2} 0q${w/2-9} 8 ${w-18} 0`,gold,1.3)))+
    p(`M${-w/2+9} ${-h+7}l${w-18} -3v50l-19 37l-3 -60Z`,'#45223d57')+
    rep(3,i=>at((i-1)*(w-44)/3,-h+62-i%2*6,.78,use('slit')))+
    (banner ? at(-6,-h+92,1.17,use('pennant')) : rep(3,i=>use('slit',(i-1)*24,-h+138)))+
    at(0,-h,1,
      rep(6,i=>at((w-23)*(i/5-.5),14,.78,use('cony')))+
      r(-w/2-5,-27,w+10,26,ref('marble'))+r(-w/2-5,-23,w+10,6,'#98383f')+
      rep(5,i=>at(w*(i/4-.5)*.86,0,1,r(-10,-48,21,22,ref('marble'))+
        r(-11,-49,23,4,ivory)+r(-8,-39,16,3,'#8d3c3d95')+r(-3,-14,5,10,plum)))+
      r(-w/2-8,-3,w+16,6,gold)+r(-w/2-8,-6,w+16,2,ivory))+
    r(-w/2,-23,w,7,'#512b4380')+r(-w/2,-25,w,3,gold));
}
function arsenal(lit) {
  const gate = 'M-74 8V-66A74 74 0 0 1 74 -66V8Z';
  return at(847,551,1,
    p('M-219 0V-164H173V0Z',ref('masonry'))+r(-208,-161,377,164,ref('ashlar'))+
    r(-207,-148,343,5,'#a44842')+r(-208,-160,387,6,gold)+
    rep(12,i=>at(-202+i*31,-180,1,r(0,0,19,22,ref('masonry'))+r(-1,0,22,4,ivory)+r(16,4,5,15,plum)))+
    p(gate,ref('alley'),ink,6)+
    p('M-53 -51L-44 -51V-37H-38V-46L-25 -57L-11 -46V-38H1V-52L9 -66L23 -53V-62L41 -72L50 -54V-18H-52Z','#753f4b')+
    p('M-44 -40L-26 -38V-21L-14 -18L-12 -30H7V-40H35V-58H51V-6H-44Z','#513149')+
    p('M-51 -19L-16 -23L5 -18L34 -21L55 6L-49 9Z','#c4764c')+
    l('M-3 -29H2M13 -33H17M-30 -49H-27M19 -33H23M29 -33H31',gold,2.8)+
    l('M-17 2L2 -17M-18 -8H37M-36 0H14','#ffd978',1.8)+
    o(0,-19,50,23,ref('fire'))+
    p('M-75 1V-69Q-71 -142 0 -139Q-48 -121 -50 -65V-13ZM72 0V-66Q58 -112 9 -136Q38 -120 40 -54V-10Z',ink)+
    rep(15,j=>at(0,-66,1,group(`transform="rotate(${12*j-84})"`,
      p('M-7 -73L-9 -92H9L7 -73Z',j%2?'#b34c43':'#ffe6a5','#743039',1.25))))+
    l('M-91 0V-66A91 91 0 0 1 91 -66V0',ivory,3)+
    rep(9,i=>p(`M${-48+i*11} -109h6v${15+i%3*3}l-3 8 -3 -8Z`,ink))+
    l('M-47 -100H44M-40 -112H42',ink,4)+
    [-1,1].map(d=>at(85*d,0,1,r(-12,-70,24,74,ref('marble'))+
      r(-17,-68,34,8,ivory)+r(-17,-9,34,9,gold)+at(0,-38,.85,use('lamp')))).join('')+
    p('M-46 -155L0 -182L46 -155Z',plum,gold,2)+
    o(0,-155,20,20,ref('brass'))+o(0,-154,16,16,plum)+use('cross',0,-154)+
    (lit?anim('lamp',o(0,-41,111,89,ref('fire'))):'')+
    at(-177,0,1,tower(11,232,143,true))+at(164,0,1,tower(17,196,116,false))+
    at(-186,-279,1,brassPole(-53,77)+at(0,-47,.86,standard(true)))+
    grain(-219,-201,91,193,59)+grain(132,-157,66,160,46));
}

function cypress(x,y,s) {
  return at(x,y,s,p('M-4 0L-4 -21Q-41 -28 -16 -110L-18 -103Q-8 -165 1 -180Q6 -155 12 -124L10 -108L16 -118Q31 -27 6 -18L5 0Z',ink)+
    p('M-2 -171L-4 -107L-2 -119L-4 -66L5 -48L0 -20Q-39 -52 -2 -171Z','#393646')+
    rep(12,i=>at(i%2?7:-7,-31-i*9,(i%3+4)*.07,use('shrub')))+
    l('M-13 -103L-2 -167M-15 -73L-9 -107M-12 -90L-5 -74M-19 -70L-13 -49','#96604d',1.8));
}
function terrace() {
  const arch = 'M0 4H85V64H73V42Q64 4 44 12Q13 10 12 41V65H0Z';
  return p('M1047 512Q1269 488 1611 464V723H1062Z',ref('masonry'))+
    rep(7,i=>at(1040+i*85,461-3*i,1,
      p(arch,ref('marble'),plum,1.2)+r(-2,-7,88,12,ref('masonry'))+p(arch,ref('ashlar'))+
      l('M0 -6H86',ivory,2)+r(0,4,11,10,plum)+r(-2,10,14,3,gold)+at(41,56,.46,use('shrub'))))+
    l('M1037 451L1612 431M1037 459L1612 439',gold,3)+
    p('M1034 529L1604 505V565L1058 586Z',ref('masonry'))+
    l('M1049 525L1612 506',gold,4);
}
function aurelian(done) {
  const land='M0 443Q287 324 541 418Q883 552 1056 488Q1260 423 1620 446V902H0Z';
  const floor='M251 495Q594 576 877 535L1627 508V772H0Z';
  return paintScene('<defs>'+imperialDefs+'</defs>'+p(land,'#3a3042')+
    cypress(538,531,1.2)+cypress(572,546,.73)+cypress(1511,463,1.23)+cypress(1555,470,.82)+
    terrace()+p(floor,ref('sunway'))+
    p('M772 552L845 537L1007 565L1230 687L694 677Z','#fce29240')+
    p('M608 551L872 573L449 610H39ZM947 551L1065 568L901 581L791 580Z','#51284397')+
    l('M417 562Q767 599 1631 539M605 590Q1075 640 1623 580M650 634Q1003 683 1649 634','#633c4d7d',2.5)+
    rep(14,i=>l(`M${442+i*85} 565l${(i-5)*35} 142`,'#8e535146',2))+
    grain(461,543,1139,163,182)+o(960,598,220,62,done?'#f9cf744d':'#e6b2542a')+
    arsenal(done)+at(1506,551,1.1,use('watchfire'))+
    rep(5,i=>at(527+i*30,559+i%2*8,.61+i%3*.23,use('shrub')))+
    rep(3,i=>at(1454+i*69,562-i%2*7,.4+i*.22,use('shrub')))+
    at(1131,598,1,r(-17,-9,34,14,plum)+r(-20,-14,40,8,ref('marble'))+brassPole(-231,222)+
      at(-1,-227,1.12,standard(true))+at(0,-169,.89,use('pennant'))+
      (done?anim('lamp',o(0,-149,84,96,ref('fire'))):''))+
    company(false,done)+
    p('M0 514Q398 505 548 573T1081 693Q1425 665 1627 600V906H0Z',ref('fringe'))+
    verge(423,524,361,153,26)+
    verge(1456,674,186,-91,14),true);
}

function paintScene(art,imperial) {
  return '<defs>'+defs+
    paint('street',imperial ? ['#292437','#c28564','#644353','#1b2433'] : ['#362436','#af5b41','#77384d','#152537'])+
    paint('masonry',['#fbca81','#cf7e5c','#82505b','#342839'])+
    paint('fringe',['#372335','#192334','#111d2c'])+
    paint('sunway',imperial?['#a65746','#f4b670','#b16f59','#46354b']:['#a94e3f','#f2af5a','#c87642','#42283b'])+
    '</defs>'+group('stroke-linejoin="round" stroke-linecap="round"',art+p('M0 326Q412 198 818 252T1600 186V790H0Z',ref('paper')));
}

export function levante(id,done) {
  return id === 'crescent_sultanate' ? crescent(done) : aurelian(done);
}
