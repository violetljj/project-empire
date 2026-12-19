import { statSync } from 'node:fs';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';

interface HudIconData {
  ICONS: { units: string[]; buildings: string[] };
  SELECTION_ART: Record<string, string | undefined>;
}

/** Match web/hud.js subjectIcon, including its registry checks and selection-art precedence. */
export async function lintDesktopIcons(
  entities: readonly { id: string; kind: string }[],
  root: string,
): Promise<string[]> {
  const catalogue = pathToFileURL(join(root, 'crates/empire-hud/src/webview/web/icon-data.js'));
  const { ICONS, SELECTION_ART }: HudIconData = await import(catalogue.href);
  const publicAssets = join(root, 'packages/assets-gen/interface/assets');
  const errors: string[] = [];
  for (const { id, kind } of entities) {
    if (kind !== 'unit' && kind !== 'building') continue;
    const selection = kind === 'unit' && SELECTION_ART[id];
    const set = kind === 'unit' ? 'units' : 'buildings';
    const dedicated = Boolean(selection) || ICONS[set].includes(id);
    let path: string;
    if (selection) path = 'hud/selection/' + selection + '.png';
    else if (dedicated) path = 'ui/generated/' + set + '/' + id + '.png';
    else path = kind === 'unit' ? 'hud/selection/infantry.png' : 'ui/generated/buildings/house.png';
    const exists = statSync(join(publicAssets, path), { throwIfNoEntry: false })?.isFile();
    if (!dedicated) errors.push(id + '：回退到 ' + path + (exists ? '' : '（回退文件也缺失）'));
    else if (!exists) errors.push(id + '：专属图标已登记但文件缺失 ' + path);
  }
  return errors.sort();
}
