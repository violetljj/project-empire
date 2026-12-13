// Research glyphs: a cut silhouette, one half-tone and open space between
// them. Draw once at import. The same 32-unit field serves the list and detail.
const cut = d => '<path d="' + d + '"/>';
const shadow = d => '<path fill="var(--sigil-mid)" d="' + d + '"/>';
const sign = (d, half) => cut(d) + (half ? shadow(half) : '');
const place = (shape, x, y, sx, sy = sx) =>
  '<g transform="translate(' + x + ' ' + y + ') scale(' + sx + ' ' + sy + ')">' + shape + '</g>';
const disk = (x, y, r) => 'M' + (x-r) + ' ' + y + 'a' + r + ' ' + r + ' 0 1 1 ' + r*2 + ' 0a' + r + ' ' + r + ' 0 1 1 -' + r*2 + ' 0Z';
const ring = (x,y,r,h) => disk(x,y,r) + disk(x,y,h);
const pair = a => a + place(a,32,0,-1,1);

// Small series marks follow the main silhouette, never obscure it.
const below = (shape, mark) => place(shape,.64,.6,.96,.72) + mark;
const waves = shadow('M2 25q4-3 9 0t10 0q5-3 9 0v3q-4-3-9 0t-10 0q-5-3-9 0Z');
const tracks = shadow('M3 25H29L26 29H6Z');
const triangle = cut('M5 30L16 23L27 30H20L16 27L12 30Z');
const swift = cut('M4 24H15L10 30H2ZM18 24H24L19 30H13ZM27 24H30L26 30H22Z');
const stairs = shadow('M3 24H10V29H3ZM12 24H20V29H12ZM22 24H29V29H22Z');
const rollers = cut(disk(9,26,3.6)+disk(23,26,3.6)) + shadow('M14 25H18V28H14Z');
const fringe = shadow('M4 24L16 27L28 24L26 28L16 30L6 28Z');
const fins = cut('M4 24H11L9 30ZM13 24H19L16 30ZM21 24H28L23 30Z');
const royal = cut('M6 24L13 26L16 23L19 26L26 24L24 30H8Z');
const pendant = cut('M6 24H26L16 30Z');
const rank = (shape,n) => below(shape,[tracks,stairs,triangle][n-1]);

// Primary silhouettes. Larger voids survive the 24-pixel command grid.
const home = sign('M2 14L16 3L30 14V18L16 8L2 18ZM6 18L16 11L26 18V29H19V20H13V29H6Z');
const keep = sign('M5 4H10V9H14V4H18V9H22V4H27V13H5ZM7 15H25L27 29H19V21Q16 17 13 21V29H5Z');
const fort = sign('M12 11L16 2L20 11ZM11 13H21V29H18V21H14V29H11Z',
  'M2 9H5V13H7V9H9V29H3V17L2 16ZM23 9H25V13H27V9H30V16L29 17V29H23Z');
const crown = sign('M2 6L10 13L16 3L22 13L30 6L26 22H6ZM16 11L13 16L16 20L19 16Z','M6 24H26V29H6Z');
const brick = sign('M3 5H15V11H3ZM17 5H29V11H17ZM3 21H15V27H3ZM17 21H29V27H17Z','M2 13H8V19H2ZM10 13H22V19H10ZM24 13H30V19H24Z');
const arch = sign('M3 12L16 3L29 12ZM5 14H27V18H5ZM5 20H10V29H5ZM22 20H27V29H22Z','M13 20H19V29H13Z');
const tent = sign('M12 3L16 8L20 3L23 5L18 11L30 28H22L16 18L10 28H2L14 11L9 5Z','M13 28L16 22L19 28Z');
const eye = sign('M2 16Q16-6 30 16Q16 38 2 16Z'+disk(16,16,7),disk(16,16,4.5));
const wheel = sign(ring(16,16,13.7,9.3)+disk(16,16,3.3),
  'M14 7H18V12H14ZM14 20H18V25H14ZM7 14H12V18H7ZM20 14H25V18H20Z');
const gear = sign('M13 2H19L20 6L25 5L28 10L25 14L30 17L28 23H23L22 28L16 30L13 26L8 28L4 24L6 19L2 16L4 10H9L9 6L12 6Z'+disk(16,16,7),disk(16,16,4));
const coin = sign(disk(16,16,13.5)+'M16 5L26 16L16 27L6 16Z','M16 10L21 16L16 22L11 16Z');
const bar = sign('M2 25L7 15L20 18L17 28ZM10 13L20 5L28 8L21 16Z','M19 28L23 18L29 11L30 19Z');
const purse = sign('M9 3L16 5L23 3L20 10H12ZM11 12H21Q37 29 21 29H11Q-5 29 11 12ZM16 15L12 21L16 26L20 21Z');
const scroll = sign('M7 3H24L22 8V21H13L10 25H5V7ZM9 9V12H18V9ZM9 15V18H15V15Z',
  'M13 23H28Q30 29 24 29H9ZM24 9L26 3Q30 4 29 9Z');
