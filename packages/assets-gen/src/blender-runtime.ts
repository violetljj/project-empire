import { execFile, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { createInterface } from 'node:readline';
import { fileURLToPath } from 'node:url';
import { mapPropGenerator, mapPropSpecs } from './map-landmark-props.js';

export const packageDir = fileURLToPath(new URL('../', import.meta.url));
export const assetsDir = path.resolve(process.env.EMPIRE_ASSET_ROOT || path.join(packageDir, '../client/public/assets'));
export const previewsDir = path.resolve(process.env.EMPIRE_ASSET_PREVIEWS || path.join(packageDir, 'previews'));
const installations = [
  'F:\\SteamLibrary\\steamapps\\common\\Blender\\blender.exe',
  'C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe',
];

export function blenderBinary(): string {
  return process.env.BLENDER_BIN || installations.find(bin => fs.existsSync(bin)) || 'blender';
}

export function detectBlenderBinary(): string {
  return detectBlender().bin;
}

export function detectBlender(): { bin: string; version: string } {
  for (const bin of new Set([blenderBinary(), ...installations, 'blender'])) {
    const found = spawnSync(bin, ['--version'], { encoding: 'utf8' });
    const version = found.stdout?.split(/\r?\n/, 1)[0]?.trim();
    if (found.status === 0 && version && /^Blender 5\.3\.\d+$/.test(version)) return { bin, version };
  }
  throw new Error('Blender 5.3.x was not found. Set BLENDER_BIN to its executable.');
}

function blenderArgs(script: string, args: string[]): string[] {
  const filter = args.indexOf('--only');
  console.log('[assets:build] ' + script + (filter < 0 ? '' : ' --only ' + args[filter+1]));
  return [
    '--background', '--factory-startup', '--python-exit-code', '1',
    '--python-expr', 'import sys; sys.dont_write_bytecode = True',
    '--python', path.join(packageDir, 'blender', script), '--', ...args,
  ];
}

function forwardGeneratorLog(line: string) {
  if (line.includes('[blender-gen]')) console.log('  ' + line);
}

const processOptions = { encoding: 'utf8' as const, maxBuffer: 32 * 1024 * 1024, windowsHide: true };

export function runBlenderScript(bin: string, script: string, args: string[]): void {
  const result = spawnSync(bin, blenderArgs(script, args), processOptions);
  if (result.error) throw result.error;
  if (result.status !== 0) throw new Error(`${script} exited with ${result.status ?? result.signal}\n${result.stdout}\n${result.stderr}`);
  result.stdout.split(/\r?\n/).forEach(forwardGeneratorLog);
}

export function runBlenderScriptAsync(bin: string, script: string, args: string[]): Promise<void> {
  return new Promise((resolve, reject) => {
    const child = execFile(bin, blenderArgs(script, args), processOptions, (error, stdout, stderr) => {
      if (error) {
        reject(new Error(`${script} failed (${error.code ?? error.signal ?? error.message})\n${stdout}\n${stderr}`, { cause: error }));
      } else {
        resolve();
      }
    });
    if (child.stdout) createInterface({ input: child.stdout }).on('line', forwardGeneratorLog);
  });
}

export function renderHudIcons(
  bin: string, root: string, previews: string, ids: string[],
  options: { skipPreviews: boolean; fullBuild?: boolean; sourceRoot?: string },
) {
  const legacy = ids.filter(id => !mapPropSpecs.has(id));
  if (legacy.length) {
    const args = [root, previews];
    if (options.skipPreviews) args.push('--skip-previews');
    if (!options.fullBuild) args.push('--only', legacy.join(','));
    if (options.sourceRoot) args.push('--source-root', options.sourceRoot);
    runBlenderScript(bin, 'gen_portraits.py', args);
  }
  const props = ids.filter(id => mapPropSpecs.has(id));
  if (props.length) {
    runBlenderScript(bin, mapPropGenerator, [
      path.join(root, 'models', 'props'), '--only', props.join(','), '--icons-only', path.join(root, 'icons', 'props'),
    ]);
  }
}
