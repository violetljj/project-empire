import { AGE_ORDER, SIM_TPS, type CivilizationDef, type EntityRenderState, type PlayerHudState, type ResourceBundle } from '@empire/contracts';
import { ageAdvanceIssue, openAgeBranchModal } from '../ui/age-branch-modal.js';
import { hudIcon, type HudIconKey } from '../ui/svg-icons.js';
import { cancelWallConstruction } from './battlefield-orders.js';
import { assets, canAttackGround, game, getMarketFeePercent, registry, sendCommand, setAttackMoveMode, setAttackOrder, setFlareMode, showToast, sound } from './game-state.js';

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
  onClick: () => void;
  tooltipHtml?: string;
  active?: boolean;
  affordable?: boolean;
  disabled?: boolean;
  status?: string;
  explicitKey?: string;
  iconDefId?: string;
  fallbackIconKey?: HudIconKey;
  /** Count of this item already queued at the selected building. */
  badge?: number;
  /** Production-queue id, so the tile can show live training progress. */
  queueId?: string;
}
type AddButton = (button: CommandButton) => void;

export const activeCommandHotkeys = new Map<string, () => void>();
const uniqueTechIds = new Set([...registry.civilizations.values()].flatMap(civ => civ.uniqueTechIds));
let lastCommandKey = '';
let hoveredCmdIndex = -1;

export function invalidateCommands(): void {
  lastCommandKey = '';
}

export function resetCommandPanel(): void {
  commandPanelEl.hidden = true;
  hideCmdTooltip();
  invalidateCommands();
}

export function clearCommandSelection(): void {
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
  const parts = COST_GLYPHS.filter(([kind]) => cost[kind] > 0).map(([kind, glyph]) =>
    `<span class="cost-item${res[kind] >= cost[kind] ? '' : ' lack'}">${cost[kind]}<i class="r-${kind}">${glyph}</i></span>`);
  return parts.length ? `<span class="cmd-cost">${parts.join('')}</span>` : '';
}

export function mountBuildTabs(): void {
  const ecoTabBtn = vilBuildTabsEl.querySelector<HTMLButtonElement>('[data-tab="eco"]');
  const milTabBtn = vilBuildTabsEl.querySelector<HTMLButtonElement>('[data-tab="mil"]');
  if (ecoTabBtn) ecoTabBtn.innerHTML = `${hudIcon('ecoTab')}<span>经济</span>`;
  if (milTabBtn) milTabBtn.innerHTML = `${hudIcon('milTab')}<span>军事</span>`;
}

function setBuildTab(tab: 'eco' | 'mil', updateHud: () => void): void {
  game.villagerBuildTab = tab;
  game.pendingBuildDefId = null;
  game.world?.updateBuildGhost(0, 0, 2, 2, false);
  invalidateCommands();
  updateHud();
}

export function bindBuildTabs(updateHud: () => void): void {
  vilBuildTabsEl.querySelectorAll<HTMLButtonElement>('.cmd-seg-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      const tab = btn.dataset.tab as 'eco' | 'mil' | undefined;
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
      ? `<img class="cmd-icon" src="${iconUrl}" alt="" />`
      : hudIcon(opts.fallbackIconKey ?? 'research');
    const btn = document.createElement('button');
    btn.className = `cmd-btn${opts.active ? ' active' : ''}${opts.disabled || opts.affordable === false ? ' cant-afford' : ''}`;
    btn.disabled = !!opts.disabled;
    if (opts.status) btn.title = opts.status;
    btn.setAttribute('aria-label', opts.title + (key ? `（${key}）` : ''));
    if (opts.active !== undefined) btn.setAttribute('aria-pressed', String(opts.active));
    const shortTitle = opts.shortTitle ?? opts.title.replace(/^(训练 |研发 |升至)/, '');
    btn.innerHTML = `
      ${key ? `<span class="cmd-btn-key">${key}</span>` : ''}
      ${opts.badge ? `<span class="cmd-btn-badge">${opts.badge}</span>` : ''}
      <span class="cmd-icon-frame">${glyphHtml}</span>
      <span class="cmd-btn-title">${shortTitle}</span>
      ${opts.status || (opts.affordable !== undefined && opts.costHtml) ? `<span class="cmd-btn-cost">${opts.status || opts.costHtml}</span>` : ''}
    `;
    if (opts.queueId) btn.dataset.queueId = opts.queueId;
    btn.addEventListener('click', opts.onClick);
    const costNote = opts.affordable !== undefined
      ? `<div class="tip-cost"><span>${opts.costLabel ?? '花费'}</span>${opts.costHtml}</div>`
      : `<br/>${opts.costHtml}`;
    const tip = (opts.tooltipHtml ?? `<strong>${opts.title}</strong>`) + (opts.costHtml ? costNote : '');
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
      activeCommandHotkeys.set(`Key${key}`, () => {
        btn.classList.remove('flash');
        void btn.offsetWidth;
        btn.classList.add('flash');
        opts.onClick();
      });
    }
  };
}

