import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

export const repo = fileURLToPath(new URL('../../../', import.meta.url));
export const browserAssets = resolve(repo, 'packages/client/public/assets');
export const desktopAssets = resolve(repo, process.env.EMPIRE_DESKTOP_ASSET_ROOT || 'crates/empire-client/assets');
export const materialLibrary = resolve(repo, 'packages/assets-gen/materials');
