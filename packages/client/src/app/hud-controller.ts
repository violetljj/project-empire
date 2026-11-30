import { AGE_ORDER, MILLI_TILE, SIM_TPS, type AIDifficulty, type AutopilotMode, type PlayerHudState, type RenderSnapshot, type SeasonId, type SimCommand, type Vec2i } from '@empire/contracts';
import { getCivCrestSvg, hudIcon } from '../ui/svg-icons.js';
import { EventTicker, victoryObjective } from '../ui/event-ticker.js';
import { ImperialPolicyPanel } from '../ui/imperial-policy-panel.js';
import { CampaignDirectiveBar } from '../ui/campaign-directive-bar.js';
import type { AdvisorAction } from '../ui/advisor-guide.js';
import { ChronicleDrawer } from '../ui/chronicle-drawer.js';
import { setCampaignMapOverlay } from '../render/battle-overlay.js';
import { addMinimapFlare } from '../render/minimap.js';
import { mountRichTooltip } from '../ui/rich-tooltip.js';
import { canvas, centerOnTownCenter, game, getSelectedEntities, isIdleMilitary, minimapCanvas, registry,
  sendCommand, setAttackOrder, setFlareMode, showToast, sound } from './game-state.js';
import { AGE_ROMAN } from './entity-presentation.js';
import { bindBuildTabs, clearCommandSelection, invalidateCommands, mountBuildTabs, renderCommandButtons, resetCommandPanel } from './command-panel.js';
import { renderSelectionDetails } from './selection-panel.js';
import { SystemUnlocks } from './system-unlocks.js';
import { tradeoffMarkup } from '../ui/tradeoff-text.js';
import { TermsOfferCard } from '../ui/endgame-terms.js';
import { getGamePreferences } from './game-preferences.js';
import { mountGathererCounts, updateGathererCounts } from './gatherer-counts.js';
import { clearBuildingRuins, getActiveBuildingRuins, rebuildAllRuins, recordBuildingRuins, syncReinforcementControlGroups } from './building-ruins.js';

export { activeCommandHotkeys, invalidateCommands } from './command-panel.js';

const cgBarEl = document.getElementById('control-group-bar') as HTMLDivElement;
const resFoodEl = document.getElementById('res-food')!;
const resWoodEl = document.getElementById('res-wood')!;
const resGoldEl = document.getElementById('res-gold')!;
const resStoneEl = document.getElementById('res-stone')!;
const resPopEl = document.getElementById('res-pop')!;
const resourceCounters = [
  ['food', resFoodEl], ['wood', resWoodEl], ['gold', resGoldEl], ['stone', resStoneEl],
] as const;
const resourceCells = resourceCounters.map(([kind, counter]) => ({ kind, counter, cell: counter.closest<HTMLElement>('[data-res-cell]')! }));
const popCell = resPopEl.closest<HTMLElement>('.population')!;
const idleWorkers = document.querySelector<HTMLButtonElement>('#btn-idle-vil')!;
const idleArmy = document.querySelector<HTMLButtonElement>('#btn-idle-mil')!;
const civCrestSlotEl = document.getElementById('civ-crest-slot')!;
const civBadgeEl = document.getElementById('civ-badge')!;
const ageBadgeEl = document.getElementById('age-badge')!;
const agePipEls = Array.from(document.querySelectorAll<HTMLElement>('#age-pips > i'));
const clockEl = document.getElementById('match-clock')!;
const victoryEl = document.getElementById('victory-countdown')!;
const objectiveEl = document.getElementById('victory-objective')!;
const victoryClockEl = document.getElementById('victory-clock')!;
const eventTicker = new EventTicker(document.getElementById('event-ticker')!);
let imperialPolicy: ImperialPolicyPanel;
let campaignBar: CampaignDirectiveBar;
let chronicleDrawer: ChronicleDrawer;
let focusFrame = 0;
const hashEl = document.getElementById('hash-readout')!;
const muteBtnEl = document.getElementById('btn-mute') as HTMLButtonElement;
const selectionPanelEl = document.getElementById('selection-panel')!;
const difficultyNames: Record<AIDifficulty, string> = { casual: '休闲', standard: '标准', hard: '困难', grandmaster: '宗师' };
const modeNames: Record<AutopilotMode, string> = {
  full: '全权托管', economy: '只托内政（手打团战）', military: '只托军团（安心种田）',
};
const autopilotButton = document.createElement('button');
const shelterButton = document.createElement('button');
const rebuildButton = document.createElement('button');
const autopilotStatus = document.createElement('section');
const autopilotIntent = document.createElement('span');
const autopilotLevel = document.createElement('select');
const autopilotMode = document.createElement('select');
const civBuff = document.createElement('span');
const seasonPill = document.createElement('span');
const treatyPill = document.createElement('span');
const seasonNames: Record<SeasonId, string> = { spring: '春霖', summer: '盛夏', autumn: '金秋', winter: '霜冬' };
const prestigeButton = document.createElement('button');
const prestigeValue = document.createElement('strong');
const activeEdict = document.createElement('span');
const edictPanel = document.createElement('section');
const edictCooldown = document.createElement('small');
const edictButtons = new Map<string, HTMLButtonElement>();

