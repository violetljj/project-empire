import { AIDifficultySchema, TEAM_COLORS, type AIDifficulty, type VictoryMode } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import {
  POPULATION_CAPS, defaultLobbySeats, firstOpponentIndex,
  type LobbySeatConfig, type MatchFormat, type PopulationCap, type SpawnLayout,
} from '../worker/roster-builder.js';
import { restoreClassicMatchRules, type ClassicMatchRules } from './classic-match-rules.js';

export interface SkirmishLaunchConfig extends ClassicMatchRules {
  matchFormat: MatchFormat;
  victoryMode: VictoryMode;
  playerCivId: string;
  enemyCivId: string;
  aiDifficulty: AIDifficulty;
  templateId: string;
  mapSize: number;
  seed: number;
  spawnLayout: SpawnLayout;
  seats: LobbySeatConfig[];
  maxPopulationCap: PopulationCap;
  diplomacyLocked: boolean;
}

export const MATCH_FORMAT_LABELS: Record<MatchFormat, string> = {
  '1v1': '1v1 单挑', '2v2': '2v2 同盟战', '3v3': '3v3 同盟战', '4v4': '4v4 同盟战',
  ffa4: '4 国混战', ffa6: '6 国混战', ffa8: '8 国混战',
};
export const MAP_SIZES = new Map([[64, '紧凑'], [80, '标准'], [96, '宏大'], [112, '宽广'], [128, '辽阔'],
  [160, '史诗'], [192, '广袤'], [224, '帝国版图']]);
export const SKIRMISH_STORAGE_KEY = 'empire.skirmish.last';
const defaults = {
  matchFormat: '1v1', victoryMode: 'standard', playerCivId: 'aegis_kingdom', enemyCivId: 'steppe_khanate',
  aiDifficulty: 'standard', templateId: 'open_plains', mapSize: 64, seed: 202611,
  spawnLayout: 'together', maxPopulationCap: 200, diplomacyLocked: false,
} satisfies Omit<SkirmishLaunchConfig, 'seats' | keyof ClassicMatchRules>;

const difficulties: Record<AIDifficulty, { name: string; description: string }> = {
  casual: { name: '休闲', description: '发展缓慢，适合熟悉战场。' },
  standard: { name: '标准', description: '兼顾经济发展与侦察。' },
  hard: { name: '困难', description: '加快升级，按战况转换兵种。' },
  grandmaster: { name: '宗师', description: '多线袭扰，频繁拉扯部队。' },
};
const layouts: Record<SpawnLayout, { name: string; description: string }> = {
  together: { name: '同队同侧', description: '盟友相邻部署，便于协防与通商。' },
  interleaved: { name: '敌我交错', description: '各队轮流部署，相邻基地更容易交战。' },
  random: { name: '完全随机', description: '按地图种子打乱所有席位的出生点。' },
};
const teams = [0, 1, 2, 3] as const;
const soloSeats = (format: MatchFormat) => format === 'ffa6' || format === 'ffa8';
const allied = (seats: readonly LobbySeatConfig[], seat: LobbySeatConfig) =>
  seat.team !== 'solo' && seat.team === seats[0]?.team;

function uniformDifficulty(seats: readonly LobbySeatConfig[]): AIDifficulty | undefined {
  const bots = seats.filter((seat, index) => index !== 0 || seat.autopilot);
  const difficulty = bots[0]?.difficulty;
  return bots.every(seat => seat.difficulty === difficulty) ? difficulty : undefined;
}

function syncLegacy(config: SkirmishLaunchConfig): void {
  config.playerCivId = config.seats[0]!.civId;
  config.enemyCivId = config.seats[firstOpponentIndex(config.seats)]?.civId ?? 'random';
  config.aiDifficulty = uniformDifficulty(config.seats) ?? config.aiDifficulty;
}

