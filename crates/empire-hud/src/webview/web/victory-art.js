// Ink, burnished steel and a few gilt details, drawn at ledger scale.
const mirror = path => path + '<g transform="translate(112 0) scale(-1 1)">' + path + '</g>';
const miniature = scene => `<svg class="heg-art" viewBox="0 0 112 108" aria-hidden="true">
  <circle cx="56" cy="53" r="40" fill="#121212" opacity=".55"/>
  <circle cx="56" cy="53" r="40" fill="none" stroke="#d9b979" stroke-width="1.25" opacity=".7"/>
  <circle cx="56" cy="53" r="36" fill="none" stroke="#efefef" stroke-dasharray="1 4.65" opacity=".45"/>
  <g stroke-linejoin="round" stroke-linecap="round">${scene}</g></svg>`;

const blade = `<g transform="rotate(44 56 56)">
  <path d="M56-9 62 7 61 86H51L50 7Z" fill="#282828" stroke="#111111" stroke-width="2"/>
  <path d="M56-9 56 85H51L50 7Z" fill="#fafafa"/><path d="m56-9 6 16-1 78h-5Z" fill="#ababab"/>
  <path d="M56 10v65" stroke="#494949" stroke-width="2"/>
  <path d="M52 85h8v22l3 5-7 6-7-6 3-5z" fill="#818181" stroke="#111111" stroke-width="2"/>
  <path d="m52 95 8-4m-8 9 8-4m-8 9 8-4" stroke="#282828" stroke-width="3"/>
  <path d="m49 112 7-4 7 4-7 1zM41 87l-1-8 5 3h22l5-3-1 8-15 4Z" fill="#dcb96f" stroke="#111111"/>
  <path d="m41 82 15 3 15-3" fill="none" stroke="#ffe3a4" stroke-width="2"/></g>`;
const battle = miniature(blade +
  '<g transform="translate(112 0) scale(-1 1)">' + blade + '</g>' + `
  <path d="M34 65Q21 66 11 81L32 79 19 97 51 86 65 92 96 88 80 76 98 74 77 61Z" fill="#282828"/>
  <path d="m11 81 29-11-21 27 20-15 18 1 39 5-19-7 21-7-18-3Z" fill="#818181"/>
  <path d="M60 35Q62 15 87 17 77 7 69 10L74 6Q49 5 42 25L49 22 48 34Z" fill="#282828" stroke="#111111" stroke-width="2"/>
  <path d="M41 29Q47 7 74 6L64 11 75 11Q58 13 51 27L57 14Z" fill="#fafafa"/>
  <path d="m49 28 2-7h10l2 7" fill="#dcb96f" stroke="#111111"/>
  <path d="M29 55Q29 26 56 24T83 55L78 80 56 94 34 80Z" fill="#111111" stroke="#111111" stroke-width="4"/>
  <path d="M29 55Q29 26 56 24T83 55L56 59Z" fill="#494949"/>
  <path d="M29 55Q30 27 56 24V57Z" fill="#dadada"/>
  <path d="M32 47Q35 32 51 28L44 33 39 45Z" fill="#fafafa"/>
  <path d="M56 26Q78 30 81 50L74 43 70 35Z" fill="#ababab"/>
  ${mirror(`<path d="M31 52 37 55 38 62 55 66 56 92 33 80Z" fill="#818181"/>
    <path d="m31 52 5 2 4 22 15 14-22-10Z" fill="#dadada"/>
    <path d="m36 59 19 5v5L39 65Z" fill="#fafafa"/>
    <path d="M42 69v5m5-4v7" stroke="#111111" stroke-width="2.6"/>`)}
  <path d="m56 23 4 3 1 22 23 1-1 6-22 3-2 28-3 7-4-8-1-27-22-3-1-6 23-1 1-22Z" fill="#818181"/>
  <path d="M56 23V91L53 84 52 55 29 52V49L52 48V26ZM56 48H83V51L56 53Z" fill="#ffe3a4"/>
  <path d="m56 44 6 7-6 7-6-7Z" fill="#ffe3a4"/><path d="m56 47 3 4-3 4-3-4Z" fill="#282828"/>
  <path d="M34 78 56 92 78 78" fill="none" stroke="#dcb96f" stroke-width="3"/>`);

const wheel = (x, y, r) => `<g transform="translate(${x} ${y}) scale(${r/14})">
  <circle r="15" fill="#111111" stroke="#111111" stroke-width="3"/>
  <path d="M-13 0H13M0-13V13M-9-9 9 9M-9 9 9-9" stroke="#818181" stroke-width="3"/>
  <circle r="13" stroke="#dadada" stroke-width="3" fill="none"/>
  <circle r="5" fill="#494949"/><circle cx="-1" cy="-1" r="3" fill="#ffe3a4"/></g>`;
const gold = (x, y, n) => Array.from({length:n}, (_, i) =>
  `<g transform="translate(${x} ${y-i*4})"><path d="M-9 0v4q9 4 18 0V0" fill="#aa7f3f" stroke="#78572a"/>
    <ellipse rx="9" ry="2.6" fill="#dcb96f"/><path d="M-6 1v3m3-2v3" stroke="#ffe3a4" stroke-width="2"/></g>`).join('');