let lastCivCrestId = '';

function sendDeputyOrOrder(command: SimCommand): void {
  if (command.type === 'set_player_autopilot' && game.network) {
    if (game.autopilotAllowed && !game.readOnly && !game.matchEnded) game.network.queueCommand(command);
    return;
  }
  sendCommand(command);
}

function requestAutopilot(changeSettings = false): void {
  const snapshot = game.latestSnapshot;
  const player = snapshot?.players.find(p => p.playerId === game.localPlayerId);
  if (!player || player.defeated || game.matchEnded || game.readOnly || !game.autopilotAllowed) return;
  sendDeputyOrOrder({
    type: 'set_player_autopilot', playerId: player.playerId,
    enabled: changeSettings || !player.autopilotEnabled,
    difficulty: changeSettings ? autopilotLevel.value as AIDifficulty : player.autopilotDifficulty ?? 'grandmaster',
    mode: changeSettings ? autopilotMode.value as AutopilotMode : player.autopilotMode ?? 'full',
  });
}

export function toggleAutopilot(): void { requestAutopilot(); }

function issueAdvisorAction(action: AdvisorAction, toggle = false): void {
  const snapshot = game.latestSnapshot;
  const player = snapshot?.players.find(p => p.playerId === game.localPlayerId);
  if (!player || player.defeated || game.matchEnded || game.readOnly || snapshot?.viewerPlayerId !== player.playerId) return;
  if (action === 'shelter') {
    if (toggle || !player.autoShelterVillagers) sendCommand({
      type: 'toggle_auto_shelter', playerId: player.playerId, enabled: toggle ? !player.autoShelterVillagers : true,
    });
  } else if (game.autopilotAllowed && (action === 'military' || action === 'economy')) {
    sendDeputyOrOrder({type: 'set_player_autopilot', playerId: player.playerId, enabled: true, mode: action,
      difficulty: player.autopilotDifficulty ?? 'grandmaster'});
    if (action === 'military') {
      const home = snapshot.entities.find(e => e.ownerId === player.playerId && e.kind === 'building' && e.hp > 0 &&
        (e.constructionProgress ?? 1) >= 1 && registry.entities.get(e.defId)?.production?.canAdvanceAge);
      if (home) sendCommand({ type: 'set_campaign_directive', playerId: player.playerId,
        directive: { kind: 'defend_zone', x: home.x, y: home.y, radiusTiles: 10, retreatLossPct: 35, avoidCastles: true } });
    }
  }
}

function mountAutopilot(): void {
  const controls = document.querySelector<HTMLElement>('.field-controls')!;
  controls.setAttribute('aria-label', '战场指挥');
  autopilotButton.id = 'btn-autopilot';
  autopilotButton.innerHTML = railFace('regent', '托管');
  autopilotButton.dataset.tipTitle = 'AI 智能托管';
  autopilotButton.dataset.tipKey = 'F6';
  autopilotButton.dataset.tip = '开启或关闭副官托管，支持全权、内政或军团分工';
  autopilotButton.setAttribute('aria-label', '切换 AI 托管（F6）');
  autopilotButton.setAttribute('aria-pressed', 'false');
  autopilotButton.setAttribute('aria-controls', 'autopilot-status');
  autopilotButton.disabled = true;
  autopilotButton.addEventListener('click', toggleAutopilot);
  shelterButton.id = 'btn-auto-shelter';
  shelterButton.type = 'button';
  shelterButton.innerHTML = railFace('shelter', '避难');
  shelterButton.dataset.tipTitle = '自动避难';
  shelterButton.dataset.tip = '遇袭时村民就近躲入驻防建筑，再点一次关闭';
  shelterButton.setAttribute('aria-label', '自动避难');
  shelterButton.setAttribute('aria-pressed', 'false');
  shelterButton.disabled = true;
  shelterButton.addEventListener('click', () => issueAdvisorAction('shelter', true));
  window.addEventListener('empire:advisor-action', event => issueAdvisorAction((event as CustomEvent<AdvisorAction>).detail));
  rebuildButton.id = 'btn-rebuild-ruins';
  rebuildButton.type = 'button';
  rebuildButton.hidden = true;
  rebuildButton.innerHTML = `${railFace('rebuild', '重建')}<b class="rail-count"></b>`;
  rebuildButton.dataset.tipTitle = '一键重建';
  rebuildButton.dataset.tip = '优先派选中的村民，其次派空闲村民，在原来的位置重建。';
  rebuildButton.addEventListener('click', () => rebuildAllRuins(getSelectedEntities()));
  controls.append(autopilotButton, shelterButton, rebuildButton);

  autopilotStatus.id = 'autopilot-status';
  autopilotStatus.className = 'glass';
  autopilotStatus.hidden = true;
  autopilotStatus.setAttribute('aria-label', 'AI 托管控制');
  autopilotIntent.setAttribute('role', 'status');
  autopilotLevel.setAttribute('aria-label', '托管难度');
  for (const [value, label] of Object.entries(difficultyNames)) autopilotLevel.add(new Option(label, value));
  autopilotMode.setAttribute('aria-label', '托管分工');
  for (const [value, label] of Object.entries(modeNames)) autopilotMode.add(new Option(label, value));
  for (const choice of [autopilotLevel, autopilotMode]) choice.addEventListener('change', () => requestAutopilot(true));
  const takeOver = document.createElement('button');
  takeOver.textContent = '接管';
  takeOver.setAttribute('aria-keyshortcuts', 'F6');
  takeOver.dataset.tipTitle = '接管部队';
  takeOver.dataset.tipKey = 'F6';
  takeOver.addEventListener('click', toggleAutopilot);
  autopilotStatus.append(autopilotIntent, autopilotLevel, autopilotMode, takeOver);
  victoryEl.after(autopilotStatus);
}

