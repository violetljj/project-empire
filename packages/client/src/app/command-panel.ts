import { AGE_ORDER, MILLI_TILE, SIM_TPS, type CivilizationDef, type CombatStance, type EntityRenderState, type PlayerHudState, type TechDef, type Vec2i } from '@empire/contracts';
import { ageAdvanceIssue, openAgeBranchModal } from '../ui/age-branch-modal.js';
import { summarizeBuildingAura } from '../ui/campaign-heraldry.js';
import { hudIcon, type HudIconKey } from '../ui/svg-icons.js';
import { bindProductionIconFallback } from '../ui/production-icon.js';
import { clearCommandTiles, syncCommandStates, canAfford, formatCostHtml, COST_GLYPHS, type CommandButton } from './command-card.js';
import { exclusiveChoices, exclusiveLock } from '../ui/exclusive-research.js';
import { appendTradeCargo } from './trade-cargo.js';
import { uniqueBuildingsOf, uniqueUnitsOf } from '../civ-roster.js';
import { resetTrainingOrders, trainUnits } from './training-orders.js';
import { cancelWallConstruction } from './battlefield-orders.js';
import { BUILD_TABS, type BuildTab, canAttackGround, canBuildWith, game, getMarketFeePercent, registry, sendCommand, setAttackMoveMode, setAttackOrder, setFlareMode, showToast, sound } from './game-state.js';

const vilBuildTabsEl = document.getElementById('vil-build-tabs')!;
const cmdStopBtn = document.getElementById('btn-cmd-stop') as HTMLButtonElement | null;
const cmdGridEl = document.getElementById('command-grid')!;
const tacticalTabsEl = document.getElementById('tactical-tabs')!;
const commandPanelEl = document.getElementById('command-panel')!;
const commandTitleEl = document.getElementById('command-title')!;
const ordersDockEl = document.getElementById('orders-dock')!;
const futureButton = document.getElementById('cmd-future') as HTMLButtonElement;
let activeStopHandler: (() => void) | null = null;
let disclosureContext = '';
let patrolUnits: number[] | null = null;
let armedDemolishKey = '';
let armedDemolishUntil = 0;

bindProductionIconFallback(cmdGridEl);
function showTacticalPage(): void {
  if (tacticalTabsEl.dataset.paged !== 'true') return;
  for (const tile of cmdGridEl.querySelectorAll<HTMLElement>('.cmd-btn')) tile.hidden = tile.classList.contains('other-tactical-group');
  for (const tab of tacticalTabsEl.querySelectorAll('button')) tab.classList.toggle('active', tab.getAttribute('aria-pressed') === 'true');
}
tacticalTabsEl.addEventListener('click', showTacticalPage);
futureButton.addEventListener('click', () => {
  futureButton.setAttribute('aria-expanded', String(futureButton.getAttribute('aria-expanded') !== 'true'));
});

type AddButton = (button: CommandButton) => void;

export const activeCommandHotkeys = new Map<string, (shiftKey?: boolean) => void>();
const uniqueTechIds = new Set([...registry.civilizations.values()].flatMap(civ => civ.uniqueTechIds));
const uniqueUnitIds = new Set([...registry.civilizations.values()].flatMap(uniqueUnitsOf));
const uniqueBuildingIds = new Set([...registry.civilizations.values()].flatMap(uniqueBuildingsOf));
const buildMenu: Record<BuildTab, string[]> = {
  eco: ['house', 'farm', 'lumber_camp', 'mill', 'granary', 'mining_camp', 'dock', 'market', 'town_center', 'treasury_vault'],
  tech: ['blacksmith', 'guild_hall', 'university', 'monastery', 'wonder'],
  mil: ['barracks', 'archery_range', 'stable', 'siege_workshop', 'arsenal', 'war_camp'],
  def: ['outpost', 'field_stakes', 'palisade_wall', 'palisade_gate', 'watch_tower', 'stone_wall', 'stone_gate', 'harbor_fort', 'keep_tower', 'castle', 'stone_bastion'],
};
const categoryTags: Record<BuildTab, string[]> = { eco: ['economic'], tech: ['tech', 'religious'], mil: ['military'], def: ['defense'] };
const fieldBuildings = ['field_stakes', 'barracks', 'watch_tower', 'outpost'];
let lastStateKey = '';

export function invalidateCommands(): void {
  lastStateKey = '';
}

export function resetCommandPanel(): void {
  resetTrainingOrders();
  clearCommandSelection();
}

export function clearCommandSelection(): void {
  if (patrolUnits && game.attackMoveMode) setAttackMoveMode(false);
  patrolUnits = null;
  if (game.attackOrder === 'land_transport' || game.attackOrder === 'set_rally') setAttackOrder(null);
  commandPanelEl.hidden = true;
  vilBuildTabsEl.classList.add('hidden');
  cmdStopBtn?.classList.add('hidden');
  activeStopHandler = null;
  cmdGridEl.innerHTML = '';
  activeCommandHotkeys.clear();
  clearCommandTiles();
  ordersDockEl.classList.remove('production-orders');
  disclosureContext = '';
  lastStateKey = 'empty';
}

const DAMAGE_ZH: Record<string,string> = { melee: '近战', pierce: '穿刺', siege: '攻城', building: '建筑' };

export function mountBuildTabs(): void {
  const icons: Record<BuildTab, HudIconKey> = { eco: 'ecoTab', tech: 'techTab', mil: 'milTab', def: 'shield' };
  for (const btn of vilBuildTabsEl.querySelectorAll<HTMLButtonElement>('[data-tab]')) {
    btn.innerHTML = `${hudIcon(icons[btn.dataset.tab as BuildTab])}<span>${btn.textContent}</span>`;
  }
  if (cmdStopBtn) {
    cmdStopBtn.innerHTML = `${hudIcon('stopTab')}<span>停止</span>`;
    cmdStopBtn.addEventListener('click', () => activeStopHandler?.());
  }
}

function setBuildTab(tab: BuildTab, updateHud: () => void): void {
  game.villagerBuildTab = tab;
  game.pendingBuildDefId = null;
  game.world?.updateBuildGhost(0, 0, 2, 2, false);
  invalidateCommands();
  updateHud();
}

