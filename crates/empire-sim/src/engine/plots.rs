//! Civilian and military plots are specified in the local frame: X across
//! the facade, Y into the court. A quarter turn changes no cost or hit points.
//! Store the chosen dimensions on the entity: observers do not share the
//! builder's culture and a transferred site must keep its original land.
mod arcade;
#[cfg(test)]
mod streets;
pub(super) use arcade::stamp;
pub use arcade::{open, wings};

use super::{EngineError, World};
use empire_contracts::generated::{
    EntityDef, EntityDefFootprint, EntityDefFootprintShape, EntityKind,
};
use std::collections::{BTreeMap, BTreeSet};

pub(super) fn resolve(
    world: &World,
    seat: i32,
    defs: &mut BTreeMap<String, EntityDef>,
) -> Result<(), EngineError> {
    let Some(plans) =
        crate::mechanics::rules(world, seat).and_then(|r| r.mechanics.building_plots.as_deref())
    else {
        return Ok(());
    };
    let mut seen = BTreeSet::new();
    for plan in plans {
        let id = &plan.building_def_id;
        let Some(def) = defs.get_mut(id) else {
            // Scenario packs can omit entire production lines. Like a
            // tag modifier, a plot only acts on a definition in this pack.
            continue;
        };
        let f = &mut def.footprint;
        if def.kind != EntityKind::Building
            || f.shape != EntityDefFootprintShape::Grid
            || f.is_gate
            || f.variable_span.is_some()
            || !seen.insert(id)
            || !(1..=16).contains(&plan.tiles_x)
            || !(1..=16).contains(&plan.tiles_y)
            || plan.arcade_width.is_some_and(|front| {
                !f.blocks_movement
                    || plan.tiles_x != plan.tiles_y
                    || !(3..=16).contains(&front)
                    || front <= plan.tiles_y
            })
        {
            return Err(EngineError(format!("invalid fixed plot {id}")));
        }
        f.tiles_x = Some(plan.tiles_x);
        f.tiles_y = Some(plan.tiles_y);
        f.quarter_turn = Some(plan.tiles_x != plan.tiles_y);
        f.arcade_width = plan.arcade_width;
    }
    Ok(())
}

/// Accept the base, a declared transpose, or a declared street plan.
/// A 4x3 gatehouse, for example, cannot be ordered as a 2x6 wall.
pub(crate) fn accepts(f: &EntityDefFootprint, w: i32, h: i32) -> bool {
    let normal = (f.tiles_x.unwrap_or(1), f.tiles_y.unwrap_or(1));
    normal == (w, h)
        || arcade::alternative(f, w, h)
        || (f.quarter_turn == Some(true) && normal == (h, w))
}

/// A physical court keeps its ground even when the receiving dynasty uses the
/// opposite frontage. Pre-plan saves have no per-actor dimensions: those lots
/// are exactly the pack's base rectangle. Only index derived definitions;
/// mutating the saved options here would invalidate the replay checkpoint.
pub(super) fn historical_size(base: &EntityDef) -> Option<(i32, i32)> {
    base.footprint.tiles_x.zip(base.footprint.tiles_y)
}

pub(super) fn recorded_variant(
    current: &EntityDef,
    base: &EntityDef,
    x: i32,
    y: i32,
) -> Option<EntityDef> {
    if current.footprint.quarter_turn == Some(true)
        && historical_size(base) == Some((x, y))
        && historical_size(current) != Some((x, y))
    {
        let mut d = current.clone();
        d.footprint.tiles_x = Some(x);
        d.footprint.tiles_y = Some(y);
        Some(d)
    } else {
        super::span::variant(current, x, y)
    }
}

impl World {
    pub(super) fn court_slot(&mut self, owner: i32, base: u32, span: Option<(i32, i32)>) -> u32 {
        let default = self.seat_definition_index(owner, base);
        let template = &self.indexed_definitions[default as usize];
        let original = &self.indexed_definitions[base as usize];
        let court = template.footprint.quarter_turn == Some(true)
            || template.footprint.arcade_width.is_some();
        let Some(size) = span.or_else(|| {
            if court {
                historical_size(original)
            } else {
                None
            }
        }) else {
            return default;
        };
        if let Some(&slot) = self
            .span_defs
            .get(&owner)
            .and_then(|k| k.get(&base))
            .and_then(|s| s.get(&size))
        {
            return slot;
        }
        if !court || historical_size(template) == Some(size) {
            return default;
        }
        let Some(def) = recorded_variant(template, original, size.0, size.1) else {
            return default;
        };
        let slot = self.indexed_definitions.len() as u32;
        self.indexed_definitions.push(def);
        self.span_defs
            .entry(owner)
            .or_default()
            .entry(base)
            .or_default()
            .insert(size, slot);
        slot
    }
}