function renderAutopilot(player: PlayerHudState): void {
  const display = game.multiplayer && game.autopilotAllowed ? 'inline-flex' : '';
  if (autopilotButton.style.display !== display) autopilotButton.style.display = display;
  setDisabled(autopilotButton, player.defeated || game.matchEnded || game.readOnly || !game.autopilotAllowed);
  const enabled = !!player.autopilotEnabled && !autopilotButton.disabled;
  if (autopilotButton.getAttribute('aria-pressed') !== String(enabled)) autopilotButton.setAttribute('aria-pressed', String(enabled));
  setHidden(autopilotStatus, !enabled);
  if (!enabled) return;
  const difficulty = player.autopilotDifficulty ?? 'grandmaster';
  if (autopilotLevel.value !== difficulty) autopilotLevel.value = difficulty;
  const mode = player.autopilotMode ?? 'full';
  if (autopilotMode.value !== mode) autopilotMode.value = mode;
  renderDeputyIntent(autopilotIntent, player);
}

export function renderDeputyIntent(label: HTMLElement, player: PlayerHudState): void {
  const intent = player.strategicIntent;
  const summary = intent?.headline ?? `AI 托管中 · ${player.autopilotStatus || '等待决策'}`;
  if (label.textContent !== summary) label.textContent = summary;
  if (!intent) {
    if (label.dataset.tip !== undefined) { delete label.dataset.tip; delete label.dataset.tipTitle; }
    return;
  }
  const detail = `判断：${intent.rationale}\n应变：${intent.fallback}`;
  if (label.dataset.tipTitle !== summary) label.dataset.tipTitle = summary;
  if (label.dataset.tip !== detail) label.dataset.tip = detail;
}

function focusBattlefield(x: number, z: number): void {
  const rig = game.world?.cameraRig, map = game.currentMap;
  if (!rig || !map || !Number.isFinite(x) || !Number.isFinite(z) ||
      x < 0 || x >= map.width || z < 0 || z >= map.height) return;
  cancelAnimationFrame(focusFrame);
  addMinimapFlare(map, x, z, '#e4c580');
  if (document.documentElement.dataset.motion === 'reduced' || window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    rig.focusOnTile(x, z);
    return;
  }
  const start = performance.now(), fromX = rig.target.x, fromZ = rig.target.z;
  let previousX = fromX, previousZ = fromZ;
  const pan = (now: number) => {
    if (rig !== game.world?.cameraRig || previousX !== rig.target.x || previousZ !== rig.target.z) return;
    const progress = Math.min(1, (now - start) / 320);
    const blend = progress * progress * (3 - 2 * progress);
    rig.focusOnTile(fromX + (x - fromX) * blend, fromZ + (z - fromZ) * blend);
    previousX = rig.target.x;
    previousZ = rig.target.z;
    if (progress < 1) focusFrame = requestAnimationFrame(pan);
  };
  focusFrame = requestAnimationFrame(pan);
}

