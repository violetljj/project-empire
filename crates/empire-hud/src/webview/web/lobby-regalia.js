// Engraved supporters for the white field emblems. Work in a 264 × 160
// die, leaving the central 80 × 80 clear for the common heraldic seal.
// No text or simulation rules live in the ornament.
const both = half => half + `<g transform="scale(-1 1)">${half}</g>`;
const cut = (d, opacity=1) => `<path d="${d}" opacity="${opacity}"/>`;
const wire = (d, thickness=1, opacity=1) =>
  `<path fill="none" stroke="currentColor" stroke-width="${thickness}" opacity="${opacity}" d="${d}"/>`;
const each = (n, f) => Array.from({length:n}, (_,i) => f(i)).join('');
const spin = (angle, shape) => `<g transform="rotate(${angle})">${shape}</g>`;
const orbit = (r, opacity=.56, dash='none', weight=.85) =>
  `<circle r="${r}" fill="none" stroke-width="${weight}" stroke="currentColor" opacity="${opacity}" stroke-dasharray="${dash}"/>`;
const star = (x,y,h) => `<path transform="translate(${x} ${y}) scale(${h/12})" d="M0-12Q1-1 8 0Q1 1 0 12Q-1 1-8 0Q-1-1 0-12Z"/>`;
const gem = (x,y,s) => cut(`M${x} ${y-s}l${s*.72} ${s}-${s*.72} ${s}-${s*.72}-${s}Z`);
const mark = (x,y,s) => `<circle cx="${x}" cy="${y}" r="${s}"/>`;

// A crown between the castle lances, two branches tied at the shield's point.
function kingdom() {
  const branch = each(8, i => spin(12+i*12, cut('M0 54Q-6 55-13 65Q-7 65 0 54Z')
    + cut('M-5 54Q-8 47-15 46Q-12 53-5 54Z',.84)));
  return orbit(42,.45) + orbit(44,.7,'1 3') + both(
    wire('M-7 53Q-74 42-48-26',1.6) + branch + cut('M-51-18Q-53-33-42-39Q-40-29-51-18Z')
    + spin(-42, cut('M0-99 4-82 0-78-4-82ZM-1-78H1V-48H-1Z')
      + cut('M-4-78H4V-76H-4ZM-2-74Q-16-79-22-77L-31-80-26-74-33-71Q-21-66-2-69Z')
      + wire('M-4-67Q-19-64-31-68',.9))
    + wire('M-37-41Q-33-44-21-49M-33-42Q-26-49-23-47M-4 53Q-12 59-32 60')
    + gem(-25,-55,2.4))
    + cut('M-17-65-8-58 0-70 8-58 17-65 13-51-13-51ZM-13-49H13V-47H-13Z')
    + mark(0,-73,1.7) + both(mark(-18,-67,1.5)) + gem(0,54,6);
}

// A composite bow, fletchings and wind-torn streamers.
function khanate() {
  const arrow = spin(-54, cut('M-1-90H1V78H-1ZM0-110 5-92 0-95-5-92ZM-1-93H1V-90H-1Z')
    + cut('M1 64 5 70V83L1 77ZM-1 64-5 70V83L-1 77Z'));
  return orbit(44,.6,'2 4') + star(0,-58,14)
    + both(arrow
      + cut('M-9-49C-46-65-50-34-73-26Q-88-20-102-30L-95-19Q-75-6-52-31Q-32-51-9-45Z')
      + wire('M-9-51C-46-66-52-37-72-29M-100-27-49 41-8 48',1,.84)
      + cut('M-59-29Q-80-10-111-12L-126-5Q-103-6-95-1Q-76 3-59-29Z')
      + cut('M-73-13Q-79 4-99 6L-114 14Q-93 11-95 16Q-71 9-73-13Z',.76)
      + cut('M-49 31Q-58 32-68 27Q-57 33-62 43Q-56 37-49 37Z')
      + wire('M-55 27Q-62 36-75 36L-79 40M-92-17-88-12M-89-19-85-13',1.4)
      + gem(-91,27,4) + wire('M-5 46Q-21 44-32 38M-5 50Q-28 50-37 42'))
    + gem(0,47,5) + cut('M0 70-2 55H2ZM-3-42H3L8-46 3-49H-3L-8-46Z');
}

