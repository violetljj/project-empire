import { join } from 'node:path';
import { pathToFileURL } from 'node:url';

type Vector = string | null | undefined;
interface Engraver { engraving(set: string, name: string): Vector }
interface Portraits { effigy(id: string): Vector }
interface Elevations { facade(id: string): Vector }

/** Resolve actual desktop drawings, without the field's generic safety fallback. */
export async function lintDesktopIcons(
  entities: readonly { id: string; kind: string }[],
  root: string,
  technologies: readonly { id: string }[] = [],
): Promise<string[]> {
  const moduleUrl = (name: string) =>
    pathToFileURL(join(root, 'crates/empire-hud/src/webview/web', name + '.js')).href;
  const { engraving }: Engraver = await import(moduleUrl('engraving'));
  const { effigy }: Portraits = await import(moduleUrl('portraits'));
  const { facade }: Elevations = await import(moduleUrl('facades'));
  const errors: string[] = [];
  function check(id: string, drawing: Vector) {
    if (!drawing?.includes('<svg')) errors.push(id + '：缺少专属矢量图标');
  }
  for (const { id, kind } of entities) {
    if (kind === 'unit') check(id, effigy(id) ?? engraving('units', id) ?? engraving('buildings', id));
    if (kind === 'building') check(id, facade(id) ?? engraving('buildings', id));
  }
  for (const { id } of technologies) check(id, engraving('technology', id));
  return errors.sort();
}
