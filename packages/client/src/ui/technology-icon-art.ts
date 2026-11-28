import type { AgeId } from '@empire/contracts';

// The HUD shows these at 22–54 px. Each drawing keeps one main silhouette and a few broad material faces.
const steel = 'url(#tool-steel)', brass = 'url(#tool-brass)', timber = 'url(#tool-wood)', leather = 'url(#tool-hide)';
const coal = '#424442', ivory = '#e4d9bf', jade = '#68856e', ember = '#c56b42', blue = '#698697';
const p = (d: string, fill = steel) => '<path d="' + d + '" fill="' + fill + '"/>';
const cut = (d: string, color = '#ece4c9', width = 1.15) =>
  '<path d="' + d + '" fill="none" stroke="' + color + '" stroke-width="' + width + '"/>';
const disc = (x: number, y: number, r: number, fill = brass) =>
  '<circle cx="' + x + '" cy="' + y + '" r="' + r + '" fill="' + fill + '"/>';
const part = (art: string, x: number, y: number, scale: number) =>
  '<g transform="translate(' + x + ' ' + y + ') scale(' + scale + ')">' + art + '</g>';
const shaft = p('M6 28l-2-2L24 5l2 2z', timber);
const pick = shaft + p('M11 4q12-1 18 12l-9-7-8-1-4 1z') + cut('m14 5 8 3');
const hammer = shaft + p('m16 3 5-1 9 8-5 6-4-5-4-1-4-3z') + cut('m18 4 4 1 6 5');
const axe = shaft + p('M11 4q5 1 7 4l4-4q4 4 3 10-5 2-9-2l-4 2z') + cut('m23 6 1 5-4 1');
const saw = p('M3 21 23 5l4 4-1 4-3-1-1 4-3-1-1 4-3-1-1 4-3-1-3 4z') + p('m2 22 6-4 5 5-5 6H4z',timber) + cut('m5 24 3-2 2 1','#eed4a6');
const stone = p('m3 18 6-7 8-1 6 5 6 9-5 4H9l-6-4z') + p('m9 11 5 6-5 11-6-4-1-6z','#81908b') + cut('m14 17 8-2 5 7');
const ore = p('m3 22 4-9 6 2 5-6 5 5 5 10-6 3H9z',brass) + cut('m7 16 4 5 7-8 2 7 5 2');
const mine = p('M3 28 5 6h4l-3 22zm21 0L23 6h4l3 22z',timber) + p('M3 4h26v5H3z',timber) + cut('m7 14 16 12m-15-4 14-9','#ad8b5f',2) + disc(17,8,2.8) + cut('M18 10v11','#d9cab4');
const cart = p('M4 12h22l-3 9H8z',timber) + p('M8 21h16v3H8z') + disc(10,25,3,coal)+disc(22,25,3,coal)+cut('m8 14 15 0','#e6c28a');
const scroll = p('M9 3h17q4 3 0 7h-2l-3 15H5l4-17q-2-2 0-5z',ivory)+p('M6 23h15q5 4 0 6H6q-4-3 0-6z',timber)+cut('m12 10 8 0m-9 4 7 0m-8 4 5 0','#9b744e');
const book = p('m3 7 11-2 3 3 12-2-2 19-10 3-5-2-10 1z',leather)+p('m4 5 10-2 3 3 10-2-1 17-10 4-4-3-10 1z',ivory)+cut('M16 8l-1 14m3-11 5-1m-5 5 5-1m-17-4 5-1m-5 5 5-1','#9b805b');
const coin = disc(16,16,12,brass)+disc(16,16,8.2,'none')+p('m16 9 4 7-4 7-4-7z',ivory);
const wheat = p('M13 29h3l5-25-2-1z',timber) + p('M15 23q-7-1-8-9 8 1 9 6m1-3q-7-1-7-8 6 1 8 6m1-3q-5-2-4-8 5 2 6 6m-4 12q8-2 10-10-8 1-9 7m2-10q5-2 6-7-5 0-6 5',brass);
const wheel = disc(16,16,12,timber) + disc(16,16,9,coal) + cut('M16 6v20M6 16h20M9 9l14 14M9 23 23 9','#bc9463',2.6)+disc(16,16,3.4,brass);
const horse = p('M7 28q4-7 1-16l5-6 1-4 4 3 4-2 1 7 6 6-2 5-6-1-3-3-2 11z',leather)+cut('m11 10 4-3-2 8m6-4 2 1','#dfbd90')+disc(22,12,1,coal);
const shoe = p('M5 6l5 1-1 8q1 10 7 10t8-10l-2-8 5-1 2 9q-2 15-13 15T3 16z')+cut('m7 12-.5 4m2 4 2 3m14-10 .5 4m-3 4-2 3','#504c46',1.5);
const arrow = p('M5 28l-2-2L24 5l2 2z',timber)+p('m19 8 10-6-4 12-2-5z')+p('m4 21 5-2-1 6-5 4 1-5-4 1z',ivory);
const blade = p('M7 23 21 7l8-5-3 10L12 26z')+cut('m10 22 14-14')+p('m4 19 11 9 2-3-11-9z',brass)+p('m5 22 4 4-5 4-3-3z',leather);
const xbow = p('m4 26-2-2L22 8l3 2z',timber)+p('M6 3q11 0 17 8 5 7 5 17l-4-9-6-9-7-4z')+cut('M7 5 11 21l16 6','#c4b898')+p('m17 9 7-7-2 8z',brass);
const shield = p('M5 6 16 2l11 4-1 12q-2 8-10 12Q7 25 5 18z')+p('M7 7 15 4v23Q8 22 7 18z','#789396')+cut('m8 8 8-3 8 3');
const coat = p('m3 10 7-6 5 2 3-1 4-2 7 7-4 5-3-2 2 16H8l2-16-3 3z') + cut('m10 7 5 3 6-4');
const scales = cut('m9 13 3 2 3-2 3 2 3-2m-13 6 4 2 4-2 4 2 3-2m-14 6 4 1 4-1 4 1','#cbb38a',1.7);
const mail = cut('m9 13 12 9m-12-5 11 8m-8-14 10 7m-2-7-11 9m13-6-11 9m13-5-8 8','#c1cec5',1.1);
const plate = p('m10 11 6 2 6-2-2 10-4 5-4-5z') + cut('m16 14 0 9m-6-7 3 3m8-3-3 3');
const wall = p('M3 11h4V6h5v5h6V6h5v5h6v16H3z')+cut('M5 16h22M4 22h23m-16-7v6m8-10v5m-2 6v5','#5b695e',1.5)+p('M3 26h26v3H3z',timber);
const bastion = p('M7 8h4V4h4v4h3V4h5v4h3v4l-3 3 2 13H7l2-13-2-3z')+p('M13 28v-7q3-5 6 0v7z',coal)+cut('m10 11 13 0m-12 6 11 0');
const fire = p('M8 28q-7-7 1-15l2 6q-2-10 8-17 0 8 5 12 8 11-4 15z',ember)+p('M12 27q-1-6 5-12 0 4 3 7l-2 6z',brass);
const furnace = p('M5 28 7 10l5-3 1-5h7v7l5 3 2 16z',timber)+p('M9 27v-8q6-9 14 0v8z',coal)+part(fire,8,15,.5)+cut('m8 12 15 0m-10-8 6 0','#e0c1a0');
const cauldron = p('m4 11 23 0-2 13q-9 8-18 0z',coal)+p('m3 10 25 0-1 4H4z',brass)+cut('m8 16 2 6 7 3','#b8b9a7')+cut('M7 10q1-11 13-7l4 8','#9a9e90',2);
const helm = p('M4 22q-1-14 10-18l3-3 3 3q8 5 8 17l-5 6-4-7-4 2-2 7-7-3z')+p('m7 17 17-2-2 4-6 1-2 5-3-6z',coal)+cut('m8 13 8-7 6 2');
const crown = p('m3 10 7 7 6-14 6 14 7-7-3 14H6z',brass)+p('M6 24h20v4H6z',brass)+disc(16,20,2,ember);
const banner = p('M6 2h3v28H6z',timber)+p('M9 5q5-4 10 0t9-1l-2 14q-5 4-10 0l-7 1z',blue)+cut('m11 7 5-1 6 2');
const gear = p('m13 2 6 0 1 4 3 1 4-2 3 5-3 3v4l3 3-3 5-4-1-3 2-1 4h-6l-1-4-3-2-4 1-3-5 3-3v-4l-3-3 3-5 4 2 3-1z')+disc(16,16,6,coal)+disc(16,16,3,brass);
const sail = p('M15 3h2v22h-2z',timber)+p('M14 4 4 18h10z',ivory)+p('m18 6 9 12-9 1z',blue)+p('m2 22 28-3-6 8H9z',timber)+cut('m8 24 13-1');
const tent = p('M2 25 12 5l5-3 13 23z',ivory)+p('m17 5 11 19H16z',leather)+p('m12 12-5 14h12z',coal)+cut('m11 9-6 14m13-12 6 11','#c0ad87');
const cannon = p('m4 16 21-12 3 4L9 21z')+p('m22 5 4-3 4 5-4 3z',brass)+p('m5 24 5-7 8-1-3 9z',timber)+disc(12,23,5,coal)+disc(12,23,2.8,brass)+cut('m11 14 10-6');
const altar = p('m3 24 6-2 1-6h12l2 6 5 2v4H3z',brass)+p('M8 10h17v5H8z',ivory)+part(fire,10,1,.48)+cut('m8 25 17 0');
const diamond = p('m4 23 17-18 8-3-3 13-17 12z','#48596a')+p('m4 23 18-14 6-7-10 17-9 8z','#86949a')+cut('m9 23 10-9','#d0bb92');
const farm = p('m2 21 7-13 20 2-5 16-14 3z',leather)+cut('m6 22 7-12m-2 16 7-15m-2 14 8-13','#d6a768',1.7);
const sacks = p('m5 7 11 0-2 4q5 6 5 14-6 7-16 1 0-7 5-15z',ivory)+cut('m7 11 6 0m-7 5-1 7','#a78a5f')+p('m19 12 8 0-1 3q5 5 4 11-5 5-12 1-1-7 3-12z',leather);
const horn = p('M3 22q8 4 13-4 3-5 5-15l7 4q-2 12-10 20Q8 32 3 25z',ivory)+p('m20 2 9 3-1 6-9-3z',brass)+cut('m8 26 7-3 6-8','#af8661');
const compass = disc(16,16,12,brass)+disc(16,16,9,blue)+p('m20 7-1 10-8 8 2-12z',ivory)+p('m13 13 6 4-8 8z',ember);
const hammerAnvil = p('M3 17h24l-5 5h-5l1 4h6v3H7v-3h6l-1-4-7-2z')+part(hammer,2,-1,.71);
const flask = p('M11 3h10v3h-2v7l8 11q3 5-4 5H8q-6 0-3-5l8-12V6h-2z',ivory)+p('m9 21 14-2 3 5-2 3H7l-1-2z',blue)+disc(16,22,1.5,brass);
const timberJoint = p('m3 23 9-6 7 5-10 7z',timber)+p('m12 17 11-13 7 6-10 12z',timber)+p('m3 7 10 0 4 5 7 2-5 6-6-3-4-6H3z',leather)+cut('m16 14 5 2m-5 2 2 1','#e5c698');
const arch = p('M3 28V14q13-22 26 0v14h-6V15q-7-11-14 0v13z')+cut('m6 12 4 3m2-10 2 5m6-5-2 5m8 3-4 2m-19 7h6m14 0h6','#6f7064');
const sawFrame = p('M3 24V6q0-3 3-3h19l4 6-1 4-4-6H7v16z',timber)+p('m3 23 23-14 2 3-3 1v3l-4 1v2l-4 1-1 3-3 0-2 3-5 1z');
const braces = p('m5 7 15-4 7 19-17 7z',leather)+p('m7 9 13-4 1 5-13 5zm3 11 13-5 2 5-13 6z',steel)+disc(12,11,1,brass)+disc(17,20,1,brass);
const tablet = p('m4 27 1-22 22-2-1 21z',ivory)+cut('m9 10 12-1m-12 5 10-1m-11 5 8-1','#997a52');
const gem = p('m6 8 12-5 10 7-2 9-13 9-10-9z',blue)+p('m6 8 7 8 5-13z','#a6c4bd')+cut('m13 16 13-4m-13 4 1 8');
const grafter = p('m3 25 20-22 4 3-21 23z',timber)+p('m16 12 12-4-3 10-14 6z',steel)+cut('m15 20 9-5');
const lances = p('m2 28 2 1L22 8l-2-2z',timber)+p('m18 7 8-6-2 10-4 2z')+p('m10 29 2 1 14-16-2-2z',timber)+p('m22 14 8-8-2 11-5 2z');
const footprints = p('m3 17 3-9 5-2 1 9-5 7z',leather)+p('m5 26 3-6 4-1-2 8z',timber)+p('m16 9 3-6 6-2 1 8-7 6z',leather)+p('m17 18 3-5 4 0-2 7z',timber);
const sheaf = p('M4 28 8 13l6-6 13-5-4 7-12 8-5 11z',timber)+p('m14 9 9-7 6-1-2 7-10 5z',ivory)+cut('m18 8 6-4','#b7ae9b');
const lead = p('M7 28V8l11-5 6 3-2 3-5-2-6 3v18z',timber)+cut('m13 10 8 9-6 7','#d7bd91',1.6);
const coinStack = p('M4 21h16v5q-7 5-16 0z',brass)+p('M4 18q7-5 16 0v4q-9 5-16 0z',brass)+part(coin,10,1,.65);
const shipyard = p('M2 24h28v4H2z',timber)+p('M5 6h4v20H5zm19 1h4v19h-4z',timber)+p('m8 15 17-2-5 8H12z',leather)+cut('m5 8 22 0m-16 4v5m12-6v5','#cbb48c');
const stockade = p('m3 26 1-12 3-5 3 5-1 12zm8 0V10l3-6 3 6v16zm9 0V12l4-7 3 7v14z',timber)+p('M3 17h25v3H3z',leather)+cut('m6 14-.5 9m8-11 0 10m10-11 0 12','#dcc097');
const spires = p('M2 27h28v3H2zm4-14 3-8 4 8v13H6zm15 0 3-8 4 8v13h-7z',steel)+p('m12 10 4-9 5 9v16h-9z',brass)+cut('m9 16 0 6m7-9 0 9m8-6 0 6','#49534d',1.9);