// Upturned eaves; the gate in the common seal completes the bridge.
function dynasty() {
  const cloud = cut('M-126-3H-97Q-101-11-91-12Q-85-13-83-8Q-83-4-88-6Q-86-10-91-9Q-96-9-93-4L-63-3Z')
    + cut('M-115 1H-55L-68 3H-102Z') + wire('M-88-14Q-77-23-71-13Q-66-15-61-11H-76Q-80-19-88-14',1);
  const spans = each(4, i => {
    const x = -43-i*16, y = 47+i*1.5;
    return cut(`M${x} ${y}l-16 2V59h1a7 7 0 0 1 14 0h1Z`);
  });
  return both(
    cut('M0-60C-35-59-49-40-85-56Q-74-43-60-42H0V-45H-42Q-22-53 0-54Z')
    + wire('M0-63Q-26-63-49-53Q-68-48-85-61M-73-43Q-58-36-37-39M-69-38H-40L-36-35H-57Z',1.1)
    + cut('M-66-41H-57V-34L-62-30-63-34H-66ZM-64-30H-60V-22H-64Z')
    + wire('M-62-22V-7M-68-32V-22M-60-18V13M-52-33V22M-48-32V17M-78-49V-28',1,.76)
    + gem(-78,-29,4.5) + cut('M-78-42Q-86-37-78-32Q-70-37-78-42ZM-78-25-80-20H-76Z')
    + cloud + cut('M-116 50Q-65 49-23 28L-22 31Q-61 51-113 52Z')
    + wire('M-101 44Q-60 43-25 26M-98 43V51M-80 41V50M-63 38V46M-47 31V41M-32 25V34')
    + cut('M-107 53H-42V59Q-38 49 0 47V44Q-45 42-70 48Z') + spans
    + cut('M-119 60H-47L-63 62H-102ZM-87 65H-28L-57 67ZM-47 43-28 39-30 32Z'))
    + cut('M0-75-4-64-20-60H20L4-64ZM-39 61Q0 59 39 61L22 63H-27ZM-28 68H28L2 71Z')
    + wire('M-38 58Q0 43 38 58',1.2) + gem(0,52,4);
}

// A keel below the wolf, dragon-headed stems, oar ports and a cold sun.
function frost() {
  const beast = cut('M-63 31Q-81 18-78-5C-74-19-90-31-105-22L-108-17-122-13'
    + 'Q-127-9-121-5L-117-7-116-3-113-8-106-9-100-6-107-3-113-2-108 1-96-1'
    + 'Q-91-6-101-14Q-90-17-89-8Q-91 16-75 28Z')
    + cut('M-97-25Q-83-27-72-38L-77-27L-65-29L-75-20L-65-18L-73-12'
      + 'L-65-5L-72-4L-64 5L-73 2L-69 16Q-78 10-75 0Q-72-21-97-25')
    + '<path d="M-104-18-93-21-98-16Z" fill="var(--silk)"/>' + wire('M-95-26Q-86-30-83-36M-85-11Q-79 20-74 21',1);
  return star(0,-57,19) + both(star(-19,-50,5) + star(-34,-52,3)
    + wire('M-9-56Q-28-60-46-45M-40-41-55-16-47-4-59 11M-41-32-46-20',1)
    + beast + wire('M-83-9Q-81 25-61 31Q-42 46 0 45',1.3)
    + cut('M0 51Q-61 45-84 20Q-66 52-34 55L0 57Z')
    + each(5,i=>mark(-15-10*i,41-11*(i/4)**2,2.6))
    + cut('M-117 53Q-108 44-95 50T-61 50Q-74 60-95 53T-117 53Z'))
    + cut('M-90 61Q-57 57-33 60Q6 63 69 59L44 64H-30ZM-41 68H31L-6 72Z') + gem(0,50,3);
}

// A caravan's arch with two pendant lamps. The moon is already in the die.
function crescent() {
  const lamp = `<g transform="translate(-69 2)">${wire('M0-39V-15M-5-9H5L8-1 5 11H-5L-8-1Z',1.4)}
    ${cut('M0-18 6-10H-6ZM-6 13H6L0 19ZM0-8 3-4 2 8H-2L-3-4Z')}${gem(0,24,3)}</g>`;
  return orbit(44,.7,'1 3') + star(0,-67,10)
    + both(wire('M-1-57C-12-42-58-48-56-8Q-54 34-34 44Q-21 50 0 55M-5-62C-22-44-54-58-62-13M-39 36Q-55 28-59 14',1.3)
      + cut('M-11-64Q-29-50-60-57Q-47-47-32-51Q-21-53-11-64ZM-65-54Q-76-52-70-40Q-68-51-59-47Z')
      + lamp + wire('M-71-44Q-83-31-95-37V-25M-29 49-21 56-17 53-6 62',1,.85)
      + star(-95,-20,7) + gem(-89,7,5) + star(-47,44,7) + gem(-35,52,2)
      + cut('M-82 26Q-75 42-59 39Q-69 45-77 38Z'))
    + gem(0,61,8);
}

