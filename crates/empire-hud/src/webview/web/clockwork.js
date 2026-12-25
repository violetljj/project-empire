// One half of each national carving, reflected about the clock, and
// a pair of matching pins. Keep all paint local to the field dial.
const metal = 'url(#filigree)', gilt = 'url(#sun-gilt)', dark = '#0e1c29';
const face = (d, fill = metal) => `<path fill="${fill}" fill-rule="evenodd" d="${d}"/>`;
const thread = (d, stroke = metal, width = 1.4) => `<path stroke="${stroke}" stroke-width="${width}" d="${d}"/>`;
const star = (x, y, r) => `<path transform="translate(${x} ${y}) scale(${r / 10})" fill="url(#sun-gilt)" d="M0-10 2-2 8 0 2 2 0 10-2 2-8 0-2-2Z"/>`;
const gem = (light, shade) =>
  face('M-24 63L0 59 24 63 0 68Z', gilt) +
  face('M0 55 11 63 0 77-11 63Z', gilt) + face('M0 57 9 63 0 74-9 63Z',dark) +
  face('M0 59 7 63 0 72-7 63Z', light) + face('M0 72-7 63H7Z', shade) +
  face('M-7 63L0 59 2 63Z', '#fff7d6');
const cuts = {
  // The imperial double eagle. Long vanes are bevelled on the return.
  aurelian_empire: {
    accent: '#c8a3ff', index: 'M0-4L2 0 0 3-2 0Z', hand: 'M0-11L4 0 0 6-4 0Z',
    enamel: '#393254',
    wing: face('M93 23Q115 20 161 4Q151 22 93 23ZM92 27Q115 25 146 18Q132 31 92 27ZM88 31L132 30Q120 39 88 31ZM83 34L119 39Q107 45 83 34ZM77 38L106 45Q94 50 77 38Z') +
      face('M94 23Q133 18 156 8Q144 22 94 23ZM93 27L140 22Q128 30 93 27ZM89 31L127 32Q119 38 89 31ZM86 35L113 40Q107 44 86 35Z','#94582c'),
    pendant: gem('#c0a0df','#794481'),
  },

  // Paired lily scrolls, with a blue triangular heater shield at the point.
  aegis_kingdom: {
    accent: '#68b4ff', index: 'M-2-3H2V1L0 4-2 1Z', hand: 'M0-11L4-1 3 4 0 6-3 4-4-1Z',
    enamel: '#153858',
    wing: face('M85 40C104 11 124 30 141 4C141 24 122 23 105 29Q89 35 85 40Z') +
      face('M93 34C121 14 132 48 149 25Q148 39 131 38C119 38 112 26 93 34Z') +
      face('M103 25Q94 16 111 8L120 6Q115 20 103 25ZM110 32Q120 34 128 45Q112 45 110 32Z',gilt) +
      face('M103 25L115 11 111 19ZM111 34L125 43 116 40Z','#af743e') +
      star(150,17,6) + star(99,42,4),
    pendant: face('M-12 60L0 56 12 60Q12 71 0 78Q-12 71-12 60Z',gilt) +
      face('M-10 61L0 58 10 61Q10 70 0 76Q-10 70-10 61Z','#1d405c') +
      face('M0 59L2 63 1 67Q5 60 7 64L4 67Q5 64 1 68H4V69H1L0 73-1 69H-4V68H-1Q-5 64-4 67L-7 64Q-5 60-1 67L-2 63Z',gilt),
  },

  // Twin recurves and a wind knot. The string runs behind the bow.
  steppe_khanate: {
    accent: '#4cd2cc', index: 'M-2 3L0-4 2 3', hand: 'M0-11L4-2 1 0 1 5H-1V0L-4-2Z',
    enamel: '#173b43',
    wing: thread('M86 42L149 14','#b18d58',1) +
      face('M84 41C103 40 112 14 135 14Q148 14 156 5Q152 19 137 18C109 22 108 42 84 44Z') +
      face('M97 34L109 19 129 8 110 15 94 30ZM116 33L145 26 133 32 150 32 120 39 105 37Z',gilt) +
      face('M101 35L119 28 112 36Z','#65babc'),
    pendant: face('M0 53L13 65 0 77-13 65ZM0 57L-9 65 0 73 9 65Z',gilt) +
      thread('M-17 63L-5 70 5 60 10 65 5 70-5 60-10 65-5 70M5 70L17 63','#85dfd6',2),
  },

  // Double flying eave, jade ridge tiles and a small hanging fringe.
  xuanyao_dynasty: {
    accent: '#74deb2', index: 'M-2-3H2V2H-2Z', hand: 'M0-10L4-2 0 5-4-2Z',
    enamel: '#18403d',
    wing: face('M92 17Q135 28 156 6L148 21Q120 28 92 20ZM89 29Q125 35 145 23L138 33Q109 37 89 32Z',gilt) +
      face('M98 22L144 23 137 29 98 30Z','#397c72') +
      face('M105 36H134L128 39H102ZM139 36H142V41L144 47H137L139 41Z') +
      thread('M101 24H135M112 24V29M118 24V29M124 24V29M130 24V29','#e1bf81',1),
    pendant: face('M0 55L11 65 0 76-11 65Z',gilt) +
      face('M0 57L8 65 0 73-8 65Z','#368f78') + face('M0 60L5 65 0 70-5 65ZM0 63L-2 65 0 67 2 65Z',gilt),
  },

  // A longship turns up into a carved beast's head, with an ice rune below.
  frostwolf_jarldom: {
    accent: '#93e4ff', index: 'M-2-4L0 3 2-4', hand: 'M0-11L4 3 0 1-4 3Z',
    enamel: '#223949',
    wing: face('M84 40Q110 38 123 26L112 22 124 16 121 4 135 12 153 15 145 23 137 20Q127 42 84 44Z',gilt) +
      face('M96 41Q124 37 131 24L139 27 119 40 124 34Z','#85afbf') +
      face('M125 14L136 16 131 19ZM97 43L123 30 110 40Z',dark) +
      face('M90 37L103 22 116 14 109 24ZM103 17L99 9 114 6Z','#b6d3da') +
      thread('M102 46L125 41 145 25','#9bbdc8'),
    pendant: face('M-13 55L-5 59 0 57 5 59 13 55 10 67 6 66 0 78-6 66-10 67Z','#c7e1e3') +
      face('M-10 59L-2 63 0 71 2 63 10 59 6 64 4 64 0 75-4 64-6 64Z',dark) + star(0,61,4),
  },

  // Stepped temple and calendrical disc, inlaid with turquoise.
  solaris_dominion: {
    accent: '#ff9b3f', index: 'M-2-2H2V2H-2Z', hand: 'M0-10L3-4V-2H5V2H2V5H-2V2H-5V-2H-3V-4Z',
    enamel: '#3e2e29',
    wing: face('M89 33H103V24H116V15H128V6H139V17H132V23H120V32H107V40H89Z') +
      face('M110 35H124V26H136V20H148L142 29H130V37H118V43H104Z',gilt) +
      face('M99 26L108 17V22L99 31ZM119 41H128V37H136L128 44H115Z','#58b8b0') +
      face('M144 14L155 4 152 15 143 18Z',gilt),
    pendant: face('M0 53L4 58 10 56 9 62 15 65 9 68 10 74 4 72 0 79-4 72-10 74-9 68-15 65-9 62-10 56-4 58Z',gilt) +
      face('M-8 65A8 8 0 1 0 8 65 8 8 0 1 0-8 65Z',dark) + face('M0 59L6 65 0 71-6 65Z','#71d3c6') + star(0,65,4),
  },

  // A crescent nested in an open ogee, one star clear of the point.
  crescent_sultanate: {
    accent: '#80ddc4', index: 'M0-4Q5 0 0 3Q-5 0 0-4Z', hand: 'M0-10L1-3 5 0 1 1 0 6-1 1-5 0-1-3Z',
    enamel: '#213f40',
    wing: face('M86 37C107 37 108 10 126 8C116 15 119 26 108 31Q100 37 86 39Z') +
      face('M93 41Q109 38 121 23Q122 45 149 29C142 45 123 43 116 34Q107 42 93 41Z',gilt) +
      thread('M102 45C128 46 124 31 139 23Q148 20 157 11') + star(134,16,9) + star(151,29,4),
    pendant: face('M5 56A11 11 0 1 0 11 69A9 9 0 1 1 5 56Z',gilt) + star(5,63,7),
  },

  // Riveted iron cheek plates. Hot seams, a small cog and a cut garnet.
  ironforge_guild: {
    accent: '#ff8746', index: 'M-2-3H2V3H-2Z', hand: 'M0-10L4-3V4H-4V-3Z',
    enamel: '#363235',
    wing: face('M88 39L108 14H143L153 22H130L116 38H104L97 44Z','#ab7243') +
      face('M95 36L110 16H140L144 19H126L112 35Z','#424853') +
      face('M102 25L109 13H147L155 21 142 17H111ZM117 40L131 25H154L148 30H134L123 42Z',gilt) +
      face('M111 21H118L110 31H103ZM136 34H147L141 38H132Z','#ed9353') +
      thread('M104 10H134M122 45H133','#cf8c59'),
    pendant: face('M-3 54H3V57L8 55 11 60 9 63H12V69H8L10 73 5 76 3 73V77H-3V73L-5 76-10 73-8 69H-12V63H-9L-11 60-8 55-3 57Z',gilt) +
      face('M-8 65A8 8 0 1 0 8 65 8 8 0 1 0-8 65Z',dark) + face('M0 59L6 65 0 71-6 65Z','#e37a3b') +
      face('M0 59L6 65H-6Z','#ffdc8e'),
  },
};

export function clockwork(civ) {
  return Object.hasOwn(cuts, civ) ? cuts[civ] : cuts.aurelian_empire;
}
