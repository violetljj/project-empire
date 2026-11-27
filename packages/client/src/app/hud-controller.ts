import { AGE_ORDER, SIM_TPS, type AIDifficulty, type AutopilotMode, type PlayerHudState, type RenderSnapshot, type SeasonId } from '@empire/contracts';
import { getCivCrestSvg, hudIcon } from '../ui/svg-icons.js';
import { EventTicker, victoryObjective } from '../ui/event-ticker.js';
import { ImperialPolicyPanel } from '../ui/imperial-policy-panel.js';
import { centerOnTownCenter, game, getSelectedEntities, registry, sendCommand, sound } from './game-state.js';
import { AGE_ROMAN } from './entity-presentation.js';
import { bindBuildTabs, clearCommandSelection, invalidateCommands, mountBuildTabs, renderCommandButtons, resetCommandPanel } from './command-panel.js';
import { renderSelectionDetails } from './selection-panel.js';
import { mountGathererCounts, updateGathererCounts } from './gatherer-counts.js';

export { activeCommandHotkeys, invalidateCommands } from './command-panel.js';

const cgBarEl = document.getElementById('control-group-bar') as HTMLDivElement;
const resFoodEl = document.getElementById('res-food')!;
const resWoodEl = document.getElementById('res-wood')!;
const resGoldEl = document.getElementById('res-gold')!;
const resStoneEl = document.getElementById('res-stone')!;
const resPopEl = document.getElementById('res-pop')!;
const idleCountEl = document.getElementById('idle-vil-count')!;
const idleBtnEl = document.querySelector<HTMLButtonElement>('#btn-idle-vil');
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
const hashEl = document.getElementById('hash-readout')!;
const muteBtnEl = document.getElementById('btn-mute') as HTMLButtonElement;
const selectionPanelEl = document.getElementById('selection-panel')!;
const difficultyNames: Record<AIDifficulty, string> = { casual: '休闲', standard: '标准', hard: '困难', grandmaster: '宗师' };
const modeNames: Record<AutopilotMode, string> = {
  full: '全权托管', economy: '只托内政（手打团战）', military: '只托军团（安心种田）',
};
const autopilotButton = document.createElement('button');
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

function requestAutopilot(changeSettings = false): void {
  const snapshot = game.latestSnapshot;
  const player = snapshot?.players.find(p => p.playerId === game.localPlayerId);
  if (!player || player.defeated || game.matchEnded || game.readOnly || game.multiplayer) return;
  sendCommand({
    type: 'set_player_autopilot', playerId: player.playerId,
    enabled: changeSettings || !player.autopilotEnabled,
    difficulty: changeSettings ? autopilotLevel.value as AIDifficulty : player.autopilotDifficulty ?? 'grandmaster',
    mode: changeSettings ? autopilotMode.value as AutopilotMode : player.autopilotMode ?? 'full',
  });
}

export function toggleAutopilot(): void { requestAutopilot(); }

function mountAutopilot(): void {
  const controls = document.querySelector<HTMLElement>('.field-controls')!;
  controls.setAttribute('aria-label', '战场指挥');
  autopilotButton.id = 'btn-autopilot';
  autopilotButton.innerHTML = 'AI 托管 <kbd>F6</kbd>';
  autopilotButton.title = '切换 AI 托管（F6）';
  autopilotButton.setAttribute('aria-pressed', 'false');
  autopilotButton.setAttribute('aria-controls', 'autopilot-status');
  autopilotButton.disabled = true;
  autopilotButton.addEventListener('click', toggleAutopilot);
  controls.append(autopilotButton);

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
  takeOver.innerHTML = '一键接管 <kbd>F6</kbd>';
  takeOver.addEventListener('click', toggleAutopilot);
  autopilotStatus.append(autopilotIntent, autopilotLevel, autopilotMode, takeOver);
  victoryEl.after(autopilotStatus);
}

