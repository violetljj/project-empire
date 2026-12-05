import { spawnSync } from 'node:child_process';
import { createRequire } from 'node:module';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { parseArgs } from 'node:util';
import { culturalArchitectureGenerator, culturalGenerator, groups, rosterGenerator, selectAssets } from './asset-catalogue.js';
import { assetsDir, detectBlenderBinary, packageDir, previewsDir, renderHudIcons, runBlenderScript, runBlenderScriptAsync } from './blender-runtime.js';
import { iconPath, portraitId } from './map-landmark-props.js';
import { mergeManifest, publish, readExisting, RollbackError, withAssetLock } from './publish-assets.js';

type Selection = ReturnType<typeof selectAssets>;
const generatorsWithIcons = [culturalGenerator, rosterGenerator, culturalArchitectureGenerator];

async function buildModels(bin: string, stage: string, recipes: Selection['recipes'], concurrency: number) {
  const jobs = new Map<string, Selection['recipes']>();
  for (const recipe of recipes) {
    const job = jobs.get(recipe.generator);
    if (job) job.push(recipe);
    else jobs.set(recipe.generator, [recipe]);
  }
  const modelsDir = path.join(stage, 'models');
  async function generate(generator: string, entries: Selection['recipes']) {
    // These generators take the models root even when an incremental run selects a single asset.
    const folder = ['gen_landscape.py', 'gen_wave6_world_props.py', 'gen_wave7_core_remaster.py',
      'gen_m8b_generic_pack.py', 'gen_m11_naval.py', 'gen_m15_highcraft_infantry.py', 'gen_m9_silhouette_variants.py',
      'gen_m10_strategic_and_forts.py', ...generatorsWithIcons].includes(generator) ? modelsDir :
      path.join(stage, path.dirname(entries[0]!.model.url.slice('/assets/'.length)));
    const args = ['gen_new_civs.py', 'gen_age_landmarks.py', 'gen_siege_art.py',
      'gen_elite_infantry.py', 'gen_mounted_elites.py'].includes(generator) ? ['--outdir', folder] : [folder];
    fs.mkdirSync(folder, { recursive: true });
    args.push('--only', entries.map(e => e.model.id).join(','));
    await runBlenderScriptAsync(bin, generator, args);
  }

  // A generator owns every ID passed to it. Stop scheduling on failure and let
  // all running children close their output files before removing the stage.
  const pending = jobs.entries();
  let failure: unknown;
  async function worker() {
    while (!failure) {
      const next = pending.next();
      if (next.done) return;
      try {
        await generate(...next.value);
      } catch (error) {
        failure ??= error;
      }
    }
  }
  await Promise.all(Array.from({ length: Math.min(concurrency, jobs.size) }, worker));
  if (failure) throw failure;
}

