// Enamel and struck metal. All drawing data is local; never interpolate a wire id as markup.
// The outer dies turn to a solid silhouette at HUD size. Only large seals have a beaded edge.
const enamels = {
  empire:            ['#21232a', '#d3aa6e', '#ffdf9f'],
  aegis_kingdom:     ['#112942', '#84b2dc', '#ffe4a9'],
  steppe_khanate:    ['#39241b', '#e3a46e', '#ffe5b1'],
  xuanyao_dynasty:   ['#183934', '#8acbb4', '#ffe5ac'],
  frostwolf_jarldom: ['#172e40', '#91c7df', '#e8f5ff'],
  solaris_dominion:  ['#113b3d', '#61cdbf', '#ffda81'],
  crescent_sultanate:['#142c4a', '#70bfd3', '#ffe3a2'],
  aurelian_empire:   ['#38213f', '#cf9ac9', '#fbd799'],
  ironforge_guild:   ['#3c2425', '#e99772', '#ffdfb5'],
  random:            ['#262630', '#d7b574', '#fff0c5'],
};

export function palette(id) {
  const [ink, accent, light] = Object.hasOwn(enamels, id) ? enamels[id] : enamels.random;
  return { ink, accent, light };
}

const dies = {
  empire: {
    rim:'M50 2L74 11L90 27V69L75 85L50 98L25 85L10 69V27L26 11Z',
    relief:'M16 41H24V46H30V41H36V63L20 56ZM84 41H76V46H70V41H64V63L80 56ZM39 33H45V38H55V33H61V67L54 71V56A4 4 0 0 0 46 56V71L39 67ZM25 64L50 77L75 64L69 74L50 85L31 74Z',
    jewels:'M50 14L53 21L63 20L58 28H42L37 20L47 21ZM33 28L34 37L22 34ZM67 28L66 37L78 34Z',
  },
  // Shield, wings and three leaves on a single stem.
  aegis_kingdom: {
    rim:'M50 3Q68 14 91 13V45Q87 78 50 97Q13 78 9 45V13Q32 14 50 3Z',
    relief:'M50 18L60 34L55 52Q63 28 77 37Q84 48 64 56Q71 40 59 53L56 57H64L62 62H55Q55 70 62 69L57 75L50 82L43 75L38 69Q45 70 45 62H38L36 57H44L41 53Q29 40 36 56Q16 48 23 37Q37 28 45 52L40 34Z',
    cut:'M50 26L54 35L50 51L46 35Z',
    jewels:'M20 24L25 23L24 29L19 29ZM80 24L75 23L76 29L81 29Z',
  },
  // A white steppe horse in profile, under a paired sky knot.
  steppe_khanate: {
    rim:'M50 3L78 12L95 36V64L78 88L50 97L22 88L5 64V36L22 12Z',
    relief:'M22 76L32 61L25 64L36 49L24 54Q31 33 53 30L52 17L63 27L71 23L68 35L80 53L76 62L69 64L56 54L49 55Q47 66 62 74L48 80L34 77L49 73L40 69Z',
    cut:'M35 55L41 39L56 33L46 42ZM61 40L67 41L63 44ZM69 55L74 52L72 57Z',
    jewels:'M30 26L38 17L46 25L38 22ZM65 69L77 67L67 77Z',
  },
  // The sun over a tiled double-eave gate. The gap in the central arch is real negative space.
  xuanyao_dynasty: {
    rim:'M24 6H76L94 24V76L76 94H24L6 76V24Z',
    relief:'M18 35Q37 37 50 24Q63 37 82 35L74 43H26ZM38 46H62Q70 53 85 50L78 58H22L15 50Q30 53 38 46ZM29 61H71V75H77V80H56V70A6 6 0 0 0 44 70V80H23V75H29Z',
    cut:'M33 63H37V74H33ZM63 63H67V74H63Z',
    jewels:'M45 19A5 5 0 1 0 55 19A5 5 0 1 0 45 19M16 30V23L25 14H32L20 26V30ZM84 30V23L75 14H68L80 26V30Z',
  },
  frostwolf_jarldom: {
    rim:'M50 2L87 21L96 59L72 87L50 98L28 87L4 59L13 21Z',
    relief:'M15 21L36 33L50 29L64 33L85 21L78 48L82 58L69 55L73 67L58 70L50 85L42 70L27 67L31 55L18 58L22 48ZM50 39L46 62H54Z',
    cut:'M24 33L34 39L28 43ZM76 33L66 39L72 43ZM29 46L43 50L44 55L37 54ZM71 46L57 50L56 55L63 54ZM44 66H56L50 73Z',
    jewels:'M50 13L56 21L50 28L44 21Z',
  },
  solaris_dominion: {
    rim:'M37 4H63V10H77V23H90V37H96V63H90V77H77V90H63V96H37V90H23V77H10V63H4V37H10V23H23V10H37Z',
    relief:'M50 14L57 31L73 23L70 41L86 50L70 59L73 77L57 69L50 86L43 69L27 77L30 59L14 50L30 41L27 23L43 31ZM50 33A17 17 0 1 0 50 67A17 17 0 1 0 50 33M50 38L62 50L50 62L38 50Z',
    cut:'M50 44L56 50L50 56L44 50Z',
    jewels:'M19 34H25V40H19ZM75 34H81V40H75ZM19 60H25V66H19ZM75 60H81V66H75Z',
  },
  crescent_sultanate: {
    rim:'M50 2L64 13L84 16L87 36L98 50L87 64L84 84L64 87L50 98L36 87L16 84L13 64L2 50L13 36L16 16L36 13Z',
    relief:'M62 22A31 31 0 1 0 79 60A25 25 0 1 1 62 22ZM64 28L67 38L76 36L71 44L80 50L69 50L69 60L63 52L55 58L57 48L47 45L57 41L55 32L62 38Z',
    cut:'M26 50L31 45L33 53L29 57Z',
    jewels:'M50 10L54 15L50 19L46 15ZM50 81L54 85L50 90L46 85Z',
  },
  aurelian_empire: {
    rim:'M50 3A47 47 0 1 1 50 97A47 47 0 1 1 50 3Z',
    relief:'M50 21L54 25L50 29L46 25ZM49 38L42 29H31L26 34L37 33L42 45L18 35L20 45L35 52L19 49L25 58L39 60L26 64L33 70L47 61L41 76L50 81L59 76L53 61L67 70L74 64L61 60L75 58L81 49L65 52L80 45L82 35L58 45L63 33L74 34L69 29H58L51 38Z',
    cut:'M50 42L57 47L50 58L43 47Z',
    jewels:'M50 45L54 48L50 54L46 48ZM39 18L46 20L50 14L54 20L61 18L58 24H42Z',
  },
  ironforge_guild: {
    rim:'M25 9L50 3L75 9L93 26V71L71 91L50 97L29 91L7 71V26Z',
    relief:'M16 42H79V51L65 54Q56 66 73 70V76H32V70Q49 65 38 56L26 53ZM45 37Q37 30 49 17Q48 27 55 25L62 19Q69 31 59 37H55L52 29L49 37Z',
    cut:'M24 46H74V49H30ZM49 57H56L53 66H48Z',
    jewels:'M20 28L27 21L34 28L27 35ZM67 28L74 21L81 28L74 35Z',
  },
  random: {
    rim:'M50 3A47 47 0 1 1 50 97A47 47 0 1 1 50 3Z',
    relief:'M26 30L55 19L77 34L76 66L46 81L23 63ZM30 38L31 59L43 69V46ZM50 46V71L70 61V38ZM34 31L47 40L65 32L54 26Z',
    jewels:'M33 50A3 3 0 1 0 39 50A3 3 0 1 0 33 50M53 59A3 3 0 1 0 59 59A3 3 0 1 0 53 59M61 48A3 3 0 1 0 67 48A3 3 0 1 0 61 48',
  },
};

