// Large left-hand portrait only. Paint the bust in planes, from the
// shadow of the neck to the front edge of the headpiece. The little
// production and roster dies in portraits.js still read by outline.
const ink = '#111c29', umber = '#573636', copper = '#b56841', skin = '#efab67';
const light = '#ffe0a0', white = '#fff7dd', blue = '#2b627c', sky = '#72b4bd';
const gold = 'url(#cameo-gold)', steel = 'url(#cameo-steel)';
const plane = (fill, d) => `<path fill="${fill}" d="${d}"/>`;
const face =
  plane(ink, 'M32 79L40 54 67 23 85 34 84 46 94 57 87 60 87 65 85 66Q89 78 79 79H69L65 90Z') +
  plane(copper, 'M36 77L46 37 82 32 82 48 91 56 84 59V64L82 66 84 72 80 77 67 76 63 86Z') +
  plane(umber, 'M32 78L46 40 79 35 56 56 61 58 57 66 72 75 61 72 64 83Z') +
  plane(skin, 'M63 48L71 38H82V47L91 56 78 55 81 59 85 61 75 64 80 68 84 70 82 75 76 76 64 63Z') +
  plane(light, 'M81 44L91 56 82 54ZM65 53L77 50 67 59ZM76 70L84 69 82 74 79 75Z') +
  plane(ink, 'M60 46L71 42 83 45 78 48 65 46ZM68 48H78L76 51 72 50ZM77 57L84 58 80 60ZM73 65L86 62 84 65Z') +
  plane(white, 'M68 47L74 47 73 49Z') +
  plane(skin, 'M56 51C43 42 45 61 54 62L54 57 50 54Z');

const mantle =
  plane(ink, 'M10 99Q13 86 36 78L34 67Q54 68 75 84L80 80 87 87 103 98Q70 132 10 110Z') +
  plane(blue, 'M15 99Q21 88 35 83L34 69Q53 72 73 87L83 85 100 99 86 113 46 121Z') +
  plane(sky, 'M35 70Q55 73 73 86L82 84 93 93 80 88 73 90ZM36 78L67 92 57 91Z') +
  plane(ink, 'M37 82Q56 89 71 97L79 92 73 101 82 109 76 116Z') +
  plane(gold, 'M41 83Q67 101 79 115H74ZM83 84L103 98 99 102Z') +
  plane(steel, 'M9 106Q21 63 58 107L56 123Z') +
  plane(ink, 'M13 109Q24 82 53 107Q28 95 23 117Z') +
  plane(gold, 'M12 100Q28 73 53 101Q28 79 12 104Z') +
  plane(light, 'M63 92L69 96 65 102 59 97Z') + plane(blue, 'M64 94L67 96 65 99 62 97Z');

const cap =
  plane(ink, 'M26 51Q23 15 57 12Q80 13 87 38L59 44 50 69 27 64Z') +
  plane(steel, 'M29 43Q28 19 57 14Q78 16 85 36L53 45 42 67 29 64Z') +
  plane('#3a5161', 'M30 42Q35 19 56 16Q45 21 44 40L36 62 29 64Z') +
  plane(white, 'M57 14Q75 15 83 34L68 35Q68 20 57 14Z') +
  plane(ink, 'M48 40Q48 24 56 15Q51 29 53 39ZM58 15Q57 25 62 36L59 38Z');
const kettle = cap +
  plane(ink, 'M11 52L30 37 79 31 102 39 59 46 55 66 29 71 36 51Z') +
  plane(gold, 'M14 50L31 38 78 32 98 38Z') +
  plane(steel, 'M23 46L32 38 77 32 89 36ZM40 49L56 46 50 64 32 69Z') +
  plane('#293e52', 'M41 50L52 48 36 66Z') +
  plane(light, 'M50 50L47 53 45 50 48 48Z');
const straw =
  plane(ink, 'M5 53L27 35 39 19 66 15 83 31 107 41 56 47 47 67 25 72 34 52Z') +
  plane(gold, 'M9 51L30 35 40 20 65 17 82 32 105 40Z') +
  plane(copper, 'M12 49L36 35 43 21 38 34 51 20 45 33 61 18 52 35Z') +
  plane(light, 'M30 36L80 30 104 39 58 38 44 44Z') +
  plane(blue, 'M30 35L34 29 76 25 81 31Z') +
  plane(umber, 'M35 49L53 47 43 64 26 70 38 58 29 63Z');
const scarf =
  plane(ink, 'M15 82Q29 64 26 41Q25 22 51 11Q77 9 91 40L63 43 57 62 45 77Z') +
  plane(steel, 'M17 81Q32 60 28 41Q26 26 51 13Q73 11 88 38L62 41 52 62 43 73Z') +
  plane(white, 'M41 29Q57 3 78 30L58 23Z') +
  plane(blue, 'M21 79L38 51 34 68 57 40 47 68Z') +
  plane(gold, 'M29 57Q51 23 70 30L88 39 63 39 52 52 56 40Z');
