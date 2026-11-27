import { AGE_ORDER, SIM_TPS, type CivilizationDef, type EntityRenderState, type PlayerHudState, type ResourceBundle, type TechDef } from '@empire/contracts';
import { ageAdvanceIssue, openAgeBranchModal } from '../ui/age-branch-modal.js';
import { summarizeBuildingAura } from '../ui/campaign-heraldry.js';
import { hudIcon, techIconKey, type HudIconKey } from '../ui/svg-icons.js';
import '../ui/hud-bottom.css';
import { exclusiveChoices, exclusiveLock } from '../ui/exclusive-research.js';
import { appendTradeCargo } from './trade-cargo.js';
import { uniqueBuildingsOf, uniqueUnitsOf } from '../civ-roster.js';
import { resetTrainingOrders, trainUnits } from './training-orders.js';
import { cancelWallConstruction } from './battlefield-orders.js';
import { assets, BUILD_TABS, type BuildTab, canAttackGround, canBuildWith, game, getMarketFeePercent, registry, sendCommand, setAttackMoveMode, setAttackOrder, setFlareMode, showToast, sound } from './game-state.js';

const cmdTooltipEl = document.getElementById('cmd-tooltip') as HTMLDivElement;
const vilBuildTabsEl = document.getElementById('vil-build-tabs')!;
const cmdGridEl = document.getElementById('command-grid')!;
const commandPanelEl = document.getElementById('command-panel')!;
const commandTitleEl = document.getElementById('command-title')!;

interface CommandButton {
  title: string;
  shortTitle?: string;
  costHtml: string;
  costLabel?: string;
  onClick: (shiftKey?: boolean) => void;
  tooltipHtml?: string;
  active?: boolean;
  affordable?: boolean;
  disabled?: boolean;
  unique?: boolean;
  specialization?: boolean;
  reason?: string;
  status?: string;
  requiredAge?: string;
  explicitKey?: string;
  iconDefId?: string;
  fallbackIconKey?: HudIconKey;
  /** Count of this item across the selected producers. */
  badge?: number;
  /** Production-queue id, so the tile can show live training progress. */
  queueId?: string;
}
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
let lastCommandKey = '';
let hoveredCmdIndex = -1;

export function invalidateCommands(): void {
  lastCommandKey = '';
}

export function resetCommandPanel(): void {
  resetTrainingOrders();
  commandPanelEl.hidden = true;
  hideCmdTooltip();
  invalidateCommands();
}

export function clearCommandSelection(): void {
  if (game.attackOrder === 'land_transport') setAttackOrder(null);
  commandPanelEl.hidden = true;
  vilBuildTabsEl.classList.add('hidden');
  cmdGridEl.innerHTML = '';
  activeCommandHotkeys.clear();
  hideCmdTooltip();
  lastCommandKey = 'empty';
}

function showCmdTooltip(html: string, anchor: HTMLElement): void {
  cmdTooltipEl.innerHTML = html;
  cmdTooltipEl.classList.remove('hidden');
  const rect = anchor.getBoundingClientRect();
  const panel = commandPanelEl.getBoundingClientRect();
  const tip = cmdTooltipEl.getBoundingClientRect();
  cmdTooltipEl.style.left = `${Math.max(8, Math.min(window.innerWidth - tip.width - 8, rect.left))}px`;
  cmdTooltipEl.style.top = `${Math.max(8, panel.top - tip.height - 7)}px`;
}

function hideCmdTooltip(): void {
  cmdTooltipEl.classList.add('hidden');
}

function canAfford(res: ResourceBundle, cost?: ResourceBundle): boolean {
  if (!cost) return true;
  return (
    res.food >= cost.food &&
    res.wood >= cost.wood &&
    res.gold >= cost.gold &&
    res.stone >= cost.stone
  );
}

const COST_GLYPHS = [['food', '食'], ['wood', '木'], ['gold', '金'], ['stone', '石']] as const;
const DAMAGE_ZH: Record<string, string> = { melee: '近战', pierce: '穿刺', siege: '攻城', building: '建筑' };

function formatCostHtml(cost: ResourceBundle | undefined, res: ResourceBundle): string {
  if (!cost) return '';
  const resources = COST_GLYPHS.filter(([kind]) => cost[kind] > 0);
  const parts = resources.map(([kind, glyph]) => {
    const value = cost[kind];
    const amount = resources.length >= 3 && value % 1000 === 0
      ? `<span class="cost-full">${value}</span><span class="cost-short">${value / 1000}k</span>`
      : String(value);
    return `<span class="cost-item${res[kind] >= value ? '' : ' lack'}" data-resource="${kind}">${amount}<i class="r-${kind}">${glyph}</i></span>`;
  });
  return parts.length ? `<span class="cmd-cost">${parts.join('')}</span>` : '';
}