export function bindBuildTabs(updateHud: () => void): void {
  vilBuildTabsEl.querySelectorAll<HTMLButtonElement>('.cmd-seg-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      const tab = btn.dataset.tab as BuildTab | undefined;
      if (!tab || tab === game.villagerBuildTab) return;
      setBuildTab(tab, updateHud);
    });
  });
}

function addTrainingCommands(producers: EntityRenderState[], p0: PlayerHudState, civ: CivilizationDef, addBtn: AddButton): void {
  const facilities = [...new Set(producers.map(p => p.defId))].map(id => registry.getEntity(id));
  const [first] = facilities;
  if (!first) return;
  const listed = first.production?.trainableIds ?? [];
  const trainableIds = first.tags.includes('castle') && !listed.includes(civ.uniqueUnitId) ? [civ.uniqueUnitId, ...listed] : listed;
  const dock = facilities.every(b => b.tags.includes('dock'));
  const ownUnits = uniqueUnitsOf(civ);
  const age = AGE_ORDER.indexOf(p0.age);
  const researched = new Set(p0.researchedTechIds), branches = new Set(Object.values(p0.chosenAgeBranches ?? {}));
  const queued = new Map<string, number>();
  for (const producer of producers) {
    for (const item of producer.productionQueue ?? []) {
      if (item.kind === 'unit') queued.set(item.id, (queued.get(item.id) ?? 0) + 1);
    }
  }
  for (const uId of trainableIds) {
    if (civ.disabledEntityIds.includes(uId)) continue;
    const ownUnique = ownUnits.includes(uId);
    if (!ownUnique && uniqueUnitIds.has(uId)) continue;
    if (!facilities.every(b => b.production?.trainableIds.includes(uId) || (b.tags.includes('castle') && uId === civ.uniqueUnitId))) continue;
    const uDef = registry.resolveEntityDef(uId, p0.civId, p0.age, researched, branches, p0.economicPolicyId, p0.doctrineId);
    const early = age >= AGE_ORDER.indexOf('castle') && facilities.every(b => b.tags.includes('unique_building') && b.production?.trainableIds.includes(uId));
    const locked = AGE_ORDER.indexOf(uDef.age) > age && !early;
    if (locked && !dock) continue;
    const w = uDef.combat?.weapons[0];
    const attack = w
      ? Object.entries(w.damageByClass).map(([k, v]) => `${DAMAGE_ZH[k] ?? k} ${v}`).join(' / ')
      : '—';
    const stats = [
      ['生命', String(uDef.health?.maxHp ?? 0)],
      ['护甲', `${uDef.health?.armorByClass.melee ?? 0} / ${uDef.health?.armorByClass.pierce ?? 0}`],
      ['攻击', attack],
    ];
    addBtn({
      title: `训练 ${uDef.displayName}`,
      trainingNote: `基础用时 ${Math.ceil(uDef.trainTicks / SIM_TPS)} 秒 · 人口 ${uDef.populationCost}`,
      costHtml: formatCostHtml(uDef.cost, p0.resources),
      affordable: canAfford(p0.resources, uDef.cost),
      subject: { kind: 'unit', id: uId },
      badge: producers.length > 1 ? queued.get(uId) : undefined,
      unique: ownUnique,
      disabled: locked,
      requiredAge: locked ? registry.getAge(uDef.age).displayName : undefined,
      tooltipHtml: `<strong>${uDef.displayName}</strong>${ownUnique ? ' <span class="hl-purple">文明专属</span>' : ''}
        <div class="tip-stats">${stats.map(([k, v]) => `<span><small>${k}</small>${v}</span>`).join('')}</div>
        <div class="tip-desc">按住 Shift 一次训练 5 名。</div>`,
      onClick: shift => trainUnits(producers, p0, uDef, shift ? 5 : 1),
    });
  }
}