const hood = scarf + plane(ink, 'M36 62L58 34Q70 28 91 40L62 44 51 70Z') +
  plane(blue, 'M16 78Q31 57 27 30L52 12Q71 15 88 37Q67 22 50 44Z') +
  plane(sky, 'M28 31L53 12 77 24 53 19ZM30 33L47 26 25 62Z');
const helm = cap +
  plane(ink, 'M39 44L81 30 94 42 85 50 94 49 89 70 74 82 45 65Z') +
  plane(steel, 'M39 44L80 32 91 42 53 49 93 50 87 69 74 79 44 64Z') +
  plane(gold, 'M54 50L94 48 87 54 77 78 74 79 79 54Z') +
  plane(ink, 'M51 54L72 57 72 72 66 57 63 68 59 55 56 64ZM85 56L89 54 82 67Z') +
  plane('#387691', 'M61 17Q47-7 14 14L21 15 6 27Q22 18 39 19L31 16 52 22Z') +
  plane(sky, 'M57 15Q42 0 15 13L34 10 28 13Z');
const spear = plane(gold, 'M16 93L18 43 12 37 20 10 25 37 21 43 20 93Z') +
  plane(ink, 'M18 41L20 15 23 36Z');
const quiver = plane(gold, 'M24 90L10 51 5 48 3 34 13 43 12 50 27 90ZM28 88L21 41 17 36 18 21 24 30V40L31 87Z');
const eagle = plane(gold, 'M15 72L6 33 23 47 11 10 41 28 38 5 61 16Q94 10 99 48L86 38 65 38 33 68Z') +
  plane(copper, 'M23 60L15 30 37 50 29 27 43 42 47 18 57 35Z') +
  plane(ink, 'M35 56Q48 14 83 25L92 36 68 31 61 37 60 30Z') +
  plane(white, 'M64 28L75 26 70 31Z');
const tunic =
  plane(ink, 'M9 103L35 71 56 76 67 86 80 83 107 100 76 119H27Z') +
  plane('#b67842', 'M8 107L36 73 68 89 79 85 103 99 83 115H46Z') +
  plane(light, 'M12 104L31 79 52 84 34 85 22 104 42 89 31 109ZM75 90L81 86 100 101 90 99 84 93Z') +
  plane(blue, 'M32 67Q54 77 69 85L82 81 77 90 85 110 74 117 63 92 32 78Z') +
  plane(sky, 'M30 69L67 85 77 107 66 91 36 76Z') +
  plane(umber, 'M33 80L41 78 66 115H52Z');
const beard =
  plane(umber, 'M57 50L67 61 81 59 87 62 79 65 83 68 88 66 85 78 78 86 59 71Z') +
  plane(copper, 'M65 62L74 64 86 60 88 64 79 63 73 71ZM67 69L82 74 84 70 79 83 76 76 74 79Z');
const veil = plane(ink, 'M56 49L91 56 84 80 68 86 37 65Z') +
  plane(blue, 'M49 51L89 57 82 76 71 80 37 65ZM15 52L42 46 41 59 4 66 17 58 1 53Z') +
  plane(sky, 'M46 50L90 56 77 61ZM57 60L81 66 74 68ZM12 53L33 46 39 49Z');
const maiden =
  plane(umber, 'M33 75Q45 54 58 29L83 36 81 49 88 57 84 60 81 73 69 75 63 87Z') +
  plane(skin, 'M47 73L63 34 81 39 80 49 87 57 81 59 82 63 79 65 81 70 78 73 66 71 59 84Z') +
  plane(light, 'M62 49L81 43 79 49 87 57 80 56 76 51 65 57ZM67 68L80 67 78 72Z') +
  plane(ink, 'M62 45L72 42 81 45 70 45ZM65 48L80 46 75 51 71 50Z') +
  plane('#963e32', 'M73 63L83 61 80 65Z') + plane(gold, 'M54 56L58 64 53 69 49 64Z');
const feather = plane(copper, 'M50 25Q21-3 7 15L15 14 3 25 25 18 21 22Z') +
  plane(light, 'M48 24Q30 4 10 13Q27 9 48 24Z');
const coronal = plane(ink, 'M22 45L18 7 39 21 53 3 69 20 88 9 85 40Z') +
  plane(gold, 'M24 40L21 11 40 25 53 6 70 24 86 13 82 37Z') +
  plane(copper, 'M26 34L24 16 40 29 56 10 46 32Z') +
  plane(blue, 'M56 26L62 20 68 26 62 32Z');
const crest = plane(gold, 'M40 28L57 2 71 22Z') + plane(umber, 'M47 23L57 6 54 22Z');
const cross = plane(gold, 'M40 13H48V22H56V28H48V38H40V28H33V22H40Z');
const crestCap = cap + crest;
const shield = plane(ink, 'M1 61L44 73 51 106 2 102Z') +
  plane(gold, 'M4 65L42 75 49 108H5Z') + plane(blue, 'M8 70L37 78 41 107H10Z');