export function mountBuildTabs(): void {
  const icons: Record<BuildTab, HudIconKey> = { eco: 'ecoTab', tech: 'research', mil: 'milTab', def: 'shield' };
  for (const btn of vilBuildTabsEl.querySelectorAll<HTMLButtonElement>('[data-tab]')) {
    btn.innerHTML = `${hudIcon(icons[btn.dataset.tab as BuildTab])}<span>${btn.textContent}</span>`;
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

function createButtonAppender(p0: PlayerHudState, reserved: Set<string>): AddButton {
  const hotkeyPool = ['Q', 'W', 'E', 'R', 'F', 'G', 'Z', 'X', 'C', 'V'].filter(key => !reserved.has(key));
  let hkIdx = 0;

  return opts => {
    const key = opts.explicitKey ?? hotkeyPool[hkIdx++];
    const iconUrl = opts.iconDefId ? assets.getIconUrl(opts.iconDefId, p0.archStyle, p0.age) : undefined;
    const glyphHtml = iconUrl
      ? `<span class="cmd-portrait"><img class="cmd-icon" src="${iconUrl}" alt="" /></span>`
      : hudIcon(opts.fallbackIconKey ?? 'research');
    const btn = document.createElement('button');
    btn.className = `cmd-btn${opts.active ? ' active' : ''}${opts.disabled || opts.affordable === false ? ' cant-afford' : ''}`;
    if (opts.unique) btn.classList.add('cmd-unique');
    btn.disabled = !!opts.disabled;
    const ageHint = opts.requiredAge ? `${opts.requiredAge}解锁` : undefined;
    const explanation = opts.reason ?? opts.status ?? ageHint;
    if (explanation) btn.title = explanation;
    btn.setAttribute('aria-label', [opts.title + (key ? `（${key}）` : ''), opts.unique && '文明专属', opts.specialization && '二选一专精', explanation].filter(Boolean).join(' · '));
    if (opts.active !== undefined) btn.setAttribute('aria-pressed', String(opts.active));
    const shortTitle = opts.shortTitle ?? opts.title.replace(/^(训练 |研发 |升至)/, '');
    const footer = opts.requiredAge ? `<span class="cmd-age-label">${opts.requiredAge}</span>` : opts.status || (opts.affordable !== undefined && opts.costHtml);
    btn.innerHTML = `
      ${key ? `<span class="cmd-btn-key">${key}</span>` : ''}
      ${opts.specialization ? '<span class="cmd-specialization">二选一专精</span>' : ''}
      ${opts.badge ? `<span class="cmd-btn-badge">${opts.badge}</span>` : ''}
      ${opts.requiredAge ? '<span class="cmd-lock-seal" aria-hidden="true"></span>' : ''}
      <span class="cmd-icon-frame">${glyphHtml}</span>
      <span class="cmd-btn-title">${shortTitle}</span>
      ${footer ? `<span class="cmd-btn-cost">${footer}</span>` : ''}
    `;
    if (opts.queueId) btn.dataset.queueId = opts.queueId;
    btn.addEventListener('click', ev => opts.onClick(ev.shiftKey));
    const costNote = opts.affordable !== undefined
      ? `<div class="tip-cost"><span>${opts.costLabel ?? '花费'}</span>${opts.costHtml}</div>`
      : `<br/>${opts.costHtml}`;
    const tip = (opts.tooltipHtml ?? `<strong>${opts.title}</strong>`) + (ageHint ? `<div class="tip-desc">${ageHint}</div>` : '') + (opts.costHtml ? costNote : '');
    const showTip = () => {
      hoveredCmdIndex = Array.prototype.indexOf.call(cmdGridEl.children, btn);
      showCmdTooltip(tip, btn);
    };
    btn.addEventListener('mouseenter', showTip);
    btn.addEventListener('focus', showTip);
    btn.addEventListener('mouseleave', () => {
      hoveredCmdIndex = -1;
      hideCmdTooltip();
    });
    btn.addEventListener('blur', hideCmdTooltip);
    cmdGridEl.appendChild(btn);
    if (key && !btn.disabled) {
      // Hotkeys flash their tile so keyboard play gets the same feedback as a click.
      activeCommandHotkeys.set(`Key${key}`, shiftKey => {
        btn.classList.remove('flash');
        void btn.offsetWidth;
        btn.classList.add('flash');
        opts.onClick(shiftKey);
      });
    }
  };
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
      costHtml: formatCostHtml(uDef.cost, p0.resources),
      affordable: canAfford(p0.resources, uDef.cost),
      iconDefId: uId,
      fallbackIconKey: 'sword',
      badge: queued.get(uId),
      queueId: uId,
      unique: ownUnique,
      disabled: locked,
      requiredAge: locked ? registry.getAge(uDef.age).displayName : undefined,
      tooltipHtml: `<strong>${uDef.displayName}</strong>${ownUnique ? ' <span class="hl-purple">文明专属</span>' : ''}
        <div class="tip-stats">${stats.map(([k, v]) => `<span><small>${k}</small>${v}</span>`).join('')}</div>
        <div class="tip-desc">Shift+点击 批量 ×5 · 快捷键同样支持 Shift</div>`,
      onClick: shift => trainUnits(producers, p0, uDef, shift ? 5 : 1),
    });
  }
}