function addResearchCommands(first: EntityRenderState, p0: PlayerHudState, civ: CivilizationDef, addBtn: AddButton, choices: ReadonlyMap<string, TechDef>, ageIssue?: string): void {
  const bDef = registry.getEntity(first.defId), dock = bDef.tags.includes('dock');
  const researched = new Set(p0.researchedTechIds);
  const queuedTechs = new Set(first.productionQueue?.filter(job => job.kind === 'tech').map(job => job.id));
  // Research discounts depend on the player's current age, including for earlier techs.
  let researchCostMilli = 1000;
  for (const hook of civ.hooks) {
    const factor = hook.params[p0.age];
    if (hook.event === 'onAgeUp' && typeof factor === 'number') {
      researchCostMilli = Math.trunc(researchCostMilli * Math.round(factor * 1000) / 1000);
    }
  }
  for (const tDef of registry.techs.values()) {
    const techId = tDef.id;
    const ownUnique = civ.uniqueTechIds.includes(techId);
    if (!tDef.researchedAtIds.includes(first.defId) && !bDef.production?.researchableIds.includes(techId) &&
      !(ownUnique && bDef.tags.includes('castle'))) continue;
    if (uniqueTechIds.has(techId) && !ownUnique) continue;
    if (civ.disabledTechIds.includes(techId) || (researched.has(techId) && !tDef.exclusiveGroup && !dock)) continue;
    if (tDef.displayNameOverrides && Object.keys(tDef.displayNameOverrides).every(id => civ.disabledEntityIds.includes(id))) continue;
    const ageLocked = AGE_ORDER.indexOf(tDef.age) > AGE_ORDER.indexOf(p0.age);
    const prerequisite = tDef.requiresTechIds.find(req => !researched.has(req));
    if ((ageLocked || prerequisite) && !dock) continue;
    const cost = { ...tDef.cost };
    for (const [resource] of COST_GLYPHS) cost[resource] = Math.floor(cost[resource] * researchCostMilli / 1000);
    const lock = exclusiveLock(tDef, choices, p0.researchedTechIds);
    const reserved = tDef.exclusiveGroup && choices.get(tDef.exclusiveGroup)?.id === techId;
    const researchState = lock ? '已互斥' : researched.has(techId) ? '已研发' : reserved || queuedTechs.has(techId) ? '已排入研发' : undefined;
    const requiredAge = !researchState && ageLocked ? registry.getAge(tDef.age).displayName : undefined;
    const status = researchState ?? (!requiredAge && prerequisite ? '需前置' : undefined);
    const prereqDesc = !requiredAge && prerequisite ? `前置科技：${registry.getTech(prerequisite).displayName}。` : '';
    addBtn({
      title: `研发 ${tDef.displayName}`,
      shortTitle: tDef.exclusiveGroup ? tDef.displayName.replace(/^专精\s*·\s*/, '') : undefined,
      costHtml: formatCostHtml(cost, p0.resources),
      affordable: canAfford(p0.resources, cost),
      subject: { kind: 'tech', id: techId },
      specialization: !!tDef.exclusiveGroup, disabled: !!(requiredAge || status), requiredAge, status, reason: lock || prereqDesc || undefined,
      tooltipHtml: `<strong>${tDef.displayName}</strong><div class="tip-desc">${lock || `${prereqDesc}${tDef.description}`}</div>`,
      onClick: () => {
        sound.playSelectBuilding(first.defId, bDef?.tags);
        sendCommand({ type: 'research', playerId: p0.playerId, buildingId: first.id, techId });
      },
    });
  }

  if (bDef?.production?.canAdvanceAge) {
    const nextAgeIdx = AGE_ORDER.indexOf(p0.age) + 1;
    const nextAge = AGE_ORDER[nextAgeIdx];
    if (nextAge) {
      const ageDef = registry.ages.get(nextAge);
      if (ageDef) {
        let shortAgeStatus: string | undefined;
        if (ageIssue && ageIssue !== '晋升资源不足') {
          const bldMatch = ageIssue.match(/需要 (\d+) 座.+（已建 (\d+) 座）/);
          shortAgeStatus = bldMatch ? `建筑 ${bldMatch[2]}/${bldMatch[1]}`
            : ageIssue === '正在晋升时代' ? '晋升中' : '暂不可升';
        }
        addBtn({
          title: `升至${ageDef.displayName}`,
          costHtml: formatCostHtml(ageDef.advanceCost, p0.resources),
          affordable: canAfford(p0.resources, ageDef.advanceCost),
          status: shortAgeStatus,
          reason: ageIssue,
          disabled: !!ageIssue,
          subject: { kind: 'age', id: nextAge },
          tooltipHtml: `<strong>晋升 ${ageDef.displayName}</strong><div class="tip-desc">${ageIssue && ageIssue !== '晋升资源不足' ? `${ageIssue}。` : ''}解锁全新建筑、精锐兵种、高阶科技与双路线战略抉择。</div>`,
          onClick: () => {
            sound.playSelectBuilding(first.defId, bDef?.tags);
            openAgeBranchModal(first.id, nextAge);
          },
        });
      }
    }
  }
}

function addBuildCommands(
  buildables: readonly string[],
  p0: PlayerHudState,
  civ: CivilizationDef,
  addBtn: AddButton,
  updateHud: () => void,
): void {
  const researched = new Set(p0.researchedTechIds), branches = new Set(Object.values(p0.chosenAgeBranches ?? {}));
  const ownBuildings = uniqueBuildingsOf(civ);
  const options = buildables.filter(id => registry.entities.has(id) && !civ.disabledEntityIds.includes(id))
    .filter(id => ownBuildings.includes(id) || !uniqueBuildingIds.has(id))
    .map(id => registry.resolveEntityDef(id, p0.civId, p0.age, researched, branches));
  const requiredAge = (def: typeof options[number]) => def.id === 'town_center' ? 'castle' : def.age;
  const age = AGE_ORDER.indexOf(p0.age);
  const rank = (def: typeof options[number]) => AGE_ORDER.indexOf(requiredAge(def)) > age
    ? 2 + AGE_ORDER.indexOf(requiredAge(def)) : ownBuildings.includes(def.id) ? 0 : 1;
  for (const bDef of options.sort((a,b) => rank(a) - rank(b))) {
    const bId = bDef.id;
    const unique = ownBuildings.includes(bId);
    const locked = AGE_ORDER.indexOf(requiredAge(bDef)) > age;
    addBtn({
      title: bDef.displayName,
      costHtml: formatCostHtml(bDef.cost, p0.resources),
      affordable: canAfford(p0.resources, bDef.cost),
      active: game.pendingBuildDefId === bId,
      unique, disabled: locked,
      requiredAge: locked ? registry.getAge(requiredAge(bDef)).displayName : undefined,
      subject: { kind: 'building', id: bId },
      tooltipHtml: `<strong>建造 ${bDef.displayName}</strong>${unique ? ' <span class="hl-purple">文明专属建筑</span>' : ''}
        <div class="tip-desc">占地 ${bDef.footprint.tilesX ?? 2}×${bDef.footprint.tilesY ?? 2} · 生命 ${bDef.health?.maxHp ?? 0}${bDef.populationProvided ? ` · 人口上限 +${bDef.populationProvided}` : ''}</div>
        ${bDef.tags.includes('stakes') ? '<div class="tip-desc">村民与步兵均可部署，用于减缓并伤害接近的敌方骑兵。</div>' : ''}
        ${bDef.buildingAura ? `<div class="tip-desc">${summarizeBuildingAura(bDef.buildingAura, registry)}</div>` : ''}`,
      onClick: () => {
        setFlareMode(false);
        setAttackMoveMode(false);
        game.pendingBuildDefId = game.pendingBuildDefId === bId ? null : bId;
        invalidateCommands();
        if (game.pendingBuildDefId) {
          showToast(bDef.footprint.placementRule === 'coastal' ? '沿海岸放置码头，并朝向深水航道' :
            bDef.footprint.placementRule === 'shore_land' ? '在距水两格内的陆地放置海防炮台' : bDef.tags.some(tag => tag === 'wall' || tag === 'stakes')
            ? `按住左键拖出${bDef.displayName}，松开建造，最多 20 格`
            : `左键放置【${bDef.displayName}】，按住 Shift 可连续摆放`);
        }
        updateHud();
      },
    });
  }
}