const drawings: Readonly<Record<string, string>> = {
  double_bit_axe: axe, bow_saw: sawFrame, two_man_saw: saw + p('m25 5 3-5 3 3-4 5z',timber),
  gold_mining: part(ore,1,9,.8)+part(pick,8,0,.78), gold_shaft_mining: mine+part(ore,9,14,.52),
  stone_mining: part(stone,0,9,.82)+part(hammer,9,-1,.78), stone_shaft_mining: mine+part(stone,9,14,.52),
  horse_collar: p('M10 3q6-3 12 3 7 10 4 18-2 6-8 5l-2-4-3 3q-11 2-11-9 2-10 8-16zm3 6q-5 4-5 13l5-2 4 2 4 1q1-9-5-14z',leather)+cut('m8 9-3 11m16-10 3 9','#e5c291'),
  heavy_plow: grafter+cut('m4 8 11 11 8 1','#996f42',3)+part(wheel,-1,12,.42), crop_rotation: farm+part(wheat,5,-3,.72),
  man_at_arms: helm+part(blade,14,8,.57), long_swordsman: blade+cut('m5 26 4 3','#d4b789',2),
  champion: blade+part(crown,-1,-1,.47), crossbowman: xbow, arbalester: xbow+part(gear,13,14,.52),
  forging: hammerAnvil, iron_casting: cauldron+part(stone,12,19,.49),
  blast_furnace: furnace, crucible_steel: part(cauldron,-1,-1,.83)+part(fire,9,11,.64),
  scale_mail_armor: coat+scales, chain_mail_armor: coat+mail, plate_mail_armor: coat+plate,
  scale_barding: horse+part(scales,6,4,1), chain_barding: horse+part(mail,5,4,.98),
  plate_barding: horse+part(plate,5,3,1),
  fletching: arrow, bodkin_arrow: shaft+p('m11 14 17-13-8 20-4-6z')+cut('m17 13 8-8'),
  bracer: braces, thumb_ring: p('M5 12q3-13 14-10l8 5-6 9q-3 14-12 10-7-3-4-14zm6 1q-3 8 1 9t6-8q-1-6-7-1z',brass)+cut('m11 8 7-3 5 2'),
  masonry: wall+part(hammer,13,-1,.55), architecture: arch+part(compass,16,1,.43), master_masonry: arch+part(hammerAnvil,10,16,.58),
  ballistics: p('M3 24h26v3H3z',timber)+cut('M4 22Q13-6 26 16','#d5bd82',1.8)+disc(26,16,3,steel)+part(arrow,-2,11,.48),
  chemistry: flask, siege_engineers: part(gear,8,6,.8)+part(hammer,-2,-1,.80),
  ut_iron_crenellations: bastion+part(shield,-1,13,.48), ut_heavy_barding: horse+part(shield,9,10,.64),
  ut_nomadic_camp: tent, ut_wind_gallop: horse+cut('M2 12h7M1 17h6m-5 5 6 0','#afc6c7',2),
  ut_great_wall_masonry: wall+part(bastion,0,-1,.60),
  ut_repeating_trigger: xbow+p('m7 14 12-10 6 4-13 11z',timber)+cut('m11 14 10-8m-7 10 9-7','#e4bf7a',1.4),
  ut_oasis_caravan: part(cart,0,10,.87)+p('m22 19 2-13h2l-1 14z',timber)+p('M24 7q-5-6-11 0l8 1q-7 0-8 8l11-8q2-6 7-4l-4 3 4 4-6-2z',jade),
  ut_heavy_siegecraft: p('M4 27 14 7l10 20h-4l-5-13-6 13z',timber)+p('m2 14 26-9 1 3-25 10z',timber)+p('m23 9 6-2 1 10-6 1z',steel)+disc(6,27,3,coal),
  ut_berserk_horn: horn, ut_northern_raid: sail+part(axe,-1,11,.58),
  ut_imperial_themes: banner+part(shield,13,15,.50), ut_cataphract_trample: shoe+part(shield,10,5,.52),
  ut_obsidian_blades: diamond, ut_golden_altar: altar, ut_steel_gears: gear, ut_siege_artillery: cannon,
  guilds_tax: scroll+part(coin,15,16,.49), heavy_caravans: part(cart,-1,4,1)+part(sacks,8,-3,.61),
  granulated_powder: p('m8 4 12-1-2 6 5 6-5 9-14 1-2-8 7-9z',leather)+disc(23,21,2,coal)+disc(27,24,1.8,coal)+disc(22,27,1.8,coal)+disc(28,29,1.3,coal),
  heavy_crossbow_bolts: lances+cut('m4 27 4-1 0-4m3 6 4-1 0-4','#b77d51',2),
  spec_heavy_phalanx: part(lances,6,-2,.95)+part(shield,0,7,.78), spec_swift_raiders: footprints+part(blade,9,10,.68),
  spec_royal_mint: coinStack+part(crown,-1,-1,.51), spec_imperial_granaries: p('M3 14 15 3l14 10-3 2v13H6V15z',timber)+p('M11 28V16h9v12z',coal)+part(wheat,6,9,.65),
  spec_heavy_bombardment: cannon+disc(25,24,4,coal)+disc(29,27,2.6,coal),
  spec_rapid_engineering: part(wheel,7,8,.72)+part(hammer,-1,-1,.86),
  urban_charters: tablet+part(crown,13,16,.54), armed_caravans: part(cart,0,2,1)+part(shield,13,0,.53),
  log_sleds: p('M1 23q3 5 8 4l19-4 2-4-2 8-21 4-5-2z',timber)+p('m3 16 18-9 5 4-18 10z',leather)+p('m6 22 17-9 5 4-18 9z',timber)+disc(6,17,3,ivory)+disc(10,23,3,ivory),
  timber_framing: timberJoint, pastoral_herding: lead+part(horn,9,14,.53),
  waterwheel_milling: wheel+cut('M3 27q3-3 7 0t8 0t8 0','#80afba',2.1), imperial_harvest: sacks+part(wheat,9,-1,.72),
  ore_prospecting: compass+part(pick,10,12,.59), vein_refining: part(cauldron,-1,4,.85)+part(gem,14,-1,.59),
  caravan_ledgers: book+part(coin,17,15,.46), coinage_charter: coinStack+part(hammer,9,-2,.66),
  grand_merchant_guild: scroll+part(sail,10,12,.68),
  fervor: footprints+part(banner,13,0,.60), sanctity: shield+cut('M16 9v13m-5-8h10','#e6c37b',2.5),
  monastic_chronicles: book+part(sheaf,9,-2,.65), squires: footprints+part(helm,11,0,.57),
  arson: fire+part(wall,3,20,.72), bloodlines: horse+part(scroll,13,16,.48), husbandry: horse+part(lead,9,1,.67),
  iron_axles: p('M2 19 27 9l2 4-25 10z')+part(wheel,-1,12,.51)+part(wheel,16,0,.51),
  careening: p('m3 19 22-11 4 3-12 13-8 3z',timber)+cut('m7 22 17-10m-14 12 14-7','#e7cba3')+part(hammer,0,-1,.54),
  dry_dock: shipyard, shipwright: part(sail,1,2,.87)+part(grafter,14,11,.59),
  timber_sledges: p('M2 24q4 5 11 4l16-3 2-3-2 7-18 3-7-2z',timber)+p('M4 13h22v7H4z',leather)+cut('M7 13v7M14 13v7M21 13v7','#e4c797',1.4)+part(axe,11,0,.52),
  mine_carts: part(cart,0,4,.96)+part(ore,7,0,.55)+cut('M2 28h28','#8c9491',2.2),
  harvest_baskets: p('M6 12h20l-3 15H9z',leather)+cut('M7 16h18M8 20h16M11 12l1 15M21 12l-1 15','#d7b179',1.2)+p('M9 12q7-8 14 0',timber)+part(wheat,10,-2,.55),
  pulley_scaffolding: p('M5 29V5h3v24zm19 0V5h3v24zM4 6h24v3H4z',timber)+disc(16,12,4,brass)+disc(16,12,1.6,coal)+cut('M12 12v14M20 12v10','#d5c7a7',1.5)+p('M17 22h6v5h-6z'),
  m21_shock_saddles: part(horse,-2,2,.88)+part(lances,8,-2,.78)+p('M11 14h9v6h-9z',brass),
  m21_remount_posts: part(shoe,-2,3,.82)+part(banner,11,-2,.74)+cut('M2 27h16','#d7bd91',1.8),
  m21_siege_arrows: part(arrow,-1,2,.88)+part(fire,12,-2,.62),
  m21_rider_barbs: p('M5 28l-2-2L22 7l2 2z',timber)+p('M15 8l14-6-5 14-3-4-4 3 1-5z')+cut('M18 11l6-5','#f0e2c2',1.3)+part(shoe,12,14,.52),
  m21_march_column: part(stockade,-1,7,.75)+part(hammer,11,-1,.68)+part(sacks,12,14,.48),
  m21_watch_districts: part(bastion,-1,2,.88)+disc(22,8,5.5,blue)+disc(22,8,2.2,ivory)+cut('M15 8h14M22 1v14','#e4d9bf',1.1),
  m21_trail_survey: part(scroll,-2,2,.84)+part(compass,11,10,.64),
  m21_hospital_stations: part(tent,-1,4,.84)+p('M17 6h10v10H17z',ivory)+p('M20.5 7.5h3v7h-3zm-2 2h7v3h-7z',ember),
  ut_estate_lances: part(lances,-1,-1,.82)+part(coin,12,13,.58)+part(shield,0,14,.48),
  ut_kurultai_spoils: part(tent,-2,5,.78)+part(horn,10,-2,.65)+part(fire,12,15,.46),
  ut_arsenal_rotations: part(xbow,-2,2,.80)+part(timberJoint,12,12,.58)+part(scroll,13,-2,.48),
  ut_caravan_bonds: part(scroll,-1,3,.82)+part(coinStack,12,12,.56)+part(wheat,13,-2,.50),
  ut_hearth_muster: part(furnace,-2,3,.80)+part(helm,12,-1,.58)+part(coin,13,15,.48),
  ut_cistern_rolls: part(arch,-1,3,.86)+cut('M4 25q4-3 8 0t8 0t8 0','#80afba',2.2)+part(tablet,13,-1,.52),
  ut_dawn_procession: part(altar,-1,4,.84)+disc(16,8,5.5,brass)+cut('M16 1v3M9 4l2 2M23 4l-2 2M8 9h3M21 9h3','#f1d696',1.5),
  ut_furnace_gauges: part(furnace,-2,4,.76)+part(cannon,10,-1,.66)+part(compass,13,15,.48),
};
const eras: Record<AgeId,string> = { dark: stockade, feudal: wall+part(tent,5,-3,.74), castle: bastion, imperial: spires };

