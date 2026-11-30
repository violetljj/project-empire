export type RightDragMode = 'pan' | 'formation';
export type PanKeys = 'arrows' | 'wasd';

export interface GamePreferences {
  graphicsQuality: 'low' | 'medium' | 'high' | 'ultra';
  healthBars: 'smart' | 'always' | 'selected';
  showFps: boolean;
  panSpeed: number;
  /** Existing profiles inherit camera panning unless they override the drag gesture. */
  rightDragMode?: RightDragMode;
  panKeys?: PanKeys;
  zoomSensitivity: number;
  edgeScroll: boolean;
  preferMilitary: boolean;
  tacticalCallouts: boolean;
  /** Show policies, edicts and the scoreboard from the first second instead of as the empire grows. */
  revealAllSystems: boolean;
  autosaveMinutes: 0 | 3 | 5 | 10;
  uiScale: 90 | 100 | 110;
}

const storageKey = 'empire.game.preferences';
const defaults: Readonly<GamePreferences> = Object.freeze({
  graphicsQuality: 'high', healthBars: 'smart', showFps: false,
  panSpeed: 100, zoomSensitivity: 100, edgeScroll: true, preferMilitary: true,
  tacticalCallouts: true, revealAllSystems: false, autosaveMinutes: 5, uiScale: 100,
});
const keys = [...Object.keys(defaults), 'rightDragMode', 'panKeys'] as (keyof GamePreferences)[];
const listeners = new Set<(prefs: Readonly<GamePreferences>) => void>();

function choice<T extends string | number>(value: unknown, allowed: readonly T[], fallback: T): T {
  return allowed.find(item => item === value) ?? fallback;
}

function percent(value: unknown): number {
  return typeof value === 'number' && Number.isInteger(value) && value >= 50 && value <= 200 ? value : 100;
}

function validate(input: unknown): Readonly<GamePreferences> {
  if (!input || typeof input !== 'object') return defaults;
  const p = input as Record<string, unknown>;
  const flag = (key: 'showFps' | 'edgeScroll' | 'preferMilitary' | 'tacticalCallouts' | 'revealAllSystems') =>
    typeof p[key] === 'boolean' ? p[key] : defaults[key];
  return Object.freeze({
    graphicsQuality: choice(p.graphicsQuality, ['low', 'medium', 'high', 'ultra'], defaults.graphicsQuality),
    healthBars: choice(p.healthBars, ['smart', 'always', 'selected'], defaults.healthBars),
    ...(p.rightDragMode === 'formation' && { rightDragMode: 'formation' as const }),
    ...(p.panKeys === 'wasd' && { panKeys: 'wasd' as const }),
    showFps: flag('showFps'), panSpeed: percent(p.panSpeed), zoomSensitivity: percent(p.zoomSensitivity),
    edgeScroll: flag('edgeScroll'), preferMilitary: flag('preferMilitary'), tacticalCallouts: flag('tacticalCallouts'),
    revealAllSystems: flag('revealAllSystems'),
    autosaveMinutes: choice(p.autosaveMinutes, [0, 3, 5, 10], defaults.autosaveMinutes),
    uiScale: choice(p.uiScale, [90, 100, 110], defaults.uiScale),
  });
}

function readSaved(): Readonly<GamePreferences> {
  try { return validate(JSON.parse(localStorage.getItem(storageKey) ?? 'null')); }
  catch { return defaults; }
}

let current = readSaved();
export function getGamePreferences(): Readonly<GamePreferences> { return current; }
export function getRightDragMode(): RightDragMode { return current.rightDragMode ?? 'pan'; }
export function getPanKeys(): PanKeys { return current.panKeys ?? 'arrows'; }

export function hasSavedGraphicsPreference(): boolean {
  try {
    const raw = localStorage.getItem(storageKey);
    if (!raw) return false;
    const parsed = JSON.parse(raw) as Record<string, unknown> | null;
    return typeof parsed?.graphicsQuality === 'string';
  } catch {
    return false;
  }
}

/** Apply hardware-detected default quality on first launch without overriding an explicit user choice. */
export function applyAutoGraphicsQuality(quality: GamePreferences['graphicsQuality']): void {
  if (hasSavedGraphicsPreference()) return;
  publish(validate({ ...current, graphicsQuality: quality }), false);
}

function publish(next: Readonly<GamePreferences>, persist: boolean): void {
  if (keys.every(key => next[key] === current[key])) return;
  const minutesChanged = current.autosaveMinutes !== next.autosaveMinutes;
  current = next;
  if (persist) {
    try { localStorage.setItem(storageKey, JSON.stringify(current)); }
    catch { /* The live settings also work when storage is unavailable. */ }
  }
  if (minutesChanged && !worker) channel?.postMessage(current.autosaveMinutes);
  for (const listener of listeners) listener(current);
}

export function updateGamePreferences(patch: Partial<GamePreferences>): void {
  publish(validate({ ...current, ...patch }), true);
}

export function subscribeGamePreferences(listener: (prefs: Readonly<GamePreferences>) => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function resetGamePreferences(): void {
  publish(defaults, true);
}

// The match worker owns the save clock but cannot read localStorage. A new
// worker asks for the current cadence even if the setting last changed days ago.
const worker = typeof WorkerGlobalScope !== 'undefined' && self instanceof WorkerGlobalScope;
const channel = (typeof window !== 'undefined' || worker) && typeof BroadcastChannel !== 'undefined'
  ? new BroadcastChannel(storageKey + '.autosave') : undefined;
let cadenceReady = !worker || !channel;
if (channel) {
  channel.onmessage = ({ data }) => {
    if (!worker && data === 'read') channel.postMessage(current.autosaveMinutes);
    if (worker && (data === 0 || data === 3 || data === 5 || data === 10)) {
      cadenceReady = true;
      publish(validate({ ...current, autosaveMinutes: data }), false);
    }
  };
  if (worker) channel.postMessage('read');
}

export function getAutosaveMinutes(): GamePreferences['autosaveMinutes'] | undefined {
  return cadenceReady ? current.autosaveMinutes : undefined;
}

if (typeof window !== 'undefined') {
  window.addEventListener('storage', event => {
    if (event.key === storageKey || event.key === null) publish(readSaved(), false);
  });
}
