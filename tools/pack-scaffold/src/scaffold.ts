import {
  AssetManifestSchema, EntityDefSchema, ModelAssetEntrySchema, PassabilityDomain, TechDefSchema,
  type AgeId, type ArchStyleId, type EntityDef, type ModelAssetEntry, type TechDef,
} from '../../../packages/contracts/src/index.js';

export type ScaffoldOptions = {
  kind: 'unit' | 'building' | 'tech' | 'landmark';
  id: string;
  name: string;
  age: AgeId;
  civ?: string;
  archStyle: ArchStyleId;
};

function createDefinition({ kind, id, name, age }: ScaffoldOptions): EntityDef | TechDef {
  if (kind === 'tech') {
    return TechDefSchema.parse({
      id, age, displayName: name, description: '步兵生命值上限 +5。',
      cost: { food: 50, gold: 50 }, researchTicks: 500, researchedAtIds: ['town_center'],
      modifiers: [{ id: id + '_hp', target: { tags: ['infantry'] }, stat: 'health.maxHp', op: 'add', value: 5 }],
      iconKey: id,
    });
  }
  const passabilityMask = PassabilityDomain.LAND | PassabilityDomain.SHALLOW;
  const common = { id, age, displayName: name, name: id.replaceAll('_', ' '), visualAssetKey: id };
  if (kind === 'unit') {
    return EntityDefSchema.parse({
      ...common, kind, tags: ['unit', 'military', 'infantry', 'melee'],
      cost: { food: 50, gold: 20 }, trainTicks: 400, populationCost: 1, formationRank: 2,
      footprint: { shape: 'circle', radiusMilli: 300, passabilityMask },
      health: { maxHp: 60, armorByClass: { infantry: 0, melee: 0, pierce: 0 } },
      locomotion: { speedMilliPerTick: 90 },
      combat: { weapons: [{ id: id + '_melee', damageByClass: { melee: 6 }, maxRangeMilli: 750, reloadTicks: 40 }] },
    });
  }
  const landmark = kind === 'landmark';
  const tiles = landmark ? 4 : 2;
  return EntityDefSchema.parse({
    ...common, kind: 'building', tags: landmark ? ['building', 'landmark'] : ['building'],
    cost: landmark ? { wood: 300, stone: 200 } : { wood: 100 },
    buildTicks: landmark ? 2400 : 700, formationRank: 10,
    footprint: { shape: 'grid', tilesX: tiles, tilesY: tiles, passabilityMask, blocksMovement: true },
    health: { maxHp: landmark ? 2400 : 600, armorByClass: { building: 0, melee: 1, pierce: 5 } },
  });
}

function createModels(options: ScaffoldOptions, definition: EntityDef | TechDef): ModelAssetEntry[] {
  if (!('footprint' in definition)) return [];
  const { id, archStyle, age, kind } = options;
  const unit = kind === 'unit';
  const modelId = unit ? id : [id, archStyle, age].join('_');
  return [ModelAssetEntrySchema.parse({
    id: modelId, logicalKey: definition.visualAssetKey, archStyle, age,
    url: '/assets/models/' + (unit ? 'units/' : 'buildings/') + modelId + '.glb',
    category: unit ? 'infantry' : kind === 'landmark' ? 'building_landmark' : 'building_standard',
    footprintTiles: unit ? [0.9, 0.9] : [definition.footprint.tilesX, definition.footprint.tilesY],
    expectedAnimations: unit ? ['idle', 'walk', 'attack', 'death'] : [],
  })];
}

const pretty = (value: unknown) => JSON.stringify(value, null, 2);

export function renderScaffold(options: ScaffoldOptions, contracts: string, moduleName: string, asTest: boolean): string {
  const definition = createDefinition(options);
  const models = createModels(options, definition);
  const iconKey = models[0]?.id ?? options.id;
  const icons = AssetManifestSchema.shape.icons.parse({ [iconKey]: '/assets/icons/' + iconKey + '.png' });
  const tech = options.kind === 'tech';
  const defType = tech ? 'TechDef' : 'EntityDef';
  const schema = defType + 'Schema';
  const source = [
    `import type { ${options.civ ? 'CivilizationDef, ' : ''}${defType}, ModelAssetEntry } from ${JSON.stringify(contracts)};`,
    '',
    `// 数值为起稿示例。将 definition 加入 ContentPack.${tech ? 'techs' : 'entities'}。`,
    ...(tech ? ['// 在研究建筑的 production.researchableIds 中加入该科技 ID。'] :
      options.kind === 'unit' ? ['// 在训练建筑的 production.trainableIds 中加入该单位 ID。'] : []),
    `export const definition: ${defType} = ${pretty(definition)};`,
    '',
    tech ? '// 科技通过 iconKey 查找图标，模型清单为空。' : '// 资产制作完成后，将以下条目加入 manifest.models 和 manifest.icons。',
    `export const models: ModelAssetEntry[] = ${pretty(models)};`,
    `export const icons: Record<string, string> = ${pretty(icons)};`,
  ];

  if (options.civ) {
    const field = tech ? 'disabledTechIds' : 'disabledEntityIds';
    source.push('', '// 合包时用 civilizations.map(applyAvailability) 生成各文明的禁限列表。',
      'export function applyAvailability(civ: CivilizationDef): CivilizationDef {',
      `  if (civ.id === ${JSON.stringify(options.civ)} || civ.${field}.includes(definition.id)) return civ;`,
      `  return { ...civ, ${field}: [...civ.${field}, definition.id] };`,
      '}');
  }

  const test = [
    "import { expect, it } from 'vitest';",
    `import { ${schema}, ModelAssetEntrySchema, AssetManifestSchema } from ${JSON.stringify(contracts)};`,
    ...(!asTest ? [`import { definition, models, icons } from ${JSON.stringify(moduleName)};`] : []),
    '',
    `it('${options.id} 符合内容与资产契约', () => {`,
    `  expect(${schema}.parse(definition)).toEqual(definition);`,
    '  expect(ModelAssetEntrySchema.array().parse(models)).toEqual(models);',
    '  expect(AssetManifestSchema.shape.icons.parse(icons)).toEqual(icons);',
    `  expect(icons[${tech ? 'definition.iconKey!' : 'models[0]!.id'}]).toBeTruthy();`,
    ...(!tech ? ['  expect(models[0]?.logicalKey).toBe(definition.visualAssetKey);'] : []),
    '});',
  ];
  source.push('', ...(asTest ? test : [
    '// 最小 Vitest 用例（复制到同目录的 *.test.ts）',
    ...test.map(line => line ? '// ' + line : '//'),
  ]));
  return source.join('\n') + '\n';
}