function mountEdicts(): void {
  prestigeButton.id = 'btn-prestige';
  prestigeButton.className = 'glass';
  prestigeButton.setAttribute('aria-label', '帝国威望与敕令');
  prestigeButton.dataset.tipTitle = '帝国威望';
  prestigeButton.dataset.tip = '战斗与发育积累威望，点击可查看或颁布帝国敕令';
  prestigeButton.disabled = true;
  activeEdict.id = 'active-edict';
  activeEdict.hidden = true;
  prestigeButton.innerHTML = hudIcon('prestige');
  prestigeButton.append(prestigeValue, activeEdict);
  edictPanel.id = 'edict-panel';
  edictPanel.popover = 'auto';
  edictPanel.setAttribute('aria-labelledby', 'edict-heading');
  prestigeButton.popoverTargetElement = edictPanel;
  const heading = document.createElement('h2');
  heading.id = 'edict-heading';
  heading.textContent = '帝国敕令';
  heading.append(edictCooldown);
  edictPanel.append(heading);
  for (const edict of registry.edicts.values()) {
    const card = document.createElement('button');
    card.type = 'button';
    card.dataset.edict = edict.id;
    const name = document.createElement('strong');
    name.textContent = edict.displayName;
    const cost = document.createElement('b');
    cost.innerHTML = `${hudIcon('prestige')}<span>${edict.prestigeCost} 威望</span>`;
    const detail = document.createElement('div');
    detail.className = 'edict-terms';
    detail.innerHTML = tradeoffMarkup(edict.description);
    card.append(name, cost, detail);
    card.addEventListener('click', () => {
      const snapshot = game.latestSnapshot;
      if (!snapshot || card.disabled || game.matchEnded) return;
      sendCommand({ type: 'enact_edict', playerId: snapshot.viewerPlayerId, edictId: edict.id });
      edictPanel.hidePopover();
    });
    edictButtons.set(edict.id, card);
    edictPanel.append(card);
  }
  // Space activates the focused native button while the map also uses Space to recenter.
  for (const el of [prestigeButton, edictPanel]) el.addEventListener('keydown', event => {
    if (event.code === 'Space') event.stopPropagation();
  });
  document.getElementById('civ-crest-btn')!.after(prestigeButton, edictPanel);
}

function renderEdicts(player: PlayerHudState): void {
  const prestige = player.prestige ?? 0;
  if (prestigeValue.dataset.value !== String(prestige)) {
    prestigeValue.dataset.value = String(prestige);
    prestigeValue.textContent = `${prestige}/100`;
    prestigeButton.dataset.tipMeta = `当前 ${prestige} / 100`;
    prestigeButton.style.setProperty('--prestige', `${prestige}%`);
  }
  setDisabled(prestigeButton, player.defeated || game.matchEnded || game.readOnly || game.latestSnapshot?.viewerPlayerId !== game.localPlayerId);
  if (prestigeButton.disabled && edictPanel.matches(':popover-open')) edictPanel.hidePopover();
  const decree = player.activeEdict;
  setHidden(activeEdict, !decree || decree.remainingTicks <= 0);
  if (decree && !activeEdict.hidden) {
    const label = `${decree.label} ${Math.ceil(decree.remainingTicks / SIM_TPS)}s`;
    if (activeEdict.textContent !== label) activeEdict.textContent = label;
  }
  const cooldown = player.edictCooldownTicks ?? 0;
  const label = cooldown > 0 ? `冷却 ${Math.ceil(cooldown / SIM_TPS)}s` : '';
  if (edictCooldown.textContent !== label) edictCooldown.textContent = label;
  for (const [id, card] of edictButtons) {
    setDisabled(card, prestigeButton.disabled || !activeEdict.hidden || cooldown > 0 || prestige < registry.edicts.get(id)!.prestigeCost);
  }
}

// Keep unchanged buttons and portraits mounted across snapshot and input callbacks.
const markupByElement = new WeakMap<HTMLElement, string>();
const liveGroupIds = new Set<number>();
const selectedSlots: number[] = [];
function setMarkup(el: HTMLElement, html: string): void {
  if (markupByElement.get(el) === html) return;
  el.innerHTML = html;
  markupByElement.set(el, html);
}

export function renderControlGroupBar(): void {
  const { latestSnapshot, controlGroups } = game;
  if (!latestSnapshot) return;
  if (!controlGroups.size) {
    setMarkup(cgBarEl, '');
    return;
  }
  liveGroupIds.clear();
  for (const entity of latestSnapshot.entities) liveGroupIds.add(entity.id);
  const items: string[] = [];

  const nums = Array.from(controlGroups.keys()).sort((a, b) => a - b);
  for (const num of nums) {
    const members = controlGroups.get(num)!;
    let count = 0;
    for (const id of members) if (liveGroupIds.has(id)) members[count++] = id;
    if (!count) {
      controlGroups.delete(num);
      continue;
    }
    members.length = count;
    items.push(`<button class="cg-pill" data-group="${num}" title="选择第 ${num} 编队（${count}）"><strong>${num}</strong><span>×${count}</span></button>`);
  }
  setMarkup(cgBarEl, items.join(''));
}

