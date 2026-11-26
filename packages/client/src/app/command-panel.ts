import { AGE_ORDER, type CivilizationDef, type EntityRenderState, type PlayerHudState, type ResourceBundle } from '@empire/contracts';
import { hudIcon, type HudIconKey } from '../ui/svg-icons.js';
import { assets, game, registry, sendCommand, setAttackMoveMode, showToast, sound } from './game-state.js';

const cmdTooltipEl = document.getElementById('cmd-tooltip') as HTMLDivElement;
const vilBuildTabsEl = document.getElementById('vil-build-tabs')!;
const cmdGridEl = document.getElementById('command-grid')!;
const commandPanelEl = document.getElementById('command-panel')!;
const commandTitleEl = document.getElementById('command-title')!;

interface CommandButton {
  title: string;
  costHtml: string;
  onClick: () => void;
  tooltipHtml?: string;
  active?: boolean;
  affordable?: boolean;
  explicitKey?: string;
  iconDefId?: string;
  fallbackIconKey?: HudIconKey;
}
type AddButton = (button: CommandButton) => void;

export const activeCommandHotkeys = new Map<string, () => void>();
let lastCommandKey = '';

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

function createButtonAppender(p0: PlayerHudState): AddButton {
  const hotkeyPool = ['Q', 'W', 'E', 'R', 'F', 'G', 'Z', 'X', 'C', 'V'];
  let hkIdx = 0;

  return opts => {
    const key = opts.explicitKey ?? hotkeyPool[hkIdx++];
    const iconUrl = opts.iconDefId ? assets.getIconUrl(opts.iconDefId, p0.archStyle, p0.age) : undefined;
    const glyphHtml = iconUrl
      ? `<img class="cmd-icon" src="${iconUrl}" alt="" />`
      : hudIcon(opts.fallbackIconKey ?? 'research');
    const btn = document.createElement('button');
    btn.className = `cmd-btn${opts.active ? ' active' : ''}${opts.affordable === false ? ' cant-afford' : ''}`;
    btn.setAttribute('aria-label', opts.title + (key ? `（${key}）` : ''));
    const shortTitle = opts.title.replace(/^(训练 |研发 |升至)/, '');
    btn.innerHTML = `
      ${key ? `<span class="cmd-btn-key">${key}</span>` : ''}
      <span class="cmd-icon-frame">${glyphHtml}</span>
      <span class="cmd-btn-title">${shortTitle}</span>
      ${opts.affordable !== undefined && opts.costHtml ? `<span class="cmd-btn-cost">${opts.costHtml}</span>` : ''}
    `;
    btn.addEventListener('click', opts.onClick);
    const costNote = opts.affordable !== undefined
      ? `<div class="tip-cost"><span>花费</span>${opts.costHtml}</div>`
      : `<br/>${opts.costHtml}`;
    const tip = (opts.tooltipHtml ?? `<strong>${opts.title}</strong>`) + (opts.costHtml ? costNote : '');
    const showTip = () => showCmdTooltip(tip, btn);
    btn.addEventListener('mouseenter', showTip);
    btn.addEventListener('focus', showTip);
    btn.addEventListener('mouseleave', hideCmdTooltip);
    btn.addEventListener('blur', hideCmdTooltip);
    cmdGridEl.appendChild(btn);
    if (key) {
      activeCommandHotkeys.set(`Key${key}`, opts.onClick);
    }
  };
}

