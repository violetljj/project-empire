// 霜狼 · 第一把火。The last band of seawater belongs to ink-north;
// the low blue bank here cups it, then rises behind the miller’s hall.
const ink = '#0b1c2b', gold = '#e8b778', frost = '#bbdbdc';
const path = (d, c = ink) => `<path fill="${c}" d="${d}"/>`;
const line = (d, c, w = 1) => `<path stroke="${c}" stroke-width="${w}" fill="none" d="${d}"/>`;
const at = (x, y, s, body, turn = 0) => `<g transform="translate(${x} ${y}) rotate(${turn}) scale(${s})">${body}</g>`;
const oval = (x, y, a, b, c) => `<ellipse cx="${x}" cy="${y}" rx="${a}" ry="${b}" fill="${c}"/>`;
const times = (n, f) => Array.from({ length: n }, (_, i) => f(i)).join('');
const paint = key => `url(#fj-${key})`;
const use = (key, x, y, scale = 1, deg = 0) =>
  `<use href="#fj-${key}" transform="translate(${x} ${y}) rotate(${deg}) scale(${scale})"/>`;
const washes = {
  bank: ['#91b5b4','#527787','#34516a','#0b2235'],
  road: ['#e0b583','#95b2b0','#588095','#1a364d'],
  flour: ['#b1d7d8','#557584','#284759'],
  boards: ['#122834','#5e3932','#3f2927'],
  rafters: ['#1a2a35','#684230','#281f23'],
  grain: ['#e2b767','#bc783b','#744126','#301f28'],
  cloak: ['#cd6040','#962e26','#481e23'],
  iron: ['#c3deda','#55737b','#1a3041','#0e2333'],
  shade: ['#07152300','#07152366','#071523'],
};
const defs = `<defs>${
  Object.entries(washes).map(([key, stops]) =>
    `<linearGradient id="fj-${key}" x2="0" y2="1">${
      stops.map((s,i) => `<stop offset="${i/(stops.length-1)}" stop-color="${s}"/>`).join('')
    }</linearGradient>`).join('')
}
<radialGradient id="fj-lamp"><stop stop-color="#fff7a5"/><stop offset=".27" stop-color="#ffae45" stop-opacity=".8"/>
<stop offset="1" stop-color="#ff6117" stop-opacity="0"/></radialGradient>
<radialGradient id="fj-smoke"><stop stop-color="#36263b"/><stop offset="1" stop-color="#32263c" stop-opacity="0"/></radialGradient>
<g id="fj-spire">
 ${times(14,i => {
   const y = -115+i*7, t = .14+i*.05;
   return at(0,y,t,path('M0-14Q20-1 48 16L35 12L42 21L21 11L27 18L10 12L13 19L-1 11L-20 16L-16 12L-32 20L-27 13L-45 20L-36 11L-51 16Q-12-3 0-14Z','#102b3e'),(i%5-2)*4);
 })}
 ${path('M0-132L4-113L2-114L11-98L4-100L17-82L8-85L20-71L14-72L29-56L19-59L28-46L13-50L38-26L19-32L32-17L41-13L12-16L4-12L5 0H-4L-3-13L-19-14L-35-10L-28-17L-43-18L-18-39L-31-33L-27-41L-37-38L-14-59L-26-54L-18-66L-23-63L-11-78L-21-74L-6-95L-12-93L-4-112L-6-110Z','#142f41')}
 ${path('M0-132L0-109L-5-102L-1-104L-3-95L-11-94L-5-107ZM-7-91L-5-88L-13-80L-19-75ZM-15-71L-14-67L-9-68L-22-63ZM-13-58L-21-42L-17-41L-26-38L-28-42L-35-39ZM-21-37L-18-32L-26-24L-38-20Z','#588090')}
</g>
<g id="fj-oat">
 ${line('M0 0Q-3-30 5-52M0-18L-8-32M2-31L9-41M4-44L0-49M4-46L10-53','currentColor',1.4)}
 ${path('M0-5Q-5-24-16-25L-7-22ZM0-13Q5-24 14-24L8-21ZM-8-33L-12-40Q-6-38-8-33ZM-8-31L-14-32L-16-36Q-8-35-8-31ZM-9-35L-5-42L-5-36ZM9-40L10-49L12-45ZM9-41L16-46Q16-41 9-41ZM0-48Q-6-48-6-55L-1-52ZM1-48L1-55L4-53ZM10-52L12-60L14-56ZM10-52L18-56Q15-50 10-52ZM5-51L4-61L8-58Z','currentColor')}
</g>
</defs>`;

