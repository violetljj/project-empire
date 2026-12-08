// Design-review data for the civilisation ledger (realm.js): one mid-game state per civilisation pair
// member, using the desktop content's own rules. Opened in a plain browser at #demo-xuanyao and so on.

const ward = {
  gridSizeTiles: 12, snapStepTiles: 2, officialDefId: 'ward_official', taxIntervalTicks: 400, taxPerBuilding: 4, taxPerCombination: 12,
  combinations: [{ id: 'artisan_quarter', requiredTags: ['house', 'ward_workshop', 'market'], gatherBonusBps: 2500, productionBonusBps: 0 },
    { id: 'garrison_quarter', requiredTags: ['barracks', 'ward_drill', 'ward_arsenal'], gatherBonusBps: 0, productionBonusBps: 2000 }],
};
const combos = (artisan, garrison) => [
  { id: 'artisan_quarter', requiredTags: ['house', 'ward_workshop', 'market'], matchedTags: artisan },
  { id: 'garrison_quarter', requiredTags: ['barracks', 'ward_drill', 'ward_arsenal'], matchedTags: garrison }];

export function realmDemos(base) {
  const names = { ...base.names, spearman: '长枪兵', shield_swordsman: '盾剑兵', skirmisher: '散兵', scout_cavalry: '侦骑', heavy_crossbowman: '重弩手',
    battering_ram: '攻城槌', saga_champion: '萨迦勇士', militia: '民兵', archer: '弓手', hand_cannoneer_guard: '火铳卫兵' };
  const at = (pairs) => Object.fromEntries(pairs.map(([id, x, y]) => [id, [x, y]]));
  const demos = {
    'demo-xuanyao': { ...base, civId: 'xuanyao_dynasty', names,
      civMechanics: { ward, network: { buildingTags: ['wall', 'outpost', 'tower'], linkRadiusTiles: 8, sharedVision: true, visionPerNodeTiles: 1, tradeBonusPerNodeBps: 0 } },
      mechanics: { plunderBalance: 0, pastures: [], packedBuildingCount: 0,
        wards: [
          { tileX: 12, tileY: 12, buildingCount: 6, combinations: combos(['house', 'ward_workshop', 'market'], ['barracks']) },
          { tileX: 24, tileY: 12, buildingCount: 4, combinations: combos(['house', 'market'], []) },
          { tileX: 12, tileY: 24, buildingCount: 5, combinations: combos(['house'], ['barracks', 'ward_drill', 'ward_arsenal']) },
          { tileX: 24, tileY: 24, buildingCount: 2, combinations: combos(['house'], []) },
          { tileX: 36, tileY: 24, buildingCount: 1, combinations: combos([], ['barracks']) }],
        officials: [{ entityId: 301, targetEntityId: 12, taxCollected: 164 }, { entityId: 302, targetEntityId: null, taxCollected: 88 }],
        networks: [{ entityIds: [401, 402, 403, 404, 405] }, { entityIds: [410, 411] }] },
      places: at([[401, 30, 8], [410, 44, 30]]) },
    'demo-crescent': { ...base, civId: 'crescent_sultanate', names,
      civMechanics: { network: { buildingTags: ['market'], linkRadiusTiles: 18, sharedVision: false, visionPerNodeTiles: 0, tradeBonusPerNodeBps: 800 },
        mercenary: { marketDefId: 'market', refreshTicks: 1200, offerCount: 3, pool: [] } },
      mechanics: { plunderBalance: 0, pastures: [], packedBuildingCount: 0, networks: [{ entityIds: [501, 502, 503] }],
        mercenary: { round: 3, ticksUntilRefresh: 460, offers: [
          { id: 'pike_screen', goldCost: 135, units: [{ unitDefId: 'spearman', count: 3 }] },
          { id: 'caravan_escort', goldCost: 155, units: [{ unitDefId: 'shield_swordsman', count: 1 }, { unitDefId: 'skirmisher', count: 2 }] },
          { id: 'siege_escort', goldCost: 260, units: [{ unitDefId: 'battering_ram', count: 1 }, { unitDefId: 'shield_swordsman', count: 1 }] }] } },
      places: at([[501, 40, 22]]) },
    'demo-nordic': { ...base, civId: 'frostwolf_jarldom', names,
      civMechanics: { fame: { unitKillPoints: 10, buildingKillPoints: 20, raidPoints: 8, raidTargetTags: [], raidCooldownTicks: 300, heroDeedPoints: 12, heroDefId: 'saga_champion', heroFameCost: 22 },
        veterancy: { unitTags: ['unit'], assistWindowTicks: 200, thresholds: [1, 3, 6], rankNames: ['破浪者', '铁盾', '灰狼', '守炬人'] },
        landingBuff: { transportTags: ['longship'], unitTags: [], durationTicks: 200, moveSpeedPct: 25, attackSpeedPct: 20 } },
      mechanics: { plunderBalance: 0, pastures: [], packedBuildingCount: 0,
        ageProgress: { targetAge: 'castle', current: 31, threshold: 40, sources: [{ kind: 'fame', points: 31 }] },
        fame: { earned: 49, balance: 17, raidCount: 4, heroDeeds: 1 }, landingCount: 3, landingBuffs: [{ entityId: 610, remainingTicks: 120 }, { entityId: 611, remainingTicks: 120 }],
        veterans: [{ entityId: 601, participations: 7, rank: 3, name: '断桨者乌尔夫' }, { entityId: 602, participations: 4, rank: 2, name: '灰鬃' },
          { entityId: 603, participations: 3, rank: 2, name: null }, { entityId: 604, participations: 1, rank: 1, name: null },
          { entityId: 605, participations: 2, rank: 1, name: null }, { entityId: 606, participations: 0, rank: 0, name: null },
          { entityId: 607, participations: 0, rank: 0, name: null }, { entityId: 608, participations: 0, rank: 0, name: null }] },
      places: at([[601, 52, 40], [602, 50, 41]]) },
    'demo-solar': { ...base, civId: 'solaris_dominion', names,
      civMechanics: { capture: { hpThresholdBps: 2000 },
        solarCycle: { phases: [{ id: 'dawn', durationTicks: 600, tributeDurationBps: 10000 }, { id: 'noon', durationTicks: 600, tributeDurationBps: 7000 },
          { id: 'dusk', durationTicks: 600, tributeDurationBps: 11000 }, { id: 'night', durationTicks: 600, tributeDurationBps: 14000 }] },
        stagedBuilding: { buildingDefId: 'sun_pyramid', stages: [{ targetAge: 'feudal', resources: { food: 80, stone: 40 }, captives: 1 },
          { targetAge: 'castle', resources: { food: 160, gold: 70, stone: 80 }, captives: 1 }, { targetAge: 'imperial', resources: { food: 240, gold: 120, stone: 120 }, captives: 2 }] } },
      mechanics: { plunderBalance: 0, pastures: [], packedBuildingCount: 0, solarPhase: { id: 'noon', remainingTicks: 220 },
        temples: [{ entityId: 701, level: 1, targetAge: 'castle', remainingTicks: 310 }],
        captives: [{ entityId: 710, formerOwnerId: 1, status: 'held', buildingId: 701 }, { entityId: 711, formerOwnerId: 1, status: 'escorting', targetEntityId: 701 }],
        captureTotals: { captured: 6, delivered: 3, rescued: 1, redeemed: 1, laborers: 1 } },
      places: at([[701, 20, 22]]) },
    'demo-aurelian': { ...base, civId: 'aurelian_empire', names,
      civMechanics: { subvert: { baseGold: 50, goldPerUnit: 15, valueBps: 3500, diplomaticGold: 420, truceTicks: 600 },
        district: { buildingDefIds: ['theme_barracks'], unitDefId: 'militia', unitCount: 4, radiusTiles: 8, costBps: 5000, outsideAttackBps: 5000 },
        fortification: { buildingTags: ['wall', 'gate', 'tower'], hpPctPerAge: 15, armorPerAge: 1 },
        network: { buildingTags: ['cistern'], linkRadiusTiles: 9, sharedVision: false, visionPerNodeTiles: 0, tradeBonusPerNodeBps: 0, serviceRadiusTiles: 6, repairHpPerSecond: 1, trainingRefundBps: 1000 } },
      mechanics: { plunderBalance: 0, pastures: [], packedBuildingCount: 0, fortificationTier: 2, districtLevies: 4,
        subvert: { uses: 3, defections: 2, truces: 1, quotes: [{ mode: 'defect', targetEntityId: 90, goldCost: 185 }, { mode: 'truce', targetPlayerId: 1, goldCost: 420 }, { mode: 'recruit_building', targetEntityId: 95, goldCost: 240 }] },
        districts: [{ entityId: 801, radiusTiles: 8, entityIds: [811, 812, 813, 814], unitDefId: 'militia', cost: { food: 60, gold: 20 } },
          { entityId: 802, radiusTiles: 8, entityIds: [], unitDefId: 'militia', cost: { food: 60, gold: 20 } }],
        networks: [{ entityIds: [820, 821] }] },
      places: at([[801, 26, 30], [802, 40, 18], [820, 22, 24]]) },
    'demo-ironforge': { ...base, civId: 'ironforge_guild', names,
      civMechanics: { refit: { armoryDefId: 'guild_armory', recipes: [{ fromDefId: 'militia', toDefId: 'shield_swordsman', arms: 2, resources: { food: 15, gold: 15 } },
        { fromDefId: 'archer', toDefId: 'hand_cannoneer_guard', arms: 3, resources: { wood: 20, gold: 25 } }] } },
      mechanics: { plunderBalance: 0, pastures: [], packedBuildingCount: 0,
        ageProgress: { targetAge: 'castle', current: 4, threshold: 6, sources: [{ kind: 'patent', points: 4 }] },
        chain: { arms: 14, produced: 30, delivered: 26, spent: 12, refitted: 3, foundries: [
          { entityId: 901, ore: 3, arms: 2, progressTicks: 120, status: 'smelting', connectedArmory: true },
          { entityId: 902, ore: 0, arms: 0, progressTicks: 0, status: 'waiting_ore', connectedArmory: false }] },
        rails: [{ buildingId: 910, entityId: 920, entityIds: [920], status: 'to_foundry', cargo: 6 }, { buildingId: 911, entityId: null, entityIds: [], status: 'no_cart', cargo: 0 }],
        patents: { earned: 12, balance: 4, researched: 3 }, refits: [{ entityId: 930, buildingId: 940, toDefId: 'shield_swordsman', arms: 2, resources: { food: 15, gold: 15 } }] },
      places: at([[901, 30, 30], [902, 34, 28], [910, 40, 40], [911, 44, 22]]) },
  };
  // The advisor reads the civilisation's line only under the resident-city rules.
  for (const demo of Object.values(demos)) Object.assign(demo, { prosperity: 640, needGaps: [{ need: 'market', houses: 2 }], residentCounts: { working: 14, hauling: 3, idle: 1, drafted: 0, sheltered: 0 } });
  return demos;
}
realmDemos.names = { 'demo-xuanyao': 1, 'demo-crescent': 1, 'demo-nordic': 1, 'demo-solar': 1, 'demo-aurelian': 1, 'demo-ironforge': 1 };