function addProductionCommands(first: EntityRenderState, p0: PlayerHudState, civ: CivilizationDef, addBtn: AddButton, ageIssue?: string): void {
  const bDef = registry.entities.get(first.defId);
  const trainableIds = [...(bDef?.production?.trainableIds ?? [])];
  if (first.defId === 'castle' && !trainableIds.includes(civ.uniqueUnitId)) {
    trainableIds.unshift(civ.uniqueUnitId);
  }

  const queue = first.productionQueue ?? [];
  const queuedCount = (id: string) => queue.filter((q) => q.id === id).length;

  for (const uId of trainableIds) {
    if (civ.disabledEntityIds.includes(uId)) continue;
    const uDef = registry.resolveEntityDef(uId, p0.civId, p0.age, new Set(p0.researchedTechIds), new Set(Object.values(p0.chosenAgeBranches ?? {})));
    if (AGE_ORDER.indexOf(uDef.age) > AGE_ORDER.indexOf(p0.age)) continue;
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
      badge: queuedCount(uId),
      queueId: uId,
      tooltipHtml: `<strong>${uDef.displayName}</strong>${uId === civ.uniqueUnitId ? ' <span class="hl-purple">文明专属</span>' : ''}
        <div class="tip-stats">${stats.map(([k, v]) => `<span><small>${k}</small>${v}</span>`).join('')}</div>`,
      onClick: () => {
        sound.playSelectBuilding();
        sendCommand({ type: 'train', playerId: 0, buildingId: first.id, unitDefId: uId, count: 1 });
      },
    });
  }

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
    if (!tDef.researchedAtIds.includes(first.defId) && !(ownUnique && bDef?.tags.includes('castle'))) continue;
    if (uniqueTechIds.has(techId) && !ownUnique) continue;
    if (civ.disabledTechIds.includes(techId) || p0.researchedTechIds.includes(techId)) continue;
    if (tDef.displayNameOverrides && Object.keys(tDef.displayNameOverrides).every(id => civ.disabledEntityIds.includes(id))) continue;
    if (AGE_ORDER.indexOf(tDef.age) > AGE_ORDER.indexOf(p0.age)) continue;
    if (tDef.requiresTechIds.some((req) => !p0.researchedTechIds.includes(req))) continue;
    const cost = { ...tDef.cost };
    for (const [resource] of COST_GLYPHS) cost[resource] = Math.floor(cost[resource] * researchCostMilli / 1000);
    addBtn({
      title: `研发 ${tDef.displayName}`,
      costHtml: formatCostHtml(cost, p0.resources),
      affordable: canAfford(p0.resources, cost),
      fallbackIconKey: 'research',
      badge: queuedCount(techId),
      queueId: techId,
      tooltipHtml: `<strong>${tDef.displayName}</strong><div class="tip-desc">${tDef.description}</div>`,
      onClick: () => {
        sound.playSelectBuilding();
        sendCommand({ type: 'research', playerId: 0, buildingId: first.id, techId });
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
            sound.playSelectBuilding();
            openAgeBranchModal(first.id, nextAge);
          },
        });
      }
    }
  }
}