function addVillagerCommands(sel: EntityRenderState[], p0: PlayerHudState, civ: CivilizationDef, addBtn: AddButton, updateHud: () => void): void {
  const tab = game.villagerBuildTab;
  const uniques = uniqueBuildingsOf(civ).filter(id => {
    const def = registry.entities.get(id);
    if (!def) return false;
    const tabs = BUILD_TABS.filter(t => categoryTags[t].some(tag => def.tags.includes(tag)));
    return tabs.length ? tabs.includes(tab) : tab === 'eco';
  });
  addBuildCommands([...new Set([...uniques, ...buildMenu[tab]])], p0, civ, addBtn, updateHud);
  const stopAction = () => {
    const entityIds = sel.map(e => e.id);
    cancelWallConstruction(entityIds);
    sendCommand({ type: 'stop', playerId: game.localPlayerId, entityIds });
    if (cmdStopBtn) {
      cmdStopBtn.classList.remove('flash');
      void cmdStopBtn.offsetWidth;
      cmdStopBtn.classList.add('flash');
    }
  };
  activeStopHandler = stopAction;
}

function addCivicCommands(building: EntityRenderState, p0: PlayerHudState, add: AddButton): void {
  const def = registry.getEntity(building.defId);
  if (def.id === 'stone_wall' && building.garrisonCount) {
    add({ title: '撤离城墙', status: `${building.garrisonCount} 人下墙`, costHtml: `城垛上的 ${building.garrisonCount} 名弓手下墙`, fallbackIconKey: 'shield',
      onClick: () => sendCommand({ type: 'ungarrison', playerId: p0.playerId, buildingId: building.id }) });
  }
  if (def.tags.includes('town_center')) {
    add({ id: 'town-bell', title: building.townBellActive ? '解除复工' : '警钟避难', active: !!building.townBellActive,
      status: building.townBellActive ? '避难中' : '召回村民',
      costHtml: '召集附近村民在城镇中心避难，解除后恢复原工作', fallbackIconKey: 'idle',
      onClick: () => {
        sendCommand({ type: 'town_bell', playerId: game.localPlayerId, buildingId: building.id, ring: !building.townBellActive });
        sound.playTownBell();
      },
    });
  }
  if (def.resourceNode?.isFarm || ['mill', 'granary', 'ovoo_pasture'].includes(def.id)) {
    add({ title: '农田自动续耕', active: !!p0.autoReseedFarms, fallbackIconKey: 'food',
      status: p0.autoReseedFarms ? '已开启' : '未开启',
      costHtml: p0.autoReseedFarms ? '已开启，点击关闭' : '耗尽时按农田造价扣木续种，点击开启',
      onClick: () => sendCommand({ type: 'toggle_auto_reseed', playerId: game.localPlayerId, enabled: !p0.autoReseedFarms }),
    });
  }
  if (def.footprint.isGate) {
    add({ id: 'gate-lock', title: building.gateLocked ? '解锁城门' : '锁定城门', active: !!building.gateLocked,
      status: building.gateLocked ? '已锁定' : '可通行',
      fallbackIconKey: 'shield', costHtml: building.gateLocked ? '恢复友军通行' : '关门并禁止所有地面单位通行',
      onClick: () => {
        sendCommand({ type: 'toggle_gate_lock', playerId: game.localPlayerId, buildingId: building.id, locked: !building.gateLocked });
        sound.playGateToggle();
      },
    });
  }
  const prices = game.latestSnapshot?.marketPrices;
  if (!def.tags.includes('market') || !prices) return;
  const fee = getMarketFeePercent(p0);
  for (const [resource, glyph] of COST_GLYPHS) {
    if (resource === 'gold') continue;
    for (const action of ['buy', 'sell'] as const) {
      const buying = action === 'buy';
      const gold = buying ? prices[resource] : Math.floor(prices[resource] * (100 - fee) / 100);
      const affordable = buying ? p0.resources.gold >= gold : p0.resources[resource] >= 100;
      const label = `${buying ? '买' : '卖'}100${glyph}`;
      add({ title: `${label}（${gold}金）`, shortTitle: label, affordable, fallbackIconKey: resource,
        costHtml: `<span class="cost-item" data-resource="gold">${gold}<i class="r-gold">金</i></span>`,
        costLabel: buying ? '支付' : `实收 · 费率 ${fee}%`,
        onClick: () => {
          if (!affordable) { sound.playError(); showToast('库存不足，无法完成这笔交易', 'warn'); return; }
          sendCommand({ type: 'market_trade', playerId: game.localPlayerId, action, resource, amount: 100 });
          sound.playTributeCoins();
        },
      });
    }
  }
}

const turretQueueId = (id: string) => `turret:${id}`;

function addTurretCommands(building: EntityRenderState, player: PlayerHudState, add: AddButton): void {
  const tags = registry.getEntity(building.defId).tags;
  const installed = building.turretUpgrade;
  const pending = building.pendingTurretUpgrade;
  const chosen = pending ?? installed;
  const age = AGE_ORDER.indexOf(player.age);
  for (const turret of registry.turretUpgrades.values()) {
    if (chosen ? turret.id !== chosen : !turret.applicableTags.some(tag => tags.includes(tag))) continue;
    const unlocked = age >= AGE_ORDER.indexOf(turret.minAge);
    const ageName = registry.getAge(turret.minAge).displayName;
    const affordable = canAfford(player.resources, turret.cost);
    const costNote = COST_GLYPHS.filter(([kind]) => turret.cost[kind] > 0)
      .map(([kind, glyph]) => `${turret.cost[kind]}${glyph}`).join(' / ');
    const reason = !unlocked ? `${ageName}解锁 · ${costNote}` : !affordable ? `资源不足 · ${costNote}` : undefined;
    add({
      id: turretQueueId(turret.id), title: chosen ? turret.displayName : `安装 ${turret.displayName}`,
      shortTitle: turret.displayName,
      subject: { kind: 'turret', id: turret.id },
      costHtml: formatCostHtml(turret.cost, player.resources),
      affordable: chosen ? undefined : affordable,
      active: chosen ? true : undefined,
      disabled: !!chosen || !unlocked || !affordable,
      status: pending ? '安装中' : installed ? '已安装' : undefined,
      requiredAge: !chosen && !unlocked ? ageName : undefined,
      reason: chosen ? undefined : reason,
      tooltipHtml: `<strong>${turret.displayName}</strong><div class="tip-desc">${turret.description}</div>
        <div class="tip-desc">${ageName}解锁 · 每座建筑限装一项 · ${Math.ceil(turret.researchTicks / SIM_TPS)} 秒</div>`,
      onClick: () => sendCommand({ type: 'upgrade_turret', playerId: player.playerId, buildingId: building.id, turretId: turret.id }),
    });
  }
}

