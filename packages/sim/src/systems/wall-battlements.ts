import type { EntityDef } from '@empire/contracts';
import type { SimEntity } from '../types.js';

/** Only garrisonable walls expose their occupants on the rampart. */
export function hasBattlements(def: EntityDef): boolean {
  return !!def.garrison && def.tags.includes('wall');
}

export function isInsideGarrison(unit: SimEntity): boolean {
  return unit.garrisonedInId !== undefined && unit.mountedOnWallId === undefined;
}
