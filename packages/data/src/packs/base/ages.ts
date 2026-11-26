import type { AgeDef } from '@empire/contracts';

export const BASE_AGES: AgeDef[] = [
  {
    id: 'dark',
    order: 1,
    displayName: '黑暗时代',
    advanceCost: { food: 0, wood: 0, gold: 0, stone: 0 },
    advanceTicks: 0,
    requiredPreviousAgeBuildings: 0,
  },
  {
    id: 'feudal',
    order: 2,
    displayName: '封建时代',
    advanceCost: { food: 500, wood: 0, gold: 0, stone: 0 },
    advanceTicks: 2600,
    requiredPreviousAgeBuildings: 2,
  },
  {
    id: 'castle',
    order: 3,
    displayName: '城堡时代',
    advanceCost: { food: 800, wood: 0, gold: 200, stone: 0 },
    advanceTicks: 3200,
    requiredPreviousAgeBuildings: 2,
  },
  {
    id: 'imperial',
    order: 4,
    displayName: '帝王时代',
    advanceCost: { food: 1000, wood: 0, gold: 800, stone: 0 },
    advanceTicks: 3800,
    requiredPreviousAgeBuildings: 2,
  },
];