export function restoreSkirmishConfig(registry: ContentRegistry): SkirmishLaunchConfig {
  let stored: Partial<SkirmishLaunchConfig> = {};
  try { stored = JSON.parse(localStorage.getItem(SKIRMISH_STORAGE_KEY) ?? 'null') ?? {}; }
  catch { /* Storage may be unavailable. */ }
  const validCiv = (id: unknown): id is string => typeof id === 'string' && (id === 'random' || registry.civilizations.has(id));
  const difficulty = (value: unknown) => AIDifficultySchema.safeParse(value).data;
  const base: Omit<SkirmishLaunchConfig, 'seats'> = {
    ...restoreClassicMatchRules(stored),
    matchFormat: typeof stored.matchFormat === 'string' && Object.hasOwn(MATCH_FORMAT_LABELS, stored.matchFormat)
      ? stored.matchFormat : defaults.matchFormat,
    victoryMode: stored.victoryMode === 'conquest' || stored.victoryMode === 'regicide' ? stored.victoryMode : defaults.victoryMode,
    playerCivId: validCiv(stored.playerCivId) ? stored.playerCivId : defaults.playerCivId,
    enemyCivId: validCiv(stored.enemyCivId) ? stored.enemyCivId : defaults.enemyCivId,
    aiDifficulty: difficulty(stored.aiDifficulty) ?? defaults.aiDifficulty,
    templateId: stored.templateId && registry.mapTemplates.has(stored.templateId) ? stored.templateId : defaults.templateId,
    mapSize: stored.mapSize && MAP_SIZES.has(stored.mapSize) ? stored.mapSize : defaults.mapSize,
    seed: stored.seed !== undefined && Number.isSafeInteger(stored.seed) ? stored.seed : defaults.seed,
    spawnLayout: typeof stored.spawnLayout === 'string' && Object.hasOwn(layouts, stored.spawnLayout)
      ? stored.spawnLayout : defaults.spawnLayout,
    maxPopulationCap: POPULATION_CAPS.find(cap => cap === stored.maxPopulationCap) ?? defaults.maxPopulationCap,
    diplomacyLocked: stored.diplomacyLocked === true,
  };
  const seats = defaultLobbySeats(base).map((fallback, index): LobbySeatConfig => {
    const saved = Array.isArray(stored.seats) ? stored.seats[index] : undefined;
    if (!saved) return fallback;
    const team = saved.team === 'solo' && soloSeats(base.matchFormat) ? 'solo' : teams.find(team => team === saved.team);
    return {
      civId: validCiv(saved.civId) ? saved.civId : fallback.civId,
      team: team ?? fallback.team,
      difficulty: difficulty(saved.difficulty) ?? fallback.difficulty,
      ...(index === 0 && saved.autopilot === true && { autopilot: true }),
    };
  });
  // A valid match needs a rival. Preserve seat picks and restore the preset teams if needed.
  if (firstOpponentIndex(seats) < 0) defaultLobbySeats(base).forEach((seat, index) => { seats[index]!.team = seat.team; });
  const config = { ...base, seats };
  syncLegacy(config);
  return config;
}

export function describeSkirmish(registry: ContentRegistry, config: SkirmishLaunchConfig): string {
  const name = (id: string) => registry.civilizations.get(id)?.displayName ?? '随机文明';
  const level = uniformDifficulty(config.seats);
  const match = config.seats.length === 2 ? `${name(config.playerCivId)} 对阵 ${name(config.enemyCivId)}` : name(config.playerCivId);
  const player = config.seats[0]!;
  return [MATCH_FORMAT_LABELS[config.matchFormat], match, level ? difficulties[level].name : 'AI 难度自定义',
    player.autopilot ? `已托管（${difficulties[player.difficulty].name}）` : '', config.diplomacyLocked ? '外交锁定' : '']
    .filter(Boolean).join(' · ');
}

