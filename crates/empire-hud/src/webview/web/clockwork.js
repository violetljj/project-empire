// National instruments. Geometry is in the clock's own coordinates, with
// the centre of the upper screen edge at (0,0). The rail is also the die
// used to place the scale and the moving hand; there is no generic bezel.
const gold = 'url(#filigree)', gilt = 'url(#sun-gilt)', ink = '#091723';
const face = (d, fill = gold) => `<path fill="${fill}" fill-rule="evenodd" d="${d}"/>`;
const line = (d, stroke = gold, width = 1.4) =>
  `<path stroke="${stroke}" stroke-width="${width}" d="${d}"/>`;
const pair = shape => shape + `<g transform="scale(-1 1)">${shape}</g>`;
const repeat = (n, make) => Array.from({length:n}, (_,i) => make(i)).join('');
const at = (x,y,shape) => `<g transform="translate(${x} ${y})">${shape}</g>`;
const radial = (start, step, n, make) => repeat(n, i =>
  `<g transform="rotate(${start+i*step})">${make(i)}</g>`);
const star = (x,y,r) => `<path transform="translate(${x} ${y}) scale(${r/10})" fill="${gilt}" d="M0-10 2-2 8 0 2 2 0 10-2 2-8 0-2-2Z"/>`;
const orb = (x,y,r,fill,stroke = gold) =>
  `<circle cx="${x}" cy="${y}" r="${r}" fill="${fill}" stroke="${stroke}" stroke-width="1.3"/>`;
const enamel = 'url(#enamel)';