pub(super) fn restore(w: &mut World, entities: &mut super::EntityStore) {
    // Only the older, implicit grid actors need a separate definition slot.
    for e in entities
        .iter_mut()
        .filter(|e| e.tile_x.is_some() && e.footprint_tiles_x.is_none())
    {
        if w.get_def_for_entity(e).footprint.quarter_turn == Some(true) {
            e.definition_index = w.court_slot(e.owner_id, e.base_definition_index, None);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{
        content::ContentRegistry,
        engine::{Engine, MatchConfig, setup::placement},
    };
    use empire_contracts::generated::{AgeId, RulesetId};
    use std::sync::Arc;

    fn town() -> (Engine, Arc<ContentRegistry>) {
        let fixture: serde_json::Value =
            serde_json::from_str(include_str!("../economy/fixtures/settlement.json")).unwrap();
        let mut config: MatchConfig = serde_json::from_value(fixture["config"].clone()).unwrap();
        config.ruleset = Some(RulesetId::DesktopV1);
        config.players[0].civ_id = "xuanyao_dynasty".into();
        config.map.placements.clear();
        let registry = Arc::new(
            ContentRegistry::from_json(include_bytes!(
                "../../../empire-client/src/host/registry.generated.json"
            ))
            .unwrap(),
        );
        (Engine::new(registry.clone(), config).unwrap(), registry)
    }

    #[test]
    fn a_square_from_an_older_checkpoint_does_not_expand_into_the_next_lane() {
        let (mut engine, registry) = town();
        let w = engine.world_mut();
        let id = w
            .spawn_entity_at_tile(&placement("barracks", 0, 12, 10), true)
            .unwrap();
        let e = w.entities.get_mut(id).unwrap();
        e.footprint_tiles_x = None;
        e.footprint_tiles_y = None;
        e.x = 13500;
        let mut snapshot = engine.capture_save().unwrap();
        for _ in 0..2 {
            let mut restored = Engine::from_save(registry.clone(), snapshot).unwrap();
            let w = restored.world_mut();
            let actor = w.entities.get(id).unwrap();
            assert_eq!(historical_size(w.get_def_for_entity(actor)), Some((3, 3)));
            assert_eq!(
                historical_size(w.definition(0, "barracks").unwrap()),
                Some((4, 3))
            );
            let mask = w
                .definition(0, "villager")
                .unwrap()
                .footprint
                .passability_mask;
            assert!(!w.nav.is_walkable(14, 12, mask, Some(0), None));
            assert!(w.nav.is_walkable(15, 12, mask, Some(0), None));
            w.set_age(0, AgeId::Feudal).unwrap();
            snapshot = restored.capture_save().unwrap();
        }
    }

    #[test]
    fn a_turn_is_not_an_upgrade_and_a_rotated_court_keeps_its_land_on_reload() {
        let (mut engine, registry) = town();
        let w = engine.world_mut();
        let original = w.definition(0, "barracks").unwrap().clone();
        let f = &original.footprint;
        assert!(accepts(f, 4, 3) && accepts(f, 3, 4));
        assert!(!accepts(f, 3, 3) && !accepts(f, 2, 6));
        let mut place = placement(&original.id, 0, 12, 10);
        place.footprint_tiles_x = Some(2);
        place.footprint_tiles_y = Some(6);
        assert!(w.spawn_entity_at_tile(&place, true).is_err());
        place.footprint_tiles_x = Some(3);
        place.footprint_tiles_y = Some(4);
        let id = w.spawn_entity_at_tile(&place, true).unwrap();
        let check = |w: &World| {
            let e = w.entities.get(id).unwrap();
            let d = w.get_def_for_entity(e);
            assert_eq!((e.x, e.y, e.facing_milli_deg), (13500, 12000, 0));
            assert_eq!(
                (d.footprint.tiles_x, d.footprint.tiles_y),
                (Some(3), Some(4))
            );
            assert_eq!(
                (e.footprint_tiles_x, e.footprint_tiles_y),
                (Some(3), Some(4))
            );
            assert_eq!(d.cost, original.cost);
            assert_eq!(d.build_ticks, original.build_ticks);
            assert_eq!(d.health, original.health);
            let mask = w
                .definition(0, "villager")
                .unwrap()
                .footprint
                .passability_mask;
            assert!(!w.nav.is_walkable(14, 13, mask, Some(0), None));
        };
        check(w);
        w.set_age(0, AgeId::Feudal).unwrap();
        check(w);
        let snapshot = engine.capture_save().unwrap();
        let restored = Engine::from_save(registry, snapshot).unwrap();
        check(restored.world());
    }
}