function addVillagerCommands(
  sel: EntityRenderState[],
  p0: PlayerHudState,
  civ: CivilizationDef,
  addBtn: AddButton,
  updateHud: () => void,
): void {
  activeCommandHotkeys.set('KeyB', () => {
    setBuildTab(game.villagerBuildTab === 'eco' ? 'mil' : 'eco', updateHud);
  });

  const buildables =
    game.villagerBuildTab === 'eco'
      ? ['house', 'farm', 'lumber_camp', 'mill', 'mining_camp', 'outpost', 'market', 'town_center']
      : [
          'barracks',
          'palisade_wall',
          'palisade_gate',
          'archery_range',
          'stable',
          'blacksmith',
          'watch_tower',
          'stone_wall',
          'stone_gate',
          'monastery',
          'siege_workshop',
          'university',
          'castle',
          'wonder',
        ];
  for (const bId of buildables) {
    if (civ.disabledEntityIds.includes(bId)) continue;
    const bDef = registry.resolveEntityDef(bId, p0.civId, p0.age, new Set(p0.researchedTechIds), new Set(Object.values(p0.chosenAgeBranches ?? {})));
    if (AGE_ORDER.indexOf(bDef.age) > AGE_ORDER.indexOf(p0.age)) continue;
    if (bId === 'town_center' && AGE_ORDER.indexOf(p0.age) < AGE_ORDER.indexOf('castle')) continue;
    addBtn({
      title: bDef.displayName,
      costHtml: formatCostHtml(bDef.cost, p0.resources),
      affordable: canAfford(p0.resources, bDef.cost),
      active: game.pendingBuildDefId === bId,
      iconDefId: bId,
      fallbackIconKey: 'home',
      tooltipHtml: `<strong>建造 ${bDef.displayName}</strong>（占地 ${bDef.footprint.tilesX ?? 2}×${bDef.footprint.tilesY ?? 2}）<br/>生命 ${bDef.health?.maxHp ?? 0}${bDef.populationProvided > 0 ? ` · 提供 +${bDef.populationProvided} 人口上限` : ''}`,
      onClick: () => {
        setFlareMode(false);
        setAttackMoveMode(false);
        game.pendingBuildDefId = game.pendingBuildDefId === bId ? null : bId;
        invalidateCommands();
        if (game.pendingBuildDefId) {
          showToast(bDef.tags.includes('wall')
            ? `按住左键拖出${bDef.displayName}，松开建造，最多 20 格`
            : `左键放置【${bDef.displayName}】，按住 Shift 可连续摆放`);
        }
        updateHud();
      },
    });
  }
  addBtn({
    title: '停止行动',
    costHtml: '清空指令',
    explicitKey: 'S',
    fallbackIconKey: 'stop',
    onClick: () => {
      const entityIds = sel.map(e => e.id);
      cancelWallConstruction(entityIds);
      sendCommand({ type: 'stop', playerId: 0, entityIds });
    },
  });
}

