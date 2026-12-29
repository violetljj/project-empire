// A camp on a wind-swept saddle. The khan and the patrol on the distant ridge
// belong to ink-plains; the two felt lodges frame the drive across the valley.
const repeat = (n, draw) => Array.from({ length:n }, (_,i)=>draw(i)).join('');
const on = (x,y,s,ink) => `<g transform="translate(${x} ${y}) scale(${s})">${ink}</g>`;
const cut = (d,fill) => `<path d="${d}" fill="${fill}"/>`;
const quill = (d,color,w=1) => `<path d="${d}" stroke="${color}" fill="none" stroke-width="${w}"/>`;
const oval = (x,y,rx,ry,c) => `<ellipse cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" fill="${c}"/>`;
const ink='#1d2230', light='#ffdf9b', rust='#933424';
const defs = `<defs>
  <linearGradient id="st-grass" x2="0" y2="1">
    <stop stop-color="#dc954a"/><stop offset=".27" stop-color="#ffc563"/>
    <stop offset=".63" stop-color="#be7137"/><stop offset="1" stop-color="#462d32"/>
  </linearGradient>
  <linearGradient id="st-brush" x2="0" y2="1">
    <stop stop-color="#7d422f"/><stop offset=".82" stop-color="#132235"/>
  </linearGradient>
  <linearGradient id="st-felt" x2="1" y2=".1">
    <stop stop-color="#634050"/><stop offset=".26" stop-color="#99715d"/>
    <stop offset=".61" stop-color="#e6b575"/><stop offset=".94" stop-color="#ffeda6"/>
  </linearGradient>
  <linearGradient id="st-lamb" x2=".32" y2="1">
    <stop stop-color="#ffefc2"/><stop offset=".38" stop-color="#ffdc9b"/>
    <stop offset=".77" stop-color="#dfa77a"/><stop offset="1" stop-color="#774346"/>
  </linearGradient>
  <radialGradient id="st-haze"><stop stop-color="#ffdf87" stop-opacity=".82"/>
    <stop offset="1" stop-color="#ffb74b" stop-opacity="0"/></radialGradient>
</defs>`;

