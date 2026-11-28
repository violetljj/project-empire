// Faces use the same 32-unit canvas and per-instance material gradients as the HUD.
export const steel = 'url(#tool-steel)', brass = 'url(#tool-brass)', timber = 'url(#tool-wood)', leather = 'url(#tool-hide)';
export const p = (d: string, fill = steel) => '<path d="' + d + '" fill="' + fill + '"/>';
export const cut = (d: string, color = '#ece4c9', width = 1.15) =>
  '<path d="' + d + '" fill="none" stroke="' + color + '" stroke-width="' + width + '"/>';
export const disc = (x: number, y: number, r: number, fill = brass) =>
  '<circle cx="' + x + '" cy="' + y + '" r="' + r + '" fill="' + fill + '"/>';

const ink = '#424442', parchment = '#e8d4a5', red = '#ad5647', blue = '#66899a';
const gold = '#f0c470', olive = '#84956c', water = '#84b1b9', ember = '#e58445';
const waves = cut('M2 26q3-3 7 0t7 0t7 0t7 0', water, 2.2);

export const M23_TECH_DRAWINGS: Readonly<Record<string, string>> = {
  // Watch and fortifications
  town_watch:
    p('M4 4h24v4H4z', timber) + disc(16,26,3,brass) +
    p('M5 23q4-3 4-9 0-6 6-7V5h3v2q6 2 6 8 0 6 4 8l-1 2H6z',brass) +
    cut('M11 17q0-5 3-6m-6 11h15',parchment,1.5),
  frontier_signal_fires:
    p('m6 29 5-13h3l-3 13zm15 0-4-13h3l6 13z',timber) +
    p('M7 16q-4-6 3-10l1 6q3-2 5-10 6 5 3 9l5-5q4 8-3 12z',red) +
    p('M12 16q0-4 4-8l1 5 4-2-3 7z',gold) + p('M4 16h24l-5 6H9z',steel),
  town_patrol:
    p('M6 13q-2-5 3-9 7-5 12 3l-5 2-2 6 5 5 2 9H2l2-11z',blue) +
    p('m7 9 10-3-3 8-5-1z',leather) + cut('m16 17 7 1 3-4',parchment,2) +
    cut('M23 19q2-8 5 0',ink,1.7) + p('m21 19 8-1-1 9-6 1z',brass) + cut('m25 21-.5 4',parchment,2),
  arrowslits:
    p('m4 6 10-3 14 2-1 23-13 2-10-3z') + p('m4 6 10-3-1 26-9-2z','#87918b') +
    p('M14 6h3v7l6-1v3l-6 1v9l-3 2V16l-5 1v-3l5-1z',ink) + cut('m5 11 6-2m9 12 6-1','#5c6b6c'),
  murder_holes:
    p('M3 4h26v8l-4 1v5h-4v-5H11v6H6v-6H3z') +
    cut('M4 9h23M11 4v5m10-5v5','#64706d',1.5) + cut('m16 14-2 5m9 1-1 3',gold,1.6) +
    p('m9 22 4-3 5 2-1 6-6 1-3-3z',leather) + disc(22,27,2.7,steel),
  fortified_casemates:
    p('M2 28v-9Q4 7 15 6l9-3 6 12v13z',steel) +
    p('m14 8 10-5 6 12-10 3z','#7e8b87') +
    p('M5 26v-6q3-8 7-2v8zm10 0v-8q2-6 5-2v10z',ink) +
    cut('M5 15q4-7 10-6m8 12 5-2m-6 5 7-2','#d9d4bd',1.4),
  bastion_artillery_ports:
    p('m4 6 16-4 8 7-1 16-15 4-9-8z',leather) + p('m5 7 15-4-1 16-15 3z',steel) +
    disc(13,13,5,ink) + p('m12 11 14 6-4 8-13-9z') + disc(24,21,5,brass) +
    disc(24,21,2.6,ink) + disc(7,9,1,brass),
  heated_shot:
    disc(16,14,9,red) + disc(15,13,6,ember) + cut('M11 13q0-4 4-5',gold,2) +
    cut('M8 10q-5 9 5 12l12 7M23 10q5 7-3 12L8 30','#bec6bb',2.7) + disc(16,24,2,brass),
  coastal_chain_boom:
    waves + cut('m2 10 9 6m12-1 7-7',leather,3.2) +
    cut('m5 9 5 4q5 4 2 7t-7-1l-2-3q-3-4 2-7zm9 7 6-2q6-1 6 4t-4 5l-6 1q-6 0-5-4t3-4z','#9aaead',3.3) +
    cut('m8 14 8 6m7-5 4-3',parchment,1.4),

  // Civic life and the field camp
  hearth_kinship:
    p('M3 16 16 4l6 5V4h4v9l4 4-3 2-2-2v11H7V17l-2 2z',timber) +
    p('M10 27v-6q6-10 12 0v6z',ink) + p('M12 26q-2-4 2-7l1 3 3-7 2 6 2 3-3 3z',ember),
  burgage_crafts:
    p('M4 3h25v4H7v21H4z',timber) + cut('M13 7v4m11-4v4',gold,1.5) +
    p('M10 11h17v14l-8 5-9-5z',olive) +
    cut('m14 15 9 8m-1-8-7 8','#e9dfbc',1.9) + disc(15,23,2,'none') + disc(22,23,2,'none'),
  village_militia_levy:
    p('m4 6 3-2 21 22-3 3z',timber) + p('M2 4 7 7l2-3 4 8-3 4-4-3z') +
    p('M3 27 20 11l2 2L6 30z',timber) +
    p('m15 11 6-8 1 1-3 6 4-2 4-6 1 1-3 7 2-1 3-5 1 1-3 8-6 2-3-1z'),
  imperial_bureaucracy:
    p('m3 20 21-2 6 6-21 5z',parchment) + p('m7 18 2-5 14-2 4 5v5l-17 3-3-3z',red) +
    p('m7 17 17-3 3 3-17 4z',brass) + p('M12 14q3-3 1-5-4-1-2-5 2-3 7-2 5 1 3 5l-2 3 2 3z',olive),
  field_rations:
    p('M3 19q1-10 12-12 7 0 9 5l-2 5-13 6z',brass) +
    cut('m9 12 3 4m2-7 3 4m2-5 2 3','#a06c47',1.6) +
    p('m22 12 5 1-1 4q5 4 2 9-3 5-9 2-4-3 1-10z',leather) +
    cut('m21 17 5 1',parchment,1.8) + p('m2 24 8-6 8 2-3 7-9 2z',parchment),
  forced_march_drums:
    p('m4 13 23-2-1 13q-11 8-21 1z',red) + cut('m6 15 4 9 3-10 4 9 4-10 3 8',parchment,1.5) +
    p('M3 11q10-6 24-3l2 3q-10 6-25 3z',parchment) +
    cut('m6 3 15 7M25 2 12 10','#a68054',2) + disc(6,3,1.6,brass) + disc(25,2,1.6,brass),
  bullion_standard:
    p('m14 4 4-2 1 23 5 2v2H9v-2l5-2z',brass) + cut('m3 9 25-4',gold,2.2) +
    cut('m7 9-5 10h11zm17-3-5 10h11z','#cfc2a0',1.2) +
    p('M2 18h11q-3 8-10 4z',brass) + p('M19 15h11q-3 8-9 3z',brass),
  royal_exchequer:
    p('m3 9 22-6 5 19-23 7z',timber) + p('m5 11 17-5 4 14-18 6z',olive) +
    cut('m6 16 17-5M8 21l17-5M10 9l4 14m3-16 4 14','#ded1ac',1.3) +
    disc(11,18,2.6,brass) + disc(18,11,2.6,brass) + disc(24,21,3.8,brass),

  // Naval and siege workshops
  gillnets:
    p('m3 6 23-3-5 23-5 4-8-6z','#648685') +
    cut('m5 12 18-4M6 18l16-5m-13 11 12-5M8 6l10 21M15 4l7 16',parchment,1.4) +
    p('m7 20-5-3v7l5-1q6 6 12-1-6-7-12-2z',steel) + disc(15,21,1,ink) + disc(25,4,2,leather),
  clinker_hulls:
    p('M2 6q13 6 28-1-1 14-14 24Q3 21 2 6z',timber) +
    cut('M4 9q11 16 24-1M6 15q9 14 19 0M10 21q6 6 11-1','#dec293',2) +
    p('M14 10h3v17l-1 3-2-3z',brass),
  naval_ram_prows:
    p('M3 7q8 9 18 7l-3-9 6-2-1 12 6-1-1 5-15 6H6z',timber) +
    p('m11 20 19-5-1 4-16 7-8-1z',brass) + cut('m6 12 3 4 6 1',parchment) + waves,
  ironclad_rams:
    disc(8,25,4,ink) + disc(20,25,4,ink) + p('M3 19 8 7h13l5 12z') +
    p('m8 7 13 0-3 10-14 3z','#91a5a6') + p('M5 19h18v4H5z',timber) +
    p('m15 17 12-2 3 2-1 3-13 2z',brass) + cut('m12 9-2 6m7-7-2 7',parchment,1.4),
  greased_torsion_springs:
    p('M4 10h4v16H4zm19-5h4v17h-4z',timber) + p('m3 17 25-7 1 5-25 7z') +
    cut('m8 12 3 11m1-13 3 12m1-13 3 12m1-14 3 12',parchment,3) +
    p('m5 12 17-9 2 2-17 10z',timber) + disc(25,22,2.5,brass),
  shrapnel_canisters:
    p('m3 23 10-12 9 8-10 11-7-2z') + p('m12 12 2-3 10 8-2 3z',brass) +
    p('m16 11 1-8 3 6 4-5-1 7 6-1-7 6z',ember) + disc(26,4,2.3,steel) +
    disc(29,12,1.7,steel) + disc(23,2,1.2,brass),

  // Monastic and imperial patronage
  herbal_medicine:
    p('M13 18Q2 16 4 6q9 2 9 10-2-11 7-14 3 9-6 15z',olive) + p('m15 19 9-14q5-2 4 3L18 21z',timber) +
    p('M2 17h26q0 8-9 10l3 2H8l3-3Q4 25 2 17z',steel) + cut('M6 19h17',parchment,1.6),
  illumination:
    p('m6 4 20-1 1 25-21 1z',parchment) + p('M9 7h9v14h-9z',blue) +
    p('m14 8 1.5 4 3 1-3 2-1.5 5-1.5-5-3-2 3-1z',brass) +
    cut('m20 8 3-.4m-3 4h3m-3 4h3M9 24l14-1','#986c4b',1.5),
  theocracy_tithe:
    p('M7 14 11 8l2 3 2-7 2 5 4-5-1 9-5 5z',brass) +
    p('m3 16 17-4 9 5-16 5z',timber) + p('M3 16l10 5v8L3 24zm10 5 16-4v8l-16 4z',leather) +
    p('m17 20 4-1v6l-4 1z',brass) + disc(23,5,3.5,brass),
  monumental_patronage:
    p('M3 28v-9l7-8 4 5-5 5v7zm26 0v-9l-7-8-4 5 5 5v7z') +
    cut('m4 22 5 1m14 0 5-1','#62716a',1.8) + p('m10 9 12 0-3 8-6 0z',brass) +
    cut('m11 8 5-5 5 5M16 3V1',parchment,1.7) + p('M2 27h9v3H2zm19 0h9v3h-9z',leather),
  sovereign_crusade:
    p('M8 6h17v16l-9 7-8-7z',red) + p('M5 7h3v23H5z',timber) +
    p('m11 4 4 2 3-5 3 5 5-2-1 6H12z',brass) + p('M16 12h3v4h4v3h-4v6h-3v-6h-4v-3h4z',parchment),

  // Age-up landmarks
  chartered_ledgers:
    p('m3 7 18-4 4 17 3 3-21 6-3-6z',leather) + p('m4 7 16-3 1 13-14 4z',parchment) +
    cut('m7 10 10-2m-9 6 10-2m-9 12 11-3','#a38254',1.5) +
    p('m22 21 5 0 2 7-4-2-2 3z',red) + disc(24,20,4,red),
  merchant_exemptions:
    p('m2 23 18-19 4 4-4 3 1 2-4 1 1 3-10 11z',timber) +
    p('m11 26 13-13-1-3 3-1-1-2 3-2 2 4-14 20z',parchment) +
    cut('m9 19 3 3m0-6 3 3m0-6 3 3','#765638',1.6) + disc(7,24,1.3,brass),
  muster_roll_call:
    p('M6 6h20l-1 21-8 3-10-3z',timber) + p('M9 8h14v16l-6 3-8-2z',parchment) +
    p('M11 4h4V2h4v2h4v5H11z',brass) +
    cut('m11 13 1.6 2 3-4m1.5 3h4m-10 5 1.5 2 3-4m1 3h4','#657a66',1.5),
  tempered_spearheads:
    p('m4 26 6-9 5-1-1 5-7 8z',timber) + p('m10 19 2-8L28 2l-5 15-9 5z') +
    cut('M13 19 25 6m-9 10 6-2',parchment,1.4) + cut('M19 26q2-3 5-1t6-1',water,2.4),
  abbey_scriptorium:
    p('m3 19 19-5 5 3-17 6z',timber) + p('M8 22h4l-2 7H6zm14-4h3l3 9h-3z',timber) +
    p('m3 17 4-10 15-2-4 10-8 5z',parchment) + cut('m8 11 7-2m-8 6 6-2','#98764e') +
    p('m19 16 2-7 7-7 1 6-5 6z',olive) + p('m19 18 5-2 2 5-7 1z',ink),
  sanctuary_alms:
    disc(17,8,5,brass) + cut('M17 5v6m-3-3h6',parchment,1.4) +
    p('m3 22 7-5q3-2 7-1l3 1q3 2 0 4l5-4q4-2 5 1l-8 8-10 1-5 3z',leather) +
    p('m2 22 4-3 6 9-5 2z',blue) + cut('m14 21 5-.5',parchment,1.5),
  royal_war_college:
    p('m3 11 18-5 8 15-19 7z',parchment) + cut('m8 15 3-3 6 4 6-5m-13 9 5-1 4 2','#9a694e',1.5) +
    p('m8 13 1-5-1-2h5l-1 2 2 4z',blue) + p('m17 19 1-4-1-2h5l-1 2 2 3z',red) +
    p('m20 7 1-4h3l1 4z',brass),
  lionheart_cavalry_drills:
    p('m4 6 12-4 12 4-1 10q-1 7-11 14Q6 24 5 17z',red) +
    p('m8 13 2-5 4-2 5 1 3-1 2 3-2 3 3 1-2 4-5 1-3 4 2 3-6-3 1-4-4 1 2-5z',brass) +
    disc(20,11,1,ink) + cut('m10 12 3-2m-1 7 3-3',parchment,1.3),
  world_clearinghouse:
    disc(14,13,10,blue) + cut('M4 13h20M14 3q-10 9 0 20m0-20q10 9 0 20',parchment,1.4) +
    p('m9 25 3 3 12-2v-3l-11 2-1-3z',olive) + disc(23,20,5.1,brass) + disc(28,25,2.6,steel),
  imperial_guild_charter:
    p('m2 9 14-6 12 14-14 10z',parchment) + p('m6 8 6-2 1 4-5 1z',red) +
    p('m11 23 8-18 2-1 5 22-3-2-4-13-5 11z') + disc(20,7,2,brass) +
    cut('m14 17 10-2',gold,2) + disc(11,24,3.6,red),
  ordnance_standardized_bore:
    p('m2 17 13-12 6 1 5 7-13 14-7-2z') + disc(21,10,7,brass) + disc(21,10,4,ink) +
    cut('m10 17 3 3 8-9m-3 12 4 2 7-9','#b5c6bf',2.5) + disc(16,19,1.7,brass),
  imperial_field_fortifications:
    p('m3 25 2-19 3-4 2 5-2 18zm18-2 2-15 4-5 2 6-2 14z',timber) +
    p('M7 14q8-7 15-2l-1 13q-7 6-14 2z',leather) +
    cut('m8 17 12-3M8 21l12-3M8 25l12-3m-9-8 1 12m5-15-1 14',parchment,1.3),

  // Distinctive crafts of the eight civilizations
  hydraulic_watermills:
    p('M2 4h26v5H9v10H5V9H2z',steel) + cut('M3 5h22v6',water,2) +
    disc(17,20,9,timber) + disc(17,20,6,blue) +
    cut('m17 13 0 14m-7-7h14m-12-5 10 10m-10 0 10-10','#d3ae7d',1.8) + disc(17,20,2.2,brass),
  byzantine_greek_fire_siphons:
    p('m2 25 5-8 6-1 4-7 5-1 2 6-4 5-6 1-5 8z',brass) +
    p('m16 10 6-6 5 1-3 3 5 1-4 4-6 1z',brass) + disc(22,8,1,ink) +
    p('m25 12 4-2-1 4 3 1-2 9-2-5-4 1 2-4-3-1z',ember) + cut('m6 22 5-4',parchment,1.6),
  steam_rail_haulage:
    p('M4 13h10l4 6 8-1v5H5z',leather) + p('m4 11-1-7h10v3H7l1 5z') +
    p('M18 8h9v11H17z',blue) + p('M16 6h13v3H16z',brass) + p('M21 10h4v5h-4z',parchment) +
    disc(9,24,3,ink) + disc(22,24,3,ink) + cut('m2 29 27-2','#adb6ab',2),
  armored_supply_bogies:
    p('m2 12 4-7h20l4 8-3 3H4z') + cut('M7 8h17m-15 3h12',parchment,1.4) +
    disc(8,23,5.2,ink) + disc(24,23,5.2,ink) + disc(8,23,2.3,brass) + disc(24,23,2.3,brass) +
    p('m5 16 10 3 12-3-4 5-8 1-8-3z',leather) + p('M13 13h5v7h-5z',brass),
  chivalric_tournaments:
    p('m2 5 25 19-1 2L4 10z',timber) + p('m6 4 11 4-5 4z',red) +
    p('m3 26 24-22 3-1-1 3L6 29z',brass) + p('m12 17-1 5 4-4 1-5z',red) +
    p('M3 19h25v3H3z',blue) + cut('M7 23v5m18-5v5',parchment,1.8),
  house_of_wisdom_astronomy:
    disc(16,4,2.5,'none') + disc(16,18,11,brass) + disc(16,18,8,blue) +
    cut('M9 20q4-10 14-7M9 23q8 1 13-5M15 10l3 15',parchment,1.2) +
    p('m7 25 16-17 2 2L9 27z',brass) + disc(16,18,2,steel),
  volcanic_glass_tempering:
    p('m2 27 6-8 4 1-6 10z',leather) + p('m6 19 12-15 7-1 4 4-15 17z',timber) +
    p('m7 16-2-4 4 1 2-5 2 1 2-5 3 1 4-3 2 2-13 16z',ink) +
    p('m14 23 4-6 4-2 5-7 3 2-3 4 1 3-4 1-1 4-5 1z','#465e68') +
    cut('m10 16 7-8m1 11 6-8','#a1b4aa',1.2),
  signal_lantern_network:
    cut('M2 5q14 9 28 0M10 9v4m12-4v2',parchment,1.8) +
    p('m4 16 6-6 6 6-2 2v6l-4 4-4-4v-6z',red) + p('m16 12 6-5 7 5-2 2v6l-5 4-4-4v-6z',brass) +
    cut('m8 18 4 0m-2 1v5m10-9h4m-2 1v4',parchment,1.6) +
    cut('M9 27v3m13-6v3',gold,1.4),
  skaldic_war_chants:
    p('m3 28 2-16 6-8 10-2 6 7 2 18-12 3z') + p('m3 28 2-16 6-8-2 22z','#8f9a94') +
    cut('M15 24V8l7 6-7 5m2-7 3-4m-8 14 3-3 6 4',red,2.1) + cut('m23 7 2 4',parchment,1.3),
  steppe_nomadic_herds:
    p('m8 18-1-7 6-6 8 1 4 4-1 9-4 6-4 4-4-3z',parchment) +
    p('M12 11q-5-5-7 1t5 6q-3 4-7 0-5-8 2-13 5-3 10 2zm8-3q5-5 9 1 4 9-3 12l-4-2q6-2 4-6t-6 1z',brass) +
    disc(13,16,1.1,ink) + disc(20,16,1.1,ink) + p('m10 23 11 1-3 3 5 2-7 1-3-4z',blue),
};