export function renderDeployment(): string {
  return `
    <fieldset class="lobby-field"><legend class="lobby-visually-hidden">参战席位</legend>
      <table class="lobby-seat-table">
        <thead><tr><th scope="col">席位</th><th scope="col">文明</th><th scope="col">队伍</th><th scope="col">难度</th></tr></thead>
        <tbody id="lobby-seats"></tbody>
      </table>
      <label class="lobby-toggle"><input type="checkbox" id="lobby-start-autopilot"> 我方开局即由 AI 托管</label>
    </fieldset>
    <fieldset class="lobby-field"><legend>全体 AI 难度</legend>
      <div class="lobby-diff-row">${AIDifficultySchema.options.map(id =>
        `<button type="button" class="lobby-opt-btn" data-diff="${id}" data-tip-title="${difficulties[id].name} AI" data-tip="${difficulties[id].description}">${difficulties[id].name}</button>`).join('')}</div>
      <p class="lobby-help" id="lobby-diff-note" aria-live="polite"></p>
    </fieldset>
    <fieldset class="lobby-field"><legend>出生点分布</legend>
      <div class="lobby-diff-row lobby-spawn-row">${Object.entries(layouts).map(([id, layout]) =>
        `<button type="button" class="lobby-opt-btn" data-spawn-layout="${id}" data-tip-title="${layout.name}" data-tip="${layout.description}">${layout.name}</button>`).join('')}</div>
      <p class="lobby-help" id="lobby-spawn-note" aria-live="polite"></p>
    </fieldset>
    <div class="lobby-row-inline lobby-rule-row">
      <label class="lobby-field">人口上限
        <select id="lobby-population-cap">${POPULATION_CAPS.map(cap => `<option value="${cap}">${cap}</option>`).join('')}</select>
      </label>
      <label class="lobby-toggle" data-tip-title="锁定外交" data-tip="开局后各方维持初始同盟与敌对关系，局内不可背盟或结盟"><input type="checkbox" id="lobby-diplomacy-locked"> 锁定外交</label>
    </div>`;
}

export class LobbyRoster {
  private readonly rows: HTMLElement;
  private readonly random: HTMLInputElement;
  private readonly autopilot: HTMLInputElement;
  private previousPicks?: string[];

  constructor(
    private readonly root: HTMLElement,
    private readonly registry: ContentRegistry,
    private readonly config: SkirmishLaunchConfig,
    private readonly onPlayerCivChange: () => void,
  ) {
    this.rows = root.querySelector('#lobby-seats')!;
    this.random = root.querySelector('#lobby-random-civs')!;
    this.autopilot = root.querySelector('#lobby-start-autopilot')!;
    this.rows.addEventListener('change', event => this.editSeat(event.target as HTMLSelectElement));
    this.random.addEventListener('change', () => this.randomizeCivs());
    this.autopilot.addEventListener('change', () => {
      this.config.seats[0]!.autopilot = this.autopilot.checked;
      this.sync();
    });
    for (const button of root.querySelectorAll<HTMLButtonElement>('[data-diff]')) {
      button.addEventListener('click', () => {
        const level = button.dataset.diff as AIDifficulty;
        this.config.aiDifficulty = level;
        this.config.seats.forEach((seat, index) => { if (index || seat.autopilot) seat.difficulty = level; });
        this.sync();
      });
    }
    for (const button of root.querySelectorAll<HTMLButtonElement>('[data-spawn-layout]')) {
      button.addEventListener('click', () => {
        this.config.spawnLayout = button.dataset.spawnLayout as SpawnLayout;
        this.syncLayout();
      });
    }
    const cap = root.querySelector<HTMLSelectElement>('#lobby-population-cap')!;
    cap.value = String(config.maxPopulationCap);
    cap.addEventListener('change', () => { config.maxPopulationCap = Number(cap.value) as PopulationCap; });
    const lock = root.querySelector<HTMLInputElement>('#lobby-diplomacy-locked')!;
    lock.checked = config.diplomacyLocked;
    lock.addEventListener('change', () => { config.diplomacyLocked = lock.checked; });
    this.renderRows();
    this.onPlayerCivChange();
  }

  setPlayerCiv(civId: string): void {
    const player = this.config.seats[0]!;
    if (player.civId === civId) return;
    player.civId = civId;
    this.sync();
  }

  setMatchFormat(format: MatchFormat): void {
    const old = this.config.seats;
    const allies = old.slice(1).filter(seat => allied(old, seat));
    const opponents = old.slice(1).filter(seat => !allied(old, seat));
    this.config.matchFormat = format;
    const fresh = defaultLobbySeats(this.config);
    this.config.seats = fresh.map((seat, index) => {
      const prior = index === 0 ? old[0] : (allied(fresh, seat) ? allies : opponents).shift();
      return prior ? { ...prior, team: seat.team } : seat;
    });
    this.previousPicks = undefined;
    this.renderRows();
  }

