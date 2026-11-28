import type { SimEntity } from '../types.js';

const UNPACK_TICKS = 15, PACK_TICKS = 12;

/** Combat runs before movement. An in-range weapon can set up once and stay emplaced. */
export function readyToFire(entity: SimEntity, tick: number): boolean {
  if (!entity.siegeDeployment) {
    entity.siegeDeployment = 'unpacking';
    entity.siegeTransitionTick = tick + UNPACK_TICKS;
  } else if (entity.siegeDeployment === 'unpacking' && tick >= entity.siegeTransitionTick!) {
    entity.siegeDeployment = 'deployed';
    entity.siegeTransitionTick = undefined;
  }
  return entity.siegeDeployment === 'deployed';
}

/** Keep the hull in local avoidance as an immovable obstacle throughout either transition. */
export function holdSiegePosition(entity: SimEntity, tick: number, wantsMove: boolean): boolean {
  if (entity.siegeDeployment === 'packing') {
    if (tick < entity.siegeTransitionTick!) return true;
    entity.siegeDeployment = undefined;
    entity.siegeTransitionTick = undefined;
    return false;
  }
  if (wantsMove) {
    entity.siegeDeployment = 'packing';
    entity.siegeTransitionTick = tick + PACK_TICKS;
  } else if (entity.siegeDeployment === 'unpacking' && tick >= entity.siegeTransitionTick!) {
    entity.siegeDeployment = 'deployed';
    entity.siegeTransitionTick = undefined;
  }
  return true;
}
