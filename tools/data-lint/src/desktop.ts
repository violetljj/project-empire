import { readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import type { ContentPack, TechDef } from '../../../packages/contracts/src/index.js';
import { ArchStyleIdSchema } from '../../../packages/contracts/src/primitives.js';
import { lintDesktopIcons } from './desktop-icons.js';
import { desktopRosters, lintDesktopModels, type DesktopBaseInput, type DesktopPackInput } from './desktop-models.js';
import { lintDesktopRules } from './desktop-rules.js';

const ROOT = fileURLToPath(new URL('../../../', import.meta.url));
const MUSIC_STATES = ['peace', 'tension', 'battle', 'age_up', 'victory', 'defeat'] as const;

function readJson<T>(path: string): T {
  try {
    return JSON.parse(readFileSync(path, 'utf8'));
  } catch (cause) {
    throw new Error(`${path}: ${cause instanceof Error ? cause.message : cause}`, { cause });
  }
}

interface Cue {
  id: string;
  civ: string;
  state: string;
  file: string;
}

function lintMusic(audioRoot: string, styles: Set<string>): string[] {
  const { cues } = readJson<{ cues: Cue[] }>(join(audioRoot, 'music/cues.json'));
  const errors: string[] = [];
  const playable = new Set<string>();
  for (const cue of cues) {
    if (!styles.has(cue.civ)) continue;
    if (!statSync(join(audioRoot, cue.file), { throwIfNoEntry: false })?.isFile()) {
      errors.push(`${cue.id} — 文件缺失 ${cue.file}`);
    } else {
      playable.add(cue.civ + '/' + cue.state);
    }
  }
  for (const style of styles) {
    for (const state of MUSIC_STATES) {
      if (!playable.has(style + '/' + state)) errors.push(`${style}/${state} — 无可播放的本风格曲目`);
    }
  }
  return errors;
}

export async function lintDesktop(strict: boolean): Promise<void> {
  const base = readJson<DesktopBaseInput & Pick<ContentPack, 'techs' | 'ages'>>(
    join(ROOT, 'crates/empire-client/src/host/registry.generated.json'));
  const desktop = readJson<DesktopPackInput & { techs: TechDef[] }>(
    join(ROOT, 'packages/data/src/packs/desktop/content.json'));
  const data = desktopRosters(base, desktop);
  const techs = new Map([...base.techs, ...desktop.techs].map(tech => [tech.id, tech]));
  for (const retired of data.retiredTechIds) techs.delete(retired);
  const pack = {
    entities: [...data.entities.values()], techs: [...techs.values()], ages: base.ages,
    civilizations: data.rosters.map(roster => roster.civ),
  };
  // BEVY_ASSET_ROOT, when set, is the parent of the runtime assets directory.
  const assets = join(process.env.BEVY_ASSET_ROOT || join(ROOT, 'crates/empire-client'), 'assets');
  const models = lintDesktopModels(assets, data);
  const icons = await lintDesktopIcons(pack.entities, ROOT, pack.techs);
  const styles = new Set(ArchStyleIdSchema.options.filter(style => style !== 'generic'));
  const music = lintMusic(join(assets, 'audio'), styles);
  const rules = lintDesktopRules(pack, data.seatRules, data.rosters);

  console.log(`[data-lint] desktop | ${pack.civilizations.length} 文明 · ${pack.entities.length} 实体 · ${pack.techs.length} 科技\n运行时资产：${assets}`);
  function section(name: string, errors: string[], warnings: string[] = []) {
    console.log(`\n[${name}] ${errors.length} Error · ${warnings.length} Warning`);
    for (const error of errors) console.log('  Error   ' + error);
    for (const warning of warnings) console.log('  Warning ' + warning);
  }
  section(`模型/VAT · ${models.checked} 项`, models.errors, models.warnings);
  section('专属 HUD 图标', icons);
  section(`音乐 · ${styles.size} 风格 × ${MUSIC_STATES.length} 状态`, music);
  section('科技可研', rules.technologyErrors);
  section('建筑 aura 钩子', rules.auraErrors);
  const errors = models.errors.length + icons.length + music.length + rules.technologyErrors.length + rules.auraErrors.length;
  console.log(`\n[data-lint] ${errors} Error · ${models.warnings.length} Warning`);
  if (errors || (strict && models.warnings.length)) process.exitCode = 1;
}