  private editSeat(select: HTMLSelectElement): void {
    const row = select.closest<HTMLElement>('tr[data-seat]')!;
    const seat = this.config.seats[Number(row.dataset.seat)]!;
    if (select.dataset.field === 'civId') seat.civId = select.value;
    if (select.dataset.field === 'team') seat.team = select.value === 'solo' ? 'solo' : Number(select.value);
    if (select.dataset.field === 'difficulty') seat.difficulty = select.value as AIDifficulty;
    this.sync();
  }

  private randomizeCivs(): void {
    const seats = this.config.seats;
    if (this.random.checked) {
      this.previousPicks = seats.map(seat => seat.civId);
      for (const seat of seats) seat.civId = 'random';
    } else if (this.previousPicks) {
      seats.forEach((seat, index) => { seat.civId = this.previousPicks![index] ?? 'random'; });
    } else {
      seats[0]!.civId = defaults.playerCivId;
      const opponent = seats[firstOpponentIndex(seats)];
      if (opponent) opponent.civId = defaults.enemyCivId;
    }
    this.sync();
  }

  private renderRows(): void {
    const civOptions = '<option value="random">随机</option>' + Array.from(this.registry.civilizations.values(),
      civ => `<option value="${civ.id}">${civ.displayName}</option>`).join('');
    const teamOptions = (soloSeats(this.config.matchFormat) ? '<option value="solo">独立</option>' : '') +
      teams.map(team => `<option value="${team}">第${team + 1}队</option>`).join('');
    const difficultyOptions = AIDifficultySchema.options.map(id => `<option value="${id}">${difficulties[id].name}</option>`).join('');
    this.rows.innerHTML = this.config.seats.map((_, index) => {
      const number = index + 1;
      return `<tr data-seat="${index}">
        <th scope="row"><span class="lobby-seat-identity"><span class="seat-dot" style="--seat-color:${TEAM_COLORS[index]}"></span>
          <span class="lobby-seat-number">${number}</span><span data-seat-role></span></span></th>
        <td><select data-field="civId" aria-label="${number} 号位文明">${civOptions}</select></td>
        <td><select data-field="team" aria-label="${number} 号位队伍">${teamOptions}</select></td>
        <td><select data-field="difficulty" aria-label="${number} 号位难度">${difficultyOptions}</select></td>
      </tr>`;
    }).join('');
    this.syncLayout();
    this.sync();
  }

  private syncLayout(): void {
    for (const button of this.root.querySelectorAll('[data-spawn-layout]')) {
      button.setAttribute('aria-pressed', String(button.getAttribute('data-spawn-layout') === this.config.spawnLayout));
    }
    this.root.querySelector('#lobby-spawn-note')!.textContent = layouts[this.config.spawnLayout].description;
  }

  private sync(): void {
    const previousCiv = this.config.playerCivId;
    syncLegacy(this.config);
    const seats = this.config.seats;
    this.random.checked = seats.every(seat => seat.civId === 'random');
    this.autopilot.checked = !!seats[0]!.autopilot;
    Array.from(this.rows.children).forEach((row, index) => {
      const seat = seats[index]!;
      row.querySelector('[data-seat-role]')!.textContent = index === 0 ? '我方' : allied(seats, seat) ? '盟友' : '对手';
      row.querySelector<HTMLSelectElement>('[data-field="civId"]')!.value = seat.civId;
      row.querySelector<HTMLSelectElement>('[data-field="team"]')!.value = String(seat.team);
      const level = row.querySelector<HTMLSelectElement>('[data-field="difficulty"]')!;
      level.value = seat.difficulty;
      level.disabled = index === 0 && !seat.autopilot;
    });
    const level = uniformDifficulty(seats);
    for (const button of this.root.querySelectorAll<HTMLButtonElement>('[data-diff]')) {
      button.setAttribute('aria-pressed', String(button.dataset.diff === level));
    }
    this.root.querySelector('#lobby-diff-note')!.textContent = level ? difficulties[level].description : '自定义 · 各席位使用所选难度。';
    const noRival = firstOpponentIndex(seats) < 0;
    this.root.querySelector<HTMLButtonElement>('#lobby-launch-btn')!.disabled = noRival;
    this.root.querySelector<HTMLElement>('#lobby-roster-error')!.hidden = !noRival;
    if (previousCiv !== this.config.playerCivId) this.onPlayerCivChange();
  }
}
