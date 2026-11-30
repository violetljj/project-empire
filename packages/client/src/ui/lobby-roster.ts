import { AIDifficultySchema, AutopilotModeSchema, TEAM_COLORS, type AIDifficulty, type AutopilotMode, type VictoryMode } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import {
  POPULATION_CAPS, defaultLobbySeats, firstOpponentIndex,
  type LobbySeatConfig, type MatchFormat, type PopulationCap, type SpawnLayout,
} from '../worker/roster-builder.js';
import { restoreClassicMatchRules, type ClassicMatchRules } from './classic-match-rules.js';
import { generatedIcon } from './generated-ui-art.js';

export interface SkirmishLaunchConfig extends ClassicMatchRules {
  lobbyMode: LobbyMode;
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
  fastForwardTicks?: number;
  observerStart?: boolean;
  autoShelterStart?: boolean;
}

export const MATCH_FORMAT_LABELS: Record<MatchFormat, string> = {
  '1v1': '1v1 单挑', '2v2': '2v2 同盟战', '3v3': '3v3 同盟战', '4v4': '4v4 同盟战',
  ffa4: '4 国混战', ffa6: '6 国混战', ffa8: '8 国混战',
};
export const MAP_SIZES = new Map([[64, '紧凑'], [80, '标准'], [96, '宏大'], [112, '宽广'], [128, '辽阔'],
  [160, '史诗'], [192, '广袤'], [224, '帝国版图']]);
export const SKIRMISH_STORAGE_KEY = 'empire.skirmish.last';
export const MIDGAME_TICKS = 4800;
export const LOBBY_PRESETS = {
  duel: { label: '双雄决战', cue: '1v1', format: '1v1', mapSize: 64 },
  team_duel: { label: '双队会战', cue: '2v2', format: '2v2', mapSize: 80 },
  six_kingdoms: { label: '六国乱世', cue: '自由外交', format: 'ffa6', mapSize: 80 },
  friendly_city: { label: '休闲建城', cue: '8 分钟和平 · 自动避难', format: 'ffa6', mapSize: 80 },
  midgame: { label: '乱世中局', cue: '快进 4 分钟', format: 'ffa6', mapSize: 80 },
  observers: { label: '诸侯演武', cue: '纯观战', format: 'ffa6', mapSize: 80 },
  survival: { label: '乱世求存', cue: '密林弑君', format: 'ffa6', mapSize: 96 },
} as const;
export type LobbyPresetId = keyof typeof LOBBY_PRESETS;
export const LOBBY_MODES = {
  classic: { label: '经典征服', cue: '公平竞技 · 对称开局 · 紧凑节奏', presets: ['duel', 'team_duel'] },
  sandbox: { label: '帝国沙盘', cue: '多国演义 · 自由外交 · 导演剧本', presets: ['six_kingdoms', 'friendly_city', 'midgame', 'observers', 'survival'] },
} as const;
export type LobbyMode = keyof typeof LOBBY_MODES;

export function applyLobbyMode(config: SkirmishLaunchConfig, mode: LobbyMode): SkirmishLaunchConfig {
  return applyLobbyPreset(config, LOBBY_MODES[mode].presets[0]);
}

