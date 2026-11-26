import { setScenePalette, type ScenePaletteId } from '../render/scene-palette.js';

export type ThemeId = ScenePaletteId;

export interface ThemeMeta {
  id: ThemeId;
  name: string;
  motto: string;
  /** Preview swatch: panel, gold, ivory. */
  swatch: readonly [string, string, string];
}

export const THEMES: readonly ThemeMeta[] = [
  { id: 'indigo', name: '帝国靛金', motto: '午夜靛蓝 · 香槟金', swatch: ['#18233b', '#e8c47e', '#f4eedf'] },
  { id: 'obsidian', name: '玄曜黑金', motto: '暖漆玄黑 · 锻造赤金', swatch: ['#221b15', '#eebe68', '#f7ecd8'] },
];

const THEME_KEY = 'empire.ui.theme';
const MOTION_KEY = 'empire.ui.motion';
const root = document.documentElement;
let shiftTimer: number | null = null;

function readPref(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

function writePref(key: string, value: string): void {
  try {
    localStorage.setItem(key, value);
  } catch {
    /* private mode: the choice simply lasts for this session */
  }
}

export function currentTheme(): ThemeId {
  return root.dataset.theme === 'obsidian' ? 'obsidian' : 'indigo';
}

export function applyTheme(id: ThemeId, animate = true): void {
  if (animate) {
    root.classList.add('theme-shift');
    if (shiftTimer !== null) window.clearTimeout(shiftTimer);
    shiftTimer = window.setTimeout(() => root.classList.remove('theme-shift'), 520);
  }
  root.dataset.theme = id;
  setScenePalette(id);
  writePref(THEME_KEY, id);
}

export function isReducedMotion(): boolean {
  return root.dataset.motion === 'reduced';
}

export function setReducedMotion(reduced: boolean): void {
  if (reduced) root.dataset.motion = 'reduced';
  else delete root.dataset.motion;
  writePref(MOTION_KEY, reduced ? 'reduced' : 'full');
}

/** Restore saved preferences before the first battlefield is built (`?theme=` previews without saving). */
export function initTheme(): void {
  const preview = new URLSearchParams(window.location.search).get('theme');
  const saved = preview ?? readPref(THEME_KEY);
  const id: ThemeId = saved === 'obsidian' ? 'obsidian' : 'indigo';
  root.dataset.theme = id;
  setScenePalette(id);
  if (readPref(MOTION_KEY) === 'reduced') root.dataset.motion = 'reduced';
}