const book = sign('M3 5Q11 4 15 9V28Q10 24 3 25ZM17 9Q21 4 29 5V25Q22 24 17 28ZM6 10V13L12 15V12ZM20 17V20L26 18V15Z');
const flask = sign('M10 3H22V7H20V13L29 26L27 29H5L3 26L12 13V7H10ZM15 8V14L11 20H21L17 14V8Z');
const flame = sign('M14 2Q24 7 22 16L26 11Q35 26 18 30Q24 23 15 16Q17 22 12 24L14 30Q-1 25 7 11L10 16Q15 11 14 2Z');
const spark = sign('M16 2L20 12L30 16L20 20L16 30L12 20L2 16L12 12Z','M4 4L11 7L7 11ZM28 4L25 11L21 7ZM28 28L21 25L25 21ZM4 28L7 21L11 25Z');
const cross = cut('M12 3H20V12H29V20H20V29H12V20H3V12H12Z');
const feather = sign('M3 29L6 20L4 14L12 6L15 8L17 4L29 2L23 9L20 9L22 11Z','M9 27L26 10L26 15L21 18L24 19L19 24Z');
const orb = sign(ring(16,16,14,9)+'M16 9L22 16L16 23L10 16Z');
const ore = sign('M3 16L11 5L18 10L12 27ZM14 28L20 11L29 17L24 27Z','M13 4H22L29 14Z');
const log = sign('M4 14L17 4Q24 1 28 9L14 19Q11 13 4 14ZM16 20L29 11V17L16 27Z',ring(8.5,22,6.5,3));
const timber = sign('M4 4H10V13H22V4H28V28H22V19H10V28H4Z','M13 4H19V11H13ZM13 21H19V28H13Z');
const grain = sign('M16 2Q24 9 16 14Q8 9 16 2ZM4 7Q15 10 15 20Q4 18 4 7ZM17 20Q17 10 28 7Q28 18 17 20ZM4 18Q14 20 15 30Q4 27 4 18ZM17 30Q18 20 28 18Q28 27 17 30Z');
const field = sign('M2 13L16 4L21 7L7 16ZM9 17L23 8L28 11L14 20Z','M16 21L30 13V19L16 28ZM2 16L13 22V28L2 22Z');
const wagon = sign('M3 15Q3 3 16 3Q29 3 29 15ZM6 17H26V21H6Z',disk(9,26,3.8)+disk(23,26,3.8));
const boat = sign('M3 20H29L24 28H8ZM14 3V18H4ZM16 5L29 17H16Z');
const waveBow = sign('M3 10L16 3L29 10L22 26L17 29V16L26 11L16 7L6 11L15 16V29L10 26Z');
const horn = sign('M3 4H14Q12 24 29 18Q25 29 14 27Q4 25 3 4Z','M16 4H23L18 15H15Z');
const drum = sign('M3 5H29V10H3ZM3 22H29V27H3ZM3 12H9L6 20H3ZM12 12H20L16 20ZM23 12H29V20H26Z','M8 20L11 14L14 20ZM18 20L21 14L24 20Z');
const helm = sign('M4 21V13Q5 3 16 3Q27 3 28 13V15H18V24L14 27V15H4ZM4 18H11V29L4 25Z','M21 18H28V25L21 29Z');
const guard = sign('M3 5L16 2L29 5L27 19L16 30L5 19ZM8 10L16 15L24 10V14L16 20L8 14Z');
const cuirass = sign('M3 8L11 3Q16 11 21 3L29 8L26 16L23 14L25 26L16 30L7 26L9 14L6 16ZM14 11H18V23L16 26L14 23Z');
const steed = sign('M5 29L9 18L15 13L12 20L15 21L20 14L26 19L30 14L22 5L19 2L18 6L11 5L4 12L10 11L2 20L7 19ZM19 8L24 10L21 12Z',
  'M7 29L11 22L17 24L21 18L19 24L24 29Z');
