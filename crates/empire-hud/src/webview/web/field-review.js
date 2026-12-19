// Fixtures never ship across the WebView bridge or execute during play.
import { realmDemos } from './realm-demo.js';

export function review({ render, session, mechanics, realm, minimap }) {
  // Design review in a plain browser. `?bg=<image>` lays a battlefield shot under the HUD.
  const backdrop = new URLSearchParams(location.search).get('bg');
  if (backdrop) document.head.insertAdjacentHTML('beforeend', `<style>:root{background:url("${encodeURI(backdrop)}") center/cover no-repeat!important}body,main{background:transparent!important}</style>`);
  const act = (id, kind, label, cost, hotkey, enabled = true) => ({ id, kind, label, cost, hotkey, enabled });
  const base = { tick: 340, playerId: 0, age: 'dark', resources: { food: 325, wood: 300, gold: 150, stone: 200 }, population: 5, populationCap: 10,
    matchEnded: false, defeated: false, names: { aegis_kingdom: '圣盾王国', town_center: '城镇中心', villager: '村民', spearman: '长枪兵', archer: '弓手' },
    civId: 'aegis_kingdom', idle: { villagers: 3, military: 1 } };
  const demoRegions = [
    { id: 'capital', name: '王都平原', captureTile: { x: 18, y: 20 }, values: [{ kind: 'core_resource' }], ownerPlayerId: 0 },
    { id: 'north_gold', name: '北岭金矿', captureTile: { x: 52, y: 14 }, values: [{ kind: 'rich_mine' }], ownerPlayerId: 0,
      capture: { playerId: 2, progressPermille: 620, contested: false } },
    { id: 'ford', name: '渡口', captureTile: { x: 46, y: 46 }, values: [{ kind: 'trade_chokepoint' }, { kind: 'strategic_pass' }],
      capture: { playerId: 0, progressPermille: 380, contested: false } },
    { id: 'shrine', name: '白塔圣所', captureTile: { x: 80, y: 28 }, values: [{ kind: 'sacred_site' }], capture: { progressPermille: 500, contested: true } },
    { id: 'jade_pass', name: '金穹关', captureTile: { x: 18, y: 76 }, values: [{ kind: 'strategic_pass' }], ownerPlayerId: 1 },
    { id: 'steppe_pasture', name: '苍原牧场', captureTile: { x: 78, y: 78 }, values: [{ kind: 'core_resource' }], ownerPlayerId: 2 },
  ];
  const demos = {
    'demo-unit': { ...base,
      selection: [{ entityId: 10, ownerId: 0, defId: 'villager', kind: 'unit', hpPermille: 1000 }],
      inspect: { attack: 3, meleeArmor: 0, pierceArmor: 0, speedMilli: 85, carry: { resource: 'wood', amount: 7, capacity: 10 }, task: 'gather' },
      productionQueue: [], actions: ['house', 'lumber_camp', 'mill', 'mining_camp', 'farm', 'barracks', 'palisade_wall', 'outpost', 'dock', 'blacksmith']
        .map((b, i) => act(`build/${b}`, 'build', b, { wood: 50 }, 'QWERADFGZX'[i])).concat([act('target/attack_move', 'target', '攻击移动', null, 'A')]) },
    'demo-one': { ...base,
      selection: [{ entityId: 1, ownerId: 0, defId: 'town_center', kind: 'building', hpPermille: 1000 }],
      productionQueue: [{ buildingId: 1, index: 0, item: { kind: 'unit', id: 'villager', progressTicks: 60, totalTicks: 250 } },
                        { buildingId: 1, index: 1, item: { kind: 'unit', id: 'villager', progressTicks: 0, totalTicks: 250 } }],
      actions: [act('train/1/villager', 'train', '村民', { food: 50 }), act('research/1/loom', 'research', '织布机', { gold: 50 }),
        act('target/bell', 'target', '城镇警备', null), act('advance/1/Feudal/pioneer', 'advance_age', '晋升封建时代・拓荒宪章', { food: 400 }, undefined, false),
        act('advance/1/Feudal/pioneer/landmark', 'advance_age', '兴建拓荒会馆', { food: 400 }, undefined, false),
        act('advance/1/Feudal/council', 'advance_age', '晋升封建时代・战备议会', { food: 400 }, undefined, false),
        act('advance/1/Feudal/council/landmark', 'advance_age', '兴建议政厅', { food: 400 }, undefined, false),
        act('target/rally', 'target', '设置集结点', null, 'G'),
        act('cancel/1/0/a', 'cancel_train', '取消队列第 1 项', null), act('cancel/1/1/b', 'cancel_train', '取消队列第 2 项', null)] },
    'demo-many': { ...base,
      selection: [...Array(5)].map((_, i) => ({ entityId: 10 + i, ownerId: 0, defId: 'villager', kind: 'unit', hpPermille: 1000 - i * 150 })),
      productionQueue: [], actions: [act('build/house', 'build', '建造房屋', { wood: 25 }, 'Q'), act('build/lumber_camp', 'build', '建造伐木场', { wood: 100 }, 'W'),
        act('build/mill', 'build', '建造磨坊', { wood: 100 }, 'E'), act('build/mining_camp', 'build', '建造采矿营地', { wood: 100 }, 'R'), act('target/attack_move', 'target', '攻击移动', null, 'A')] },
  };
  const summary = { durationMs: 1_423_000, resourcesCollected: { food: 9840, wood: 7210, gold: 3120, stone: 1460 }, unitsTrained: 64, unitsLost: 27, buildingsBuilt: 31, buildingsLost: 4 };
  demos['demo-victory'] = { ...demos['demo-one'], tick: 28_460, speed: 1, paused: false, outcome: { result: 'victory', reason: 'surrender', tick: 28_460 }, summary };
  demos['demo-defeat'] = { ...demos['demo-many'], tick: 19_220, speed: 1, paused: false, outcome: { result: 'defeat', reason: 'conquest', tick: 19_220 },
    summary: { ...summary, durationMs: 961_000, unitsTrained: 41, unitsLost: 41, buildingsBuilt: 18, buildingsLost: 18 } };
  // The resident city (desktop_v1): a farm short of hands, a house waiting on a market.
  const cityDemo = { prosperity: 640, needGaps: [{ need: 'market', houses: 3 }, { need: 'food', houses: 1 }],
    residentCounts: { idle: 1, working: 14, hauling: 4, drafted: 0, sheltered: 0 } };
  demos['demo-farm'] = { ...base, ...cityDemo, names: { ...base.names, farm: '农田' },
    selection: [{ entityId: 40, ownerId: 0, defId: 'farm', kind: 'building', hpPermille: 1000,
      workers: { assigned: 2, slots: 4, priority: 'high' }, output: 'slowed', stopReason: 'no_workers' }],
    productionQueue: [], actions: ['slots/3', 'slots/5', 'priority/low', 'priority/normal', 'priority/high']
      .map(t => act(`workers/40/${t}`, 'workplace', t, null)) };
  demos['demo-house'] = { ...base, ...cityDemo, names: { ...base.names, house: '民居' },
    selection: [{ entityId: 41, ownerId: 0, defId: 'house', kind: 'building', hpPermille: 1000,
      houseTier: 2, residents: 5, capacity: 6, unmetNeeds: ['market'] }], productionQueue: [], actions: [] };
  demos['demo-raid'] = { ...demos['demo-farm'], residentCounts: { ...cityDemo.residentCounts, working: 6, sheltered: 9 },
    selection: [{ ...demos['demo-farm'].selection[0], output: 'stopped', stopReason: 'sheltered', workers: { assigned: 0, slots: 4, priority: 'high' } }] };
  demos['demo-fast'] = { ...demos['demo-one'], speed: 4, paused: false };
  demos['demo-paused'] = { ...demos['demo-one'], speed: 2, paused: true };
  // The match around the field: news arriving, a raid on two fronts, a refusal; the menu and the sheet.
  const news = [{ id: 1, kind: 'built', text: '民居已建成', at: { x: 24000, y: 30000 } }, { id: 2, kind: 'research_done', text: '织布机研究完成' },
    { id: 3, kind: 'under_attack', text: '我方正在遭受攻击', at: { x: 40000, y: 22000 } }, { id: 4, kind: 'under_attack', text: '我方正在遭受攻击', at: { x: 12000, y: 50000 } },
    { id: 5, kind: 'rejected', text: '资源不足' }];
  demos['demo-news'] = { ...demos['demo-many'], speed: 1, paused: false, notices: news };
  demos['demo-menu'] = { ...demos['demo-one'], tick: 15_380, speed: 1, paused: true };
  demos['demo-help'] = demos['demo-one'];
  const spears = { ...base, names: { ...base.names, spearman: '长枪兵' },
    selection: [...Array(8)].map((_, i) => ({ entityId: 30 + i, ownerId: 0, defId: 'spearman', kind: 'unit', hpPermille: 1000 })), productionQueue: [], actions: [] };
  demos['demo-forecast'] = { ...spears, engagementForecast: { verdict: 'advantage', reason: 'counter', ourArchetype: 'spear', theirArchetype: 'heavy_cavalry' } };
  demos['demo-forecast-bad'] = { ...spears, engagementForecast: { verdict: 'disadvantage', reason: 'numbers', ourArchetype: 'spear', theirArchetype: 'archer' } };
  // Hegemony (blackwood thresholds): our trade halfway there, a rival's diplomatic clock running, an ally's economy.
  const heg = { targets: { routes: 3, wealth: 20000, economyHold: 7200, regionPermille: 750, diplomacyHold: 9600 },
    clocks: [{ playerId: 2, civ: '苍穹汗国', relation: 'enemy', diplomacy: 3_840 }, { playerId: 1, civ: '玄曜皇朝', relation: 'ally', economy: 6_120 }] };
  const hegProgress = { economy: { guardedTradeRoutes: 2, wealth: 13_480, heldTicks: 0 }, diplomacy: { controlledRegions: 3, totalRegions: 8 } };
  demos['demo-hegemony'] = { ...demos['demo-one'], speed: 1, paused: false, tick: 21_400, hegemony: heg, hegemonyProgress: hegProgress };
  demos['demo-hegemony-own'] = { ...demos['demo-hegemony'], hegemony: { ...heg, clocks: [{ playerId: 0, civ: '圣盾王国', relation: 'own', economy: 5_020 }] },
    hegemonyProgress: { economy: { guardedTradeRoutes: 3, wealth: 21_960, heldTicks: 2_180 }, diplomacy: { controlledRegions: 4, totalRegions: 8 } } };
  demos['demo-hegemony-quiet'] = { ...demos['demo-hegemony'], hegemony: { ...heg, clocks: [] } };
  demos['demo-hegemony-border'] = { ...demos['demo-hegemony'], playerId: 0,
    hegemony: { targets: { routes: 1, wealth: 14000, economyHold: 2400, regionPermille: 428, diplomacyHold: 26400 },
      clocks: [{ playerId: 0, relation: 'own', diplomacy: 25140 }] },
    hegemonyProgress: { ...hegProgress, diplomacy: { controlledRegions: 2, controlledRegionMilli: 2500, totalRegions: 5 } },
    regions: [{ id: 'pass', name: '黑林隘口', ownerPlayerId: 1, controllerPlayerId: 0, occupiedValuePermille: 500,
      captureTile: { x: 34, y: 29 }, values: [{ kind: 'trade_chokepoint' }] }] };
  demos['demo-hegemony-win'] = { ...demos['demo-hegemony-own'], outcome: { result: 'victory', reason: 'economic_hegemony', tick: 28_460 }, summary };
  // Realms and regions: at war with the khanate, allied with the dynasty; one of our regions under siege.
  const term = (who, key, enabled = true) => ({ id: `terms/${who}/${key}`, kind: 'terms', label: key, enabled });
  const realms = { ...demos['demo-hegemony'], regions: demoRegions, actions: [term(2, 'peace'), term(2, 'vassal'), term(2, 'demand', false), term(2, 'yield')],
    diplomacy: { weariness: 34, power: 4_820, locked: false,
      seats: [{ playerId: 0, civ: '圣盾王国' }, { playerId: 1, civ: '玄曜皇朝' }, { playerId: 2, civ: '苍穹汗国' }],
      rivals: [{ playerId: 1, civId: 'xuanyao_dynasty', civ: '玄曜皇朝', relation: 'ally', weariness: 12, power: 3_900, defeated: false },
        { playerId: 2, civId: 'steppe_khanate', civ: '苍穹汗国', relation: 'war', weariness: 71, power: 5_310, defeated: false }],
      offers: [] } };
  demos['demo-realms'] = realms;
  // Limited war: the khanate sits on our gold field but has walked off, so it is coming home; we sit on
  // its pasture at half yield, and its riders are back to reclaim it. Fealty would sign the pasture over.
  const occupiedRegions = demoRegions.map(g => g.id === 'north_gold' ? { ...g, controllerPlayerId: 2, occupiedValuePermille: 500, capture: { playerId: 0, progressPermille: 340, contested: false } }
    : g.id === 'steppe_pasture' ? { ...g, controllerPlayerId: 0, occupiedValuePermille: 500, capture: { playerId: 2, progressPermille: 180, contested: false } }
    : g.id === 'capital' || g.id === 'jade_pass' ? { ...g, controllerPlayerId: g.ownerPlayerId } : g);
  demos['demo-occupied'] = { ...realms, regions: occupiedRegions };
  // Ages and mechanics: the khanate two thirds of the way to feudal on plunder and food, herds and a camp
  // on the move, the economy handed to the deputy; Aegis ready to advance on prosperity with a branch.
  demos['demo-steppe'] = { ...demos['demo-hegemony'], civId: 'steppe_khanate', delegation: { economy: true, military: false, diplomacy: false },
    mechanics: { plunderBalance: 820, pastures: [{ pastureId: 1, livestockCount: 9, capacity: 12 }, { pastureId: 2, livestockCount: 12, capacity: 12 }],
      ageProgress: { targetAge: 'feudal', current: 1_220, threshold: 1_800, sources: [{ kind: 'plunder', points: 820 }, { kind: 'food', points: 400 }] },
      packedBuildingCount: 2 } };
  // A camp on the move: the khan's tent as a cart, ready to unpack; then a camp coming down, and one going up.
  const caravanNames = { ...base.names, khan_ger_fort: '汗帐', stable: '马厩', ovoo_pasture: '敖包牧场', steppe_camp_wagon: '迁营车队' };
  demos['demo-caravan'] = { ...demos['demo-steppe'], names: caravanNames,
    selection: [{ entityId: 77, ownerId: 0, defId: 'steppe_camp_wagon', kind: 'unit', hpPermille: 820, camp: { phase: 'packed', permille: 1000, buildingDefId: 'khan_ger_fort' } }],
    inspect: { meleeArmor: 0, pierceArmor: 0, speedMilli: 65, task: 'move' }, productionQueue: [],
    actions: [act('target/unpack', 'target', '展开', null, 'U'), act('target/attack_move', 'target', '攻击移动', null, 'A')] };
  demos['demo-caravan-unpacking'] = { ...demos['demo-caravan'],
    selection: [{ ...demos['demo-caravan'].selection[0], camp: { phase: 'unpacking', permille: 640, buildingDefId: 'khan_ger_fort' } }],
    inspect: { meleeArmor: 0, pierceArmor: 0, speedMilli: 65, task: 'idle' }, actions: [] };
  demos['demo-caravan-packing'] = { ...demos['demo-caravan'],
    selection: [{ entityId: 78, ownerId: 0, defId: 'stable', kind: 'building', hpPermille: 1000, camp: { phase: 'packing', permille: 350, buildingDefId: 'stable' } }],
    inspect: { meleeArmor: 1, pierceArmor: 6 }, actions: [] };
  demos['demo-pasture'] = { ...demos['demo-caravan'],
    selection: [{ entityId: 79, ownerId: 0, defId: 'ovoo_pasture', kind: 'building', hpPermille: 1000 }], inspect: { meleeArmor: 1, pierceArmor: 6 },
    actions: [act('target/pack', 'target', '收拢成车队', null, 'P'), act('target/slaughter_1', 'target', '宰杀一头', null), act('target/slaughter_5', 'target', '宰杀五头', null, undefined, false)] };
  demos['demo-aegis-ready'] = { ...demos['demo-hegemony'], delegation: { economy: false, military: false, diplomacy: false }, age: 'feudal',
    mechanics: { plunderBalance: 0, pastures: [], packedBuildingCount: 0,
      ageProgress: { targetAge: 'castle', current: 2_400, threshold: 2_400, sources: [{ kind: 'prosperity', points: 2_400 }] },
      pendingAgeBranch: { targetAge: 'castle', choices: [{ id: 'knights', displayName: '骑士团' }, { id: 'monastic', displayName: '修道会' }] } } };
  Object.assign(demos, realmDemos(demos['demo-hegemony']));
  demos['demo-terms'] = { ...realms, regions: occupiedRegions, diplomacy: { ...realms.diplomacy, offers: [
    { id: 41, from: 2, civId: 'steppe_khanate', kind: 'vassalage', theyYield: false, cede: ['north_gold'], tribute: [{ regionId: 'ford', gold: 120, seconds: 60 }], ratePct: 15, expiresTick: 21_400 + 22 * 20 },
    { id: 40, from: 2, civId: 'steppe_khanate', kind: 'peace', theyYield: false, cede: ['ford'], expiresTick: 21_400 + 9 * 20 }] } };
  demos['demo-terms-favour'] = { ...realms, regions: occupiedRegions, diplomacy: { ...realms.diplomacy, offers: [
    { id: 52, from: 2, civId: 'steppe_khanate', kind: 'peace', theyYield: true, cede: ['steppe_pasture'], expiresTick: 21_400 + 27 * 20 }] } };
  // The archive: a quick save, two autosaves and two named saves; the list arrives after opening.
  const day = Date.parse('2026-12-04T09:00:00+08:00');
  const saves = [
    { slot: 'quick', name: '快速存档', savedAt: day + 5_400_000, tick: 21_400, mapName: '黑林', civs: ['aegis_kingdom', 'steppe_khanate'], autosave: false },
    { slot: 'auto-1', name: '自动存档', savedAt: day + 5_100_000, tick: 19_800, mapName: '黑林', civs: ['aegis_kingdom', 'steppe_khanate'], autosave: true },
    { slot: 'auto-2', name: '自动存档', savedAt: day + 4_500_000, tick: 13_800, mapName: '黑林', civs: ['aegis_kingdom', 'steppe_khanate'], autosave: true },
    { slot: 'manual-a1', name: '封建时代前的布局', savedAt: day + 2_700_000, tick: 9_200, mapName: '黑林', civs: ['aegis_kingdom', 'steppe_khanate'], autosave: false },
    { slot: 'manual-a0', name: '河口试打', savedAt: day - 86_400_000, tick: 74_600, mapName: '双河口', civs: ['aegis_kingdom', 'xuanyao_dynasty', 'steppe_khanate'], autosave: false },
  ];
  const civNames = { aegis_kingdom: '圣盾王国', steppe_khanate: '苍穹汗国', xuanyao_dynasty: '玄曜皇朝' };
  demos['demo-archive'] = { ...demos['demo-one'], tick: 21_400, speed: 1, paused: false };
  demos['demo-archive-load'] = demos['demo-archive'];
  demos['demo-archive-empty'] = demos['demo-archive'];
  const pick = () => {
    const name = location.hash.slice(1);
    render(demos[name] ?? demos['demo-one']);
    if (name === 'demo-menu') session.open.menu();
    if (name === 'demo-help') session.open.help();
    if (name.startsWith('demo-archive')) {
      session.open.archive(name === 'demo-archive-load' ? 'load' : 'save');
      render({ ...demos[name], paused: true, saves: name === 'demo-archive-empty' ? [] : saves, civNames });
    }
    if (name.startsWith('demo-hegemony') && name !== 'demo-hegemony-win') document.getElementById('hegemony-chip').click();
    if (name === 'demo-realms' || name === 'demo-occupied') document.getElementById('realms-chip').click();
    if (name === 'demo-steppe') mechanics.open.deputy();
    if (name === 'demo-aegis-ready') mechanics.open.ledger();
    if (name in realmDemos.names) realm.open();
  };
  addEventListener('hashchange', pick);
  pick();
  // A 96-tile demo chart: meadow and forest bands, a river, the home corner explored.
  const n = 96, terrain = [], elevation = [], fog = [];
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    const river = Math.abs(x - y - 8 + 6 * Math.sin(y / 9)) < 2.2;
    terrain.push(river ? 6 : (x * 3 + y * 5) % 23 < 6 ? 1 : (x + y) % 17 < 2 ? 2 : 0);
    elevation.push(Math.max(0, Math.min(35, Math.round(3 + 2 * Math.sin(x / 11) + 2 * Math.cos(y / 13)))).toString(36));
    const d = Math.hypot(x - 18, y - 20);
    fog.push(d < 13 ? 2 : d < 26 ? 1 : 0);
  }
  // Regions: each tile to its nearest capture point.
  const tiles = [];
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    let best = 0;
    demoRegions.forEach((g, i) => { if (Math.hypot(x - g.captureTile.x, y - g.captureTile.y) < Math.hypot(x - demoRegions[best].captureTile.x, y - demoRegions[best].captureTile.y)) best = i; });
    tiles.push(best.toString(36));
  }
  minimap.receive({ type: 'map', name: '', w: n, h: n, terrain: terrain.join(''), elevation: elevation.join(''), models: ['town_center', 'villager', 'gold_mine'],
    regions: tiles.join(''), regionIds: demoRegions.map(g => g.id) });
  minimap.receive({ type: 'chart', fog: fog.join(''), marks: [180, 200, 0, 20, 0, 160, 220, 0, 3, 1, 210, 180, 0, 3, 1], neutral: [240, 150, 0, 10, 2],
    memory: [], view: [100, 90, 300, 90, 330, 300, 70, 300] });
  minimap.setPlayer(0);
}