async function build(selection: Selection, incremental: boolean, skipPreviews: boolean, concurrency: number) {
  const file = path.join(assetsDir, 'manifest.json');
  fs.mkdirSync(assetsDir, { recursive: true });
  if (incremental) readExisting(file);
  const bin = detectBlenderBinary();
  console.log(`[assets:build] Using Blender 5.3.0 (${bin}), up to ${concurrency} model generator(s).`);
  const stage = fs.mkdtempSync(path.join(assetsDir, '.build-'));
  let previewStage: string | undefined;
  let keepBackups = false;
  try {
    const { recipes, textures } = selection;
    await buildModels(bin, stage, recipes, concurrency);
    const [{ AssetManifestSchema }, { checkModelOutput, checkPng }] = await Promise.all([
      import('@empire/contracts'), import('./check-output.js'),
    ]);
    // Only private model outputs exist so far. Hold the publish lock while
    // reading shared assets for preview plates, merging and replacing files.
    await withAssetLock(assetsDir, () => {
      if (!skipPreviews) {
        fs.mkdirSync(previewsDir, { recursive: true });
        previewStage = fs.mkdtempSync(path.join(previewsDir, '.build-'));
      }
      const models = recipes.map(r => r.model);
      const flags = skipPreviews ? ['--skip-previews'] : [];
      // A skip build never writes to the previews directory.
      const stagedPlates = previewStage ?? stage;
      if (textures.length) {
        const args = [path.join(stage, 'textures'), '--previews-dir', stagedPlates, ...flags];
        if (incremental) args.push('--only', textures.join(','), '--source-root', path.join(assetsDir, 'textures'));
        runBlenderScript(bin, 'gen_terrain.py', args);
      }
      // These generators render transparent icons from their own staged GLBs.
      const portraitIds = recipes.filter(r => !generatorsWithIcons.includes(r.generator) &&
        portraitId(r.model.id) === r.model.id).map(r => r.model.id);
      if (portraitIds.length) {
        renderHudIcons(bin, stage, stagedPlates, portraitIds, {
          skipPreviews, fullBuild: !incremental, sourceRoot: incremental ? assetsDir : undefined,
        });
      }

      const files: Array<{staged: string; target: string}> = [];
      function add(relative: string) {
        const staged = path.join(stage, relative);
        files.push({ staged, target: path.join(assetsDir, relative) });
        return staged;
      }
      for (const model of models) {
        checkModelOutput(add(model.url.slice('/assets/'.length)), model);
        if (portraitId(model.id) === model.id) checkPng(add(iconPath(model.id)), 128);
        else if (!models.some(m => m.id === portraitId(model.id))) {
          checkPng(path.join(assetsDir, iconPath(model.id)), 128);
        }
      }
      for (const id of textures) checkPng(add('textures/' + id + '.png'), 512);
      if (previewStage) {
        for (const name of fs.readdirSync(previewStage)) {
          const staged = path.join(previewStage, name);
          checkPng(staged);
          files.push({ staged, target: path.join(previewsDir, name) });
        }
      }
      const updates = AssetManifestSchema.parse({
        formatVersion: 1, generatedAt: new Date().toISOString(), blenderVersion: 'Blender 5.3.0', models,
        textures: Object.fromEntries(textures.map(id => [id, '/assets/textures/' + id + '.png'])),
        icons: Object.fromEntries(models.map(m => [m.id, '/assets/' + iconPath(m.id)])),
      });
      // A content editor may have added unrelated entries during a long render.
      // Merge the current document, never an earlier snapshot of it.
      const manifest = incremental ? mergeManifest(readExisting(file), updates) : updates;
      fs.writeFileSync(add('manifest.json'), JSON.stringify(manifest, null, 2) + '\n', 'utf8');
      publish(files);
      const icons = models.filter(m => portraitId(m.id) === m.id).length;
      console.log(`[assets:build] Published ${models.length} models, ${icons} icons, ${textures.length} textures; manifest contains ${manifest.models.length} models.`);
    });
  } catch (error) {
    if (error instanceof RollbackError) {
      keepBackups = true;
      console.error('Retained backups:', [stage, previewStage].filter(Boolean).join(', '));
    }
    throw error;
  } finally {
    if (!keepBackups) {
      fs.rmSync(stage, { recursive: true });
      if (previewStage) fs.rmSync(previewStage, { recursive: true });
    }
  }
}

export async function buildBrowserAssets(args: string[]) {
  // The workspace's recursive build has always compiled this TypeScript package.
  // Root assets:build enters without this marker and retains its full art build.
  const packageCommand = args[0] === '--package-build';
  if (packageCommand) args = args.slice(1);
  if (args[0] === '--') args = args.slice(1);
  if (packageCommand && !args.length) {
    const require = createRequire(import.meta.url);
    const result = spawnSync(process.execPath, [require.resolve('typescript/bin/tsc'), '-b'], { cwd: packageDir, stdio: 'inherit' });
    if (result.error) throw result.error;
    process.exitCode = result.status ?? 1;
    return;
  }
  const { values } = parseArgs({ args, options: {
    only: { type: 'string', multiple: true }, 'skip-previews': { type: 'boolean' }, list: { type: 'boolean' }, jobs: { type: 'string' },
  } });
  const concurrency = values.jobs === undefined ? Math.min(3, Math.max(1, Math.floor(os.cpus().length / 4))) : Number(values.jobs);
  if (!Number.isSafeInteger(concurrency) || concurrency < 1) throw new Error('--jobs expects a positive integer.');
  const terms = (values.only ?? []).flatMap(value => value.split(',').map(term => term.trim()));
  if (terms.includes('')) throw new Error('--only expects a nonempty comma-separated list of IDs or group names.');
  const selection = selectAssets(terms);
  // The environment-variant recipe is implemented by the silhouette generator.
  selection.recipes = selection.recipes.map(recipe => recipe.generator === 'gen_m9_env_variants.py'
    ? { ...recipe, generator: 'gen_m9_silhouette_variants.py' } : recipe);
  if (values.list) {
    console.log(['ASSET ID\tGENERATOR\tLOGICAL KEY',
      ...selection.recipes.map(({model,generator}) => [model.id,generator,model.logicalKey].join('\t')),
      ...selection.textures.map(id => id + '\tgen_terrain.py\t' + id),
      '\nGroups: ' + [...groups.keys()].join(', '),
    ].join('\n'));
    return;
  }
  await build(selection, terms.length > 0, !!values['skip-previews'], concurrency);
}

if (process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href) {
  buildBrowserAssets(process.argv.slice(2)).catch((error: unknown) => {
    console.error('[assets:build]', error);
    process.exitCode = 1;
  });
}