const stances = [
  { id: 'aggressive', name: '主动进攻', icon: 'sword', hint: '主动接敌并追击' },
  { id: 'defensive', name: '防御反击', icon: 'shield', hint: '警戒附近敌人，接敌反击' },
  { id: 'stand_ground', name: '坚守阵地', icon: 'formationBox', hint: '在射程内攻击，不主动追击' },
  { id: 'no_attack', name: '按兵不动', icon: 'pause', hint: '不主动寻找新目标' },
] as const satisfies readonly { id: CombatStance; name: string; icon: HudIconKey; hint: string }[];

function isArmedUnit(e: EntityRenderState): boolean {
  return e.ownerId === game.localPlayerId && e.kind === 'unit' && e.hp > 0 && e.action !== 'dead' &&
    !!registry.getEntity(e.defId).combat?.weapons.length;
}

export function pickingPatrol(): boolean { return !!patrolUnits && game.attackMoveMode; }

export function commitPatrol(target: Vec2i | null): boolean {
  if (!pickingPatrol()) return false;
  const snap = game.latestSnapshot;
  if (!snap || game.readOnly || game.matchEnded || snap.viewerPlayerId !== game.localPlayerId) return true;
  if (!target || target.x < 0 || target.y < 0 || target.x >= snap.mapWidth * MILLI_TILE || target.y >= snap.mapHeight * MILLI_TILE) {
    showToast('请在地图内指定巡逻折返点');
    return true;
  }
  const members = new Set(patrolUnits);
  const units = snap.entities.filter(e => members.has(e.id) && game.selectedIds.has(e.id) && isArmedUnit(e));
  if (units.length) {
    const home = { x: 0, y: 0 };
    for (const unit of units) { home.x += unit.x; home.y += unit.y; }
    home.x = Math.round(home.x / units.length);
    home.y = Math.round(home.y / units.length);
    const order = { type: 'attack_move', playerId: game.localPlayerId, entityIds: units.map(e => e.id) } as const;
    cancelWallConstruction(order.entityIds);
    sendCommand({ ...order, target });
    sendCommand({ ...order, target: home, queued: true });
    game.world?.spawnOrderPulse(target.x / MILLI_TILE, target.y / MILLI_TILE, 0xefc46e);
  }
  patrolUnits = null;
  setAttackMoveMode(false);
  return true;
}

function addCombatOrders(sel: EntityRenderState[], add: AddButton, updateHud: () => void): void {
  const units = sel.filter(isArmedUnit);
  if (!units.length || game.readOnly || game.matchEnded) return;
  const stance = units[0]!.stance ?? 'aggressive';
  const mixed = units.some(e => (e.stance ?? 'aggressive') !== stance);
  const index = stances.findIndex(option => option.id === stance);
  const current = stances[index]!;
  const next = stances[mixed ? 0 : (index + 1) % stances.length]!;
  const label = mixed ? '混合姿态' : current.name;
  add({ id: 'combat-stance', group: '部队阵形', title: '战斗姿态 · ' + label, shortTitle: label,
    active: !mixed, fallbackIconKey: mixed ? 'shield' : current.icon, costHtml: '点击切换为' + next.name,
    tooltipHtml: '<strong>战斗姿态 · ' + label + '</strong>' +
      stances.map(s => `<div class="tip-desc">${s.name} · ${s.hint}</div>`).join(''),
    onClick: () => sendCommand({ type: 'set_stance', playerId: game.localPlayerId,
      entityIds: units.map(e => e.id), stance: next.id, queued: true }),
  });
  if (!units.some(e => !!registry.getEntity(e.defId).locomotion)) return;
  add({ id: 'patrol', group: '部队阵形', title: '巡逻往返', explicitKey: 'P', fallbackIconKey: 'compass',
    active: pickingPatrol(), costHtml: '左键指定折返点，沿途接敌，返回当前集结位置后结束。右键或 Esc 取消。',
    onClick: () => {
      patrolUnits = pickingPatrol() ? null : units.filter(e => !!registry.getEntity(e.defId).locomotion).map(e => e.id);
      setAttackMoveMode(!!patrolUnits);
      if (patrolUnits) showToast('左键指定巡逻折返点，往返一轮；右键或 Esc 取消');
      invalidateCommands();
      updateHud();
    },
  });
}

function addTacticalCommands(sel: EntityRenderState[], addBtn: AddButton, updateHud: () => void): void {
  addBtn({
    title: '攻击移动',
    status: game.attackMoveMode && !pickingPatrol() ? '选择落点' : undefined,
    costHtml: '沿途自动接敌',
    active: game.attackMoveMode && !pickingPatrol(),
    explicitKey: 'A',
    fallbackIconKey: 'attackMove',
    onClick: () => {
      setAttackMoveMode(!game.attackMoveMode || pickingPatrol());
      patrolUnits = null;
      invalidateCommands();
      if (game.attackMoveMode) showToast('左键指定进攻目标，或右键拖动展开阵线；右键点按取消');
      updateHud();
    },
  });
  addBtn({
    title: '停止待命',
    costHtml: '取消当前指令，在原地警戒',
    explicitKey: 'S',
    fallbackIconKey: 'stop',
    onClick: () => sendCommand({ type: 'stop', playerId: game.localPlayerId, entityIds: sel.map((e) => e.id) }),
  });
  for (const [formation,title,description,key,icon] of [
    ['box','方阵队形','前排护盾，后排弓手','Q','formationBox'],
    ['staggered','散阵躲避','分散站位，减少溅射伤害','W','formationStaggered'],
    ['flank','分翼包抄','从两翼夹击敌阵','E','formationFlank'],
  ] as const) {
    addBtn({ title,costHtml: description,explicitKey: key,fallbackIconKey: icon,group: '部队阵形',
      onClick: () => {
        sendCommand({ type: 'set_formation',playerId: game.localPlayerId,entityIds: sel.map(e=>e.id),formation });
        showToast('已切换为【'+title+'】');
      } });
  }
  addCombatOrders(sel, addBtn, updateHud);
}