/** Field-rail face: a monoline glyph above a two-character label. */
function railFace(icon: Parameters<typeof hudIcon>[0], label: string): string {
  return `<span class="rail-glyph" aria-hidden="true">${hudIcon(icon)}</span><span class="rail-label">${label}</span>`;
}

function putText(el: Element, text: string): void {
  if (el.textContent !== text) el.textContent = text;
}

function setHidden(el: HTMLElement, hidden: boolean): void {
  if (el.hidden !== hidden) el.hidden = hidden;
}

function setDisabled(el: HTMLButtonElement, disabled: boolean): void {
  if (el.disabled !== disabled) el.disabled = disabled;
}

function updateIdleCount(button: HTMLButtonElement, count: number, readOnly: boolean): void {
  setDisabled(button, readOnly);
  const label = `当前空闲 ${count}`;
  if (button.dataset.tipMeta === label) return;
  button.dataset.tipMeta = label;
  const counter = button.querySelector('strong')!;
  putText(counter, String(count));
  counter.classList.toggle('zero', count === 0);
  button.classList.toggle('has-idle', count > 0);
}

const pendingFlashes = new Map<HTMLElement, string>();
let flashFrame = 0;

function setTickingValue(el: HTMLElement, value: number, text = String(value)): void {
  const prev = el.dataset.value;
  if (prev !== undefined && Number(prev) !== value) {
    el.classList.remove('tick-up', 'tick-down');
    pendingFlashes.set(el, value > Number(prev) ? 'tick-up' : 'tick-down');
    if (!flashFrame) {
      // Let the browser paint the cleared class before restarting the CSS animation.
      flashFrame = requestAnimationFrame(() => {
        flashFrame = requestAnimationFrame(() => {
          for (const [counter, direction] of pendingFlashes) counter.classList.add(direction);
          pendingFlashes.clear();
          flashFrame = 0;
        });
      });
    }
  }
  if (prev !== String(value)) el.dataset.value = String(value);
  putText(el, text);
}

function renderTopBar(latestSnapshot: RenderSnapshot, p0: PlayerHudState): void {
  const readOnly = game.readOnly || game.matchEnded || latestSnapshot.viewerPlayerId !== game.localPlayerId;
  updateGathererCounts(readOnly ? undefined : p0);
  imperialPolicy.update(p0);
  renderEdicts(p0);
  const buff = p0.activeCivBuff;
  setHidden(civBuff, !buff || buff.remainingTicks <= 0);
  if (buff && !civBuff.hidden) {
    const label = `${buff.label} ${Math.ceil(buff.remainingTicks / SIM_TPS)}s`;
    if (civBuff.textContent !== label) civBuff.textContent = label;
  }
  for (const { kind, counter, cell } of resourceCells) {
    const amount = p0.resources[kind];
    setTickingValue(counter, amount);
    const workers = readOnly ? 0 : (p0.gatherersByResource?.[kind] ?? 0);
    const meta = `储备 ${amount} · 采集 ${workers} 人`;
    if (cell.dataset.tipMeta !== meta) cell.dataset.tipMeta = meta;
  }
  setTickingValue(resPopEl, p0.population, `${p0.population} / ${p0.populationCap}`);
  const remaining = p0.populationCap - p0.population;
  const nearCap = remaining > 0 && remaining <= 2;
  popCell.classList.toggle('capped', remaining <= 0);
  popCell.classList.toggle('near-cap', nearCap);
  const popState = remaining <= 0 ? ' · 已达人口上限' : nearCap ? ` · 仅余 ${remaining} 人口` : '';
  const popMeta = `${p0.population} / ${p0.populationCap}${popState}`;
  if (popCell.dataset.tipMeta !== popMeta) popCell.dataset.tipMeta = popMeta;

  let idleMilitary = 0;
  if (!readOnly) for (const e of latestSnapshot.entities) {
    if (e.ownerId === p0.playerId && isIdleMilitary(e)) idleMilitary++;
  }
  updateIdleCount(idleWorkers, readOnly ? 0 : p0.idleVillagerIds.length, readOnly);
  updateIdleCount(idleArmy, idleMilitary, readOnly);

  const civ = registry.civilizations.get(p0.civId);
  if (lastCivCrestId !== p0.civId) {
    lastCivCrestId = p0.civId;
    civCrestSlotEl.innerHTML = getCivCrestSvg(p0.civId);
  }
  putText(civBadgeEl, civ?.displayName ?? p0.civId);
  putText(ageBadgeEl, `${AGE_ROMAN[p0.age] ?? 'I'} ${registry.ages.get(p0.age)?.displayName ?? p0.age}`);
  const ageIndex = AGE_ORDER.indexOf(p0.age);
  agePipEls.forEach((pip, index) => pip.classList.toggle('on', index <= ageIndex));

  putText(clockEl, formatClock(Math.floor(latestSnapshot.tick / SIM_TPS)));
  renderMatchRules(latestSnapshot);
  const countdown = latestSnapshot.victoryCountdown;
  setHidden(victoryEl, !countdown);
  if (countdown) {
    const owner = latestSnapshot.players.find(p => p.playerId === countdown.ownerPlayerId);
    const realm = owner && (registry.civilizations.get(owner.civId)?.displayName ?? owner.name);
    putText(objectiveEl, `${realm ?? '帝国'} · ${victoryObjective[countdown.kind]}胜利倒计时`);
    putText(victoryClockEl, formatClock(Math.ceil(countdown.remainingTicks / SIM_TPS)));
  }
  putText(hashEl, `SYNC 0x${latestSnapshot.stateHash.toString(16).padStart(8, '0')}`);
}