function renderAutopilot(player: PlayerHudState): void {
  autopilotButton.disabled = player.defeated || game.matchEnded || game.readOnly || game.multiplayer;
  const enabled = !!player.autopilotEnabled && !autopilotButton.disabled;
  autopilotButton.setAttribute('aria-pressed', String(enabled));
  autopilotStatus.hidden = !enabled;
  if (!enabled) return;
  const difficulty = player.autopilotDifficulty ?? 'grandmaster';
  if (autopilotLevel.value !== difficulty) autopilotLevel.value = difficulty;
  const mode = player.autopilotMode ?? 'full';
  if (autopilotMode.value !== mode) autopilotMode.value = mode;
  const intent = player.autopilotStatus ? `正在：${player.autopilotStatus}` : '等待决策';
  const summary = `AI 托管中（${difficultyNames[difficulty]}）· ${intent}`;
  if (autopilotIntent.textContent !== summary) autopilotIntent.textContent = summary;
}

function mountEdicts(): void {
  prestigeButton.id = 'btn-prestige';
  prestigeButton.className = 'glass';
  prestigeButton.title = '帝国威望 · 查看或颁布敕令';
  prestigeButton.disabled = true;
  activeEdict.id = 'active-edict';
  activeEdict.hidden = true;
  prestigeButton.append('⚡ 威望', prestigeValue, activeEdict);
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
    cost.textContent = `⚡ ${edict.prestigeCost}`;
    const detail = document.createElement('span');
    detail.textContent = edict.description;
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
    prestigeButton.style.setProperty('--prestige', `${prestige}%`);
  }
  prestigeButton.disabled = player.defeated || game.matchEnded || game.readOnly || game.latestSnapshot?.viewerPlayerId !== game.localPlayerId;
  if (prestigeButton.disabled && edictPanel.matches(':popover-open')) edictPanel.hidePopover();
  const decree = player.activeEdict;
  activeEdict.hidden = !decree || decree.remainingTicks <= 0;
  if (decree && !activeEdict.hidden) {
    const label = `♛ ${decree.label} ${Math.ceil(decree.remainingTicks / SIM_TPS)}s`;
    if (activeEdict.textContent !== label) activeEdict.textContent = label;
  }
  const cooldown = player.edictCooldownTicks ?? 0;
  const label = cooldown > 0 ? `冷却 ${Math.ceil(cooldown / SIM_TPS)}s` : '';
  if (edictCooldown.textContent !== label) edictCooldown.textContent = label;
  for (const [id, card] of edictButtons) {
    card.disabled = prestigeButton.disabled || !activeEdict.hidden || cooldown > 0 || prestige < registry.edicts.get(id)!.prestigeCost;
  }
}

// The worker publishes at 20 Hz. Keep unchanged buttons and portraits mounted
// so pointer-down, keyboard focus and tooltip state survive adjacent ticks.
const markupByElement = new WeakMap<HTMLElement, string>();
function setMarkup(el: HTMLElement, html: string): void {
  if (markupByElement.get(el) === html) return;
  el.innerHTML = html;
  markupByElement.set(el, html);
}

export function renderControlGroupBar(): void {
  const { latestSnapshot, controlGroups } = game;
  if (!latestSnapshot) return;
  const aliveSet = new Set(latestSnapshot.entities.map((e) => e.id));
  const items: string[] = [];

  const nums = Array.from(controlGroups.keys()).sort((a, b) => a - b);
  for (const num of nums) {
    const valid = (controlGroups.get(num) ?? []).filter((id) => aliveSet.has(id));
    if (valid.length === 0) {
      controlGroups.delete(num);
      continue;
    }
    controlGroups.set(num, valid);
    items.push(`<button class="cg-pill" data-group="${num}" title="选择第 ${num} 编队（${valid.length}）"><strong>${num}</strong><span>×${valid.length}</span></button>`);
  }
  setMarkup(cgBarEl, items.join(''));
}