const seconds = (ticks = 0) => Math.ceil(ticks / SIM_TPS);

type AbilityButton = CommandButton & { explicitKey: string };

function abilityButtons(selection: EntityRenderState[], playerId: number): AbilityButton[] {
  const buttons: AbilityButton[] = [];
  for (const ability of registry.abilities.values()) {
    const units = selection.filter(e => e.kind === 'unit' && e.ownerId === playerId && e.action !== 'dead' &&
      (ability.appliesToDefIds.includes(e.defId) || registry.getEntity(e.defId).tags.some(tag => ability.appliesToTags.includes(tag))));
    if (!units.length) continue;
    const ready = units.filter(e => !e.activeAbility?.remainingTicks && !e.abilityCooldownTicks);
    const active = Math.max(...units.map(e => e.activeAbility?.id === ability.id ? seconds(e.activeAbility.remainingTicks) : 0));
    const timeToReady = Math.min(...units.map(e => seconds(Math.max(e.abilityCooldownTicks ?? 0, e.activeAbility?.remainingTicks ?? 0))));
    const status = ready.length ? (units.length === 1 ? '就绪' : `${ready.length}/${units.length} 就绪`) :
      active ? `生效 ${active}s` : `冷却 ${timeToReady}s`;
    buttons.push({
      title: ability.displayName, explicitKey: ability.hotkey.toUpperCase(), status, active: active > 0,
      costHtml: '', disabled: ready.length === 0,
      fallbackIconKey: ability.effects.meleeArmorAdd ? 'shield' : ability.effects.speedPct > 0 ? 'speed' : 'attackMove',
      tooltipHtml: `<strong>${ability.displayName}</strong><div class="tip-desc">${ability.description}</div>`,
      onClick: () => {
        sendCommand({ type: 'use_ability', playerId, abilityId: ability.id, entityIds: ready.map(e => e.id) });
        sound.playAbility(ability.id);
      },
    });
  }
  // A shared hotkey triggers the first ready card; the remaining cards stay clickable.
  const owners = new Map<string, AbilityButton>();
  for (const btn of buttons) {
    const owner = owners.get(btn.explicitKey);
    if (!owner || (owner.disabled && !btn.disabled)) owners.set(btn.explicitKey, btn);
  }
  for (const btn of buttons) if (owners.get(btn.explicitKey) !== btn) btn.explicitKey = '';
  return buttons;
}

