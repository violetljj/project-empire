// Atlas frontispieces: shapes are sized for a 100–150px print, not a scaled
// copy of the panorama or a promise about the generated terrain. The brass
// arc and the horizon are common. The landscape cuts through both edges.
const ink = '#142939', slate = '#365364', steel = '#7895a0';
const paper = '#fff0bc', gold = '#ecc179', ochre = '#b78451', clay = '#a9432b';

const cut = (d, fill = ink) => `<path fill="${fill}" d="${d}"/>`;
const line = (d, color = gold, w = 1) => `<path fill="none" stroke="${color}" stroke-width="${w}" d="${d}"/>`;
const place = (x, y, scale, marks) => `<g transform="translate(${x} ${y}) scale(${scale})">${marks}</g>`;
const motion = (name, marks) => `<g class="print-${name}">${marks}</g>`;

function dawn(key, sky, veil, x, y) {
  // The ray fan stops within the halo. The sky gradients need separate
  // fragment IDs because the SVGs live in one HTML document.
  let rays = '';
  for (let i = 0; i < 17; i++) {
    const a = Math.PI * (i + 1) / 18;
    const u = (80 + 46 * Math.cos(a)).toFixed(1);
    const v = (54 - 46 * Math.sin(a)).toFixed(1);
    rays += `M${x} ${y}L${u} ${v}l1.5 1Z`;
  }
  return `<defs>
    <linearGradient id="atlas-sky-${key}" x2="0" y2="1">
      <stop stop-color="${sky}"/><stop offset=".67" stop-color="${veil}"/><stop offset="1" stop-color="${gold}"/>
    </linearGradient>
  </defs>` +
    line('M30 54A50 50 0 0 1 75 4.25M85 4.25A50 50 0 0 1 130 54','#efd18cbb',1.2) +
    cut('M80 1l2 3-2 3-2-3Z',gold) +
    cut('M33 54A47 47 0 0 1 127 54Z',`url(#atlas-sky-${key})`) +
    cut(rays,'#ffecb138') +
    `<circle cx="${x}" cy="${y}" r="13" fill="${paper}"/>` +
    cut('M33 38l13-3 17 1-10 1-6 1ZM90 24l16-2 9 1-15 2Z','#fff0c582');
}

function pines(points, color, edge) {
  return points.map(([x,y,h]) => place(x,y,h/40,
    cut('M-1 0v-5l-11 1 6-8-4 1 6-10-3 1 5-11-2 1 4-10 4 11-2-1 6 12-4-2 6 10-4-2 7 9-12-2v5Z', color) +
    (edge ? cut('M0-40l1 14-2 5 2-2-3 9 3-2-8 9 3-6-3 1 6-10-3 2 3-10-2 1Z',edge) : '')
  )).join('');
}

function flights(x,y,s) {
  return place(x,y,s,cut('M0 1Q3-1 5 2Q6-1 11 0Q7 .4 5 4Q3 1 0 1M10-3q2-1 4 1 2-3 5-2-3 1-5 4-2-3-4-3',ink));
}