const cuts = {
  // A deep heraldic point, blue cloisonné and gilt fleurs-de-lis.
  aegis_kingdom: {
    compact: .94, color: '#194c83', accent: '#77cfff',
    rails: ['M-110 6L-104 29C-99 54-42 51 0 72C42 51 99 54 104 29L110 6'],
    hand: 'M0-10L4-2 3 3 0 6-3 3-4-2Z',
    index: 'M-2.6-3H2.6V0Q2 3 0 4Q-2 3-2.6 0Z',
    body: face('M-114 0H114L107 30C102 58 46 54 0 80C-46 54-102 58-107 30Z',enamel) +
      pair(face('M45 49Q87 46 99 28C96 45 82 48 45 49Z') +
        line('M2 63C39 45 87 55 98 28L103 1', '#7498c4',1) +
        face('M109 2H121V11H129V5H136V23L109 40Z') +
        face('M112 6H118V14H132V21L110 34Z','#1c4672') +
        face('M119 13L122 19 120 23Q124 16 128 20L126 24Q125 21 121 24H123V26H120L119 29 118 26H115V24H118Q115 21 114 24L113 20Q115 16 118 23L116 19Z',gilt) +
        line('M103 40L134 23V30L118 44L119 36Z',gold) +
        star(139,16,5) + star(113,48,4)),
    foot: face('M-18 71L0 77 18 71 0 84Z') + face('M-7 76L0 79 7 76 0 82Z','#80d4ff'),
  },

  // The bow has stiff recurved tips and a wrapped, straight grip.
  steppe_khanate: {
    compact: .89, color: '#15474a', accent: '#68e2d6',
    rails: ['M-151 12C-143 38-122 18-96 39S-53 64-22 61Q0 58 22 61C53 64 70 60 96 39S143 38 151 12'],
    hand: 'M0-10L5-1 1-3 1 6H-1V-3L-5-1Z', index: 'M-3 2L0-4 3 2 0 0Z',
    body: face('M-146 0H146L140 27Q112 21 84 49Q64 67 0 60Q-64 67-84 49Q-112 21-140 27Z',enamel) +
      pair(line('M43 51L147 16', '#d7b97c',1) +
        face('M86 42L114 16 134 8 116 21 104 33Z') +
        face('M100 37L120 16 143 6 126 17Z','#78c9bc') +
        face('M78 58Q103 36 132 37L119 43 132 44 108 50 111 45Z',gilt) +
        face('M108 51L127 49 121 53 100 54Z','#6bc3be') +
        line('M17 68L48 74 66 68M27 69L46 73','#8ab9ab',1)),
    foot: pair(face('M0 67L8 74 16 67 22 67 8 80-4 69Z',gilt)) +
      face('M-7 71L0 65 7 71 0 78Z','#53d3ca') + face('M-4 71L0 68 4 71 0 74Z',ink),
  },

  // A palace clepsydra. The calibrated beam hangs under two tiled eaves.
  xuanyao_dynasty: {
    compact: .90, color: '#164438', accent: '#96efbc',
    rails: ['M-117 61H117'], hand: 'M0-10L4-4V3L0 7-4 3V-4Z', index: 'M-2-3H2V3H-2Z',
    body: face('M-112 0H112V57H-112Z',enamel) +
      pair(face('M47 50H93V34H100V20H106V12H115V33L108 48H122V56H47Z','#347966') +
        line('M46 50H93V42H101V34H116M102 47V39H124M102 8V27',gilt,1.6) +
        line('M52 53H82V46H76V49M64 50V45H59V47M108 41V48H113M120 41V46H116','#f1c987',1.4) +
        face('M103 7Q136 22 150 1L143 22Q118 23 103 14Z',gilt) +
        face('M104 15Q124 23 144 20L139 30H107Z','#306759') +
        repeat(6,i=>line(`M${108+i*6} 21v8`,'#b7d6b7',1)) +
        face('M93 27Q123 34 151 24L141 35H105ZM112 36H138L132 41H113Z') +
        line('M141 35V58M113 43H130V51H122',gold,1.6) +
        face('M141 46L145 51 141 55 137 51ZM139 57H143L145 71 141 68 137 71Z',gilt) +
        line('M6 68H83L87 65H112M80 68H103V73H97V69M26 68H40L43 71H77','#b4975e',1.3)),
    foot: orb(0,73,9,'#296853') + orb(0,73,5,'#7ad2a4') + orb(0,73,2,ink),
  },

  // One off-centre crescent. A fine stellar orbit cuts across its horns.
  crescent_sultanate: {
    compact: .92, color: '#104659', accent: '#82eedc',
    rails: ['M-114 10C-97 80 81 89 132 10'],
    hand: 'M0-10L1.6-3 6 0 1.6 2 0 7-1.6 2-6 0-1.6-3Z',
    index: 'M0-4Q6 0 0 4Q-6 0 0-4Z',
    body: face('M-115 0H135Q97 66-5 66Q-95 66-115 0Z',enamel) +
      face('M-105 0C-102 70 72 116 146 4C104 101-84 120-105 0Z',gilt) +
      face('M-136 0C-116 97 66 103 138 4C85 100-130 118-136 0Z') +
      face('M-134 8Q-124 47-73 62Q-121 57-134 8Z','#d8a255') +
      line('M-148 12C-105 105 65 86 119 4','#77b9be',1) +
      face('M-98 33Q-83 47-60 45Q-75 54-98 33Z','#c9eedf') +
      star(-143,35,6)+star(-102,50,4)+star(110,10,7)+star(64,46,4),
    foot: star(126,46,12) + star(141,33,5) + star(-47,75,6) + star(73,64,4),
  },
// A clinker hull with its carved prows, iron shields and exposed keel.
  frostwolf_jarldom: {
    compact: .86, color: '#263f56', accent: '#b8e9f6',
    rails: ['M-130 25L-91 52L-52 60H52L91 52L130 25'],
    hand: 'M0-10L5 3 0 1-5 3Z', index: 'M-3-4L0 4 3-4 0 0Z',
    body: face('M-108 0H108L130 21 92 54 56 66H-56L-92 54-130 21Z',enamel) +
      pair(face('M85 42L113 26 112 14 105 8 120 8 126 1 143 7 153 16 141 21 132 14 128 29 110 47Z','#c0dce4') +
        face('M98 39L121 24 118 11 142 10 133 14 126 12 126 27Z','#345672') +
        face('M131 8L140 9 134 12Z',ink) + line('M115 6L131 4 148 13',gilt,1.6) +
        face('M40 59L97 52 131 30 109 58 77 70 14 70Z','#537487') +
        line('M14 68H69L107 57 134 29M68 73L104 64 125 50','#bfd5d9') +
        face('M60 69L80 65 65 79ZM87 64L101 60 94 71Z','#cdebf1') +
        repeat(3,i=>at(53+i*16,45-i*3,orb(0,0,6, i%2?'#132337':'#537187','#92b5c3') +
          line('M-3-3L3 3M-3 3L3-3','#dbe9e5',1.2)))),
    foot: face('M-55 66L-15 71 0 68 15 71 55 66 23 76 12 75 0 83-12 75-23 76Z','#ade0ec') +
      face('M-12 70L0 74 12 70 0 81Z',ink) + line('M-7 72L0 77 7 72M0 76V68',gilt,2),
  },

  // A semicircular halo. Alternating tesserae and rays surround the dome;
  // the two controls sit outside, on separate porphyry roundels.
  aurelian_empire: {
    compact: 1, color: '#432b66', accent: '#dab2ff',
    rails: ['M-60 4C-60 46-45 69 0 69S60 46 60 4'],
    hand: 'M0-9L4-1 0 6-4-1Z', index: 'M-3-1H-1V-4H1V-1H3V1H1V3H-1V1H-3Z',
    body: face('M-64 0V4A64 69 0 0 0 64 4V0Z',enamel) +
      pair(face('M73 4Q98 10 143 1Q125 19 79 13L133 16Q122 29 81 21L121 30Q105 38 75 26L107 42Q92 46 65 30Z') +
        face('M85 11L135 5Q113 15 85 11ZM84 17L126 18Q113 25 84 17ZM81 24L115 31Q98 33 81 24Z','#974f2c') +
        orb(76,21,15,'#342444') + orb(76,21,12,'#1c1c31','#7d5e65') + star(103,48,5)) +
      at(0,8,radial(-60,6,21,i=>
        face(i%2?'M-2 65V70L0 73 2 70V65Z':'M-3 65L0 76 3 65Z',i%2?'#bc9ddd':gilt)) +
        line('M-53 0C-52 41-35 54 0 54S52 41 53 0','#c4985c',1.2)),
    foot: face('M-7 76L0 70 7 76 0 84Z',gilt) + face('M-4 76L0 72 4 76 0 81Z','#9260b9'),
  },

  // The terraces of the sun temple are the calendar, not its border.
  solaris_dominion: {
    compact: .87, color: '#553529', accent: '#ffbe54',
    rails: ['M-146 12H-131Q-128 12-128 15V31Q-128 34-125 34H-104Q-101 34-101 37V45Q-101 48-98 48H-68Q-65 48-65 51V60Q-65 63-62 63H62Q65 63 65 60V51Q65 48 68 48H98Q101 48 101 45V37Q101 34 104 34H125Q128 34 128 31V15Q128 12 131 12H146'],
    hand: 'M0-8L4-3V2L0 6-4 2V-3Z', index: 'M-2.3-2.3H2.3V2.3H-2.3Z',
    body: face('M-127 0H127V33H100V51H68V68H-68V51H-100V33H-127Z',enamel) +
      pair(face('M47 50H55V37H102V21H116V1H146V5H120V25H106V41H59V54H47Z') +
        face('M104 5H113V17H104ZM68 30H77V34H68ZM46 40H52V46H46Z','#54bfbb') +
        face('M158 5V21H140V44H114V58H80V70H46V75H20V68H74V55H109V40H136V16H150V5Z') +
        face('M148 24H144V47H119V57H87V69L96 61H124V51H148Z','#4db5ad') +
        line('M26 78H39V72H34V75M54 73H64V77H58',gold,2)),
    foot: at(0,71,radial(0,45,8,()=>face('M-3 7L0 13 3 7Z',gilt)) +
      orb(0,0,8,ink) + orb(0,0,5,'#eb8235') + face('M0-4L4 0 0 4-4 0Z','#ffdf6c')),
  },

  // Two escapements. The left wheel winds for thirty seconds; from
  // the half-minute the right wheel picks up, turning the opposite way.
  ironforge_guild: {
    compact: .91, color: '#46373a', accent: '#ff9e49',
    rails: ['M-132 45.42A21 21 0 1 1-116 45.42','M132 45.42A21 21 0 1 0 116 45.42'],
    hand: 'M0-5L3-1V4H-3V-1Z', index: 'M-2-3H2V3H-2Z',
    body: face('M-109 0H109V48H79L59 64H-59L-79 48H-109Z',enamel) +
      pair(face('M4 57H49L69 40H107V56H87L68 72H12Z','#855531') +
        face('M9 58H52L74 42H102V50H81L63 66H14Z','#25333c') +
        line('M0 54H48L65 38H94M47 69H65L84 53H105',gilt,2) +
        repeat(5,i=>face(`M${15+7*i} 59h5l-3 5h-5Z`,i%2?'#b25d27':'#ffae51')) +
        at(124,26,radial(0,22.5,16,()=>face('M-5 24L-4 29H4L5 24Z','#be8e58')) +
          orb(0,0,26,'#2c3235') + orb(0,0,15,'#8c4c2e',ink) +
          radial(0,60,6,()=>face('M-4 2L-2 14H2L4 2Z','#263039')) +
          orb(0,0,7,'#192431') + orb(0,0,3,'#ff882f'))),
    foot: face('M-16 54H16L11 72 0 80-11 72Z') +
      face('M-12 56H12L8 70 0 76-8 70Z',ink) + face('M0 58L7 65 0 74-7 65Z','#ec7231') +
      face('M0 58L7 65H-7Z','#ffdb89'),
  },
};

export function clockwork(civ) {
  return Object.hasOwn(cuts, civ) ? cuts[civ] : cuts.aurelian_empire;
}