export function seal(id, size = 48) {
  const key = Object.hasOwn(dies, id) ? id : 'empire';
  const { rim, relief, cut, jewels } = dies[key];
  const { ink, accent, light } = palette(key);
  const side = Number.isFinite(size) ? Math.max(1, size) : 48;
  const fine = side >= 38;
  return `<svg class="court-seal" xmlns="http://www.w3.org/2000/svg" width="${side}" height="${side}" viewBox="0 0 100 100" aria-hidden="true" focusable="false">
    <path d="${rim}" fill="${ink}" stroke="#140f0b" stroke-width="4"/>
    <path d="${rim}" fill="none" stroke="${light}" stroke-width="${fine ? 2 : 3.6}"/>
    <path d="${rim}" fill="${accent}" opacity=".19" transform="translate(6 6) scale(.88)"/>
    ${fine ? `<path d="${rim}" transform="translate(4 4) scale(.92)" fill="none" stroke="${accent}" stroke-width="1.6" stroke-dasharray="1 4" stroke-linecap="round"/>` : ''}
    <path d="${rim}" fill="${ink}" stroke="${accent}" stroke-opacity=".7" stroke-width="1.2" transform="translate(9 9) scale(.82)"/>
    <path d="${relief}" fill="#090b11" fill-rule="evenodd" transform="translate(0 2)"/>
    <path d="${relief}" fill="${light}" fill-rule="evenodd"/>
    ${cut ? `<path d="${cut}" fill="${ink}"/>` : ''}
    ${jewels ? `<path d="${jewels}" fill="${accent}"/>` : ''}
  </svg>`;
}