export function applyLobbyPreset(config: SkirmishLaunchConfig, preset: LobbyPresetId): SkirmishLaunchConfig {
  const { format: matchFormat, mapSize } = LOBBY_PRESETS[preset];
  const classic = matchFormat === '1v1' || matchFormat === '2v2';
  const survival = preset === 'survival';
  const friendly = preset === 'friendly_city';
  const midgame = preset === 'midgame';
  const observerStart = preset === 'observers';
  const seats = seatsForFormat(config, matchFormat).map(({ civId, team, difficulty }, index) => ({
    civId, team, difficulty: friendly ? 'casual' as const : survival ? 'hard' as const : difficulty,
    ...(index === 0 && observerStart && { autopilot: true }),
  }));
  const next: SkirmishLaunchConfig = {
    ...config, ...restoreClassicMatchRules({}), matchFormat, seats,
    lobbyMode: classic ? 'classic' : 'sandbox',
    templateId: survival ? 'blackwood_pass' : 'open_plains', mapSize, spawnLayout: 'together',
    victoryMode: classic ? 'conquest' : survival ? 'regicide' : 'standard', maxPopulationCap: 200,
    diplomacyLocked: classic, seasonsEnabled: !classic,
    treatyMinutes: friendly ? 8 : 0, autoShelterStart: friendly,
    startingAge: midgame ? 'feudal' : 'dark', fastForwardTicks: midgame ? MIDGAME_TICKS : 0, observerStart,
  };
  syncLegacy(next);
  return next;
}
export { applyLobbyPreset as applySandboxPreset };
const defaults = {
  lobbyMode: 'classic', matchFormat: '1v1', victoryMode: 'conquest', playerCivId: 'aegis_kingdom', enemyCivId: 'steppe_khanate',
  aiDifficulty: 'standard', templateId: 'open_plains', mapSize: 64, seed: 202611,
  spawnLayout: 'together', maxPopulationCap: 200, diplomacyLocked: true,
} satisfies Omit<SkirmishLaunchConfig, 'seats' | keyof ClassicMatchRules>;