const hoof = sign('M5 29L2 15Q3 3 16 3Q29 3 30 15L27 29H20L23 15Q23 9 16 9Q9 9 9 15L12 29ZM5 13H9V17H5ZM23 13H27V17H23Z');
const blade = sign('M2 26L8 20L3 15L7 11L21 25L17 29L12 24L6 30ZM10 11L18 3L30 2L29 14L21 22ZM17 14L24 7L20 17Z');
const pike = sign('M16 2L29 17L16 22L3 17ZM16 8L16 18L23 16ZM12 23L16 25L20 23V30H12Z');
const dart = sign('M2 16L15 3H28V16L15 29L16 19L6 29L3 26L14 15Z');
const bow = sign('M2 8Q16-3 30 8V15L20 10H12L2 15ZM12 12H20L19 30H13Z','M2 17L10 20V24L2 21ZM22 20L30 17V21L22 24Z');
const hammer = sign('M2 11L12 3H22V11H17L15 16H8ZM10 18H15V29H10Z','M24 3H29V13H24Z');
const anvil = sign('M2 7H30V13H24L20 18H11Q5 16 2 7ZM12 20H20L25 27H7Z');
const bolt = sign('M19 2H29L18 14H27L6 30L12 18H3Z');
const ram = sign('M3 9L11 4H26L30 16H2ZM5 18H27V22H5Z',disk(9,27,3)+disk(23,27,3));
const shot = sign(disk(18,18,11),'M2 17L5 4L12 6L6 10ZM14 2L26 4L21 6Z');