const motion = `<style>
@media(prefers-reduced-motion:no-preference){
 :root:not([data-motion="reduced"]) {
  & .fj-dash {animation:fj-arrive 1.15s cubic-bezier(.3,.06,.7,1) backwards}
  & .fj-body {animation:fj-lift var(--fj-pace) ease-in-out var(--fj-cycles)}
  & .fj-leg {animation:fj-stride var(--fj-pace) ease-in-out var(--fj-cycles)}
  & .fj-leg .fj-boot {animation:fj-push var(--fj-pace) ease-in-out var(--fj-cycles)}
  & .fj-toss {animation:fj-swing .45s .79s ease-in-out}
  & .fj-open {animation:fj-catch .1s 1s backwards}
  & .fj-launch {animation:fj-cast .43s 1s linear both}
  & .fj-kindling {animation:fj-catch .32s 1.34s both}
  & .fj-flame {animation:fj-blaze .47s ease-in-out infinite alternate}
  & .fj-kindling > g:nth-child(2n) .fj-flame {animation-delay:-.32s}
  & .fj-kindling > g:nth-child(3n) .fj-flame {animation-delay:-.68s}
  & .fj-coal {animation:fj-fly 1.64s infinite}
  & .fj-scarf {animation:fj-gust 2.7s ease-in-out infinite alternate}
  & .fj-wing {animation:fj-beat .22s infinite alternate}
  & .fj-flight {animation:fj-rise 1.47s 1.27s backwards}
 }
}
.fj-launch {opacity:0}
@keyframes fj-arrive{from{transform:translate(var(--fj-x),var(--fj-y))}}
@keyframes fj-lift{25%,75%{transform:translateY(-5px)}}
@keyframes fj-stride{
 25%,75%{transform:scaleY(.81) rotate(calc(var(--fj-step)*.5))}
 50%{transform:scaleY(1) rotate(var(--fj-step))}
}
@keyframes fj-push{50%{transform:rotate(102deg)}}
@keyframes fj-swing{36%{transform:rotate(-34deg)} 72%{transform:rotate(7deg)}}
@keyframes fj-cast{
 0%{opacity:1;transform:none} 45%{transform:translate(38px,-29px) rotate(85deg)}
 95%{opacity:1} 100%{opacity:0;transform:translate(107px,34px) rotate(162deg)}
}
@keyframes fj-rise{from{transform:translate(-100px,270px) scale(.8);opacity:0} 15%{opacity:1}}
@keyframes fj-beat{to{transform:scaleY(-.35)}}
@keyframes fj-catch{from{opacity:0}}
@keyframes fj-blaze{to{transform:skewX(-8deg) scaleY(.84)}}
@keyframes fj-fly{from{opacity:0} 20%{opacity:1} to{opacity:0;transform:translate(27px,-62px)}}
@keyframes fj-gust{to{transform:skewY(-4deg) scaleX(.96)}}
</style>`;

