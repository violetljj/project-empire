import { runValidator } from '../../../tools/asset-validator/src/cli.ts';
import { readBuildingAtlas } from '../../../tools/asset-validator/src/glb.ts';
import { readdir } from 'node:fs/promises';
import { basename, join } from 'node:path';
import { parseArgs } from 'node:util';
import { modelBudget } from '../src/check-output.ts';
import { canopyPlan, checkSection } from './ground-plan.mjs';
import { validateVats } from './vat-bounds.mjs';
import { audioRegistry, validateAudio } from './validate-audio.mjs';
import { reviewSession } from './review-session.mjs';
import buildingLimits from '../desktop-building-limits.json' with { type: 'json' };

function inspectBuilding({ doc, bytes, headers }, entry, id) {
  const mat = doc.materials[0];
  // Most atlases have three maps. A constant source glow gets an isolated
  // UV0 emission mask; legacy texture-authored glow reuses the base map on UV2.
  const emission = mat.emissiveTexture;
  const separateEmission = emission?.index === 3 && (emission.texCoord ?? 0) === 0;
  const sharedEmission = emission?.index === 0 && emission.texCoord === 2;
  const mapCount = separateEmission ? 4 : 3;
  const audit = doc.asset?.extras?.empireBuildingAtlas;
  const meshNodes = doc.nodes.filter(node => node.mesh !== undefined);
  if (!audit || !/^[0-9a-f]{64}$/u.test(audit.sourceSha256) || doc.materials.length !== 1 ||
      mat.name !== 'MAT_BUILDING_ATLAS' || mat.doubleSided !== false || doc.images.length !== mapCount ||
      doc.textures.length !== mapCount || doc.meshes.length !== meshNodes.length) {
    throw new Error('Expected a shared single-sided building atlas with source provenance');
  }
  const pbr = mat.pbrMetallicRoughness;
  if (pbr.baseColorTexture.index !== 0 || mat.normalTexture.index !== 1 ||
      pbr.metallicRoughnessTexture.index !== 2 || mat.occlusionTexture?.index !== 2 ||
      mat.occlusionTexture?.texCoord !== 1 || (emission && !separateEmission && !sharedEmission) ||
      (mat.alphaMode !== undefined && (mat.alphaMode !== 'MASK' || mat.alphaCutoff !== 0.5))) {
    throw new Error('Invalid PBR layout or alpha mask on the shared atlas');
  }
  const dims = doc.images.map((image, i) => {
    const header = headers[i];
    if (doc.textures[i].source !== i || image.mimeType !== 'image/png' ||
        header.toString('hex', 0, 8) !== '89504e470d0a1a0a') throw new Error('Expected embedded PNG atlases');
    return [header.readUInt32BE(16), header.readUInt32BE(20)];
  });
  if (dims.some(([width, height]) => width !== dims[0][0] || height !== dims[0][1] || !width || !height)) {
    throw new Error('Building maps must share the same atlas dimensions');
  }
  if (meshNodes.length !== audit.independentNodes.length + 1 ||
      audit.independentNodes.some(name => !meshNodes.some(node => node.name === name && node.translation?.length === 3))) {
    throw new Error('Missing an independently driven building node or its pivot');
  }

  const resolveAccessor = index => {
    const acc = doc.accessors[index];
    const view = doc.bufferViews[acc.bufferView];
    if (view.byteStride || view.buffer !== 0 || acc.sparse) throw new Error('Expected packed building streams');
    return { ...acc, offset: (view.byteOffset ?? 0) + (acc.byteOffset ?? 0) };
  };
  const court = entry && canopyPlan(entry, doc);
  let totalFronts = 0;
  let drawnTriangles = 0;
  let hasTeamColor = false;
  for (const mesh of doc.meshes) {
    const [part] = mesh.primitives;
    const { attributes, extras } = part;
    if (mesh.primitives.length !== 1 || part.material !== 0 || (part.mode ?? 4) !== 4 ||
        extras.empireTeamColorAttribute !== 'COLOR_0.r') throw new Error('Expected one primitive per building node');
    const position = resolveAccessor(attributes.POSITION);
    const color = resolveAccessor(attributes.COLOR_0);
    const wear = resolveAccessor(attributes.COLOR_1);
    const indices = resolveAccessor(part.indices);
    const frontVertices = extras.empireFrontVertices;
    const frontTri = extras.empireFrontTriangles;
    if (color.componentType !== 5121 || color.type !== 'VEC4' || color.normalized !== true ||
        position.count !== color.count || wear.count !== color.count || wear.type !== 'VEC4' ||
        !Number.isInteger(frontTri) || frontTri <= 0 || frontTri * 3 > indices.count ||
        !Number.isInteger(frontVertices) || frontVertices < 1 || frontVertices > position.count ||
        indices.count % 3 || ![5123, 5125].includes(indices.componentType)) {
      throw new Error('Invalid building mask, surface wear or index layout');
    }
    for (const channel of ['TEXCOORD_0', 'TEXCOORD_1', ...(sharedEmission ? ['TEXCOORD_2'] : [])]) {
      const uv = resolveAccessor(attributes[channel]);
      if (uv.count !== position.count || uv.type !== 'VEC2') throw new Error(`Invalid ${channel}`);
      for (let i = 0; i < position.count * 2; i++) {
        const value = bytes.readFloatLE(uv.offset + i * 4);
        if (!Number.isFinite(value) || value < 0 || value > 1) throw new Error(`Atlas UV outside [0, 1] for ${channel}`);
      }
    }
    const at = i => indices.componentType === 5123 ? bytes.readUInt16LE(indices.offset + i * 2) :
      bytes.readUInt32LE(indices.offset + i * 4);
    for (let i = 0; i < indices.count; i += 3) {
      const back = i >= frontTri * 3;
      let mask;
      for (let j = i; j < i + 3; j++) {
        const v = at(j);
        if (v >= position.count || (v >= frontVertices) !== back) throw new Error('Front/back index split differs');
        const value = bytes.readUInt32LE(color.offset + v * 4);
        mask ??= value;
        if ((value !== 0xffffff00 && value !== 0xffffffff) || value !== mask) {
          throw new Error('A building triangle mixes the two team mask values');
        }
      }
      hasTeamColor ||= mask === 0xffffffff;
    }
    if (court) checkSection(bytes, position, indices, at, court);
    totalFronts += frontTri;
    drawnTriangles += indices.count / 3;
  }
  if (totalFronts !== audit.frontTriangles) throw new Error('Source triangle count differs');
  // The original two cultures also have slice-only entries. The role precedes
  // the culture in the asset ID, including on staged, cold and age variants.
  if (doc.asset.generator?.startsWith('Boroughs / ') ||
      ['east_asia', 'desert_oasis', 'nordic_viking', 'meso_sun', 'ironforge_guild', 'byzantine_med'].includes(entry?.archStyle)) {
    const role = Object.keys(buildingLimits.byRole).find(key => id.startsWith(`v2_${key}_`));
    const limit = buildingLimits.byRole[role] ?? buildingLimits.default;
    if (drawnTriangles > limit || Math.max(...dims[0]) > 2048) {
      console.warn(`[art-review] ${id}: ${drawnTriangles}/${limit} drawn triangles, ${dims[0].join('×')} atlas (reference 2048)`);
    }
  } else if (entry && drawnTriangles > modelBudget(entry).targetMax) {
    console.warn(`[art-review] ${id}: ${drawnTriangles} drawn triangles vs ${modelBudget(entry).targetMax} reference`);
  }
  if (entry) {
    if (entry.expectsTeamColor && !hasTeamColor) throw new Error('Missing registered building team mask');
    if (court) return { primitives: doc.meshes.length, triangles: totalFronts };
    const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
    for (const node of meshNodes) {
      const [part] = doc.meshes[node.mesh].primitives;
      const position = doc.accessors[part.attributes.POSITION];
      for (let axis = 0; axis < 3; axis++) {
        const shift = node.translation?.[axis] ?? 0;
        min[axis] = Math.min(min[axis], position.min[axis] + shift);
        max[axis] = Math.max(max[axis], position.max[axis] + shift);
      }
    }
    if (Math.abs(min[1]) > .001 || [0, 2].some((axis, i) =>
      Math.abs(max[axis] - min[axis] - entry.footprintTiles[i]) > .001 || Math.abs(max[axis] + min[axis]) > .001)) {
      throw new Error('Registered footprint differs from the grounded atlas geometry');
    }
  }
  return { primitives: doc.meshes.length, triangles: totalFronts };
}