function addProductionCommands(first: EntityRenderState, p0: PlayerHudState, civ: CivilizationDef, addBtn: AddButton): void {
  const bDef = registry.entities.get(first.defId);
  const trainableIds = [...(bDef?.production?.trainableIds ?? [])];
  if (first.defId === 'castle' && !trainableIds.includes(civ.uniqueUnitId)) {
    trainableIds.unshift(civ.uniqueUnitId);
  }

  for (const uId of trainableIds) {
    if (civ.disabledEntityIds.includes(uId)) continue;
    const uDef = registry.resolveEntityDef(uId, p0.civId, p0.age, new Set(p0.researchedTechIds));
    if (AGE_ORDER.indexOf(uDef.age) > AGE_ORDER.indexOf(p0.age)) continue;
    const w = uDef.combat?.weapons[0];
    const atkText = w
      ? Object.entries(w.damageByClass)
          .map(([k, v]) => `${k}:${v}`)
          .join(' ')
      : '无';
    addBtn({
      title: `训练 ${uDef.displayName}`,
      costHtml: formatCostHtml(uDef.cost, p0.resources),
      affordable: canAfford(p0.resources, uDef.cost),
      iconDefId: uId,
      fallbackIconKey: 'sword',
      tooltipHtml: `<strong>${uDef.displayName}</strong>${uId === civ.uniqueUnitId ? ' <span class="hl-purple">[文明专属]</span>' : ''}<br/>生命 ${uDef.health?.maxHp ?? 0} · 近/远护甲 ${uDef.health?.armorByClass.melee ?? 0}/${uDef.health?.armorByClass.pierce ?? 0} · 攻击 ${atkText}`,
      onClick: () => {
        sound.playSelectBuilding();
        sendCommand({ type: 'train', playerId: 0, buildingId: first.id, unitDefId: uId, count: 1 });
      },
    });
  }

  const researchIds = [...(bDef?.production?.researchableIds ?? [])];
  if (first.defId === 'castle') {
    for (const ut of civ.uniqueTechIds) {
      if (!researchIds.includes(ut)) researchIds.push(ut);
    }
  }
  for (const techId of researchIds) {
    if (civ.disabledTechIds.includes(techId) || p0.researchedTechIds.includes(techId)) continue;
    const tDef = registry.techs.get(techId);
    if (!tDef || AGE_ORDER.indexOf(tDef.age) > AGE_ORDER.indexOf(p0.age)) continue;
    if (tDef.requiresTechIds.some((req) => !p0.researchedTechIds.includes(req))) continue;
    addBtn({
      title: `研发 ${tDef.displayName}`,
      costHtml: formatCostHtml(tDef.cost, p0.resources),
      affordable: canAfford(p0.resources, tDef.cost),
      fallbackIconKey: 'research',
      tooltipHtml: `<strong>${tDef.displayName}</strong><br/>${tDef.description}`,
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
          fallbackIconKey: 'ageUp',
          tooltipHtml: `<strong>晋升 ${ageDef.displayName}</strong><br/>解锁全新建筑、精锐兵种、高阶科技与建筑外观蜕变！`,
          onClick: () => {
            sound.playSelectBuilding();
            sendCommand({
              type: 'advance_age',
              playerId: 0,
              buildingId: first.id,
              targetAge: nextAge,
            });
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
      ? ['house', 'farm', 'lumber_camp', 'mill', 'mining_camp', 'market', 'town_center']
      : [
          'barracks',
          'palisade_wall',
          'archery_range',
          'stable',
          'blacksmith',
          'watch_tower',
          'stone_wall',
          'monastery',
          'siege_workshop',
          'university',
          'castle',
          'wonder',
        ];
  for (const bId of buildables) {
    if (civ.disabledEntityIds.includes(bId)) continue;
    const bDef = registry.resolveEntityDef(bId, p0.civId, p0.age, new Set(p0.researchedTechIds));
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
        setAttackMoveMode(false);
        game.pendingBuildDefId = game.pendingBuildDefId === bId ? null : bId;
        invalidateCommands();
        if (game.pendingBuildDefId) {
          showToast(`建造模式：左键绿框空地放置【${bDef.displayName}】，按住 Shift 可连续摆放`);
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
    onClick: () => sendCommand({ type: 'stop', playerId: 0, entityIds: sel.map((e) => e.id) }),
  });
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
  const cmdKey = `${sel.map(e => e.id).join(',')}:${isSingleBuilding}:${game.villagerBuildTab}:${p0.age}:${game.pendingBuildDefId ?? ''}:${game.attackMoveMode}:${p0.researchedTechIds.join(',')}:${resKey}`;
  if (cmdKey === lastCommandKey) return;
  lastCommandKey = cmdKey;

  hideCmdTooltip();
  cmdGridEl.innerHTML = '';
  activeCommandHotkeys.clear();
  commandTitleEl.textContent = isSingleBuilding ? '生产与发展' : hasVillager ? '建造' : '战术指令';

  const addBtn = createButtonAppender(p0);
  if (isSingleBuilding) {
    addProductionCommands(first, p0, civ, addBtn);
  } else if (hasVillager) {
    addVillagerCommands(sel, p0, civ, addBtn, updateHud);
  } else if (sel.some(e => e.kind === 'unit')) {
    addTacticalCommands(sel, addBtn, updateHud);
  }
  commandPanelEl.hidden = cmdGridEl.childElementCount === 0;
  cmdGridEl.style.setProperty('--cols', String(Math.min(6, cmdGridEl.childElementCount)));
}