// Sawn gable boards, projecting log ends, a turf roof and carved beasts
// over the ridge. Keep the open barn door the warmest point on the bank.
function steading(rand) {
  const dragon = path('M-12 12L13-17Q23-29 17-44L26-38L34-51L35-39Q46-40 48-34L62-29L59-21L51-23Q49-16 43-19L37-24Q29-21 27-13L0 17Z') +
    line('M-4 12L24-21Q28-34 23-36M23-19Q23-43 43-34L57-27M35-37L31-30L42-25L51-28',gold,1.8) +
    oval(41,-31,2,1.5,'#f7dba4');
  const light = (x,y) => at(x,y,1,
    path('M-4-4H20V23H-4Z') + path('M0 0H16V19H0Z','#ffd181') +
    oval(8,10,29,25,paint('lamp')) + line('M8 0V19M0 9H16','#612d1f',1.8) +
    line('M-3-3H19','#c9ae86',2));
  return oval(43,0,205,18,'#122438a3') +
    path('M-68 0V-69L0-137L67-85L219-76V-9L74 2Z',paint('boards')) +
    path('M70 0V-79H222V-9Z','#1c2630') +
    times(10,i => line(`M-67 ${-2-i*6}h142M77 ${-3-i*6}l143 -9`,'#110d22a3',2)) +
    times(9,i => {
      const x = i*15-60, y = -130 + Math.abs(x);
      return path(`M${x} ${y}l1 ${-y-63}h12v-${-y-51}Z`,i%2?'#7a4c36':'#573526') +
        line(`M${x+2} ${y+4}V-64`,'#ae6a3f');
    }) +
    path('M0-139L152-136L247-61Q164-72 72-56Z',paint('rafters')) +
    times(85,i => {
      const x = i*1.8, y = rand(-141,-133);
      return line(`M${x} ${y}q47 33 ${rand(70,88)} 75`, i%3?'#c19a6936':'#1718299b',rand(.7,2.1));
    }) +
    path('M0-139L151-137Q207-94 241-67L190-86L200-74L153-96L150-90L135-91L106-108L105-101L81-107L85-103L51-100Z',paint('flour')) +
    path('M18-137L151-136L172-117L129-127L133-123L82-126L79-123L62-118Z','#d1e1d7') +
    path('M-86-53L-4-151L80-66L245-74L248-59L127-57L72-50L0-123L-77-42Z') +
    line('M-82-51L0-143L76-59L244-66M6-140L152-141L213-92','#9a6d48',4) +
    line('M3-144L150-145L174-123M-79-58L-4-144M8-138L75-64L204-69',frost,2) +
    at(0,-137,.78,dragon) + at(0,-137,'-.78 .78',dragon) + at(149,-140,.56,dragon) +
    line('M-65-1V-64M-59-63H69V-2M82-2V-64M153-6V-60M212-10V-64',ink,10) +
    line('M-69-6V-63M61-3V-64M78-2V-60M148-6V-55','#b17c4e',2) +
    times(8,i => oval(-72,-9-i*6,4,2.7,i%2?'#a57854':'#694432')) +
    line('M-59-59H63M-47-65L-35-49L-24-65L-12-49L0-65L12-49L24-65L35-49L47-65',gold,1.5) +
    path('M-26 2V-44L0-55L26-44V2Z') +
    path('M-18 1V-39L0-48L19-39V1Z','#cc6429') +
    path('M-13 1V-36L3-41V0Z','#ffc560') +
    line('M-23 0V-43L0-52L23-43V0M-14-34V0','#452b24',3) +
    path('M1-43L19-38V1H12V-22L1-30Z','#5f301b') +
    line('M4-34L18-30M-16-18L-11-17M6-30V-41',gold,1.3) +
    `<g opacity=".58">`+oval(-1,-17,66,53,paint('lamp'))+'</g>' + light(-53,-39) + light(32,-39) +
    at(0,0,1,'<g transform="skewY(-3)">'+times(4,i=>light(95+27*i,-41))+'</g>') +
    line('M-29 0H29M-35 6H36M-41 13H41',ink,5) +
    line('M-21 3H18M-23 9H16M-18 15H21','#f4c37b',2) +
    times(12,i=>line(`M${74+i*13}-59l6 3l6 -5`,'#e2b477',1.35)) +
    line('M-48-45L0-114L49-45L0-72Z',ink,5) +
    line('M-33-69L0-113L34-69M-15-87L0-103L15-87L0-73ZM0-113V-81M-8-93L0-86L8-93','#d19a64',2) +
    path('M-76-5L-58-8L-38-3L-24 4L-71 8L-97 5ZM53 0L85-6L83-3L109-7L161-2L181-11L229-15L239-3L71 9Z',paint('flour'));
}

