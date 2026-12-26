use empire_contracts::generated::{
    DiplomaticStance, EntityActionState, EntityDef, EntityDefFootprintShape, EntityKind, Vec2i,
    WeaponDef, WildlifeBehaviorDefTemperament,
};

use crate::engine::{Entity, Player, World};
use crate::math::{dist_milli, milli_to_tile};
use crate::nav::{
    TravelProfile, building_strike_reach, frontage, hull_separation_radius, plan_route,
};

use super::{
    frame::{CombatFrame, Query, footprint},
    inside_garrison, point, sq_distance, tactics, tagged, treaty_protects,
};

#[cfg(test)]
mod herd_tests;

// Stolen stock no longer belongs to the pastoral seat. Match the recipe of
// any participating herd, not the current owner's economy or a general prey tag.
pub(super) fn herd_stock(world: &World, def: &EntityDef) -> bool {
    def.kind == EntityKind::Unit
        && def.combat.is_none()
        && def.wildlife_behavior.is_none()
        && tagged(def, "livestock")
        && world.players.keys().any(|&seat| {
            crate::mechanics::rules(world, seat)
                .and_then(|rules| rules.mechanics.herd.as_ref())
                .is_some_and(|herd| {
                    herd.pastures
                        .iter()
                        .any(|recipe| recipe.livestock_def_id == def.id)
                })
        })
}

pub(super) fn elevation_at(world: &World, point: &Vec2i) -> i32 {
    let i = milli_to_tile(point.y) * world.map.width + milli_to_tile(point.x);
    world.map.elevation.get(i as usize).copied().unwrap_or(1)
}

pub(super) fn combat_elevation(world: &World, entity: &Entity) -> i32 {
    elevation_at(world, &point(entity)) + i32::from(entity.mounted_on_wall_id.is_some())
}

pub(super) fn ranged_high_ground(
    world: &World,
    attacker: &Entity,
    target: &Vec2i,
    weapon: &WeaponDef,
) -> i32 {
    if weapon.projectile_speed_milli_per_tick <= 0 {
        return 0;
    }
    let hill = elevation_at(world, &point(attacker)) > elevation_at(world, target);
    1000 * (i32::from(hill) + i32::from(attacker.mounted_on_wall_id.is_some()))
}

fn hull_radius(def: &EntityDef) -> i32 {
    hull_separation_radius(def.footprint.radius_milli, def.footprint.passability_mask)
}

fn distance_from_structure(
    attacker: &Entity,
    dimensions: (i32, i32),
    target: &Entity,
    target_dimensions: (i32, i32),
) -> i64 {
    let dx = ((attacker.x - target.x).abs() - (dimensions.0 + target_dimensions.0) * 500).max(0);
    let dy = ((attacker.y - target.y).abs() - (dimensions.1 + target_dimensions.1) * 500).max(0);
    sq_distance(dx, dy, 0, 0)
}

pub(super) fn in_strike_range(
    world: &World,
    attacker: &Entity,
    def: &EntityDef,
    target: &Entity,
    weapon: &WeaponDef,
) -> bool {
    let target_def = world.get_def_for_entity(target);
    let high = ranged_high_ground(world, attacker, &point(target), weapon);
    let grid_target = target_def.footprint.shape == EntityDefFootprintShape::Grid;
    if def.footprint.shape == EntityDefFootprintShape::Grid && weapon.max_range_milli <= 4000 {
        let range = weapon.max_range_milli
            + high
            + if grid_target {
                0
            } else {
                hull_radius(target_def)
            };
        let target_size = if grid_target {
            footprint(target, target_def)
        } else {
            (0, 0)
        };
        return distance_from_structure(attacker, footprint(attacker, def), target, target_size)
            <= i64::from(range).pow(2);
    }
    let radius = def.footprint.radius_milli.unwrap_or(300);
    if grid_target {
        let reach = building_strike_reach(
            weapon.max_range_milli,
            weapon.projectile_speed_milli_per_tick,
            radius,
            high,
        );
        return frontage::in_range(
            &point(attacker),
            &point(target),
            footprint(target, target_def),
            &target_def.footprint,
            weapon.projectile_speed_milli_per_tick,
            reach,
        );
    }
    let range = weapon.max_range_milli + high + hull_radius(def) - radius + hull_radius(target_def);
    sq_distance(attacker.x, attacker.y, target.x, target.y) <= i64::from(range).pow(2)
}

pub(super) struct Attack<'a> {
    pub attacker: &'a Entity,
    pub def: &'a EntityDef,
    pub owner: &'a Player,
    pub weapon: &'a WeaponDef,
    pub can_chase: bool,
}