function pass() {
  const bastion = cut('M-7 0v-24h-2v-6l9-15 9 15v6H7V0Z') +
    cut('M-6 0v-23H5V0H0v-7h-5V0Z','#845f45') +
    cut('M-6 0v-24h4V0Z',gold) +
    cut('M-9-30L0-45l-3 15Zm6-1 3-14v14Z',slate) +
    line('M-9-30H9M-8-24H8M-7-8H5M-5-28v3m4-3v3m4-3v3',paper,1.25) +
    cut('M-2-23h6v13l-3-2-3 2Z',clay) +
    cut('M1-21l1.7 4L1-14l-1.5-3Z',paper);
  return dawn('pass','#758999','#e6be81',68,32) +
    cut('M23 56l21-18 4 1 9-11 12 17 25-17 4 3 10-7 15 19 15 12Z','#8c7863') +
    cut('M28 56l19-18 4 1 6-11-1 10-4 6 1-6-9 9 1-4Z',gold) +
    flights(47,23,.8) +
    pines([[26,65,25],[45,59,30],[52,58,22],[113,60,30],[132,65,26]],steel) +
    cut('M35 69V51h6v4h4v-5h6v4h5V44h10v-4h6v-4l11-8 10 8v5h11v9h7v4h5v-4h5v4h6v14Z') +
    cut('M44 59H57V67H44ZM103 58h15v8h-15ZM71 37l11-9 13 9-10-3-4-1Z',gold) +
    cut('M69 67V46H95V66H92V58Q82 40 72 58V67Z',ochre) +
    line('M68 46H95M72 38v5m5-5v5m5-5v5m5-5v5m5-5v5M98 25V10',paper,1.5) +
    motion('flag',cut('M99 10Q106 9 110 12T123 12L117 16L122 18Q114 21 108 18T99 17Z',clay) +
      line('M99 10Q106 9 110 12T123 12',gold,1.35)) +
    place(66,68,.99,bastion) + place(98,68,1.05,bastion) +
    cut('M74 67V59Q75 55 82 51Q89 55 90 59V67Z','#ad6235') +
    motion('lamp',cut('M77 67V61Q77 57 82 55Q87 57 87 61V67Z',paper)) +
    cut('M9 72L27 60L43 61L59 65L83 64L110 63L130 59L152 72L128 71L136 75L92 77L70 79L24 74Z',slate) +
    pines([[39,68,41],[23,72,28],[51,69,28],[119,69,38],[136,71,24]],ink,'#95a681') +
    cut('M2 73Q40 67 82 65L67 69L38 71L51 73ZM97 67L136 70L153 73L103 72Z',ochre) +
    cut('M79 64Q90 65 77 69Q69 72 97 74L119 79L77 78L86 76Q47 72 73 68L81 66L76 65L82 64Z',paper);
}

function crossing() {
  const knight = cut('M-23-12l4-10v-3l4 3q6 0 8 6l12 2q6-3 10 1l3 4 9 4-6 1-6-3-4 1 3 7-3 1-5-8-6-1-8 1-6 6h-3l5-9-3-7-5 6Z') +
    cut('M-12-10l-5 1-3 6-2 1 2-8 6-3zm19 0 6-1 3 8 4 4-3 1-6-6Z') +
    cut('M-9-17l15 1 3 8-14-4Z',clay) +
    cut('M-7-26v-3l4-5 4 6 1 3 4 9-9 2-3 5h-2l2-10-8-2 6-1Z') +
    cut('M0-25Q10-29 18-22Q8-24 4-19Z',clay) +
    line('M-9-28h10M-8-24l7 3M-19-20l2-1 5 3M-4-11L9-8',gold,1.4);
  return dawn('ford','#a76b55','#f3bb67',61,32) +
    cut('M14 53l23-17 4 2 9-5 12 12 15-1 22-12 5 5 8-7 31 27Z','#c2925f') +
    cut('M13 56l29-14 10 6 8-4 19 8 24-9 25 2 11 12Z',slate) +
    cut('M17 54H142L120 71L96 75L24 74Z',steel) +
    cut('M49 54H83L75 59H58L71 61L54 62H81L79 68H50Z',gold) +
    line('M50 56H83M62 59H86M41 64H74M79 69H128','#fff1be',1.3) +
    flights(41,24,.7) + pines([[32,55,26],[119,59,27],[125,58,23]],steel) +
    cut('M22 39L138 56L137 71H118Q112 58 96 64L94 71H86C83 48 56 45 54 71H44C42 55 32 54 30 65L23 64Z') +
    cut('M20 41L137 58L137 68L126 69Q118 55 102 63L99 70H89C86 45 52 46 53 68H46C44 52 31 54 28 63L17 62Z',ochre) +
    line('M23 41L139 58M45 65Q41 48 28 62M52 68C52 41 88 48 90 68M98 69Q104 54 124 66',paper,1.5) +
    cut('M48 57l3-2 3 2-1 12-6 1ZM89 60l4-2 3 3 2 10h-8Z') +
    line('M47 57v11m42-7v8M70 49v3m-11-2 1 4m20-3-2 4',gold,1.8) +
    cut('M24 54V34h-2v-5h4v3h3v-4h4v4h2v-3h4v6h-2v21Z') +
    line('M24 36H37M29 38v5',gold,2) +
    place(48,42,.36,knight) + place(108,51,.45,knight) +
    place(78,47,.75,knight) +
    line('M71 38L66 10M45 39l-3-14M108 45l4-13',ink,1.5) +
    motion('flag',cut('M67 11Q77 8 86 13T110 14L98 20L105 22Q94 25 84 21T68 21Z',clay) +
      cut('M68 12Q76 10 86 14T107 15Q97 20 84 15L77 13Z',gold) +
      cut('M71 14L78 16L79 14L84 19L78 18L74 20L75 17Z',paper)) +
    cut('M1 71L24 50L38 62L47 71L59 73L22 74ZM104 72L119 61L131 54L157 70L146 73Z',slate) +
    pines([[15,68,26],[27,64,24],[135,69,32],[143,70,20]],ink,'#78908b') +
    cut('M3 72L19 68L34 70L39 68L61 72H32L43 74H17ZM97 75L113 70L134 71L128 68L156 73L123 75Z',gold) +
    motion('ripple',cut('M57 69H82L72 71ZM43 76H89L81 78H58ZM76 72H106L99 74H87ZM80 80H115L98 82Z',paper));
}