function shore(rand) {
  const left = 'M0 397L262 332L338 352L417 341L488 388L578 421L646 408L748 455L877 476L962 503Q1074 515 1164 489L1249 455L1329 435L1465 400L1600 370V905H0Z';
  const rocks = times(87,i => {
    const x = rand(435,1290), y = rand(510,681), r = rand(.2,1.6);
    return at(x,y,r,path('M-12 1L-7-4L0-5L12 0L6 2Z',i%4?'#31505f8e':'#142632') +
      line('M-10-1L-5-5H-1','#cbe4dcad',1));
  });
  return times(28,i => use('spire', 522+11*i, 425+i*2.7, rand(.22,.95)*(1-i/35))) +
    times(17,i => use('spire', 1324+i*19, 447-i*2, rand(.47,1.28))) +
    times(44,i => {
      const x = rand(800,1210), y = rand(464,505);
      return line(`M${x} ${y}h${rand(11,42)}`,i%2?'#88d6cf94':'#bddfd784',rand(1,2.5));
    }) +
    path(left,paint('bank')) +
    path('M0 397L262 332L338 352L417 341L488 388L579 421L647 407L724 441L669 431L692 448L555 425L629 480L462 438L391 461Z',paint('flour')) +
    path('M508 438Q617 429 786 461L876 475L927 493L848 482L892 495L739 474L766 487L585 478Z','#acd0cc') +
    path('M707 464L821 488L809 488L927 511L801 503L819 511L625 483L622 491L513 466Z','#365977') +
    path('M911 488L978 500L1023 502L1094 494L1064 501L1125 493L1242 456L1312 443L1246 485L1156 513L1219 508L1156 533L1020 538L1076 526L933 532L972 518L879 500L957 506Z','#adc9c5') +
    path('M0 582Q387 464 596 492L712 504L706 516L882 534L712 531L751 550L628 529L367 628Z','#274157') +
    path('M0 632Q434 650 758 552Q804 539 881 545L1078 549Q1279 535 1301 476L1358 480L1313 518Q1225 571 1077 582L864 613Q626 653 542 764L0 844Z',paint('road')) +
    path('M648 623Q881 567 977 568L1116 553L1028 568Q837 590 766 621L807 603L656 640Z','#dbd9b397') +
    path('M550 674Q748 603 848 611L739 640L813 631L712 686Z','#87a6aa') +
    path('M1087 557Q1226 529 1284 498L1378 467L1350 511L1314 521L1331 512L1246 543Z','#fbd29795') +
    times(228,i => {
      const x = rand(471,1326), y = rand(511,669), s = rand(.15,1.04);
      return at(x,y,s,path('M0 0L47-2L36 1H12L17 3Z',i%3?'#d1e7dc77':'#1435548c'),(x-1042)*.024);
    }) + rocks +
    // The wrack line sweeps around the inlet. Short verticals interrupt
    // the highlights on the water before the road turns toward the door.
    times(47,i=>{
      const x=919+7*i, y=501-((x-1032)/32)**2+rand(-2,2);
      return at(x,y,rand(.19,.68),
        path('M-26 1L-16-4L-11-11L8-10L19-3L22 1Z','#1a3948') +
        path('M-17-5L-11-11L8-10L11-6L0-8Z','#86aeb6') +
        (i%3?'':line('M6-4L-3-29M4-1L7-38M8-2L21-25M2-5L-15-19','#342e31',2.8)));
    }) +
    at(1539,423,.68,steading(rand)) +
    at(1363,472,.95,steading(rand)) +
    `<g opacity=".69">`+oval(1363,492,115,37,paint('lamp'))+'</g>' +
    use('spire',1567,484,1.35) + use('spire',1614,487,1.8);
}

const bundle = at(0,0,1,
  path('M-32 1L-7-35L-14-69L-4-64L0-78L7-68L15-74L8-36L33-2L22 1L17-6L15 3L-9 5L-14-4L-22 6Z',paint('grain')) +
  times(10,i => line(`M${i*3-14} ${-72+i%3*5}L${i*1.3-7}-34L${i*6-28} 1`,i%2?'#ffe293':'#8e4624',1.6)) +
  line('M-12-39L12-34M-13-35L11-40','#53302a',5) + line('M-11-37L11-42',gold,2));