function setTickingValue(el: HTMLElement, value: number, text = String(value)): void {
  const prev = el.dataset.value;
  if (prev !== undefined && Number(prev) !== value) {
    el.classList.remove('tick-up', 'tick-down');
    void el.offsetWidth; // restart the CSS flash for consecutive deposits
    el.classList.add(value > Number(prev) ? 'tick-up' : 'tick-down');
  }
  el.dataset.value = String(value);
  el.textContent = text;
}

function renderTopBar(latestSnapshot: RenderSnapshot, p0: PlayerHudState): void {
  const readOnly = game.readOnly || game.matchEnded || latestSnapshot.viewerPlayerId !== game.localPlayerId;
  updateGathererCounts(readOnly ? undefined : p0);
  imperialPolicy.update(p0);
  const localPlayer = latestSnapshot.players.find(player => player.playerId === game.localPlayerId);
  if (localPlayer) renderAutopilot(localPlayer);
  renderEdicts(p0);
  const buff = p0.activeCivBuff;
  civBuff.hidden = !buff || buff.remainingTicks <= 0;
  if (buff && !civBuff.hidden) {
    const label = `${buff.label} ${Math.ceil(buff.remainingTicks / SIM_TPS)}s`;
    if (civBuff.textContent !== label) civBuff.textContent = label;
  }
  setTickingValue(resFoodEl, p0.resources.food);
  setTickingValue(resWoodEl, p0.resources.wood);
  setTickingValue(resGoldEl, p0.resources.gold);
  setTickingValue(resStoneEl, p0.resources.stone);
  setTickingValue(resPopEl, p0.population, `${p0.population} / ${p0.populationCap}`);
  resPopEl.closest('.population')?.classList.toggle('capped', p0.population >= p0.populationCap);

  const idleCount = readOnly ? 0 : p0.idleVillagerIds.length;
  idleCountEl.textContent = String(idleCount);
  idleCountEl.classList.toggle('zero', idleCount === 0);
  idleBtnEl?.classList.toggle('has-idle', idleCount > 0);
  if (idleBtnEl) idleBtnEl.disabled = readOnly;

  const civ = registry.civilizations.get(p0.civId);
  if (lastCivCrestId !== p0.civId) {
    lastCivCrestId = p0.civId;
    civCrestSlotEl.innerHTML = getCivCrestSvg(p0.civId);
  }
  civBadgeEl.textContent = civ?.displayName ?? p0.civId;
  ageBadgeEl.textContent = `${AGE_ROMAN[p0.age] ?? 'I'} ${registry.ages.get(p0.age)?.displayName ?? p0.age}`;
  const ageIndex = AGE_ORDER.indexOf(p0.age);
  agePipEls.forEach((pip, index) => pip.classList.toggle('on', index <= ageIndex));

  clockEl.textContent = formatClock(Math.floor(latestSnapshot.tick / SIM_TPS));
  renderMatchRules(latestSnapshot);
  const countdown = latestSnapshot.victoryCountdown;
  victoryEl.hidden = !countdown;
  if (countdown) {
    const owner = latestSnapshot.players.find(p => p.playerId === countdown.ownerPlayerId);
    const realm = owner && (registry.civilizations.get(owner.civId)?.displayName ?? owner.name);
    objectiveEl.textContent = `${realm ?? '帝国'} · ${victoryObjective[countdown.kind]}胜利倒计时`;
    victoryClockEl.textContent = formatClock(Math.ceil(countdown.remainingTicks / SIM_TPS));
  }
  hashEl.textContent = `SYNC 0x${latestSnapshot.stateHash.toString(16).padStart(8, '0')}`;
}