function basin() {
  return dawn('ore','#758ca1','#ffd890',92,32) +
    cut('M4 63l22-18 8-1 17-21 9 14 12 4 12 12 12-11 8 4 18-22 7 13 12 7 9 18Z',slate) +
    cut('M19 58L51 23L42 43L37 46L38 43ZM105 46l17-22-4 20-3-5-1 7Z',gold) +
    cut('M18 68L40 47L45 49L57 29L60 28L70 11L78 23L81 25L84 32L87 31L103 55L130 38L149 68Z','#465d68') +
    cut('M30 59L42 46L44 48L57 29L60 28L70 11L71 25L65 37L62 33L53 44L57 32L47 51L30 61Z',paper) +
    cut('M70 11L78 23L81 25L84 32L78 30L81 38L73 31L68 24L60 32L65 22Z','#fef6df') +
    cut('M41 60L57 41L54 50L67 34L65 45L59 49L63 48L56 62L36 64ZM68 33L68 51L73 46L72 59L85 60Z',steel) +
    flights(92,17,.72) +
    cut('M7 63L30 49L46 55L62 65L82 67L95 58L117 50L123 47L148 65L135 72L111 76H55L16 70Z',ochre) +
    cut('M7 63L38 57L55 67L79 69L93 65L108 54L125 53L140 61L138 71L106 74L61 76L21 69Z','#784f37') +
    cut('M36 59L65 65L55 64L70 69L45 64L22 65ZM84 69L119 52L137 55L130 57L122 56L98 66L107 65L95 70Z',gold) +
    cut('M86 66V52H117L121 62L114 65V59Q109 52 104 59V66H100V59Q95 52 90 59V65ZM42 56h45v3H42Z') +
    line('M44 59l11 9v-9l12 10V59l12 8v-8M91 51l12-15 11 15M103 26v26M84 23l32 18',ink,2.6) +
    line('M42 56H86M85 51H118',paper,1.3) +
    line('M85 22L103 27L113 39M84 23V41L79 47M84 41L90 47',ink,1.3) +
    cut('M78 46H91L89 52H80ZM82 21H87V26H82ZM111 39H117L119 44H110Z') +
    cut('M79 46L82 43L85 44L86 42L90 46Z',gold) +
    pines([[31,67,24],[19,68,20],[131,65,24]],ink,steel) +
    cut('M3 72L34 60L56 71L69 73L103 71L136 56L157 70L125 74L117 78L76 76L36 75Z') +
    cut('M19 73L33 69L54 73L48 74ZM104 76L128 67L140 70L154 70L134 73Z',gold) +
    cut('M40 76L53 68L65 69L73 63L83 63L89 70L98 68L113 75L101 78L72 80Z','#bb7534') +
    cut('M42 75L52 68L65 69L59 74ZM64 71L73 63L83 63L78 71L65 78ZM83 74L96 68L108 71L101 76Z','#ffcd54') +
    cut('M61 74L73 63L70 70ZM83 64L87 71L84 75L78 71ZM52 68L63 69L44 74ZM88 73L96 68L106 71Z',paper) +
    motion('glint',cut('M79 56L81 63L87 65L81 66L79 73L77 66L71 65L77 63Z','#fffcec'));
}