function oats(rand) {
  let blades = '';
  // Different cuts and angles on every row, not a repeating tile pattern.
  for (let i = 0; i < 11; i++) {
    const y = 515+i*18, x0 = 1321-i*24, depth = .37+i*.064;
    blades += line(`M${x0} ${y}l515 -31`,'#613526',5) + times(34,j => {
      const x = x0+j*16+rand(-10,7);
      if (x>1635) return '';
      return use('oat', x, y-(x-x0)*.07+rand(-5,8), depth*rand(.71,1.16), rand(-17,6));
    });
  }
  return path('M1081 743L1202 597L1336 489L1604 465V722Z',paint('grain')) +
    '<g color="#af6935">'+blades+'</g>' +
    times(4,i=>at(1397+i*65,531-i*5,rand(.46,.64),bundle,3-i*4)) +
    at(1291,583,1.35,bundle,-6) + at(1333,578,1,bundle,9) +
    times(5,i => `<g color="${['#ffcc6e','#d18a44','#f4b94e','#bc7137','#e8aa4c'][i]}">` +
      times(35,j => {
        const x = 1320-i*49+j*17+rand(-7,6);
        return x>1635 ? '' : use('oat',x,558+i*39-j*2+rand(-4,9),rand(.48,.91)+i*.11,rand(-15,3));
      })+'</g>');
}

const beardedAxe =
  path('M-4 44L-4-79L3-81L3 42Z','#37262a') + line('M2 38V-78','#dcad73',2) +
  path('M-13-78Q17-71 34-90Q50-64 30-42L30-56Q12-66-13-66Z') +
  path('M-12-76Q17-70 32-86Q44-67 34-50L30-60Q8-67-12-68Z',paint('iron')) +
  path('M30-83L34-89Q50-64 30-42Q40-67 30-83Z','#ffe6ba') +
  line('M7-71L19-64L26-76L31-66',gold,2);
const pennant =
  path('M-3 94L-4-104L0-131L6-105L2-87L3 94Z') + line('M2 86V-108L0-125','#afac87',2) +
  `<g transform="translate(-1 -100)"><g class="fj-scarf">${
    path('M0 0C-45 24-82-4-172 22L-111 32L-145 51C-79 26-56 70 0 55Z',paint('cloak')) +
    line('M-4 6C-41 24-63 5-144 19M-6 51C-54 60-75 29-117 43',gold,2) +
    path('M-43 15L-22 32L-41 52L-62 34Z') +
    line('M-44 19L-27 32L-41 48L-57 34ZM-43 44V24L-34 30L-41 37L-51 29',gold,2)
  }</g></g>`;
const buckler = oval(0,0,34,34,'#091b25') + oval(0,0,32,32,'#b88b58') +
  oval(0,0,30,30,'#112735') + times(8,i => at(0,0,1,
    path('M1-8L1-28L18-21L5-6Z',i%2?'#973931':'#2b495c') +
    line('M4-10L6-21L13-21L11-15L2-12','#dbac70',1.3) + oval(0,-29,1.8,1.8,'#f4d398'),45*i)) +
  oval(0,0,11,11,'#111e2b') + oval(0,0,8,8,paint('iron')) + oval(-2,-4,3,1.8,'#fff0cc') +
  line('M-29-14Q-16-42 13-30Q28-24 32-7',frost,2);

const leftLeg = path('M-20-77L4-66L-23-27L-34-26L-60-33L-67-32L-75-14L-82-14L-84-26L-77-50L-65-49L-35-44Z') +
  path('M-21-67L-37-38L-58-42L-58-48L-36-44ZM-76-48L-69-45L-78-31Z','#294659') +
  line('M-60-50L-64-32M-69-43L-62-40L-69-36','#ac8050',2);
const rightLeg = path('M-8-75L17-79L49-51L45-12L62-5L62 0L24 0L27-20L28-40L-10-52Z') +
  path('M3-71L14-77L46-51L36-44L23-54L24-51L9-56ZM29-37L44-38L40-15L33-21Z','#274357') +
  path('M23-43L50-42L50-35L45-30L44-35L30-32L28-34L23-33Z','#674332') +
  line('M47-49L44-19M44-10L58-5',gold,1.4) +
  line('M29-33L41-26L30-22L40-17L29-15M43-34L32-29L41-23L32-17','#b5915f',1.3);

