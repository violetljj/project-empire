use super::{
    Definitions, DifficultyRules, Fortifications, ResourceObservations, SpatialBuckets, has_tag,
    primary_weapon,
};
use crate::engine::{PlayerView, VisibleEntityView};
use crate::math::dist_sq_big_int;
use empire_contracts::generated::{CivAIProfile, EntityDef, EntityKind, Vec2i};
use std::collections::BTreeSet;

#[derive(Default)]
pub(super) struct EnemyRanges {
    pub reach: i32,
    pub footprint: i32,
    pub pursuit: i32,
}

pub struct TacticalFrame<'a> {
    pub view: &'a PlayerView,
    pub enemy_defs: &'a Definitions,
    pub resources: &'a ResourceObservations,
    pub forts: &'a Fortifications,
    pub profile: Option<&'a CivAIProfile>,
    pub rules: DifficultyRules,
    pub own: SpatialBuckets<&'a VisibleEntityView>,
    pub enemies: SpatialBuckets<&'a VisibleEntityView>,
    pub army: Vec<&'a VisibleEntityView>,
    pub workers: Vec<&'a VisibleEntityView>,
    pub home: Option<&'a VisibleEntityView>,
    pub(super) ranges: EnemyRanges,
}

impl<'a> TacticalFrame<'a> {
    pub fn new(
        view: &'a PlayerView,
        enemy_defs: &'a Definitions,
        resources: &'a ResourceObservations,
        forts: &'a Fortifications,
        profile: Option<&'a CivAIProfile>,
        rules: DifficultyRules,
    ) -> Self {
        let ordered = |units: &'a [VisibleEntityView]| {
            let mut units: Vec<_> = units.iter().collect();
            if !units.is_sorted_by_key(|unit| unit.id) {
                units.sort_by_key(|unit| unit.id);
            }
            units
        };
        let own = ordered(&view.own_entities);
        let mut capital = None;
        let mut drop_off = None;
        let mut gatherer = None;
        let mut workers = Vec::new();
        let mut army = Vec::new();
        for &unit in &own {
            let Some(def) = view.resolved_defs.get(&unit.def_id) else {
                continue;
            };
            if def.production.as_ref().is_some_and(|p| p.can_advance_age) {
                capital.get_or_insert(unit);
            }
            if def
                .drop_off_resources
                .as_ref()
                .is_some_and(|r| !r.is_empty())
            {
                drop_off.get_or_insert(unit);
            }
            if def.gatherer.is_some() {
                gatherer.get_or_insert(unit);
                if !has_tag(def, "ship") {
                    workers.push(unit);
                }
            } else if def.kind == EntityKind::Unit
                && def.combat.is_some()
                && !["monk", "healer", "trade", "ship"]
                    .iter()
                    .any(|tag| has_tag(def, tag))
            {
                army.push(unit);
            }
        }
        let coordinates = |unit: &&VisibleEntityView| (unit.x, unit.y);
        let enemies = ordered(&view.visible_enemies);
        let mut ranges = EnemyRanges::default();
        let mut types = BTreeSet::new();
        for enemy in &enemies {
            if !types.insert(enemy.def_id.as_str()) {
                continue;
            }
            let Some(def) = enemy_defs.get(&enemy.def_id) else {
                continue;
            };
            ranges.footprint = ranges.footprint.max(footprint_radius(def));
            if let Some(weapon) = primary_weapon(def) {
                let aggro = def.combat.as_ref().map_or(0, |c| c.aggro_range_milli);
                let speed = movement_speed(def);
                ranges.reach = ranges.reach.max(weapon.max_range_milli);
                ranges.pursuit = ranges
                    .pursuit
                    .max((weapon.max_range_milli + 3000).max(aggro + speed * 18));
            }
        }
        Self {
            view,
            enemy_defs,
            resources,
            forts,
            profile,
            rules,
            own: SpatialBuckets::new(own, coordinates),
            enemies: SpatialBuckets::new(enemies, coordinates),
            army,
            workers,
            home: capital.or(drop_off).or(gatherer),
            ranges,
        }
    }

    pub(super) fn definition(&self, unit: &VisibleEntityView) -> Option<&EntityDef> {
        self.view.resolved_defs.get(&unit.def_id)
    }

    pub(super) fn enemy_definition(&self, unit: &VisibleEntityView) -> Option<&EntityDef> {
        self.enemy_defs.get(&unit.def_id)
    }

    pub(super) fn safe_leg(&self, from: &Vec2i, to: &Vec2i) -> bool {
        self.forts.safe_leg(from, to, None)
    }
}

pub(super) fn distance_sq(a: &VisibleEntityView, b: &VisibleEntityView) -> i128 {
    dist_sq_big_int(a.x, a.y, b.x, b.y)
}

pub(super) fn distance_to_point(a: &VisibleEntityView, b: &Vec2i) -> i128 {
    dist_sq_big_int(a.x, a.y, b.x, b.y)
}

pub(super) fn square(milli: i32) -> i128 {
    i128::from(milli).pow(2)
}

pub(super) fn footprint_radius(def: &EntityDef) -> i32 {
    let footprint = &def.footprint;
    footprint.radius_milli.unwrap_or_else(|| {
        500 * footprint
            .tiles_x
            .unwrap_or(1)
            .max(footprint.tiles_y.unwrap_or(1))
    })
}

pub(super) fn movement_speed(def: &EntityDef) -> i32 {
    def.locomotion
        .as_ref()
        .map_or(0, |l| l.speed_milli_per_tick)
}