// Red felt ogee appliqués, a braided compression band and two crown poles.
function lodge(door) {
  const rim = repeat(19,i=>{
    const x=-110+i*12, y=-92-10*(x/110)**2;
    return on(x,y,.94, cut('M-6 -1V8H-2L0 12L2 8H6V-1Z',rust)+cut('M-4 0L0 6L4 0M-2 8L0 10L2 8',light));
  });
  return cut('M121 -9Q71 4 -100 2L-295 -4L-129 -30L19 -43Z','#552d336b')+
    oval(-7,-4,134,15,'#341f2aba')+
    cut('M-112 -102Q-116 -43 -121 -11Q-16 15 118 -11L112 -105Z','url(#st-felt)')+
    cut('M-114 -101L-121 -11Q-79 2 -40 2Q-66 -32 -50 -52L-14 -91L-39 -119Z','#3526386d')+
    repeat(13,i=> {
      const x=-106+i*17;
      return cut(`M${x} -97l-3 51 4 34 3 -61Z`,'#3b23322c');
    })+
    quill('M-115 -47Q-2 -24 115 -47M-118 -20Q5 1 117 -20',rust,6)+
    quill('M-116 -41Q-2 -18 115 -41M-118 -15Q5 6 117 -15',ink,2)+
    cut('M-120 -99Q-85 -148 -27 -158L23 -159Q91 -143 120 -99Q5 -75 -120 -99','url(#st-felt)')+
    cut('M-120 -98Q-85 -148 -26 -158L0 -155Q-41 -126 -56 -93Z','#63405199')+
    cut('M14 -156Q77 -144 118 -99L61 -92Q54 -134 14 -156',light)+
    quill('M-120 -101Q-14 -79 120 -101M-28 -157Q-89 -132 -100 -99M-12 -157Q-48 -139 -52 -93M8 -157Q45 -131 41 -93M22 -158Q82 -140 93 -99',rust,2.5)+rim+
    cut('M-32 -153L-24 -165Q-11 -170 22 -166L37 -154Q-1 -149 -32 -153Z',rust)+
    quill('M-30 -157Q5 -154 34 -157M119 -102Q96 -143 25 -163',light,2)+
    quill('M-105 -88L-157 -7M98 -95L141 -15M-54 -86L-84 1M79 -92L97 -8','#472934',2)+
    on(door,-1,1,cut('M-27 0V-68H28V-2Z',ink)+
      quill('M-25 0V-65H26V-2M-34 -72H35',rust,7)+quill('M-33 -75H36M-22 -2V-61H22',light,2)+
      cut('M-13 -61L21 -60V-16Q2 -28 -13 -61Z','#ae5838')+
      quill('M12 -56l-8 10 8 10 7 -10Z',light,1.8));
}
function fleece() {
  const hoof = cut('M-22 -36L-28 -16L-27 -3L-22 -1L-25 -6L-22 -15L-11 -28L12 -24L17 -7L16 -3L22 -2L19 -17L24 -34Z','#492f36');
  const sheep = hoof + on(7,0,.94,hoof) +
    cut('M-37 -43Q-38 -52 -28 -52Q-23 -59 -10 -57Q-6 -61 2 -58Q8 -61 15 -56Q25 -57 29 -52Q40 -51 38 -40L32 -30Q30 -22 23 -23Q12 -16 6 -21Q-1 -17 -11 -22Q-20 -20 -25 -28Q-33 -29 -34 -39L-37 -31Q-42 -36 -37 -43Z','url(#st-lamb)')+
    cut('M-31 -41Q-19 -33 -14 -39Q-12 -31 -1 -36Q6 -29 15 -36Q10 -29 5 -30Q-5 -26 -11 -30Q-28 -27 -31 -41Z','#f7cd93')+
    quill('M-32 -49Q-28 -54 -21 -53Q-17 -57 -11 -56M-7 -57Q-2 -61 2 -58Q7 -61 15 -56Q25 -57 29 -52Q40 -51 38 -40','#fff3be',2)+
    `<g class="st-graze">`+cut('M28 -53Q38 -60 47 -50L54 -35L50 -31Q40 -31 34 -42Q22 -39 18 -51L30 -49Z','#442934')+
    cut('M28 -49Q25 -59 34 -58Q39 -64 44 -56L48 -54Q44 -45 38 -49Z','#ffdd9b')+
    oval(42,-44,1.4,1.1,light)+quill('M43 -55L50 -44L53 -38',light,1.5)+'</g>';
  return sheep;
}

function lamb(x,y,s,walk=false) {
  return on(x,y,s,`<g class="${walk?'st-lead':'st-stay'}">`+
    cut('M28 0L-33 1L-113 11L-34 10Z','#572b386e')+oval(0,0,36,5,'#4d2034a6')+
    `<g style="--pause:-${(x%35)*.12}s" class="st-wool">${fleece()}</g></g>`);
}

function fence(x,y,n,dx,dy) {
  const span = `M0 -34l${n*dx} ${n*dy}M0 -19l${n*dx} ${n*dy}`;
  return on(x,y,1,quill(span,'#4a2a2d',6)+on(0,-3,1,quill(span,'#fbb768',1.5))+
    repeat(n+1,i=>on(dx*i,dy*i,1,cut('M4 1L-4 1L-6 -44L-2 -49L3 -45Z','#382632')+
      quill('M-4 -43L2 -45L4 -2',light,1.6)+quill('M-8 -35L6 -30M-8 -30L6 -35','#aa6436',2))));
}

function standard() {
  return quill('M0 0V-182',ink,4)+quill('M2 -3V-179',light,1.6)+
    cut('M0 -201L6 -182L0 -177L-6 -182Z',ink)+oval(0,-174,5,5,light)+
    `<g class="st-banner">`+
    cut('M2 -168C48 -188 72 -133 136 -156L117 -138L127 -137Q105 -125 76 -131L100 -118C53 -114 45 -145 2 -129Z',rust)+
    cut('M4 -165Q31 -176 61 -154Q32 -168 4 -160M9 -151L22 -164L39 -151L23 -157L20 -153L34 -148L23 -140L26 -147Z',light)+
    cut('M1 -125Q14 -113 6 -97L0 -110L-3 -89Q-18 -112 1 -125Z',ink)+'</g>';
}