// The torch carrier is already pushing off; the nearer axeman is just
// about to land. Their legs pass under their respective hips out of phase.
const pushing = path('M-14-76L0-64L-22-35L-54-13L-69-22L-59-30L-39-44Z') +
  path('M-25-60L-33-41L-55-24L-61-27L-38-45Z','#2f4655') +
  line('M-54-32L-43-19M-46-38L-39-26','#a97c53',2) +
  at(-57,-22,1,'<g class="fj-boot">' + path('M-13-2L-3-6L7 3L2 13L4 21L-16 21Z') +
    line('M-11 0L-3 5L-4 12M-15 19H-6','#a97c53',2) + '</g>');
const raised = path('M-4-71L13-79L52-63L54-55L36-26L48-14L45-9L17-17L27-46L3-44Z') +
  path('M17-72L48-62L30-58L33-53L11-59L6-52L0-58ZM33-48L45-44L36-31L27-32Z','#304354') +
  path('M27-54L56-50L49-42L44-46L38-42L28-46L26-41Z','#674332') +
  line('M31-47L41-38L26-34L34-30L24-26M50-56L37-28L44-17','#c79054',1.8);
const roundShield = path('M-22-11Q-10-27 11-24L18-16L8-16L15-10L-2-19L-12-15L-3-13L-16-2L-14 1L-17 12L-23 0L-13-9Z','#ebbe75') +
  oval(8,-21,1.8,1.4,'#361d20') +
  line('M-20-9L-11-11L-18-4L-17 6M-19-13L-4-19L1-19','#663f2a',1.4);
const ravensShield = oval(0,0,34,34,ink) + oval(0,0,32,32,gold) + oval(0,0,30,30,'#77332c') +
  oval(0,0,28,28,'#213c4e') + roundShield + at(0,0,1,roundShield,180) +
  times(16,i => at(0,0,1,oval(0,-31,1.4,1.4,'#55352b'),22.5*i)) +
  oval(0,0,10,10,'#101a25') + oval(0,0,8,8,paint('iron')) + oval(-1,-3,3.5,1.7,'#fef1c2');