function renderMatchRules({ season, waterFrozen, treatyRemainingTicks = 0 }: RenderSnapshot): void {
  seasonPill.hidden = !season;
  if (season) {
    if (seasonPill.dataset.season !== season) seasonPill.dataset.season = season;
    const label = season === 'winter' && waterFrozen ? '霜冬·冰封' : seasonNames[season];
    if (seasonPill.textContent !== label) seasonPill.textContent = label;
  }
  treatyPill.hidden = treatyRemainingTicks <= 0;
  if (treatyRemainingTicks > 0) {
    const label = `停战 ${formatClock(Math.ceil(treatyRemainingTicks / SIM_TPS))}`;
    if (treatyPill.textContent !== label) treatyPill.textContent = label;
  }
}

function formatClock(seconds: number): string {
  return `${String(Math.floor(seconds / 60)).padStart(2, '0')}:${String(seconds % 60).padStart(2, '0')}`;
}

export function updateHud(): void {
  const { latestSnapshot, selectedIds } = game;
  if (!latestSnapshot) return;
  const p0 = latestSnapshot.players.find(p => p.playerId === latestSnapshot.viewerPlayerId) ?? latestSnapshot.players[0];
  if (!p0) {
    selectionPanelEl.hidden = true;
    clearCommandSelection();
    return;
  }
  renderTopBar(latestSnapshot, p0);
  eventTicker.update(latestSnapshot);

  const aliveSet = new Set(latestSnapshot.entities.map((e) => e.id));
  for (const id of Array.from(selectedIds)) {
    if (!aliveSet.has(id)) selectedIds.delete(id);
  }
  renderControlGroupBar();

  const sel = getSelectedEntities();
  selectionPanelEl.hidden = sel.length === 0;
  if (sel.length === 0) {
    clearCommandSelection();
    return;
  }
  renderSelectionDetails(sel, p0, latestSnapshot, setMarkup);
  if (game.matchEnded || game.readOnly || latestSnapshot.viewerPlayerId !== game.localPlayerId) clearCommandSelection();
  else renderCommandButtons(sel.filter(e => e.ownerId === p0.playerId), p0, updateHud);
}

export function resetHudForSession(): void {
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
  setMarkup(cgBarEl, '');
  for (const el of [resFoodEl, resWoodEl, resGoldEl, resStoneEl, resPopEl]) delete el.dataset.value;
  selectionPanelEl.hidden = true;
  resetCommandPanel();
}

export function mountHudChrome(): void {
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
  mountSvg('ico-tech-tree', 'techTree');
  mountSvg('ico-lobby', 'lobby');
  muteBtnEl.innerHTML = hudIcon('soundOn');
  const pauseBtn = document.querySelector<HTMLButtonElement>('.speed-btn[data-speed="0"]');
  if (pauseBtn) pauseBtn.innerHTML = hudIcon('pause');
  const centerTcBtn = document.getElementById('btn-center-tc');
  if (centerTcBtn) centerTcBtn.innerHTML = `${hudIcon('home')}<span>回城</span><kbd>H</kbd>`;
  mountAutopilot();
  mountEdicts();
  civBuff.id = 'civ-buff';
  civBuff.hidden = true;
  civBuff.setAttribute('role', 'timer');
  civBuff.setAttribute('aria-label', '文明增益剩余时间');
  clockEl.before(civBuff);
  seasonPill.id = 'season-pill';
  seasonPill.hidden = true;
  seasonPill.title = '当前季节';
  treatyPill.id = 'treaty-pill';
  treatyPill.hidden = true;
  treatyPill.title = '停战剩余时间';
  clockEl.before(seasonPill, treatyPill);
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
  muteBtnEl.addEventListener('click', () => {
    const muted = sound.toggleMute();
    muteBtnEl.innerHTML = hudIcon(muted ? 'soundOff' : 'soundOn');
    muteBtnEl.setAttribute('aria-pressed', String(muted));
    muteBtnEl.setAttribute('aria-label', muted ? '开启音效' : '静音');
  });
  document.querySelectorAll<HTMLButtonElement>('.speed-btn').forEach((btn) => {
    btn.addEventListener('click', () => actions.setSpeed(Number(btn.dataset.speed)));
  });
}