async function validateBuildingAtlases(ids, quiet, stats) {
  const { desktopBuildingModels, desktopBuildingAtlases: buildings } = await import('../src/desktop-models.ts');
  const registeredBuildings = new Map(desktopBuildingModels.map(entry => [entry.id, entry]));
  const files = await readdir(buildings);
  if (stats) { stats.readBytes = 0; stats.inputBytes = 0; }
  let count = 0, failures = 0;
  for (const file of files.sort()) {
    const id = file.slice(0, -4);
    if (!file.endsWith('.glb') || (ids.size && !ids.has(id))) continue;
    count++;
    try {
      const atlas = await readBuildingAtlas(join(buildings, file));
      if (stats) {
        stats.readBytes += atlas.readBytes;
        stats.inputBytes += atlas.totalLength;
      }
      const info = inspectBuilding(atlas, registeredBuildings.get(id), id);
      if (!quiet) console.log(`[building-atlas] ${id}: ${info.primitives} primitive(s), ${info.triangles} original triangles`);
    } catch (error) {
      console.error(`[building-atlas] ${id}: ${error.message}`);
      failures++;
    }
  }
  console.log(`[building-atlas] ${count - failures}/${count} passed`);
  if (stats) stats.models = count;
  return Number(failures > 0);
}

async function profileStage(stage, quiet) {
  const validate = stage === 'vat' ? validateVats : stage === 'buildings' ? validateBuildingAtlases : undefined;
  if (!validate) throw new Error('--profile expects vat or buildings');
  const stats = { stage };
  const start = performance.now();
  const cpu = process.cpuUsage();
  const status = await validate(new Set(), quiet, stats);
  const wallMs = Math.round(performance.now() - start);
  const { user, system } = process.cpuUsage(cpu);
  const cpuMs = Math.round((user + system) / 1000);
  const peakRssKiB = process.resourceUsage().maxRSS;
  if (!stats.models) throw new Error(`No models found for ${stage}`);
  console.log('[asset-profile] single stage only:', JSON.stringify({ ...stats, wallMs, cpuMs, peakRssKiB, status }));
  return status;
}