export function technologyArtKey(id: string): string | undefined { return Object.hasOwn(drawings,id) ? id : undefined; }
export function eraArtKey(id: string): string | undefined { return Object.hasOwn(eras,id) ? 'age-' + id : undefined; }
let serial = 0;
export function technologyArtMarkup(key: string, instance?: string): string {
  const face = key.startsWith('age-') ? eras[key.slice(4) as AgeId] : drawings[key];
  if (!face) return '';
  const name = 'product-' + (instance ?? ++serial) + '-';
  const gradient = (id: string, light: string, mid: string, dark: string) =>
    '<linearGradient id="tool-' + id + '" x2="72%" y2="100%"><stop stop-color="' + light + '"/><stop offset=".50" stop-color="' + mid + '"/><stop offset="1" stop-color="' + dark + '"/></linearGradient>';
  const defs = gradient('steel','#e4ece1','#a0afad','#596971') + gradient('brass','#f1d696','#c59d59','#977447') +
    gradient('wood','#e2b983','#a67a51','#654832') + gradient('hide','#c6a77b','#977454','#5a4b40');
  const svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><defs>' + defs + '</defs><g stroke="#423a32" stroke-width="1.05" stroke-linejoin="round" stroke-linecap="round">' + face + '</g></svg>';
  return '<span class="hud-svg" aria-hidden="true" data-product-art="' + key + '">' + svg.replaceAll('tool-',name) + '</span>';
}