export const technology = {
  'age-dark': home, 'age-feudal': keep, 'age-castle': fort, 'age-imperial': crown,
  loom: sign('M3 4H29V9H3ZM3 23H29V28H3ZM4 11H8V21H4ZM14 11H18V21H14ZM24 11H28V21H24Z',
    'M10 11H12V21H10ZM20 11H22V21H20Z'),
  wheelbarrow: sign('M2 4H7L10 10H30L25 19H11L5 8H2ZM9 21H15L12 28H7Z',ring(22,25,5,2)),
  hand_cart: sign('M2 5H8L10 9H29L26 19H9L5 9H2ZM12 4H27V7H12Z',disk(11,25,4.5)+disk(24,25,4.5)),
  harvest_baskets: sign('M2 11H30V15H2ZM4 17H28L25 28H7ZM10 19H13V26H11ZM19 19H22L21 26H19Z',
    'M7 9L13 2H19L25 9H21L17 5H15L11 9Z'),
  horse_collar: hoof, hearth_kinship: below(flame,fringe), village_militia_levy: helm,
  heavy_plow: sign('M3 6H10L16 16H28L21 25L8 28L12 19ZM18 14L26 4H30L24 14Z'),
  crop_rotation: field, imperial_harvest: below(grain,royal), field_rations: below(grain,tracks),
  pastoral_herding: horn, steppe_nomadic_herds: below(horn,swift),
  double_bit_axe: pair(sign('M2 6L11 9V17L2 21Z'))+cut('M13 3H19V29H13Z'),
  bow_saw: sign('M2 16L19 3H27L6 21ZM6 24L28 6L30 11L26 15L22 15L21 19L16 20L15 24L10 25L9 29Z'),
  two_man_saw: sign('M2 5H7V13H25V5H30V23H25V20L21 24L17 20L13 24L9 20L7 22V26H2Z'),
  log_sleds: log, timber_sledges: below(log,tracks), timber_framing: timber,
  ore_prospecting: below(ore,triangle), stone_mining: ore, stone_shaft_mining: below(ore,pendant),
  gold_mining: bar, gold_shaft_mining: below(bar,pendant), vein_refining: below(bar,stairs),
  mine_carts: below(ore,rollers), pulley_scaffolding: below(wheel,triangle),
  masonry: brick, master_masonry: below(brick,triangle), architecture: arch, waterwheel_milling: below(wheel,waves),
  hydraulic_watermills: below(arch,waves), siege_engineers: hammer, chemistry: flask,
  ballistics: sign('M2 23C4-1 25-2 28 16H23C19 5 9 8 7 23ZM17 16L30 19L26 30Z',disk(5,27,3)),
  iron_axles: wheel, ironclad_rams: ram, greased_torsion_springs: below(gear,swift),
  granulated_powder: below(flask,stairs), shrapnel_canisters: below(shot,fins),
  arson: flame, heated_shot: shot, forging: anvil, iron_casting: below(anvil,stairs),
  blast_furnace: below(flame,tracks), crucible_steel: below(flame,pendant),
  man_at_arms: rank(blade,1), long_swordsman: blade, champion: below(blade,royal),
  pikeman: pike, halberdier: below(pike,fins), tempered_spearheads: below(pike,royal),
  light_cavalry: steed, cavalier: below(steed,royal), squires: below(helm,swift),
  bloodlines: below(steed,fringe), husbandry: below(hoof,tracks), forced_march_drums: drum,
  crossbowman: bow, arbalester: below(bow,triangle), heavy_crossbow_bolts: below(dart,stairs),
  fletching: feather, bodkin_arrow: dart, bracer: guard, thumb_ring: orb,
  scale_mail_armor: rank(cuirass,1), chain_mail_armor: rank(cuirass,2), plate_mail_armor: rank(cuirass,3),
  scale_barding: rank(steed,1), chain_barding: rank(steed,2), plate_barding: rank(steed,3),
  town_watch: eye, town_patrol: below(eye,swift), frontier_signal_fires: below(flame,triangle),
  arrowslits: sign('M5 3H27V29H5ZM13 6H19V12H24V16H19V26H13V16H8V12H13Z'),
  murder_holes: below(keep,stairs), fortified_casemates: below(keep,fringe),
  bastion_artillery_ports: below(fort,rollers), imperial_field_fortifications: below(fort,stairs),
  coastal_chain_boom: below(timber,waves), signal_lantern_network: below(eye,stairs),
  gillnets: below(orb,waves), clinker_hulls: waveBow, careening: boat, dry_dock: below(boat,tracks),
  naval_ram_prows: below(waveBow,fins), shipwright: below(hammer,waves),
  steam_rail_haulage: below(gear,rollers), armored_supply_bogies: below(guard,rollers),
  ordnance_standardized_bore: below(shot,tracks), byzantine_greek_fire_siphons: below(flame,waves),
  heavy_caravans: wagon, armed_caravans: below(helm,rollers), caravan_ledgers: below(scroll,rollers),
  coinage_charter: coin, bullion_standard: below(bar,tracks), merchant_exemptions: below(scroll,swift),
  guilds_tax: purse, royal_exchequer: below(purse,royal), world_clearinghouse: below(coin,stairs),
  urban_charters: scroll, chartered_ledgers: below(scroll,tracks), imperial_bureaucracy: below(arch,royal),
  imperial_guild_charter: below(scroll,royal), grand_merchant_guild: below(arch,stairs),
  monumental_patronage: below(arch,fringe), burgage_crafts: below(hammer,tracks),
  sanctity: spark, fervor: below(cross,swift), monastic_chronicles: book,
  illumination: below(book,triangle), theocracy_tithe: below(cross,stairs), sanctuary_alms: below(cross,fringe),
  herbal_medicine: below(grain,triangle), abbey_scriptorium: below(feather,tracks),
  sovereign_crusade: below(cross,royal), house_of_wisdom_astronomy: below(orb,royal),
  royal_war_college: below(book,royal), lionheart_cavalry_drills: below(hoof,royal),
  chivalric_tournaments: below(helm,royal), skaldic_war_chants: below(horn,tracks),
  volcanic_glass_tempering: below(ore,fins), muster_roll_call: below(helm,stairs),
  m21_march_column: below(wagon,swift), m21_watch_districts: below(eye,tracks),
  m21_trail_survey: below(feather,triangle), m21_hospital_stations: cross, m21_siege_arrows: below(dart,triangle),
  m21_rider_barbs: below(dart,fins), m21_remount_posts: below(hoof,stairs), m21_shock_saddles: below(hoof,triangle),
  spec_heavy_phalanx: below(guard,stairs), spec_swift_raiders: below(steed,swift),
  spec_royal_mint: below(coin,royal), spec_imperial_granaries: below(home,royal),
  spec_heavy_bombardment: below(shot,royal), spec_rapid_engineering: below(hammer,swift),
  ut_arsenal_rotations: below(cuirass,swift), ut_berserk_horn: below(horn,triangle),
  ut_caravan_bonds: below(coin,rollers), ut_cataphract_trample: below(steed,fins),
  ut_cistern_rolls: below(scroll,waves), ut_dawn_procession: below(spark,tracks),
  ut_estate_lances: below(pike,fringe), ut_furnace_gauges: below(flame,stairs),
  ut_golden_altar: below(spark,stairs), ut_great_wall_masonry: below(brick,tracks),
  ut_hearth_muster: below(flame,swift), ut_heavy_barding: below(hoof,fringe),
  ut_heavy_siegecraft: below(ram,triangle), ut_imperial_themes: below(fort,royal),
  ut_iron_crenellations: below(keep,fins), ut_kurultai_spoils: below(purse,swift),
  ut_nomadic_camp: tent, ut_northern_raid: below(boat,swift), ut_oasis_caravan: below(wagon,waves),
  ut_obsidian_blades: below(blade,fins), ut_repeating_trigger: below(bow,swift),
  ut_siege_artillery: below(shot,rollers), ut_steel_gears: gear, ut_wind_gallop: below(bolt,swift),
};
