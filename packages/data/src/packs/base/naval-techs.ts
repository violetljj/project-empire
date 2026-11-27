import type { TechDef } from '@empire/contracts';

const ships = { tags: ['ship'] };
const transports = { tags: ['transport'] };

export const NAVAL_TECHS: TechDef[] = [
  {
    id: 'careening', displayName: '船体倾修', age: 'castle', researchedAtIds: ['dock'],
    description: '船只近战护甲 +1、远程护甲 +2，运输船多载 5 人。',
    cost: { food: 250, wood: 0, gold: 150, stone: 0 }, researchTicks: 900,
    requiresTechIds: [], hooks: [], unlocksEntityIds: [],
    modifiers: [
      { id: 'careening_melee', target: ships, stat: 'health.armorByClass.melee', op: 'add', value: 1 },
      { id: 'careening_pierce', target: ships, stat: 'health.armorByClass.pierce', op: 'add', value: 2 },
      { id: 'careening_capacity', target: transports, stat: 'garrison.capacity', op: 'add', value: 5 },
    ],
  },
  {
    id: 'dry_dock', displayName: '干船坞', age: 'imperial', researchedAtIds: ['dock'],
    description: '船只航速提高 15%，运输船多载 5 人。',
    cost: { food: 600, wood: 0, gold: 400, stone: 0 }, researchTicks: 1200,
    requiresTechIds: [], hooks: [], unlocksEntityIds: [],
    modifiers: [
      { id: 'dry_dock_speed', target: ships, stat: 'locomotion.speedMilliPerTick', op: 'mul', value: 1.15 },
      { id: 'dry_dock_capacity', target: transports, stat: 'garrison.capacity', op: 'add', value: 5 },
    ],
  },
  {
    id: 'shipwright', displayName: '造船工艺', age: 'imperial', researchedAtIds: ['dock'],
    description: '建造舰船的木材消耗减少 20%，训练耗时缩短 25%。',
    cost: { food: 0, wood: 600, gold: 350, stone: 0 }, researchTicks: 1200,
    requiresTechIds: [], hooks: [], unlocksEntityIds: [],
    modifiers: [
      { id: 'shipwright_wood', target: ships, stat: 'cost.wood', op: 'mul', value: 0.80 },
      { id: 'shipwright_time', target: ships, stat: 'trainTicks', op: 'mul', value: 0.75 },
    ],
  },
];