function steppe() {
  const tent = cut('M-19 0v-9Q-16-15-5-17l2-3h6l2 3Q15-15 19-9v9Z') +
    cut('M-18-8H14V0H-18ZM-17-9Q-14-16 0-17Q5-14 13-9Z',paper) +
    cut('M4-16L15-10L7-10ZM-17-6H13v2H-17Z',ochre) +
    cut('M-5 0v-7h8v7ZM-5-17v-3h9v3Z');
  return dawn('camp','#547994','#f2c879',62,34) +
    cut('M14 56Q46 37 66 45L88 39L130 45L148 51L127 59H36Z',steel) +
    cut('M15 55Q31 46 56 48Q99 54 128 41L152 56L123 66L46 65Z','#987a47') +
    cut('M9 58Q40 52 80 52Q111 52 140 46Q124 55 79 57L100 59L34 67Z',gold) +
    flights(41,28,.9) +
    place(37,57,.5,tent) + place(53,54,.38,tent) + place(98,57,.5,tent) +
    place(64,63,1.26,tent) +
    cut('M4 70Q34 58 67 62Q107 67 144 54L154 71L127 74L56 76Z','#745837') +
    cut('M11 69Q47 56 90 65Q143 59 146 59L102 67L30 72Z','#dca85b') +
    cut('M65 68L43 65L78 66L71 68L112 63L73 70ZM4 69L38 63L29 67Z',paper) +
    cut('M82 69V17L85 11L88 17H85V69Z') +
    line('M83 18V64',gold,1) +
    motion('flag',cut('M85 18C102 13 111 26 132 20L125 26L136 28L114 33L123 36Q111 41 96 34L85 35Z',ink) +
      cut('M86 19Q96 15 107 20T130 21L121 26L131 28Q111 27 117 36Q100 30 86 33Z','#23577f') +
      cut('M93 21L97 25L104 23L101 26L107 28L101 29L102 32L97 29L92 31L93 28L88 26L94 26Z',gold) +
      line('M85 18Q94 15 105 19T131 21M85 36Q99 40 110 39Q98 43 85 39',gold,1.3)) +
    cut('M9 72Q45 66 78 74Q106 67 125 67Q132 59 145 58L138 65L155 70Q122 71 110 77L71 79Z') +
    cut('M8 73Q29 67 64 76L24 75L37 73ZM90 75Q112 68 135 69L107 74L130 72L100 79ZM43 78Q68 71 96 75L62 80Z',gold) +
    cut('M31 71Q28 61 19 57Q29 58 33 67L32 51L37 67L45 55L40 69L54 64L43 71ZM116 72Q128 63 127 55L131 63Q132 53 139 50L135 65L147 59L139 68Z') +
    line('M102 72q1-6 8-10M112 70q2-8 9-12M132 68l9-12M52 72l-6-5',paper);
}