function renderMatchRules({ season, waterFrozen, treatyRemainingTicks = 0 }: RenderSnapshot): void {
  setHidden(seasonPill, !season);
  if (season) {
    if (seasonPill.dataset.season !== season) seasonPill.dataset.season = season;
    const label = season === 'winter' && waterFrozen ? '霜冬·冰封' : seasonNames[season];
    if (seasonPill.textContent !== label) seasonPill.textContent = label;
  }
  setHidden(treatyPill, treatyRemainingTicks <= 0);
  if (treatyRemainingTicks > 0) {
    const label = `停战 ${formatClock(Math.ceil(treatyRemainingTicks / SIM_TPS))}`;
    if (treatyPill.textContent !== label) treatyPill.textContent = label;
  }
}

function formatClock(seconds: number): string {
  return `${String(Math.floor(seconds / 60)).padStart(2, '0')}:${String(seconds % 60).padStart(2, '0')}`;
}

/** Native deltas retain slots across the two paint buffers. Resolve the displayed
 * records in snapshot order, falling back on a selection change or a slot move. */
function selectedForHud(entities: RenderSnapshot['entities'], ids: ReadonlySet<number>): RenderSnapshot['entities'] {
  const selected: RenderSnapshot['entities'] = [];
  if (ids.size === selectedSlots.length) {
    for (const slot of selectedSlots) {
      const entity = entities[slot];
      if (!entity || !ids.has(entity.id)) break;
      selected.push(entity);
    }
    if (selected.length === ids.size) return selected;
  }
  selectedSlots.length = selected.length = 0;
  for (let slot = 0; slot < entities.length; slot++) {
    const entity = entities[slot]!;
    if (!ids.has(entity.id)) continue;
    selectedSlots.push(slot);
    selected.push(entity);
    if (selected.length === ids.size) break;
  }
  return selected;
}

export function updateHud(): void {
  const { latestSnapshot, selectedIds } = game;
  if (!latestSnapshot) return;
  const readOnly = game.readOnly || game.matchEnded || latestSnapshot.viewerPlayerId !== game.localPlayerId;
  const contextChanged = !lastHudSnapshot || latestSnapshot.tick < lastHudSnapshot.tick ||
    latestSnapshot.viewerPlayerId !== lastHudSnapshot.viewerPlayerId || game.localPlayerId !== lastLocalPlayer ||
    readOnly !== lastReadOnly || game.autopilotAllowed !== lastDeputyPermission;
  if (contextChanged || latestSnapshot !== lastHudSnapshot) {
    lastHudSnapshot = latestSnapshot;
    lastReadOnly = readOnly;
    lastLocalPlayer = game.localPlayerId;
    lastDeputyPermission = game.autopilotAllowed;
    recordBuildingRuins(latestSnapshot);
    syncReinforcementControlGroups(latestSnapshot);
    setCampaignMapOverlay(latestSnapshot, game.localPlayerId, game.world?.terrain.getHeightAtWorld);
    chronicleDrawer.update(latestSnapshot);
    const local = latestSnapshot.players.find(p => p.playerId === game.localPlayerId);
    campaignBar.update(local, latestSnapshot.mapWidth, latestSnapshot.mapHeight, !readOnly, game.autopilotAllowed);
    if (local) renderAutopilot(local);
    systemUnlocks.sync(local && !readOnly ? { player: local, snapshot: latestSnapshot, diplomacyLocked: game.diplomacyLocked } : undefined,
      getGamePreferences().revealAllSystems || game.multiplayer);
    termsOffer ??= new TermsOfferCard(registry, sendCommand, document.getElementById('hud')!);
    termsOffer.update(local, latestSnapshot, !readOnly && !!local && !local.defeated);
    setDisabled(shelterButton, readOnly || !local || local.defeated);
    const shelter = String(!readOnly && !!local?.autoShelterVillagers);
    if (shelterButton.getAttribute('aria-pressed') !== shelter) shelterButton.setAttribute('aria-pressed', shelter);
    eventTicker.update(latestSnapshot);
    statsCadence.update(contextChanged);
  }
  const p0 = latestSnapshot.players.find(p => p.playerId === latestSnapshot.viewerPlayerId) ?? latestSnapshot.players[0];
  const sel = p0 && selectedIds.size ? selectedForHud(latestSnapshot.entities, selectedIds) : undefined;
  if (sel && sel.length < selectedIds.size) {
    const present = new Set(sel.map(e => e.id));
    for (const id of selectedIds) if (!present.has(id)) selectedIds.delete(id);
  }
  setHidden(selectionPanelEl, !sel?.length);
  if (p0 && sel?.length) renderSelectionDetails(sel, p0, latestSnapshot, setMarkup);
  if (p0 && sel?.length && !readOnly) {
    commandsCleared = false;
    renderCommandButtons(sel.filter(e => e.ownerId === p0.playerId), p0, updateHud);
  } else if (!commandsCleared || game.attackOrder === 'set_rally' || game.attackOrder === 'land_transport') {
    clearCommandSelection();
    commandsCleared = true;
  }
}

