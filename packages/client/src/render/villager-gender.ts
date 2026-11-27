export function isFemaleVillager(entity: { defId: string; id: number }): boolean {
  return entity.defId === 'villager' && (entity.id & 1) === 1;
}