function warrior(role, done) {
  const captain = role === 'fire', axe = role === 'axe';
  const leg = (leg,step) => `<g transform="translate(0 -67)"><g class="${done?'fj-leg':''}" style="--fj-step:${step}deg"><g transform="translate(0 67)">${leg}</g></g></g>`;
  const hood = path('M6-118L13-137L20-143L19-157L27-150L40-147L48-139L60-133L55-125L50-128L48-124L37-132L24-120L9-113Z','#b4c5b8') +
    path('M11-121L21-142L24-134L31-140L26-126L35-129L12-110L16-119L3-113Z','#687577') +
    path('M26-147L40-146L47-138L54-136L39-138Z','#fff3ce') +
    path('M57-135L61-132L56-128ZM39-138L45-136L41-135Z');
  const steel = path('M9-120Q9-145 29-148Q48-146 48-128L51-125L50-111L44-116L38-119L34-110L28-115L17-111Z',paint('iron')) +
    line('M9-124L49-129M25-146Q38-140 37-127M44-129L47-116',gold,2) +
    path('M18-123L31-125L27-108L18-111Z','#27353c') +
    line('M25-123L26-117L22-112L19-118L22-121L23-119M11-128L16-130M31-127L35-128','#d59463',1.4) +
    path('M36-146Q48-142 48-131L45-131ZM20-145L28-147L24-138L16-131Z',frost);
  const weapon = captain ? at(73,-111,.73,`<g${done?' class="fj-launch"':''}>${
      line('M0 23V-38','#372020',7) + line('M3-35L2 18',gold,1.6) +
      path('M-6-28L-10-42L8-43L5-28Z','#4a3023') +
      line('M-9-33L7-39M-8-38L6-32','#c98238',2) + at(0,-37,1.05,firebrand())
    }</g>`,18) : at(72,-108,1,axe?beardedAxe:pennant,axe?-4:-15);
  const arm = path('M9-107L30-113L54-88L65-115L83-108L66-77L53-70L44-75L16-88Z') +
    path('M36-101L56-85L69-111L76-106L59-80L50-81Z','#80432d') +
    line('M46-99L54-91L66-110M62-107L76-99M58-99L71-91',gold,2) + weapon +
    path('M63-107L66-118L72-123L80-121L81-108L74-104Z','#5e392d') +
    line('M70-120L79-119L80-115M68-116L76-114M69-112L76-111',gold,1.5);
  const release = captain && done ? at(27,-109,1,'<g class="fj-toss"><g transform="translate(-27 109)">' +
    arm + '<g class="fj-open">' + path('M69-121L83-127L80-119L92-123L91-119L79-110Z','#884528') +
    line('M73-121L84-127M82-120L92-123',gold,1.7)+'</g></g></g>') : arm;
  return (captain ? leg(pushing,-109)+leg(raised,87) : leg(leftLeg,-94)+leg(rightLeg,88)) +
    `<g${done?' class="fj-body"':''}>` +
    `<g class="fj-scarf">` +
    path('M16-112Q-13-120-41-108C-82-87-96-116-135-86L-106-91L-124-76L-86-77L-105-64Q-68-55-54-68L-62-58L-7-66L10-80Z',captain?paint('cloak'):'#1b3142') +
    path('M-4-108Q-19-116-51-100Q-75-95-99-96L-76-91L-89-86L-42-94L-53-86Z',captain?'#ec7550':'#557585') +
    line('M-100-67Q-79-61-59-74L-71-65L-33-78','#a47449',2) + '</g>' +
    (axe?`<g transform="rotate(-18 22 -108)">`+arm+'</g>':release) +
    path('M-25-97L-3-115L25-119L44-100L22-71L29-59L8-44L-2-46L-10-37L-56-57L-29-69Z') +
    path('M6-85L35-100L21-74L27-58L17-65L4-49L-28-60Z','#243b4d') +
    line('M-9-58L22-69M19-61L8-51L6-58M-24-47L-7-43','#b68755',3) +
    path('M-32-98L-26-112L-16-110L-3-122L0-118L16-133L42-117L51-98L43-99L48-89L30-99L34-92L16-103L12-99L-2-105L-14-94Z',captain?'#bcbdad':'#674838') +
    path('M-23-108L-4-118L-8-111L13-123L6-109L21-111L7-102L-10-104L-18-97Z',captain?'#778b8c':'#39282a') +
    path('M17-132L41-135L46-123L52-117L46-116L47-110L56-94L48-96L47-84L34-98L33-89L22-113L14-115Z','#472727') +
    path('M29-123L44-128L46-121L51-117L44-116L44-112L38-114L33-120L30-115Z','#ca7950') +
    path('M34-124L45-125L39-120L32-120ZM41-112L49-111L40-109Z') +
    line('M42-119L45-118M44-114L48-115M42-109L50-101M38-109L41-100','#ffbb72',1.5) +
    (captain ? hood : steel + line('M12-122Q-5-114-9-103M19-120L-1-109L-6-100M18-116L1-103','#b97142',2)) +
    at(-12,-77,axe?'1 1.05':'.86 1',axe?ravensShield:buckler,axe?-18:11) + '</g>';
}

function firebrand() {
  return oval(0,-10,40,49,paint('lamp')) + `<g class="fj-flame">` +
    path('M0 4C-16 3-22-17-18-26L-12-18Q-22-29-20-49C-10-27 2-29 5-19L8-27Q16-4 0 4Z','#ee652b') +
    path('M0 4Q-10 4-16-17L-8-10L-11-29Q-3-15 3-17L5-9L9-12Q8-2 0 4Z','#ffbf3d') +
    path('M-1 2Q-9 1-5-10L-1-5L1-13Q9-5-1 2Z','#ffffb0') + '</g>';
}

// The birds lift out of the oats, away from the opening hand.
function ravens() {
  return [[1295,221,.65],[1345,180,.89],[1410,206,.74],[1433,137,.8]].map(([x,y,s],i) =>
    at(x,y,s,`<g class="fj-flight"><g class="fj-wing" style="animation-delay:-${i*.131}s">` +
      path('M0 1Q-2-16-24-21L-18-16L-24-15L-16-12L-20-10L-10-9L-5-3L-7 0L0 4L15-10L11-10L24-18L17-17L26-23Q5-20 0 1Z') +
      '</g>' + path('M-12 3L0-3L7-6L11-6L16-3L11-3L4 4L-8 8Z') + '</g>',i%2?5:-16)
  ).join('');
}