/** Snapshot bursts share one statistics refresh. Deliver the trailing snapshot even if play pauses. */
export class HudStatsCadence {
  private next = -Infinity;
  private timer?: number;
  private frame?: number;
  constructor(private readonly paint: () => void) {}

  update(immediate = false): void {
    const now = performance.now();
    if (immediate || now >= this.next) {
      this.reset();
      this.next = now + 100;
      this.paint();
    } else if (this.timer === undefined && this.frame === undefined) {
      this.timer = window.setTimeout(() => {
        this.timer = undefined;
        this.frame = requestAnimationFrame(() => {
          this.frame = undefined;
          this.update(true);
        });
      }, this.next - now);
    }
  }

  reset(): void {
    if (this.timer !== undefined) clearTimeout(this.timer);
    if (this.frame !== undefined) cancelAnimationFrame(this.frame);
    this.frame = this.timer = undefined;
    this.next = -Infinity;
  }
}

let lastHudSnapshot: RenderSnapshot | undefined;
const systemUnlocks = new SystemUnlocks({ announce: text => showToast(text, 'success') });
let termsOffer: TermsOfferCard | undefined;
let lastLocalPlayer = -1, lastReadOnly = true, lastDeputyPermission = false, commandsCleared = false;
const statsCadence = new HudStatsCadence(() => {
  const latestSnapshot = game.latestSnapshot;
  if (!latestSnapshot) return;
  const ruinCount = getActiveBuildingRuins().length;
  const canRebuild = ruinCount > 0 && !game.matchEnded && !game.readOnly && latestSnapshot.viewerPlayerId === game.localPlayerId &&
    latestSnapshot.entities.some(e => e.ownerId === game.localPlayerId && e.kind === 'unit' && e.hp > 0 &&
      e.action !== 'dead' && registry.entities.get(e.defId)?.tags.includes('villager'));
  setHidden(rebuildButton, !canRebuild);
  if (canRebuild) {
    putText(rebuildButton.querySelector('.rail-count')!, String(ruinCount));
    const label = `一键重建 ${ruinCount} 处废墟`;
    if (rebuildButton.getAttribute('aria-label') !== label) rebuildButton.setAttribute('aria-label', label);
  }
  const p0 = latestSnapshot.players.find(p => p.playerId === latestSnapshot.viewerPlayerId) ?? latestSnapshot.players[0];
  if (p0) renderTopBar(latestSnapshot, p0);
  renderControlGroupBar();
});

export function resetHudForSession(): void {
  statsCadence.reset();
  systemUnlocks.reset();
  termsOffer?.reset();
  lastHudSnapshot = undefined;
  commandsCleared = true;
  liveGroupIds.clear();
  selectedSlots.length = 0;
  clearBuildingRuins();
  rebuildButton.hidden = true;
  cancelAnimationFrame(focusFrame);
  campaignBar.reset();
  chronicleDrawer.reset();
  setCampaignMapOverlay(null, game.localPlayerId);
  updateGathererCounts();
  imperialPolicy.reset();
  eventTicker.reset();
  if (edictPanel.matches(':popover-open')) edictPanel.hidePopover();
  prestigeButton.disabled = true;
  activeEdict.hidden = true;
  victoryEl.hidden = true;
  civBuff.hidden = true;
  seasonPill.hidden = true;
  treatyPill.hidden = true;
  autopilotStatus.hidden = true;
  autopilotButton.disabled = true;
  autopilotButton.setAttribute('aria-pressed', 'false');
  shelterButton.disabled = true;
  shelterButton.setAttribute('aria-pressed', 'false');
  setMarkup(cgBarEl, '');
  cancelAnimationFrame(flashFrame);
  flashFrame = 0;
  pendingFlashes.clear();
  for (const el of [resFoodEl, resWoodEl, resGoldEl, resStoneEl, resPopEl]) {
    delete el.dataset.value;
    el.classList.remove('tick-up', 'tick-down');
  }
  selectionPanelEl.hidden = true;
  resetCommandPanel();
}