const economy = miniature(`
  <ellipse cx="55" cy="91" rx="48" ry="4" fill="#111111" opacity=".65"/>
  <path d="M10 47Q14 17 33 16L71 12Q95 10 99 40L89 68 21 78Z" fill="#282828" stroke="#111111" stroke-width="3"/>
  <path d="M13 47Q16 18 34 18T58 47L54 62 12 61Z" fill="#494949"/>
  <path d="M17 50Q16 22 34 22T55 47L48 66 19 62Z" fill="#111111"/>
  <path d="M8 47Q15 14 33 15L71 11Q94 9 101 41L55 49Q44 3 13 46Z" fill="#fafafa"/>
  <path d="M33 15Q54 14 60 46L99 40 92 28 51 34Z" fill="#494949"/>
  <path d="M47 14Q65 12 72 45L61 47Q55 19 37 15ZM68 11Q86 10 94 42L83 44Q77 16 59 13Z" fill="#494949"/>
  <path d="M55 29 81 24 90 25 64 30Z" fill="#fafafa" opacity=".65"/>
  <path d="M54 45 102 37 100 47Q95 53 89 48 84 55 78 50 72 57 66 52 61 58 55 54Z" fill="#282828" stroke="#fafafa" stroke-width="2"/>
  <path d="M24 39h10l-3 5q19 15 3 20H19q-8-12 7-20Z" fill="#ababab"/>
  <path d="M37 45h13l-4 4q12 9 3 16H33q-4-9 7-16Z" fill="#dadada"/>
  <path d="M9 56 58 61 99 54 93 75 56 82 13 76Z" fill="#282828" stroke="#111111" stroke-width="3"/>
  <path d="M11 58 58 63 99 55M13 67 58 71 96 63" stroke="#ababab" stroke-width="4" fill="none"/>
  <path d="M20 55 24 73M57 59 56 78M90 53 86 73" stroke="#282828" stroke-width="5"/>
  ${wheel(30,77,14)}${wheel(69,76,17)}${gold(93,85,4)}${gold(86,92,2)}
  <path fill="#ffe3a4" d="m15 16 2 6 6 2-6 2-2 7-2-7-6-2 6-2ZM93 54l2 6 6 2-6 2-2 6-2-6-6-2 6-2Z"/>`);

const tower = (x,y,s) => `<g transform="translate(${x} ${y}) scale(${s})">
  <path d="M-11 0H11V36H-11Z" fill="#818181" stroke="#111111" stroke-width="2"/>
  <path d="M-11 2H2V36H-11Z" fill="#fafafa"/><path d="M-12 3H12V7H-12Z" fill="#282828"/>
  <path d="M-5 17v-5q2-5 4 0v5Zm9 0v-5q2-5 4 0v5Z" fill="#111111"/>
  <path d="M-14 1 -5-11 0-24 5-11 14 1Z" fill="#818181" stroke="#ababab" stroke-width="1.1"/>
  <path d="M-14 1 -4-12 0-24 -3-6Z" fill="#fafafa"/><path d="M0-24 5-11 14 1H4Z" fill="#282828"/>
  <path d="M-14 1H14M-7-7H7" stroke="#dadada" stroke-width="2"/></g>`;
const diplomacy = miniature(`
  <path d="M1 75 23 39 30 55 51 23 68 55 81 36 109 77Z" fill="#494949"/>
  <path d="m8 61 15-22 7 16-8-7-1 9-3-4ZM74 46l7-10 13 18-9-6-1 5-5-9Z" fill="#dadada"/>
  <path d="M55 30V5" stroke="#dcb96f" stroke-width="2"/>
  <path d="M56 6C66 1 77 15 91 8L84 15 88 20C74 25 66 12 56 17Z" fill="#aa7f3f"/>
  <path d="M56 6C66 1 77 15 91 8L83 14Q73 14 69 11L65 15 56 12Z" fill="#ffe3a4"/>
  ${tower(55,45,1.15)}${tower(29,55,.84)}${tower(82,54,.9)}
  <path d="M17 64h7v5h7v-5h7v5h6v-9h8v5h7v-5h8v9h7v-5h7v5h7v-5h7v23H17Z" fill="#dadada" stroke="#111111" stroke-width="2"/>
  <path d="M18 71H94M44 63v22m23-22v22" stroke="#fafafa" stroke-width="3"/>
  <path d="M49 86V78q6-14 13 0v8" fill="#111111"/>
  <path d="M4 90 22 75 48 83 62 84 89 77 108 87 71 96 44 98Z" fill="#282828"/>
  <path d="M4 90 24 76 48 84 26 82 14 90ZM67 90l23-13 15 9-16-3Z" fill="#ababab"/>
  <path d="M53 83Q69 85 47 91T55 102H69Q45 96 59 91T59 83Z" fill="#fafafa"/>`);

export const victoryArt = { battle, economy, diplomacy };