function river() {
  const tower = cut('M-6 0V-22L0-32L7-22V0Z',gold) +
    cut('M-7-21L0-32L8-21ZM-7-13H7V-10H-7ZM-3-15V-20H-1V-15ZM1-15V-20H3V-15ZM-2-1V-9H3V-3L0-5Z') +
    cut('M-6-20H-4V0H-6ZM-7-23L0-32L-3-23Z',paper);
  return dawn('river','#457695','#b8cacc',80,33) +
    cut('M11 58L32 43L42 44L54 23L60 29L66 24L80 42L97 37L103 43L124 32L152 57Z',steel) +
    cut('M35 48L54 23L49 37L46 35ZM54 23L60 29L62 37L54 28L54 32Z',paper) +
    flights(71,18,.75) +
    cut('M18 48H142L134 72L94 79L65 75L20 72Z','#417693') +
    cut('M62 47H122V57H99q-8-16-15 0h-4q-7-16-14 0H62Z',ochre) +
    line('M58 47H112M64 56Q72 39 81 56Q89 39 97 56',paper,2) +
    line('M69 58H91M79 61H102M64 64H81','#fef2ce',1.3) +
    cut('M25 62V46H40V38H53V42H61V51H69V61Z',ochre) +
    line('M30 45H63M32 50H66M38 55H63',paper,1.4) +
    place(49,54,1.03,tower) + place(36,60,.82,tower) + place(61,58,.66,tower) +
    cut('M9 69L24 54L60 58L70 61L58 66L66 69L50 72L12 72ZM122 58L132 47L149 61L153 68Z',slate) +
    pines([[24,64,28],[17,68,20],[139,63,22]],ink,'#8ca195') +
    cut('M3 71L28 64L64 63L67 65L28 69L46 70L14 73ZM128 63L153 69L129 67Z',gold) +
    place(11,0,1,motion('boat',
      line('M98 66V22M80 32L109 35M98 30L124 55',ink,2.2) +
      cut('M98 21Q90 21 79 25Q90 26 98 25Z',slate) +
      cut('M80 33L109 35Q119 46 111 59Q101 54 83 57Q89 44 80 33ZM117 42L127 57L117 55Z',paper) +
      cut('M87 34L105 36Q113 45 107 56Q98 53 91 55Q93 44 87 34Z',gold) +
      cut('M92 41L98 43L102 39L101 44L108 43L102 47L104 51L99 48L95 51L96 47Z','#245579') +
      cut('M70 55Q100 65 130 55Q126 65 116 68H84Z') +
      line('M74 57Q100 68 126 58M82 65H118M90 61l1 4m8-3 1 4m6-4 1 4m7-6 1 5',gold,1.45))) +
    motion('ripple',cut('M37 69H84L77 71H49ZM69 73H119L93 75ZM117 71L147 70L138 73H112ZM73 78H109L95 80Z',paper));
}

function council() {
  const pennant = (x, y, s, silk) => place(x, y, s,
    line('M0 2V-42', ink, 2.6) + line('M.7 0V-42', gold) +
    cut('M0-41l2-4-2-3-2 3Z', ink) +
    motion('flag', cut('M0-42c10-4 17 4 28 1l-6 6 6 6c-11 4-17-5-28-1Z', silk) +
      line('M0-41c10-4 17 4 25 1M0-31c10-4 17 4 25 1', gold) +
      cut('M7-41l3 5-3 4-3-4Z',paper)));
  return dawn('council','#a6758a','#ffb77e',80,32) +
    cut('M14 60L36 39L43 43L55 33L72 50L101 39L115 42L129 31L148 57Z',slate) +
    cut('M10 64L41 53L91 56L139 49L153 64L80 69Z',steel) +
    cut('M3 72L40 61L55 64L41 69L68 67L78 59L117 62L134 60L156 72L80 79Z') +
    cut('M37 71L59 64L107 64L119 70L89 69L95 75H62L70 69Z',ochre) +
    line('M29 69L59 62H108L134 69M66 67H92M61 70H96M56 73H101',paper,1.6) +
    pennant(58,62,.55,ochre) + pennant(88,62,.55,'#155553') +
    pennant(40,65,.81,clay) + pennant(103,65,.81,'#802b49') +
    pennant(19,70,1.01,'#234376') + pennant(124,70,1.01,'#393d6c') +
    motion('ripple',cut('M14 74H43L38 76ZM89 79L146 74L113 79ZM44 79H84L71 81Z',gold));
}

// A future catalogue entry should not imply the presence of a known landmark.
function uncharted() {
  return dawn('plain','#6b8d9a','#ddc69f',75,32) + flights(90,27,.85) +
    cut('M10 65L49 30L77 54L105 36L146 65Z',steel) +
    cut('M10 69L48 50L86 61L131 49L150 72Z',slate) +
    pines([[37,66,39],[53,72,22],[122,68,32]],ink,gold) +
    cut('M4 71L59 65L90 72L120 66L155 72L91 76Z',ochre);
}

const cuts = {
  blackwood_pass: pass,
  twin_river_crossings: crossing,
  golden_basin_highlands: basin,
  grass_sea: steppe,
  longwater_demesne: river,
  six_rivers: council,
};

export function mapPrint(id) {
  const scene = Object.hasOwn(cuts, id) ? cuts[id] : uncharted;
  return `<svg aria-hidden="true" class="print" viewBox="0 0 160 88">${scene()}</svg>`;
}