function kettle() {
  return cut('M-81 1L-26 -8L34 -7L55 5L-71 8Z','#4525359c')+
    quill('M-42 0L8 -103M36 0L-6 -104M-10 -97L13 -101M0 -94V-57',ink,5)+
    quill('M-39 -4L10 -101M31 -3L-7 -100M0 -57L-19 -31H18L0 -57',light,1.7)+
    cut('M-24 -35H23V-30Q15 1 -16 -12L-24 -31Z',ink)+
    quill('M-20 -31H20M-15 -17Q-6 -7 10 -13','#ea8651',3)+
    cut('M-27 0L-41 -5L-21 -8L26 4L40 -4L18 -6L-21 6Z',ink)+
    `<g class="st-coals">`+oval(0,-13,90,60,'url(#st-haze)')+
    cut('M-16 1Q-24 -8 -10 -23L-7 -10L-1 -19L3 -6Q11 -8 12 -26Q25 -7 12 1Z','#ffe898')+'</g>';
}

function pasture() {
  let seed=4543;
  const r=()=> (seed=seed*16807%2147483647)/2147483647;
  const glints = repeat(3,k=>cut(repeat(157,()=>{
    const x=Math.round(420+r()*1180),y=Math.round(446+r()*239);
    return `M${x} ${y}l${Math.round(r()*33+6)} -3 -8 4Z`;
  }),['#8733224d','#fff0ad75','#8c512552'][k]));
  function tufts(count,edge,shade,length) {
    return cut(repeat(count,()=>{
      const x=Math.round(300+r()*1300), y=Math.round(edge + Math.cos(x/101)*22 + r()*40);
      const h=Math.round(length*(.15+r()));
      return `M${x} ${y}l4 -${h} 2 ${Math.round(.8*h)} 13 -${Math.round(h*.58)} -11 ${h}Z`;
    }),shade);
  }
  return cut('M0 348Q263 289 728 372T1311 402T1600 328V793H0Z','url(#st-grass)')+
    cut('M0 348Q263 289 728 372T1311 402T1600 328V441L959 434Z','#9a543470')+
    quill('M370 339Q478 325 728 372T1311 402T1600 328','#ffe6a0',2)+
    cut('M302 485Q606 349 924 424T1690 365L1610 449L1249 463L836 446Z','#ffd26a91')+
    cut('M799 469Q1170 459 1283 521Q1441 627 841 718H587Q1343 584 1233 524Q1158 479 799 469Z','#fff4b343')+
    oval(1129,431,401,116,'url(#st-haze)')+glints+tufts(221,471,'#aa63313f',20)+
    on(527,403,.37,lodge(-20))+on(1550,408,.42,lodge(-20))+
    on(1455,427,.52,lodge(18))+on(597,479,.72,lodge(16))+
    on(768,496,1.14,lodge(26))+on(630,495,1.22,standard())+
    on(1385,504,.83,lodge(-24))+on(1484,508,.78,standard())+
    fence(668,553,4,63,-11)+fence(1347,542,5,56,9)+
    tufts(168,527,'#72332149',17);
}

export function steppeCamp(_id,done) {
  return defs+pasture()+
    lamb(858,547,.79)+lamb(980,554,.76)+on(1277,555,.95,kettle())+
    lamb(740,577,.91)+lamb(887,615,1.08)+lamb(1073,587,1,done)+
    fence(525,575,6,50,14)+fence(825,659,4,50,-4)+fence(1360,626,5,62,-18)+
    cut('M0 464Q273 474 675 630T1207 668T1600 563V820H0Z','url(#st-brush)')+
    cut(reeds(385,615,94,274)+reeds(1500,607,72,272)+reeds(943,713,38,345),ink);
}

function reeds(x,y,h,n) {
  return repeat(n,i=>{
    const a=Math.round(Math.sin(351*i+9)*295*Math.cos(i*34.2));
    const b=Math.round(h*(.58+.38*Math.cos(i*61.3)));
    const v=Math.round(y+Math.cos(i*6)*17+Math.abs(a)*.32);
    const u=x+a, spine=Math.round(b*(.11+.23*Math.sin(i)));
    return `M${u} ${v+58}Q${u-7} ${v-b/2} ${u+spine} ${v-b}Q${u+3} ${v-b/3} ${u+6} ${v+57}Z`;
  });
}