const axe = spear + plane(steel, 'M4 21L20 28 36 21 31 38 19 36 6 40Z');
const rifle = plane(ink, 'M6 22L19 20 35 94H18Z') + plane(steel, 'M9 23L16 22 29 87H21Z') +
  plane(gold, 'M6 24L20 21 21 29 7 31ZM11 46L25 44 26 50 12 52Z');
const brim = plane(gold, 'M11 43L52 21 103 37 49 31Z');
const court = plane(ink, 'M22 44L27 22 39 20V9H74V20L84 24 86 39ZM4 25L31 29 30 36 7 32ZM82 26L103 21 100 28 82 34Z') +
  plane(gold, 'M31 41L83 34V38L31 44ZM53 31L58 22 64 29 58 36Z');
const jaguar = plane(copper, 'M17 56L24 28Q14 5 39 14Q64 8 73 15Q94 6 87 29L100 41 63 39 31 66Z') +
  plane(gold, 'M21 50L31 22 65 16 84 23 99 40 73 33 59 39 36 56Z') +
  plane(ink, 'M56 22L79 27 68 31ZM29 34L36 22 46 27 39 32ZM23 46L32 39 37 43 26 48ZM40 39L52 31 55 36 45 43Z');

// Assemble a profile once per die, not on every load/health update.
const soldier = (gear, trim = '', head = face) => head + gear + mantle + trim;
const scout = (gear, head = face) => head + gear + tunic;
const dies = {
  militia: soldier(kettle), knight: soldier(helm), spearman: soldier(cap + spear),
  villager: scout(straw + beard), villager_female: scout(scarf, maiden),
  field_pioneer: scout(kettle + crest), solar_captive_laborer: scout(brim + crest),
  ward_official: scout(court + beard), king: soldier(hood + coronal + beard), monk: scout(hood + beard),
  shield_swordsman: soldier(cap, shield), halberdier: soldier(cap + axe),
  heavy_crossbowman: soldier(kettle + veil + quiver), pavise_warden: soldier(helm, shield),
  petard: scout(crestCap + veil), hand_cannoneer: scout(kettle + feather + rifle),
  hand_cannoneer_guard: soldier(helm + rifle),
  archer: scout(hood + quiver), royal_longbowman: soldier(hood + feather + quiver),
  hospitaller_standard: soldier(scarf + cross), skirmisher: scout(straw + spear),
  repeater_crossbowman: scout(kettle + crest + quiver),
  scout_cavalry: scout(hood + brim + veil), cavalry_archer: scout(cap + veil + quiver),
  cataphract: soldier(helm + crest), templar_paladin: soldier(helm + cross),
  camel_rider: scout(scarf + veil), imperial_camel: soldier(scarf + veil + crest),
  hussar_raider: soldier(kettle + feather + beard), carbine_dragoon: soldier(kettle + rifle),
  nomad_horse_archer: scout(crestCap + quiver), steppe_mangudai: soldier(crestCap + veil + quiver),
  frost_berserker: soldier(hood + beard + axe), saga_champion: soldier(kettle + beard + shield),
  eagle_scout: scout(eagle), jaguar_warrior: soldier(jaguar),
};


// A single inspector owns these paint servers; group portraits never clone them.
export function cameo(id, fallback) {
  const bust = Object.hasOwn(dies, id) ? dies[id] : '';
  return `<svg class="cameo" viewBox="0 0 120 120" aria-hidden="true">
    <defs>
      <linearGradient id="cameo-gold" x2=".9" y2=".3">
        <stop stop-color="#94603a"/><stop offset=".56" stop-color="#ffda87"/><stop offset="1" stop-color="#fff4c4"/>
      </linearGradient>
      <linearGradient id="cameo-steel" x2=".86" y2=".3">
        <stop stop-color="#2c475f"/><stop offset=".33" stop-color="#98acb0"/>
        <stop offset=".52" stop-color="#e8e0c8"/><stop offset=".71" stop-color="#798f9c"/><stop offset="1" stop-color="#fff4d2"/>
      </linearGradient>
      <radialGradient id="cameo-ground" cx=".85" cy=".42" r=".83">
        <stop stop-color="#4b7d8a"/><stop offset=".68" stop-color="#182c41"/><stop offset="1" stop-color="#0e1924"/>
      </radialGradient>
      <clipPath id="cameo-cut"><path d="M0 0H120V60H112A52 52 0 0 1 8 60H0Z"/></clipPath>
    </defs>
    <circle fill="url(#cameo-ground)" stroke="url(#cameo-gold)" stroke-width="2" cx="60" cy="60" r="53"/>
    <path fill="none" stroke="url(#cameo-gold)" d="M4 60A56 56 0 0 1 115 49M115 71A56 56 0 0 1 4 60"/>
    <g clip-path="url(#cameo-cut)">${bust}</g>
  </svg>${bust ? '' : fallback}`;
}