function addResearchCommands(first: EntityRenderState, p0: PlayerHudState, civ: CivilizationDef, addBtn: AddButton, choices: ReadonlyMap<string, TechDef>, ageIssue?: string): void {
  const bDef = registry.getEntity(first.defId), dock = bDef.tags.includes('dock');
  const researched = new Set(p0.researchedTechIds);
  const queuedCount = (id: string) => first.productionQueue?.filter(q => q.id === id).length ?? 0;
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
    const researchState = lock ? '已互斥锁定' : researched.has(techId) ? '已研发' : reserved || (dock && queuedCount(techId)) ? '研发中' : undefined;
    const requiredAge = !researchState && ageLocked ? registry.getAge(tDef.age).displayName : undefined;
    const status = researchState ?? (!requiredAge && prerequisite ? `需${registry.getTech(prerequisite).displayName}` : undefined);
    addBtn({
      title: `研发 ${tDef.displayName}`,
      shortTitle: tDef.exclusiveGroup ? tDef.displayName.replace(/^专精\s*·\s*/, '') : undefined,
      costHtml: formatCostHtml(cost, p0.resources),
      affordable: canAfford(p0.resources, cost),
      fallbackIconKey: techIconKey(tDef, registry.entities, ownUnique),
      badge: tDef.exclusiveGroup ? undefined : queuedCount(techId),
      specialization: !!tDef.exclusiveGroup, disabled: !!(requiredAge || status), requiredAge, status, reason: lock || undefined,
      queueId: techId,
      tooltipHtml: `<strong>${tDef.displayName}</strong><div class="tip-desc">${lock || tDef.description}</div>`,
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
        addBtn({
          title: `升至${ageDef.displayName}`,
          costHtml: formatCostHtml(ageDef.advanceCost, p0.resources),
          affordable: canAfford(p0.resources, ageDef.advanceCost),
          status: ageIssue && ageIssue !== '晋升资源不足' ? ageIssue : undefined,
          disabled: !!ageIssue,
          fallbackIconKey: 'ageUp',
          queueId: nextAge,
          tooltipHtml: `<strong>晋升 ${ageDef.displayName}</strong><div class="tip-desc">${ageIssue ? `${ageIssue}。` : ''}解锁全新建筑、精锐兵种、高阶科技与双路线战略抉择。</div>`,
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
  for (const bId of buildables) {
    if (!registry.entities.has(bId) || civ.disabledEntityIds.includes(bId)) continue;
    const unique = ownBuildings.includes(bId);
    if (!unique && uniqueBuildingIds.has(bId)) continue;
    const bDef = registry.resolveEntityDef(bId, p0.civId, p0.age, researched, branches);
    const locked = AGE_ORDER.indexOf(bDef.age) > AGE_ORDER.indexOf(p0.age);
    if (locked && !unique && !bDef.tags.includes('harbor_fort') && !bDef.tags.includes('stakes')) continue;
    if (bId === 'town_center' && AGE_ORDER.indexOf(p0.age) < AGE_ORDER.indexOf('castle')) continue;
    addBtn({
      title: bDef.displayName,
      costHtml: formatCostHtml(bDef.cost, p0.resources),
      affordable: canAfford(p0.resources, bDef.cost),
      active: game.pendingBuildDefId === bId,
      unique, disabled: locked,
      requiredAge: locked ? registry.getAge(bDef.age).displayName : undefined,
      iconDefId: bId,
      fallbackIconKey: 'home',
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
  activeCommandHotkeys.set('KeyB', () => setBuildTab(BUILD_TABS[(BUILD_TABS.indexOf(tab) + 1) % BUILD_TABS.length]!, updateHud));
  const uniques = uniqueBuildingsOf(civ).filter(id => {
    const def = registry.entities.get(id);
    if (!def) return false;
    const tabs = BUILD_TABS.filter(t => categoryTags[t].some(tag => def.tags.includes(tag)));
    return tabs.length ? tabs.includes(tab) : tab === 'eco';
  });
  addBuildCommands([...new Set([...uniques, ...buildMenu[tab]])], p0, civ, addBtn, updateHud);
  addBtn({
    title: '停止行动',
    costHtml: '清空指令',
    explicitKey: 'S',
    fallbackIconKey: 'stop',
    onClick: () => {
      const entityIds = sel.map(e => e.id);
      cancelWallConstruction(entityIds);
      sendCommand({ type: 'stop', playerId: game.localPlayerId, entityIds });
    },
  });
}

function addCivicCommands(building: EntityRenderState, p0: PlayerHudState, add: AddButton): void {
  const def = registry.getEntity(building.defId);
  if (def.id === 'stone_wall' && building.garrisonCount) {
    add({ title: '撤离城墙', costHtml: `城垛上的 ${building.garrisonCount} 名弓手下墙`, fallbackIconKey: 'shield',
      onClick: () => sendCommand({ type: 'ungarrison', playerId: p0.playerId, buildingId: building.id }) });
  }
  if (def.tags.includes('town_center')) {
    add({ title: building.townBellActive ? '解除复工' : '警钟避难', active: !!building.townBellActive,
      costHtml: '召集附近村民在城镇中心避难，解除后恢复原工作', fallbackIconKey: 'idle',
      onClick: () => {
        sendCommand({ type: 'town_bell', playerId: game.localPlayerId, buildingId: building.id, ring: !building.townBellActive });
        sound.playTownBell();
      },
    });
  }
  if (def.resourceNode?.isFarm || ['mill', 'granary', 'ovoo_pasture'].includes(def.id)) {
    add({ title: '农田自动续耕', active: !!p0.autoReseedFarms, fallbackIconKey: 'food',
      costHtml: p0.autoReseedFarms ? '已开启，点击关闭' : '耗尽时按农田造价扣木续种，点击开启',
      onClick: () => sendCommand({ type: 'toggle_auto_reseed', playerId: game.localPlayerId, enabled: !p0.autoReseedFarms }),
    });
  }
  if (def.footprint.isGate) {
    add({ title: building.gateLocked ? '解锁城门' : '锁定城门', active: !!building.gateLocked,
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
      title: chosen ? turret.displayName : `安装 ${turret.displayName}`,
      shortTitle: turret.displayName,
      fallbackIconKey: turret.id === 'cannon' ? 'attackMove' : turret.id === 'springald' ? 'sword' : 'shield',
      costHtml: formatCostHtml(turret.cost, player.resources),
      affordable: chosen ? undefined : affordable,
      active: chosen ? true : undefined,
      disabled: !!chosen || !unlocked || !affordable,
      status: pending ? '安装中' : installed ? '已安装' : undefined,
      requiredAge: !chosen && !unlocked ? ageName : undefined,
      reason: chosen ? undefined : reason,
      queueId: pending ? turretQueueId(pending) : undefined,
      tooltipHtml: `<strong>${turret.displayName}</strong><div class="tip-desc">${turret.description}</div>
        <div class="tip-desc">${ageName}解锁 · 每座建筑限装一项 · ${Math.ceil(turret.researchTicks / SIM_TPS)} 秒</div>`,
      onClick: () => sendCommand({ type: 'upgrade_turret', playerId: player.playerId, buildingId: building.id, turretId: turret.id }),
    });
  }
}

function addTacticalCommands(sel: EntityRenderState[], addBtn: AddButton, updateHud: () => void): void {
  addBtn({
    title: '攻击移动',
    costHtml: '沿途自动接敌',
    active: game.attackMoveMode,
    explicitKey: 'A',
    fallbackIconKey: 'attackMove',
    onClick: () => {
      setAttackMoveMode(!game.attackMoveMode);
      invalidateCommands();
      if (game.attackMoveMode) showToast('左键指定进攻目标，或右键拖动展开阵线；右键点按取消');
      updateHud();
    },
  });
  addBtn({
    title: '方阵队形',
    costHtml: '前排护盾后排弓',
    explicitKey: 'Q',
    fallbackIconKey: 'formationBox',
    onClick: () => {
      sendCommand({
        type: 'set_formation',
        playerId: game.localPlayerId,
        entityIds: sel.map((e) => e.id),
        formation: 'box',
      });
      showToast('已切换为【方阵】');
    },
  });
  addBtn({
    title: '散阵躲避',
    costHtml: '防投石车溅射',
    explicitKey: 'W',
    fallbackIconKey: 'formationStaggered',
    onClick: () => {
      sendCommand({
        type: 'set_formation',
        playerId: game.localPlayerId,
        entityIds: sel.map((e) => e.id),
        formation: 'staggered',
      });
      showToast('已切换为【散阵】');
    },
  });
  addBtn({
    title: '分翼包抄',
    costHtml: '两翼夹击敌阵',
    explicitKey: 'E',
    fallbackIconKey: 'formationFlank',
    onClick: () => {
      sendCommand({
        type: 'set_formation',
        playerId: game.localPlayerId,
        entityIds: sel.map((e) => e.id),
        formation: 'flank',
      });
      showToast('已切换为【分翼阵】');
    },
  });
  addBtn({
    title: '停止待命',
    costHtml: '原地警戒',
    explicitKey: 'S',
    fallbackIconKey: 'stop',
    onClick: () => sendCommand({ type: 'stop', playerId: game.localPlayerId, entityIds: sel.map((e) => e.id) }),
  });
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
  if (game.attackOrder === 'land_transport' && (sel.length !== 1 || first?.ownerId !== p0.playerId ||
      !first.garrisonCount || !registry.getEntity(first.defId).tags.includes('transport'))) setAttackOrder(null);
  if (!first || first.ownerId !== game.localPlayerId) {
    commandPanelEl.hidden = true;
    vilBuildTabsEl.classList.add('hidden');
    if (lastCommandKey !== 'none') {
      cmdGridEl.innerHTML = '';
      activeCommandHotkeys.clear();
      hideCmdTooltip();
      lastCommandKey = 'none';
    }
    return;
  }

  const civ = registry.getCivilization(p0.civId);
  const hasVillager = sel.some(e => e.ownerId === p0.playerId && e.kind === 'unit' && registry.getEntity(e.defId).tags.includes('villager'));
  const buildings = sel.every(e => e.kind === 'building' && e.ownerId === p0.playerId && e.action !== 'dead' &&
    (e.constructionProgress ?? 1) >= 1);
  const isSingleBuilding = buildings && sel.length === 1;
  const infantrySites = buildings || hasVillager ? [] : fieldBuildings.filter(id => {
    const def = registry.entities.get(id);
    return !!def && sel.some(e => canBuildWith(e, def, civ));
  });

  vilBuildTabsEl.classList.toggle('hidden', !hasVillager && infantrySites.length === 0);
  if (hasVillager || infantrySites.length) {
    const tab = hasVillager ? game.villagerBuildTab : 'def';
    vilBuildTabsEl.querySelector('kbd')!.hidden = !hasVillager;
    vilBuildTabsEl.querySelectorAll<HTMLButtonElement>('.cmd-seg-btn').forEach((btn) => {
      const active = btn.dataset.tab === tab;
      btn.disabled = !hasVillager && !active;
      btn.classList.toggle('active', active);
      btn.setAttribute('aria-pressed', String(active));
    });
  }

  const resKey = [p0.resources.food, p0.resources.wood, p0.resources.gold, p0.resources.stone].join('/');
  const queueKey = buildings ? sel.map(e => e.productionQueue?.map(q => q.id).join(',') ?? '').join('|') : '';
  const prices = game.latestSnapshot?.marketPrices;
  const choices = isSingleBuilding ? exclusiveChoices(registry, p0, game.latestSnapshot?.entities ?? []) : undefined;
  const civicKey = [first.townBellActive, first.gateLocked, first.turretUpgrade, first.pendingTurretUpgrade,
    p0.autoReseedFarms, prices?.food, prices?.wood, prices?.stone,
    ...(choices ? [...choices.values()].map(tech => tech.id) : [])].join('/');
  const nextAge = AGE_ORDER[AGE_ORDER.indexOf(p0.age) + 1];
  const ageIssue = isSingleBuilding && nextAge && registry.getEntity(first.defId).production?.canAdvanceAge
    ? ageAdvanceIssue(first.id, nextAge) : undefined;
  const selectionKey = sel.map(e => [e.id, e.defId, e.ownerId, e.action === 'dead', e.activeAbility?.id, seconds(e.activeAbility?.remainingTicks),
    seconds(e.abilityCooldownTicks), e.garrisonCount, e.tradeCargoResource].join('/')).join(',');
  const cmdKey = `${selectionKey}:${buildings}:${game.villagerBuildTab}:${p0.civId}:${p0.age}:${p0.economicPolicyId}:${p0.doctrineId}:${ageIssue ?? ''}:${game.pendingBuildDefId ?? ''}:${game.attackOrder}:${p0.researchedTechIds.join(',')}:${resKey}:${queueKey}:${civicKey}`;
  if (cmdKey === lastCommandKey) {
    if (buildings) syncProductionProgress(sel);
    return;
  }
  lastCommandKey = cmdKey;

  const hoveredIndex = hoveredCmdIndex;
  hideCmdTooltip();
  cmdGridEl.innerHTML = '';
  activeCommandHotkeys.clear();
  if (buildings && !isSingleBuilding) {
    const total = sel.reduce((n, e) => n + (e.productionQueue?.length ?? 0), 0);
    commandTitleEl.textContent = `联合训练 · ${sel.length} 座 · 排队 ${total}`;
  } else commandTitleEl.textContent = isSingleBuilding ? '生产与发展' : hasVillager ? '建造' : '战术指令';

  const abilities = abilityButtons(sel, p0.playerId);
  const reserved = new Set(abilities.map(a => a.explicitKey));
  if (!buildings && !hasVillager) for (const key of ['Q', 'W', 'E']) reserved.add(key);
  const addBtn = createButtonAppender(p0, reserved);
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
    addBuildCommands(infantrySites, p0, civ, addBtn, updateHud);
  }
  for (const button of abilities) addBtn(button);
  if (sel.length === 1 && first.kind === 'unit' && registry.getEntity(first.defId).garrison) {
    const transport = registry.getEntity(first.defId).tags.includes('transport');
    addBtn({ title: transport ? '抢滩登陆 / 卸载' : '全体下车', shortTitle: transport ? '抢滩登陆' : undefined, explicitKey: 'U',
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
      title: '轰击地面', explicitKey: 'T', costHtml: '向指定地面开火', fallbackIconKey: 'attackMove',
      active: game.attackOrder === 'attack_ground',
      onClick: () => {
        setAttackOrder(game.attackOrder === 'attack_ground' ? null : 'attack_ground');
        if (game.attackOrder) showToast('左键指定轰击位置，右键取消');
        updateHud();
      },
    });
  }
  commandPanelEl.hidden = cmdGridEl.childElementCount === 0;
  cmdGridEl.style.setProperty('--cols', String(Math.min(6, cmdGridEl.childElementCount)));
  appendTradeCargo(cmdGridEl, sel, p0.playerId);
  if (buildings) syncProductionProgress(sel);
  // Rebuilds happen on every resource tick; keep the tooltip on the tile under the cursor.
  const stillHovered = cmdGridEl.children[hoveredIndex];
  if (stillHovered?.matches(':hover')) stillHovered.dispatchEvent(new Event('mouseenter'));
}

/** For simultaneous training show the next unit of each type to finish. */
function syncProductionProgress(buildings: EntityRenderState[]): void {
  const progress = new Map<string, number>();
  for (const building of buildings) {
    const head = building.productionQueue?.[0];
    if (head) progress.set(head.id, Math.max(progress.get(head.id) ?? 0, Math.min(1, head.progressTicks / Math.max(1, head.totalTicks))));
    if (building.pendingTurretUpgrade) progress.set(turretQueueId(building.pendingTurretUpgrade), building.turretUpgradeProgress ?? 0);
  }
  for (const tile of cmdGridEl.querySelectorAll<HTMLElement>('[data-queue-id]')) {
    const id = tile.dataset.queueId!;
    const value = progress.get(id);
    if (value !== undefined) tile.style.setProperty('--progress', value.toFixed(3));
    else tile.style.removeProperty('--progress');
    if (value !== undefined && id.startsWith('turret:')) {
      const status = tile.querySelector<HTMLElement>('.cmd-btn-cost')!;
      const label = `安装中 ${Math.floor(value * 100)}%`;
      if (status.textContent !== label) status.textContent = label;
    }
  }
}