// A double fan of flight feathers below a domed crown.
function aurelian() {
  const wings = each(6,i=>{
    const x = 125-i*9, y=-39+i*17-i*i*.9;
    return cut(`M-45 ${-18+9*i}Q-${x-22} ${y-3} -${x} ${y}Q-${x-19} ${y+11} -45 ${-11+9*i}Z`,.96-i*.07);
  });
  return orbit(43,.72) + orbit(47,.55,'1 3')
    + both(wings + cut('M-43-21Q-48-38-69-40Q-105-48-118-53C-104-41-69-35-64-32L-76-25Z')
      + wire('M-51-36Q-56-45-72-45L-111-55M-44 38Q-40 45-24 49M-30 49-18 56-7 54-3 58',1.2)
      + gem(-44,-43,5) + mark(-30,-50,2)
      + cut('M-4 51-24 61-38 59-21 67ZM-34 45-60 55-52 55-48 60Z'))
    + cut('M-21-49H21L19-53H-19ZM-17-55Q-16-64 0-67Q16-64 17-55L10-55Q7-63 0-66Q-8-63-9-55Z')
    + star(0,-69,9) + gem(0,63,9);
}

// An engraved solar wheel; the step frets echo both the temple and its seal.
function sun() {
  const ray = cut('M-3-57H3L0-74ZM-6-56H-9V-60H-6ZM6-56H9V-60H6Z')
    + wire('M-9-47V-53H9V-47M-6-47V-50H6V-47',1.2);
  return orbit(42) + orbit(45,.9) + orbit(57,.4)
    + each(16,i=>spin(i*22.5, i%2 ? cut('M-2-47V-53L0-59 2-53V-47Z') : ray))
    + both(cut('M-61-4H-92L-102 0-92 4H-61L-79 0ZM-60-15H-78L-84-11H-71L-66-8ZM-60 15H-78L-84 11H-71L-66 8Z')
      + wire('M-60-20H-85V-15H-92V-9H-99M-60 20H-85V15H-92V9H-99',1.6)
      + gem(-109,0,4.6) + mark(-117,0,1.3));
}

// Riveted wheel, two forging hammers, metal filings.
function forge() {
  const hammer = spin(-54, cut('M-2-71H2V67H-2ZM-4-91H4V-89L27-85V-78H10L5-73H-19L-23-82-20-89H-4Z')
    + wire('M-14-92H8M-5-70H5M-5-66H5M-3-61H3',1.5));
  return orbit(43) + orbit(49,.93,'none',2)
    + each(16,i=>spin(i*22.5, cut('M-6-51-4-57H4L6-51Z') + mark(0,-46,1.3)))
    + both(hammer + gem(-82,10,6) + cut('M-62 31-79 41-74 35ZM-69 18-104 24-87 18ZM-55-38-65-63-63-46Z')
      + star(-90,-7,8) + star(-105,7,3) + star(-33,-59,4) + gem(-23,-64,3))
    + cut('M-26 60H26L18 64H-18ZM-9 68H9L0 74Z') + star(0,-68,9);
}

function chart() {
  return orbit(42,.7) + orbit(54,.9,'1 3') + orbit(58)
    + both(wire('M-110 0H-49M0-49V-68M-37 37-49 49M-37-37-49-49')
      + gem(-65,0,7) + star(-101,0,9) + gem(-46,46,5) + star(-40,-40,7)
      + wire('M-71-19-86-28-95-12M-78 10-63 24-45 32',.7,.75)
      + mark(-71,-19,2.4) + mark(-86,-28,1.8) + mark(-95,-12,1) + mark(-63,24,2))
    + spin(-22,'<ellipse rx="98" ry="27" fill="none" stroke="currentColor" opacity=".75"/>')
    + star(0,-64,14) + gem(0,60,6);
}

const supporters = {
  aegis_kingdom: kingdom, steppe_khanate: khanate, xuanyao_dynasty: dynasty,
  frostwolf_jarldom: frost, solaris_dominion: sun, crescent_sultanate: crescent,
  aurelian_empire: aurelian, ironforge_guild: forge,
};

export function regalia(id) {
  const draw = Object.hasOwn(supporters, id) ? supporters[id] : chart;
  return `<svg class="mantle" aria-hidden="true" viewBox="-132 -80 264 160" fill="currentColor">
    ${draw()}<circle r="40" fill="var(--silk)" fill-opacity=".96"/></svg>`;
}