function blaze(rand) {
  return '<g class="fj-kindling">' +
    path('M1254 564Q1290 526 1266 486C1251 448 1347 420 1308 383Q1353 414 1307 465Q1284 481 1306 525L1304 561Z','#472e3f77') +
    `<g opacity=".42">` + times(13,i => oval(1291+Math.sin(i/2)*18+i*3,544-i*14,i*2+20,i*2+26,paint('smoke'))) +
    oval(1291,553,176,116,paint('lamp')) + '</g>' +
    times(7,i => at(1253+i*14,546+rand(-10,19),[1.1,1.54,2.37,1.77,1.26,1.5,.85][i],firebrand(),rand(5,28))) +
    times(47,i=>at(rand(1252,1348),rand(437,559),rand(.5,1.24),
      `<g class="fj-coal" style="animation-delay:-${rand(0,1.6)}s">${path('M0 0L3-8L4-2Z',i%2?'#ffa637':'#ffe681')}</g>`)) +
    '</g>';
}

function near(rand) {
  const fence = line('M-20-19L231 7M-30-31L202-7','#191e29',8) +
    line('M-21-22L194 1M-28-34L171-13','#bd986d',2) +
    times(4,i=>at(i*64,-10+i*8,1,
      path('M-5 11L-6-33L-3-39L6-38L6 11Z','#171f2c') +
      line('M-5-35L-4-8M-9-28L8-31M-8-22L9-26','#947357',2) +
      path('M-9-36L-6-40H5L8-36Z',frost), rand(-9,11)));
  return at(1333,637,1.4,fence,3) + at(461,609,.83,fence,-12) +
    path('M0 589L305 558L450 592L587 661L642 643L730 691L953 680L1134 642L1256 657L1502 611L1600 599V900H0Z','#112a3d') +
    times(26,i=>use('spire',rand(340,586),rand(586,722),rand(.54,1.51))) +
    use('spire',458,636,2.46) + use('spire',1615,684,2.27) +
    times(56,i => {
      const x=rand(1128,1600),y=rand(642,688)-(x-1132)*.08;
      return at(x,y,rand(.29,1.28),path('M-3 3Q-9-22-26-29Q-6-20-3-12Q-8-27-1-55L0-14Q10-28 19-30L6-16L3 5Z','#132837'),rand(-23,30));
    }) +
    times(99,i => {
      const x=510+11*i, y=674-Math.cos(x/83)*9-Math.abs(x-887)*.07;
      return at(x,y,rand(.37,1.04),
        path('M-10 18Q-9-16-27-22L-8-14L-15-31Q-4-21-2-9L3-38L4-8Q10-16 19-17L13-11L17-13L7 18Z') +
        (i%4 ? '' : use('oat',2,5,.89,rand(-25,11))),rand(-16,17));
    }) + path('M0 630Q444 586 632 659Q801 673 940 666Q1128 628 1206 647T1600 602V900H0Z') +
    path('M0 609H1600V891H0Z',paint('shade'));
}

export function fjord(id, done) {
  let seed = 12851;
  const rand = (a,b) => a+(b-a)*(seed = seed*48271%2147483647)/2147483647;
  const party = (role,x,y,scale,dx,dy) => {
    const [pace, cycles] = role === 'flag' ? [.28,4] : role === 'fire' ? [.36,3] : [.38,3];
    const run = done ? `class="fj-dash" style="--fj-x:${-dx}px;--fj-y:${-dy}px;--fj-pace:${pace}s;--fj-cycles:${cycles}"` : '';
    return `<g color="${ink}" ${run}>` + at(x+(done?dx:0),y+(done?dy:0),scale,
      oval(-14,1,91,6,'#12233688')+warrior(role,done))+'</g>';
  };
  const land = shore(rand) + oats(rand), edge = `<g color="${ink}">` + near(rand) + '</g>';
  return defs + motion + land +
    party('flag',611,584,.85,223,-28) +
    party('fire',936,611,1.07,197,-7) +
    party('axe',730,659,1.22,217,-23) +
    (done?blaze(rand)+ravens():'') + edge;
}