// Same pipeline and validate flag as convert.ts, without a second JS runtime
// (or a Windows command line limit) per incremental review. No result cache.
async function checkDesktop(files) {
  const { browserAssets, syncDesktopAssets } = await import('../../../tools/desktop-assets/src/pipeline.ts');
  const { failures } = await syncDesktopAssets({ validate: true, files, source: browserAssets });
  if (failures.length) throw new Error(`Desktop model check: ${failures.length} failure(s)`);
}

async function validateSelection(values) {
  const ids = new Set(values.only?.flatMap(value => value.split(',').map(id => id.trim())));
  if (ids.has('')) throw new Error('--only expects a nonempty comma-separated list of asset IDs.');
  const registry = await audioRegistry();
  const audioIds = values.only ? [...ids].filter(id => registry.has(id)) : [...registry.keys()];
  const { wardModels, wardRoot } = await import('../../../tools/desktop-assets/src/ward.ts');
  const ward = wardModels.filter(entry => !values.only || ids.has(entry.id));
  const modelIds = new Set([...ids].filter(id => !registry.has(id) && !ward.some(entry => entry.id === id)));
  let result = 0;
  // An empty model filter means "all" to the original validators.
  if (!values.only || modelIds.size) {
    const { blackwoodInteriors, desktopAdditionalModels } = await import('../src/desktop-models.ts');
    const { validateTerrainProps } = await import('./terrain-props.mjs');
    const { validateGroves } = await import('./groves.mjs');
    const modelArgs = values.only ? ['--only', [...modelIds].join(',')] : [];
    if (values.quiet) modelArgs.push('--quiet');
    result = Math.max(await runValidator(modelArgs, undefined, [...desktopAdditionalModels, ...blackwoodInteriors], values.only ? checkDesktop : undefined),
      await validateVats(modelIds, values.quiet), await validateBuildingAtlases(modelIds, values.quiet),
      await validateTerrainProps(modelIds, values.quiet), await validateGroves(modelIds, values.quiet));
  }
  if (ward.length) {
    const args = ['--only', ward.map(entry => entry.id).join(',')];
    if (values.quiet) args.push('--quiet');
    const status = await runValidator(args, wardRoot);
    if (!status) await checkDesktop(ward.map(entry => entry.file));
    result = Math.max(result, status);
  }
  if (audioIds.length) result = Math.max(result, await validateAudio(registry, audioIds, values.quiet));
  return result;
}

try {
  const { values } = parseArgs({ options: {
    only: { type: 'string', multiple: true }, quiet: { type: 'boolean', short: 'q', default: false },
    profile: { type: 'string' }, stdin: { type: 'boolean' }, watch: { type: 'boolean' },
    'public-dir': { type: 'string' }, 'atlas-file': { type: 'string' },
  } });
  if ([values.only, values.profile, values.stdin, values.watch, values['atlas-file']].filter(v => v !== undefined).length > 1) {
    throw new Error('Choose one of --only, --profile, --stdin, --atlas-file or --watch');
  }
  if (values['atlas-file'] !== undefined) {
    if (values['public-dir']) throw new Error('--atlas-file requires a single standalone atlas');
    const file = values['atlas-file'];
    const id = basename(file, '.glb');
    const { desktopBuildingModels } = await import('../src/desktop-models.ts');
    const entry = desktopBuildingModels.find(model => model.id === id);
    if (!entry) throw new Error(`Unknown building atlas: ${id}`);
    const info = inspectBuilding(await readBuildingAtlas(file), entry, id);
    console.log(`[building-atlas] candidate only: ${id}, ${info.triangles} original triangles; deployment not checked`);
  } else if (values['public-dir']) {
    // Standalone Blender review sets have their own manifest and no content registry.
    if (values.profile || values.watch || values.stdin) throw new Error('--public-dir expects a model selection');
    const args = values.only?.flatMap(id => ['--only', id]) ?? [];
    if (values.quiet) args.push('--quiet');
    process.exitCode = await runValidator(args, values['public-dir']);
  } else if (values.profile !== undefined) process.exitCode = await profileStage(values.profile, values.quiet);
  else if (values.stdin || values.watch) {
    process.exitCode = await reviewSession(values, only => validateSelection({ only, quiet: values.quiet }));
  } else process.exitCode = await validateSelection(values);
} catch (error) {
  console.error(`[asset-validator] FAILED: ${error.message}`);
  process.exitCode = 1;
}