export function renderCommandButtons(
  sel: EntityRenderState[],
  p0: PlayerHudState,
  updateHud: () => void,
): void {
  const first = sel[0];
  if (patrolUnits && (!game.attackMoveMode || !patrolUnits.every(id => game.selectedIds.has(id)) ||
      game.readOnly || game.matchEnded || game.latestSnapshot?.viewerPlayerId !== game.localPlayerId)) {
    if (game.attackMoveMode) setAttackMoveMode(false);
    patrolUnits = null;
  }
  const allOwnBuildings = sel.every(e => e.kind === 'building' && e.ownerId === game.localPlayerId && e.hp > 0 && e.action !== 'dead');
  const completedBuildings = allOwnBuildings
    ? sel.filter(e => (e.constructionProgress ?? 1) >= 1) : [];
  const rallyBuildings = completedBuildings.filter(e => {
    const def = registry.getEntity(e.defId);
    return !!def.production?.trainableIds.length || def.tags.includes('castle');
  });
  if (game.attackOrder === 'set_rally' && !rallyBuildings.length) setAttackOrder(null);
  if (game.attackOrder === 'land_transport' && (sel.length !== 1 || first?.ownerId !== p0.playerId ||
      !first.garrisonCount || !registry.getEntity(first.defId).tags.includes('transport'))) setAttackOrder(null);
  if (!first || first.ownerId !== game.localPlayerId) {
    commandPanelEl.hidden = true;
    ordersDockEl.classList.remove('production-orders');
    disclosureContext = '';
    vilBuildTabsEl.classList.add('hidden');
    if (lastStateKey !== 'none') {
      cmdGridEl.innerHTML = '';
      activeCommandHotkeys.clear();
      clearCommandTiles();
      lastStateKey = 'none';
    }
    return;
  }

  const civ = registry.getCivilization(p0.civId);
  const hasVillager = sel.some(e => e.ownerId === p0.playerId && e.kind === 'unit' && registry.getEntity(e.defId).tags.includes('villager'));
  const buildings = completedBuildings.length === sel.length;
  const isSingleBuilding = buildings && sel.length === 1;
  const infantrySites = buildings || hasVillager ? [] : fieldBuildings.filter(id => {
    const def = registry.entities.get(id);
    return !!def && sel.some(e => canBuildWith(e, def, civ));
  });

  const showBuildTabs = hasVillager;
  vilBuildTabsEl.classList.toggle('hidden', !showBuildTabs);
  cmdStopBtn?.classList.toggle('hidden', !hasVillager);
  if (!hasVillager) activeStopHandler = null;
  commandTitleEl.hidden = showBuildTabs;
  if (showBuildTabs) {
    const tab = game.villagerBuildTab;
    vilBuildTabsEl.querySelectorAll<HTMLButtonElement>('.cmd-seg-btn').forEach((btn) => {
      const active = btn.dataset.tab === tab;
      btn.disabled = false;
      btn.classList.toggle('active', active);
      btn.setAttribute('aria-pressed', String(active));
    });
  }

  const resKey = [p0.resources.food, p0.resources.wood, p0.resources.gold, p0.resources.stone].join('/');
  const queueKey = buildings ? sel.map(e => e.productionQueue?.map(q => q.id).join(',') ?? '').join('|') : '';
  const prices = game.latestSnapshot?.marketPrices;
  const choices = isSingleBuilding ? exclusiveChoices(registry, p0, game.latestSnapshot?.entities ?? []) : undefined;
  const rallyStatus = !rallyBuildings.length ? undefined : game.attackOrder === 'set_rally' ? '选择目标'
    : rallyBuildings.every(e => e.rallyX !== undefined && e.rallyY !== undefined) ? '已设集结' : '右键直设';
  const civicKey = [rallyStatus, first.townBellActive, first.gateLocked, first.turretUpgrade, first.pendingTurretUpgrade,
    p0.autoReseedFarms, prices?.food, prices?.wood, prices?.stone,
    ...(choices ? [...choices.values()].map(tech => tech.id) : [])].join('/');
  const nextAge = AGE_ORDER[AGE_ORDER.indexOf(p0.age) + 1];
  const ageIssue = isSingleBuilding && nextAge && registry.getEntity(first.defId).production?.canAdvanceAge
    ? ageAdvanceIssue(first.id, nextAge) : undefined;
  const selectionKey = sel.map(e => [e.id, e.defId, e.ownerId, e.stance, e.action === 'dead', e.activeAbility?.id, seconds(e.activeAbility?.remainingTicks),
    seconds(e.abilityCooldownTicks), e.garrisonCount, e.tradeCargoResource].join('/')).join(',');
  const demolishIdKey = allOwnBuildings ? sel.map(e => e.id).sort((a, b) => a - b).join(',') : '';
  const demolishArmed = !!demolishIdKey && armedDemolishKey === demolishIdKey && Date.now() < armedDemolishUntil;
  const stateKey = `${selectionKey}:${buildings}:${allOwnBuildings}:${demolishArmed}:${game.villagerBuildTab}:${p0.civId}:${p0.age}:${p0.economicPolicyId}:${p0.doctrineId}:${ageIssue ?? ''}:${game.pendingBuildDefId ?? ''}:${game.attackOrder}:${game.attackMoveMode}:${Object.values(p0.chosenAgeBranches ?? {}).join(',')}:${p0.researchedTechIds.join(',')}:${resKey}:${queueKey}:${civicKey}`;
  if (stateKey === lastStateKey) return;
  lastStateKey = stateKey;

  if (buildings && !isSingleBuilding) {
    const total = sel.reduce((n, e) => n + (e.productionQueue?.length ?? 0), 0);
    commandTitleEl.textContent = `联合训练 · ${sel.length} 座 · 排队 ${total}`;
  } else commandTitleEl.textContent = isSingleBuilding || rallyStatus ? '' : allOwnBuildings ? '施工中建筑' : hasVillager ? '建造' : '战术指令';

  const abilities = abilityButtons(sel, p0.playerId);
  const tactical = !buildings && !allOwnBuildings && !hasVillager && sel.some(e => e.kind === 'unit');
  const cards: CommandButton[] = [];
  const addBtn: AddButton = data => { cards.push(data); };
  if (buildings) {
    if (isSingleBuilding) addTurretCommands(first, p0, addBtn);
    addTrainingCommands(sel, p0, civ, addBtn);
    if (choices) {
      addResearchCommands(first, p0, civ, addBtn, choices, ageIssue);
      addCivicCommands(first, p0, addBtn);
    }
  } else if (hasVillager) {
    addVillagerCommands(sel, p0, civ, addBtn, updateHud);
  } else if (sel.some(e => e.kind === 'unit')) {
    addTacticalCommands(sel, addBtn, updateHud);
    addBuildCommands(infantrySites, p0, civ, card => addBtn({ ...card, group: '野战筑城',
      shortTitle: card.subject?.id === 'field_stakes' ? '拒马桩' : card.shortTitle }), updateHud);
  }
  if (allOwnBuildings && !game.readOnly && !game.matchEnded) {
    const anyIncomplete = sel.some(e => (e.constructionProgress ?? 1) < 1);
    const demolishTitle = demolishArmed ? '确认拆毁' : anyIncomplete ? '取消 / 拆毁' : '拆毁建筑';
    addBtn({
      id: 'demolish-building',
      title: demolishTitle,
      shortTitle: demolishTitle,
      explicitKey: 'Del',
      active: demolishArmed,
      status: demolishArmed ? '再点拆毁' : anyIncomplete ? '退未建资源' : '立刻拆除',
      costHtml: demolishArmed ? '再次点击立即拆毁所选己方建筑（驻军会安全撤出）' : '双击或按 Del 拆毁所选己方建筑（未建成按剩余进度退还资源）',
      fallbackIconKey: 'stop',
      onClick: () => {
        if (armedDemolishKey === demolishIdKey && Date.now() < armedDemolishUntil) {
          armedDemolishKey = '';
          armedDemolishUntil = 0;
          sendCommand({ type: 'delete_entity', playerId: game.localPlayerId, entityIds: sel.map(e => e.id) });
          game.selectedIds.clear();
          showToast(sel.length > 1 ? `已拆毁 ${sel.length} 座建筑` : '已拆毁建筑');
          updateHud();
        } else {
          armedDemolishKey = demolishIdKey;
          armedDemolishUntil = Date.now() + 3500;
          showToast('再次点击「确认拆毁」或按 Del 立刻拆毁', 'warn');
          updateHud();
        }
      },
    });
  }
  if (rallyStatus) {
    // Keep the rally action beside the first order even on a dock with a long roster.
    cards.splice(1, 0, { id: 'set-rally', title: '设置集结点', explicitKey: 'G', fallbackIconKey: 'signalPin',
      active: game.attackOrder === 'set_rally', status: rallyStatus,
      costHtml: '左键指定集结点（或直接右键地图/资源/目标快速设置）',
      onClick: () => {
        setAttackOrder(game.attackOrder === 'set_rally' ? null : 'set_rally');
        updateHud();
      },
    });
  }
  for (const button of abilities) addBtn(button);
  if (sel.length === 1 && first.kind === 'unit' && registry.getEntity(first.defId).garrison) {
    const transport = registry.getEntity(first.defId).tags.includes('transport');
    addBtn({ title: transport ? '抢滩登陆 / 卸载' : '全体下车', shortTitle: transport ? '抢滩登陆' : undefined, explicitKey: 'U',
      status: first.garrisonCount ? `${first.garrisonCount} 人在载` : '空载',
      costHtml: transport ? '选择登陆海岸，运输船靠岸后全员卸载' : '让全部乘员在车旁下车',
      active: transport ? game.attackOrder === 'land_transport' : undefined,
      disabled: !first.garrisonCount, fallbackIconKey: 'carry', onClick: () => {
        if (transport) {
          setAttackOrder(game.attackOrder === 'land_transport' ? null : 'land_transport');
          if (game.attackOrder) showToast('左键选择登陆海岸，右键或 Esc 取消');
          updateHud();
        } else sendCommand({ type: 'ungarrison', playerId: p0.playerId, buildingId: first.id });
      } });
  }
  if (sel.some(canAttackGround)) {
    addBtn({
      title: '轰击地面', explicitKey: 'T', status: game.attackOrder === 'attack_ground' ? '选择落点' : undefined, costHtml: '向指定地面开火', fallbackIconKey: 'attackGround',
      active: game.attackOrder === 'attack_ground',
      onClick: () => {
        setAttackOrder(game.attackOrder === 'attack_ground' ? null : 'attack_ground');
        if (game.attackOrder) showToast('左键指定轰击位置，右键取消');
        updateHud();
      },
    });
  }
  if (tactical) {
    const groups = ['行动指令','部队阵形','野战筑城'];
    for (const card of cards) {
      if (!card.group || (cards.length > 10 && (card.id === 'patrol' || card.id === 'combat-stance'))) card.group = '行动指令';
    }
    cards.sort((a,b) => groups.indexOf(a.group!) - groups.indexOf(b.group!));
  }
  const townCenter = isSingleBuilding && registry.getEntity(first.defId).tags.includes('town_center');
  const paired = isSingleBuilding && cards.length >= 2 && cards.length <= 4;
  commandPanelEl.dataset.layout = townCenter ? 'town-center' : paired ? 'paired' : 'grid';
  const combatDeck = tactical && cards.some(card => card.id === 'patrol');
  // Five four-character labels fit the command rail when adjacent cells share their gutter.
  cmdGridEl.style.columnGap = combatDeck ? '0' : '';
  // The opening town has five actions. Keep them on one rail when there's room.
  cmdGridEl.style.gridTemplateColumns = townCenter && cards.length === 5
    ? 'repeat(auto-fit, minmax(min(100%, max(20%, 88px)), 1fr))'
    : combatDeck ? 'repeat(auto-fit, minmax(min(100%, max(20%, 62px)), 1fr))' : '';
  if (isSingleBuilding && cards.length > 0) {
    if (cards.every(card => card.subject?.kind === 'unit')) commandTitleEl.textContent = '训练';
    else if (cards.every(card => card.subject?.kind === 'tech')) commandTitleEl.textContent = '研究';
    if (townCenter || cards.length <= 4) {
      for (const card of cards) {
        if (card.subject?.kind === 'unit') card.shortTitle = card.title.replace(/^训练\s+/, '训练');
        if (card.subject?.kind === 'tech') card.shortTitle = '研发' + (card.shortTitle ?? card.title.replace(/^研发\s+/, ''));
        if (card.subject?.kind === 'age') card.shortTitle = card.title.replace(/^升至/, '晋升');
      }
    }
  }
  const context = JSON.stringify([sel.map(e => [e.id,e.defId]),p0.civId,p0.archStyle,p0.age,p0.researchedTechIds,
    game.villagerBuildTab,choices && [...choices.values()].map(t => t.id)]);
  const rebuilt = syncCommandStates(cmdGridEl,cards,p0,context,activeCommandHotkeys);
  if (rebuilt) {
    const paged = tactical && cards.length > 10;
    tacticalTabsEl.dataset.paged = String(paged);
    tacticalTabsEl.style.display = paged ? 'flex' : '';
    // A third heading would push field construction below the two-row rail.
    if (tactical && (infantrySites.length || paged)) {
      for (const heading of cmdGridEl.querySelectorAll<HTMLElement>('.cmd-group-heading')) heading.hidden = true;
    }
    if (paged) {
      for (const tab of tacticalTabsEl.querySelectorAll('button')) tab.classList.add('cmd-seg-btn');
      showTacticalPage();
    }
  }
  if (rebuilt && hasVillager) {
    activeCommandHotkeys.set('KeyS', () => activeStopHandler?.());
    activeCommandHotkeys.set('KeyB',() => setBuildTab(BUILD_TABS[(BUILD_TABS.indexOf(game.villagerBuildTab)+1)%BUILD_TABS.length]!,updateHud));
  }
  commandPanelEl.hidden = cards.length === 0;
  const production = (hasVillager || buildings) && cards.length > 0;
  ordersDockEl.classList.toggle('production-orders', production);
  const futureCount = buildings ? cards.filter(card => card.requiredAge).length : 0;
  const currentCount = cards.length - futureCount;
  futureButton.hidden = !futureCount || !currentCount;
  const disclosureKey = sel.map(entity => entity.id).join(',') + '/' + game.villagerBuildTab;
  if (disclosureKey !== disclosureContext || futureButton.hidden) {
    futureButton.setAttribute('aria-expanded', 'false');
    disclosureContext = disclosureKey;
  }
  if (!futureButton.hidden) {
    const label = '待解锁项目（' + futureCount + '）';
    if (futureButton.textContent !== label) futureButton.textContent = label;
  }
  if (rebuilt) appendTradeCargo(cmdGridEl,sel,p0.playerId);
  else {
    const cargo = cmdGridEl.querySelector('.cmd-trade-cargo');
    if (cargo) {
      const carts = sel.filter(e => registry.getEntity(e.defId).tags.includes('trade'));
      for (const btn of cargo.querySelectorAll<HTMLButtonElement>('[data-cargo]'))
        btn.setAttribute('aria-pressed',String(carts.every(e => (e.tradeCargoResource ?? 'gold') === btn.dataset.cargo)));
    }
  }
}