function addCivicCommands(building: EntityRenderState, p0: PlayerHudState, add: AddButton): void {
  const def = registry.getEntity(building.defId);
  if (def.tags.includes('town_center')) {
    add({ title: building.townBellActive ? '解除复工' : '警钟避难', active: !!building.townBellActive,
      costHtml: '召集附近村民在城镇中心避难，解除后恢复原工作', fallbackIconKey: 'idle',
      onClick: () => {
        sendCommand({ type: 'town_bell', playerId: 0, buildingId: building.id, ring: !building.townBellActive });
        sound.playTownBell();
      },
    });
  }
  if (def.resourceNode?.isFarm || def.id === 'mill') {
    add({ title: '农田自动续耕', active: !!p0.autoReseedFarms, fallbackIconKey: 'food',
      costHtml: p0.autoReseedFarms ? '已开启，点击关闭' : '耗尽时按农田造价扣木续种，点击开启',
      onClick: () => sendCommand({ type: 'toggle_auto_reseed', playerId: 0, enabled: !p0.autoReseedFarms }),
    });
  }
  if (def.footprint.isGate) {
    add({ title: building.gateLocked ? '解锁城门' : '锁定城门', active: !!building.gateLocked,
      fallbackIconKey: 'shield', costHtml: building.gateLocked ? '恢复友军通行' : '关门并禁止所有地面单位通行',
      onClick: () => {
        sendCommand({ type: 'toggle_gate_lock', playerId: 0, buildingId: building.id, locked: !building.gateLocked });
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
        costHtml: `<span class="cost-item">${gold}<i class="r-gold">金</i></span>`,
        costLabel: buying ? '支付' : `实收 · 费率 ${fee}%`,
        onClick: () => {
          if (!affordable) { sound.playError(); showToast('库存不足，无法完成这笔交易', 'warn'); return; }
          sendCommand({ type: 'market_trade', playerId: 0, action, resource, amount: 100 });
          sound.playTributeCoins();
        },
      });
    }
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
      if (game.attackMoveMode) showToast('攻击移动模式：左键目标区域出击，右键取消');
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
        playerId: 0,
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
        playerId: 0,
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
        playerId: 0,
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
    onClick: () => sendCommand({ type: 'stop', playerId: 0, entityIds: sel.map((e) => e.id) }),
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
      onClick: () => sendCommand({ type: 'use_ability', playerId, abilityId: ability.id, entityIds: ready.map(e => e.id) }),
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
  if (!first || first.ownerId !== 0) {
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
  const hasVillager = sel.some((e) => e.defId === 'villager');
  const isSingleBuilding =
    sel.length === 1 && first.kind === 'building' && (first.constructionProgress ?? 1) >= 1;

  vilBuildTabsEl.classList.toggle('hidden', isSingleBuilding || !hasVillager);
  if (!isSingleBuilding && hasVillager) {
    vilBuildTabsEl.querySelectorAll<HTMLButtonElement>('.cmd-seg-btn').forEach((btn) => {
      btn.classList.toggle('active', btn.dataset.tab === game.villagerBuildTab);
    });
  }

  const resKey = [p0.resources.food, p0.resources.wood, p0.resources.gold, p0.resources.stone].join('/');
  const queueKey = (first.productionQueue ?? []).map((q) => q.id).join(',');
  const prices = game.latestSnapshot?.marketPrices;
  const civicKey = [first.townBellActive, first.gateLocked, p0.autoReseedFarms, prices?.food, prices?.wood, prices?.stone].join('/');
  const nextAge = AGE_ORDER[AGE_ORDER.indexOf(p0.age) + 1];
  const ageIssue = isSingleBuilding && nextAge && registry.getEntity(first.defId).production?.canAdvanceAge
    ? ageAdvanceIssue(first.id, nextAge) : undefined;
  const selectionKey = sel.map(e => [e.id, e.activeAbility?.id, seconds(e.activeAbility?.remainingTicks),
    seconds(e.abilityCooldownTicks), e.garrisonCount].join('/')).join(',');
  const cmdKey = `${selectionKey}:${isSingleBuilding}:${game.villagerBuildTab}:${p0.age}:${ageIssue ?? ''}:${game.pendingBuildDefId ?? ''}:${game.attackOrder}:${p0.researchedTechIds.join(',')}:${resKey}:${queueKey}:${civicKey}`;
  if (cmdKey === lastCommandKey) {
    syncProductionProgress(first);
    return;
  }
  lastCommandKey = cmdKey;

  const hoveredIndex = hoveredCmdIndex;
  hideCmdTooltip();
  cmdGridEl.innerHTML = '';
  activeCommandHotkeys.clear();
  commandTitleEl.textContent = isSingleBuilding ? '生产与发展' : hasVillager ? '建造' : '战术指令';

  const abilities = abilityButtons(sel, p0.playerId);
  const addBtn = createButtonAppender(p0, new Set(abilities.map(a => a.explicitKey)));
  if (isSingleBuilding) {
    addProductionCommands(first, p0, civ, addBtn, ageIssue);
    addCivicCommands(first, p0, addBtn);
  } else if (hasVillager) {
    addVillagerCommands(sel, p0, civ, addBtn, updateHud);
  } else if (sel.some(e => e.kind === 'unit')) {
    addTacticalCommands(sel, addBtn, updateHud);
  }
  for (const button of abilities) addBtn(button);
  if (sel.length === 1 && first.kind === 'unit' && registry.getEntity(first.defId).garrison) {
    addBtn({ title: '全体下车', explicitKey: 'U', costHtml: '让全部乘员在车旁下车',
      disabled: !first.garrisonCount, fallbackIconKey: 'carry',
      onClick: () => sendCommand({ type: 'ungarrison', playerId: p0.playerId, buildingId: first.id }) });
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
  syncProductionProgress(first);
  // Rebuilds happen on every resource tick; keep the tooltip on the tile under the cursor.
  const stillHovered = cmdGridEl.children[hoveredIndex];
  if (stillHovered?.matches(':hover')) stillHovered.dispatchEvent(new Event('mouseenter'));
}

/** Live training/research progress on the tile of the item at the head of the queue. */
function syncProductionProgress(first: EntityRenderState): void {
  const head = first.productionQueue?.[0];
  const progress = head ? Math.min(1, head.progressTicks / Math.max(1, head.totalTicks)) : 0;
  for (const tile of cmdGridEl.querySelectorAll<HTMLElement>('[data-queue-id]')) {
    if (head && tile.dataset.queueId === head.id) tile.style.setProperty('--progress', progress.toFixed(3));
    else tile.style.removeProperty('--progress');
  }
}