const difficulties: Record<AIDifficulty, { name: string; description: string }> = {
  casual: { name: '休闲', description: '发展缓慢，适合熟悉战场。' },
  standard: { name: '标准', description: '兼顾经济发展与侦察。' },
  hard: { name: '困难', description: '加快升级，按战况转换兵种。' },
  grandmaster: { name: '宗师', description: '多线袭扰，频繁拉扯部队。' },
};
const playerRoles: Record<'manual' | AutopilotMode, string> = {
  manual: '亲自统筹', military: '专注建城（军团副官守家）', economy: '专注打仗（内政副官管资源）', full: '全权托管',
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

function seatsForFormat(config: SkirmishLaunchConfig, matchFormat: MatchFormat): LobbySeatConfig[] {
  const old = config.seats;
  const allies = old.slice(1).filter(seat => allied(old, seat));
  const opponents = old.slice(1).filter(seat => !allied(old, seat));
  const fresh = defaultLobbySeats({ ...config, matchFormat });
  return fresh.map((seat, index) => {
    const prior = index === 0 ? old[0] : (allied(fresh, seat) ? allies : opponents).shift();
    return prior ? { ...prior, team: seat.team } : seat;
  });
}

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
  const oldConfig = !stored.lobbyMode && Object.keys(stored).length > 0;
  const director = stored.observerStart === true || stored.fastForwardTicks === MIDGAME_TICKS || stored.seats?.[0]?.autopilot === true;
  const sandbox = stored.lobbyMode === 'sandbox' || (oldConfig && (director || String(stored.matchFormat).startsWith('ffa')));
  const base: Omit<SkirmishLaunchConfig, 'seats'> = {
    ...restoreClassicMatchRules(stored),
    ...(sandbox && stored.treatyMinutes === 8 && { treatyMinutes: 8 }),
    lobbyMode: sandbox ? 'sandbox' : 'classic',
    matchFormat: typeof stored.matchFormat === 'string' && Object.hasOwn(MATCH_FORMAT_LABELS, stored.matchFormat)
      ? stored.matchFormat : defaults.matchFormat,
    victoryMode: stored.victoryMode === 'conquest' || stored.victoryMode === 'regicide' || stored.victoryMode === 'standard'
      ? stored.victoryMode : oldConfig || sandbox ? 'standard' : defaults.victoryMode,
    playerCivId: validCiv(stored.playerCivId) ? stored.playerCivId : defaults.playerCivId,
    enemyCivId: validCiv(stored.enemyCivId) ? stored.enemyCivId : defaults.enemyCivId,
    aiDifficulty: difficulty(stored.aiDifficulty) ?? defaults.aiDifficulty,
    templateId: stored.templateId && registry.mapTemplates.has(stored.templateId) ? stored.templateId : defaults.templateId,
    mapSize: stored.mapSize && MAP_SIZES.has(stored.mapSize) ? stored.mapSize : defaults.mapSize,
    seed: stored.seed !== undefined && Number.isSafeInteger(stored.seed) ? stored.seed : defaults.seed,
    spawnLayout: typeof stored.spawnLayout === 'string' && Object.hasOwn(layouts, stored.spawnLayout)
      ? stored.spawnLayout : defaults.spawnLayout,
    maxPopulationCap: POPULATION_CAPS.find(cap => cap === stored.maxPopulationCap) ?? defaults.maxPopulationCap,
    diplomacyLocked: stored.diplomacyLocked === undefined ? !oldConfig && !sandbox : stored.diplomacyLocked === true,
    fastForwardTicks: sandbox && stored.fastForwardTicks === MIDGAME_TICKS ? MIDGAME_TICKS : 0,
    observerStart: sandbox && stored.observerStart === true,
    autoShelterStart: sandbox && stored.autoShelterStart === true,
  };
  const seats = defaultLobbySeats(base).map((fallback, index): LobbySeatConfig => {
    const saved = Array.isArray(stored.seats) ? stored.seats[index] : undefined;
    if (!saved) return index === 0 && base.observerStart ? { ...fallback, autopilot: true } : fallback;
    const team = saved.team === 'solo' && soloSeats(base.matchFormat) ? 'solo' : teams.find(team => team === saved.team);
    return {
      civId: validCiv(saved.civId) ? saved.civId : fallback.civId,
      team: team ?? fallback.team,
      difficulty: difficulty(saved.difficulty) ?? fallback.difficulty,
      ...(index === 0 && (saved.autopilot === true || base.observerStart) && {
        autopilot: true, autopilotMode: base.observerStart ? 'full' : AutopilotModeSchema.safeParse(saved.autopilotMode).data ?? 'full',
      }),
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
    config.observerStart ? '纯观战' : player.autopilot ? playerRoles[player.autopilotMode ?? 'full'] : '',
    config.fastForwardTicks ? '快进 4 分钟' : '', config.diplomacyLocked ? '外交锁定' : '']
    .filter(Boolean).join(' · ');
}

export function lobbyIllustration(id: 'map' | 'match' | 'diplomacy' | 'host' | 'join' | 'ready' | 'lock' | 'copy' | 'rules' | 'chat'): string {
  return generatedIcon('identity', id);
}

export function renderDeployment(): string {
  return `
    <fieldset class="lobby-field"><legend class="lobby-visually-hidden">参战席位</legend>
      <table class="lobby-seat-table">
        <thead><tr><th scope="col">席位</th><th scope="col">文明</th><th scope="col">队伍</th><th scope="col">难度</th></tr></thead>
        <tbody id="lobby-seats"></tbody>
      </table>
    </fieldset>
    <fieldset class="lobby-field"><legend>全体 AI 难度</legend>
      <div class="lobby-diff-row">${AIDifficultySchema.options.map(id =>
        `<button type="button" class="lobby-opt-btn" data-diff="${id}" data-tip-title="${difficulties[id].name} AI" data-tip="${difficulties[id].description}">${difficulties[id].name}</button>`).join('')}</div>
      <p class="lobby-help" id="lobby-diff-note" aria-live="polite"></p>
    </fieldset>`;
}

export function renderPlacementRules(): string {
  return `<fieldset class="lobby-field"><legend>出生点分布</legend>
      <div class="lobby-diff-row lobby-spawn-row">${Object.entries(layouts).map(([id, layout]) =>
        `<button type="button" class="lobby-opt-btn" data-spawn-layout="${id}" data-tip-title="${layout.name}" data-tip="${layout.description}">${layout.name}</button>`).join('')}</div>
      <p class="lobby-help" id="lobby-spawn-note" aria-live="polite"></p>
    </fieldset>
    <div class="lobby-row-inline lobby-rule-row">
      <label class="lobby-field">人口上限
        <select id="lobby-population-cap">${POPULATION_CAPS.map(cap => `<option value="${cap}">${cap}</option>`).join('')}</select>
      </label>
      <label class="lobby-field">外交规则
        <select id="lobby-diplomacy-rule">
          <option value="free">自由外交</option><option value="locked">锁定外交</option>
        </select>
      </label>
    </div>`;
}

export class LobbyRoster {
  private readonly rows: HTMLElement;
  private readonly random: HTMLInputElement;
  private previousPicks?: string[];

  constructor(
    private readonly root: HTMLElement,
    private readonly registry: ContentRegistry,
    private readonly config: SkirmishLaunchConfig,
    private readonly onPlayerCivChange: () => void,
  ) {
    this.rows = root.querySelector('#lobby-seats')!;
    this.random = root.querySelector('#lobby-random-civs')!;
    this.rows.addEventListener('change', event => this.editSeat(event.target as HTMLSelectElement));
    this.random.addEventListener('change', () => this.randomizeCivs());
    const observer = root.querySelector<HTMLInputElement>('#lobby-observer-start');
    if (observer) {
      observer.checked = !!config.observerStart;
      observer.addEventListener('change', () => {
        config.observerStart = observer.checked;
        const player = config.seats[0]!;
        player.autopilot = observer.checked;
        delete player.autopilotMode;
        this.sync();
      });
    }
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
    const diplomacy = root.querySelector<HTMLSelectElement>('#lobby-diplomacy-rule')!;
    diplomacy.value = config.diplomacyLocked ? 'locked' : 'free';
    diplomacy.addEventListener('change', () => { config.diplomacyLocked = diplomacy.value === 'locked'; });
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
    this.config.seats = seatsForFormat(this.config, format);
    this.config.matchFormat = format;
    this.previousPicks = undefined;
    this.renderRows();
  }

  private editSeat(select: HTMLSelectElement): void {
    if (select.dataset.field === 'autopilotMode') {
      const player = this.config.seats[0]!;
      player.autopilot = select.value !== 'manual';
      player.autopilotMode = AutopilotModeSchema.safeParse(select.value).data;
      this.sync();
      return;
    }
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
      </tr>${index === 0 ? `<tr class="lobby-player-role">
        <th scope="row"><label for="lobby-player-role">扮演角色</label></th>
        <td colspan="3"><select id="lobby-player-role" data-field="autopilotMode">
          ${Object.entries(playerRoles).map(([role, label]) => `<option value="${role}">${label}</option>`).join('')}
        </select></td>
      </tr>` : ''}`;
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
    const role = this.rows.querySelector<HTMLSelectElement>('#lobby-player-role')!;
    role.value = seats[0]!.autopilot ? seats[0]!.autopilotMode ?? 'full' : 'manual';
    role.disabled = !!this.config.observerStart;
    this.rows.querySelectorAll('tr[data-seat]').forEach((row, index) => {
      const seat = seats[index]!;
      row.querySelector('[data-seat-role]')!.textContent = this.config.observerStart ? 'AI' : index === 0 ? '我方' : allied(seats, seat) ? '盟友' : '对手';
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
    const launch = this.root.querySelector<HTMLButtonElement>('#lobby-launch-btn')!;
    launch.disabled = noRival;
    launch.querySelector('[data-launch-label]')!.textContent = this.config.observerStart ? '入席观战' : '开始对局';
    this.root.querySelector<HTMLElement>('#lobby-roster-error')!.hidden = !noRival;
    if (previousCiv !== this.config.playerCivId) this.onPlayerCivChange();
  }
}