impl Attack<'_> {
    pub fn can_target(
        &self,
        world: &World,
        frame: &CombatFrame,
        target: &Entity,
        force_neutral: bool,
    ) -> bool {
        let attacker = self.attacker;
        if target.action == EntityActionState::Dead
            || target.hp <= 0
            || inside_garrison(target)
            || (target.mounted_on_wall_id.is_some()
                && self.weapon.projectile_speed_milli_per_tick <= 0)
            || treaty_protects(world, attacker.owner_id, target.owner_id)
            || crate::rules::has_truce(self.owner, target.owner_id, world.tick)
        {
            return false;
        }
        let stance = self.owner.stance(target.owner_id);
        if world.players.contains_key(&target.owner_id)
            && stance != DiplomaticStance::Enemy
            && !(force_neutral && stance == DiplomaticStance::Neutral)
        {
            return false;
        }
        let def = world.get_def_for_entity(target);
        if def.health.is_none() || !force_neutral && herd_stock(world, def) {
            return false;
        }
        if let Some(behavior) = &def.wildlife_behavior
            && target.owner_id == -1
            && !force_neutral
            && attacker.gather_target_id != Some(target.id)
            && !target.wildlife_enraged
            && behavior.temperament != WildlifeBehaviorDefTemperament::Aggressive
        {
            return false;
        }
        let distance = sq_distance(attacker.x, attacker.y, target.x, target.y);
        if (self.weapon.min_range_milli > 0
            && distance < i64::from(self.weapon.min_range_milli).pow(2))
            || (!self.can_chase && !in_strike_range(world, attacker, self.def, target, self.weapon))
        {
            return false;
        }
        if target.stealthed
            && distance > i64::from(tactics::STEALTH_REVEAL_RADIUS).pow(2)
            && !frame.can_see_stealth(world, self.owner.player_id, target)
        {
            return false;
        }
        let (tx, ty) = (milli_to_tile(target.x), milli_to_tile(target.y));
        let sight = self.def.vision_radius_tiles;
        let radius = sight + tactics::high_ground_sight(combat_elevation(world, attacker));
        (sight > 0
            && sq_distance(milli_to_tile(attacker.x), milli_to_tile(attacker.y), tx, ty)
                <= i64::from(radius).pow(2))
            || world.is_visible(self.owner.player_id, tx, ty)
    }

    pub fn acquisition(&self, world: &World, ward: Option<&Entity>) -> (Query, i32, i32) {
        let aggro = if ward.is_some() {
            7000
        } else {
            self.def
                .combat
                .as_ref()
                .expect("attack has weapons")
                .aggro_range_milli
                .max(self.weapon.max_range_milli)
        };
        let attacker = self.attacker;
        let origin = ward.unwrap_or(attacker);
        let radius = aggro
            + if ward.is_none() && self.weapon.projectile_speed_milli_per_tick > 0 {
                1000 * (i32::from(elevation_at(world, &point(attacker)) > 0)
                    + i32::from(attacker.mounted_on_wall_id.is_some()))
            } else {
                0
            };
        let extra = if self.def.footprint.shape == EntityDefFootprintShape::Grid {
            let (width, height) = footprint(attacker, self.def);
            (width + height) * 500
        } else {
            0
        };
        (
            Query {
                owner: self.owner.player_id,
                x: origin.x,
                y: origin.y,
                radius: radius + extra,
            },
            aggro,
            radius,
        )
    }

    pub fn nearest(
        &self,
        world: &World,
        frame: &CombatFrame,
        ward: Option<&Entity>,
        intent: Option<&super::frame::CandidateIntent>,
    ) -> Option<u32> {
        let (query, aggro, radius) = self.acquisition(world, ward);
        let attacker = self.attacker;
        let origin = ward.unwrap_or(attacker);
        let grid = self.def.footprint.shape == EntityDefFootprintShape::Grid;
        let mut nearest: Option<&Entity> = None;
        let mut best_sq = i64::from(radius).pow(2);
        let mut consider = |id: u32, wild: bool| {
            let Some(candidate) = world.entities.get(id) else {
                return;
            };
            if ward.is_some() && world.get_def_for_entity(candidate).locomotion.is_none() {
                return;
            }
            let distance = if grid {
                distance_from_structure(attacker, footprint(attacker, self.def), candidate, (0, 0))
            } else {
                sq_distance(origin.x, origin.y, candidate.x, candidate.y)
            };
            if distance > best_sq
                || (distance == best_sq
                    && nearest.is_some_and(|best| {
                        if ward.is_some() || wild {
                            candidate.id >= best.id
                        } else {
                            !preferred_tie(candidate, best, self.weapon)
                        }
                    }))
            {
                return;
            }
            if distance > i64::from(aggro).pow(2)
                && distance
                    > i64::from(
                        aggro + ranged_high_ground(world, attacker, &point(candidate), self.weapon),
                    )
                    .pow(2)
            {
                return;
            }
            if self.can_target(world, frame, candidate, false) {
                nearest = Some(candidate);
                best_sq = distance;
            }
        };
        if let Some(intent) =
            intent.filter(|intent| frame.geometry_revision == 0 && intent.query == query)
        {
            for &id in &intent.candidates {
                consider(id, false);
            }
        } else if (grid && ward.is_some())
            || !frame.visit_duel(world, query, |id| consider(id as u32, false))
        {
            // A structure escorting a ward measures from the structure, not
            // the ward. Keep the original group search for that case.
            for &id in frame.nearby_enemies(world, query).iter() {
                consider(id, false);
            }
        }
        if ward.is_none() {
            for &id in &frame.wildlife_threats {
                consider(id, true);
            }
        }
        nearest.map(|target| target.id)
    }

    pub fn nearest_turret_target(&self, world: &World, frame: &CombatFrame) -> Option<u32> {
        let building = self.attacker;
        let high = if self.weapon.projectile_speed_milli_per_tick > 0 {
            1000 + i32::from(building.mounted_on_wall_id.is_some()) * 1000
        } else {
            0
        };
        let radius = self.def.footprint.radius_milli.unwrap_or(300);
        let reach = building_strike_reach(
            self.weapon.max_range_milli,
            self.weapon.projectile_speed_milli_per_tick,
            radius,
            high,
        )
        .max(self.weapon.max_range_milli + high + hull_radius(self.def) - radius);
        let (width, height) = footprint(building, self.def);
        frame
            .candidates(
                building.x,
                building.y,
                reach + width.max(height) * 500 + frame.max_extent,
            )
            .into_iter()
            .filter_map(|id| {
                let candidate = world.entities.get(id as u32)?;
                if !world.players.contains_key(&candidate.owner_id)
                    || self.owner.stance(candidate.owner_id) != DiplomaticStance::Enemy
                    || !self.can_target(world, frame, candidate, false)
                {
                    return None;
                }
                let def = world.get_def_for_entity(candidate);
                let counters = &self.weapon.damage_by_class;
                let priority = counters
                    .iter()
                    .filter_map(|(tag, &bonus)| {
                        let broad = (def.kind == EntityKind::Unit && tag == "unit")
                            || (def.kind == EntityKind::Building && tag == "building");
                        (!matches!(tag.as_str(), "melee" | "pierce" | "fire")
                            && (broad || tagged(def, tag)))
                        .then_some(bonus)
                    })
                    .max()
                    .unwrap_or(0)
                    .max(0);
                let priority = if counters.get("building").is_some_and(|&n| n != 0)
                    && def.kind == EntityKind::Building
                    && def.combat.is_none()
                    && candidate.turret_upgrade.is_none()
                {
                    -1
                } else {
                    priority
                };
                Some((
                    -priority,
                    sq_distance(building.x, building.y, candidate.x, candidate.y),
                    candidate.id,
                ))
            })
            .min()
            .map(|(_, _, id)| id)
    }
}