export function mountHudChrome(): void {
  mountRichTooltip();
  mountGathererCounts(() => { invalidateCommands(); updateHud(); });
  imperialPolicy = new ImperialPolicyPanel();
  const mountSvg = (id: string, key: Parameters<typeof hudIcon>[0]) => {
    const el = document.getElementById(id);
    if (el) el.innerHTML = hudIcon(key);
  };
  mountSvg('ico-food', 'food');
  mountSvg('ico-wood', 'wood');
  mountSvg('ico-gold', 'gold');
  mountSvg('ico-stone', 'stone');
  mountSvg('ico-pop', 'pop');
  mountSvg('ico-idle', 'idle');
  mountSvg('ico-idle-mil', 'sword');
  mountSvg('ico-tech-tree', 'techTree');
  mountSvg('ico-diplomacy', 'diplomacy');
  mountSvg('ico-flare', 'signalPin');
  mountSvg('ico-map-compass', 'compass');
  mountSvg('ico-lobby', 'lobbyBar');
  muteBtnEl.innerHTML = hudIcon('soundOn');
  const pauseBtn = document.querySelector<HTMLButtonElement>('.speed-btn[data-speed="0"]');
  if (pauseBtn) pauseBtn.innerHTML = hudIcon('pause');
  const centerTcBtn = document.getElementById('btn-center-tc');
  if (centerTcBtn) centerTcBtn.innerHTML = hudIcon('home');
  mountAutopilot();
  const caption = document.querySelector<HTMLElement>('.map-caption')!;
  campaignBar = new CampaignDirectiveBar(caption, canvas, minimapCanvas, {
    send: sendDeputyOrOrder,
    pickWorld: (x, y) => game.world?.cameraRig.screenToMilli(x, y, canvas.getBoundingClientRect()) ?? null,
    prepare: () => {
      setFlareMode(false);
      setAttackOrder(null);
      game.pendingBuildDefId = null;
      game.world?.updateBuildGhost(0, 0, 1, 1, false);
    },
    notify: showToast,
  });
  chronicleDrawer = new ChronicleDrawer(caption, focusBattlefield);
  window.addEventListener('empire:focus-world', event => {
    const point = (event as CustomEvent<Vec2i>).detail;
    if (point) focusBattlefield(point.x / MILLI_TILE, point.y / MILLI_TILE);
  });
  caption.querySelector('#btn-chronicle-drawer')!.addEventListener('click', () => campaignBar.close());
  caption.querySelector('#btn-campaign-directive')!.addEventListener('click', () => chronicleDrawer.close());
  mountEdicts();
  civBuff.id = 'civ-buff';
  civBuff.hidden = true;
  civBuff.setAttribute('role', 'timer');
  civBuff.setAttribute('aria-label', '文明增益剩余时间');
  seasonPill.id = 'season-pill';
  seasonPill.hidden = true;
  seasonPill.dataset.tipTitle = '当前季节';
  treatyPill.id = 'treaty-pill';
  treatyPill.hidden = true;
  treatyPill.dataset.tipTitle = '停战剩余时间';
  const conditions = document.createElement('span');
  conditions.className = 'match-conditions';
  conditions.append(civBuff, seasonPill, treatyPill);
  clockEl.before(conditions);
  mountBuildTabs();
}

interface HudActions {
  selectNextIdleVillager: () => void;
  openTechTree: () => void;
  openLobby: () => void;
  setSpeed: (speed: number) => void;
}

export function bindHudControls(actions: HudActions): void {
  document.getElementById('btn-idle-vil')?.addEventListener('click', actions.selectNextIdleVillager);
  document.getElementById('btn-center-tc')?.addEventListener('click', centerOnTownCenter);
  document.getElementById('btn-tech-tree')?.addEventListener('click', actions.openTechTree);
  document.getElementById('civ-crest-btn')?.addEventListener('click', actions.openTechTree);
  document.getElementById('btn-lobby')?.addEventListener('click', actions.openLobby);
  bindBuildTabs(updateHud);
  document.querySelectorAll<HTMLButtonElement>('.speed-btn:not([data-speed="0"])').forEach((btn) => {
    btn.addEventListener('click', () => actions.setSpeed(Number(btn.dataset.speed)));
  });
}