fn preferred_tie(candidate: &Entity, old: &Entity, weapon: &WeaponDef) -> bool {
    if weapon.projectile_speed_milli_per_tick > 0 && weapon.splash_radius_milli == 0 {
        let mounted = candidate.mounted_on_wall_id.is_some();
        if mounted != old.mounted_on_wall_id.is_some() {
            return mounted;
        }
    }
    candidate.id < old.id
}

const FIRING_DIRECTIONS: [(i32, i32); 8] = [
    (1000, 0),
    (707, 707),
    (707, -707),
    (0, 1000),
    (0, -1000),
    (-707, 707),
    (-707, -707),
    (-1000, 0),
];

pub(super) fn approach_ground(world: &World, attack: &Attack<'_>, aim: &Vec2i) -> Vec<Vec2i> {
    let (attacker, weapon) = (attack.attacker, attack.weapon);
    let distance = dist_milli(attacker.x, attacker.y, aim.x, aim.y);
    let r = weapon.max_range_milli.min(weapon.min_range_milli.max(
        if distance < i64::from(weapon.min_range_milli) {
            weapon.min_range_milli + 500
        } else {
            weapon.max_range_milli - 500
        },
    ));
    let (dx, dy) = if distance == 0 {
        (i64::from(r), 0)
    } else {
        let scale = |value: i32| i64::from(value) * i64::from(r) / distance;
        (scale(attacker.x - aim.x), scale(attacker.y - aim.y))
    };
    let fp = &attack.def.footprint;
    let team = Some(attack.owner.team);
    let profile = TravelProfile {
        mask: fp.passability_mask,
        team,
        radius: fp.radius_milli.unwrap_or(300),
        excluded_tiles: None,
    };
    for (cos, sin) in FIRING_DIRECTIONS {
        let goal = Vec2i {
            x: aim.x + ((dx * i64::from(cos) - dy * i64::from(sin)) / 1000) as i32,
            y: aim.y + ((dx * i64::from(sin) + dy * i64::from(cos)) / 1000) as i32,
        };
        let Some(goal) = world.nav.resolve_goal(&goal, profile.mask, team) else {
            continue;
        };
        let distance = sq_distance(goal.x, goal.y, aim.x, aim.y);
        if distance < i64::from(weapon.min_range_milli).pow(2)
            || distance > i64::from(weapon.max_range_milli).pow(2)
        {
            continue;
        }
        let route = plan_route(&world.nav, &point(attacker), &goal, profile, None);
        if !route.is_empty() {
            return route;
        }
    }
    Vec::new()
}
