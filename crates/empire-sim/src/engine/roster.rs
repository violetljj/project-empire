use super::{Entity, EntityStore};
use empire_contracts::generated::{EntityActionState, EntityDef, EntityKind, ResourceType};

/// Derived from content and ownership, never from timers or other per-tick state.
/// Modifiers change numbers but not kinds, tags or the presence of locomotion.
#[derive(Clone, Copy)]
pub(crate) enum Roster {
    Owned,
    UnitsAndBuildings,
    Mobile,
    Healers,
    Sites,
    ControlPoints,
    VictoryObjects,
    Waystations,
    Traders,
    Wildlife,
    Auras,
    FoodSources,
    TechSources,
    Houses,
    Farms,
    TrainingSites,
    Markets,
    Forts,
    Defenders,
    Gatherers,
    ArmedUnits,
    Refuges,
    Actors,
    OreDeposits,
    Sight,
}

#[derive(Clone, Default)]
pub(super) struct Rosters {
    lists: [Vec<u32>; Roster::Sight as usize + 1],
}

impl Rosters {
    pub(super) fn remove(&mut self, id: u32) {
        for list in &mut self.lists {
            if let Ok(at) = list.binary_search(&id) {
                list.remove(at);
            }
        }
    }

    pub(super) fn add(&mut self, id: u32, owner: i32, def: &EntityDef, captured: bool) {
        use Roster::*;
        let tagged = |tag: &str| def.tags.iter().any(|t| t == tag);
        let station = def.is_trade_waystation == Some(true);
        let sacred = tagged("sacred_site");
        let defender = owner != -1 && def.kind == EntityKind::Unit && tagged("military");
        let building = owner >= 0 && def.kind == EntityKind::Building;
        let site = building || (owner >= 0 && defender);
        let plain = site && def.building_aura.is_none();
        // The three economic effects are mutually exclusive, in this order.
        // A tower or castle can additionally project a defensive effect.
        let farm = building && def.resource_node.as_ref().is_some_and(|node| node.is_farm);
        let trains = building
            && !farm
            && tagged("military")
            && def
                .production
                .as_ref()
                .is_some_and(|p| !p.trainable_ids.is_empty());
        // Exclude only immobile, unowned resource props. Keep neutral units,
        // structures, capturable livestock and modded attackable resources.
        let actor = owner != -1
            || def.kind != EntityKind::Resource
            || def.health.is_some()
            || def.combat.is_some()
            || def.locomotion.is_some()
            || def.garrison.is_some()
            || def.footprint.is_gate
            || station
            || def.wildlife_behavior.is_some()
            || tagged("herdable");
        for (roster, member) in [
            (Actors, actor),
            (Owned, owner != -1),
            (
                UnitsAndBuildings,
                matches!(def.kind, EntityKind::Unit | EntityKind::Building),
            ),
            (Mobile, def.locomotion.is_some()),
            (Healers, tagged("monk") || tagged("healer")),
            (Sites, sacred),
            // Power counts saved control even when a replacement pack no
            // longer allows the site to be captured. Do not restore the role.
            (ControlPoints, sacred || station || captured),
            (VictoryObjects, tagged("relic") || tagged("wonder")),
            (Waystations, station),
            (Traders, tagged("trade")),
            // Index only the stable resource type. Current extraction rate
            // and unmined stock can change without a roster rebuild.
            (
                OreDeposits,
                owner == -1
                    && def.kind == EntityKind::Resource
                    && def.resource_node.as_ref().is_some_and(|node| {
                        matches!(node.resource_type, ResourceType::Gold | ResourceType::Stone)
                    }),
            ),
            (
                Wildlife,
                tagged("herdable")
                    || (owner == -1 && (def.wildlife_behavior.is_some() || tagged("huntable"))),
            ),
            (Auras, def.building_aura.is_some()),
            (
                FoodSources,
                plain
                    && def
                        .drop_off_resources
                        .as_ref()
                        .is_some_and(|items| items.contains(&ResourceType::Food)),
            ),
            (TechSources, plain && tagged("tech")),
            (Houses, site && tagged("house")),
            (Farms, farm),
            (TrainingSites, trains),
            (Markets, building && !farm && !trains && tagged("market")),
            (
                Forts,
                building && (tagged("castle") || tagged("tower") || tagged("town_center")),
            ),
            (Defenders, defender),
            (Gatherers, owner >= 0 && def.gatherer.is_some()),
            (
                ArmedUnits,
                def.kind == EntityKind::Unit
                    && def.gatherer.is_none()
                    && def
                        .combat
                        .as_ref()
                        .is_some_and(|combat| !combat.weapons.is_empty()),
            ),
            (
                Refuges,
                owner >= 0 && def.kind == EntityKind::Building && def.garrison.is_some(),
            ),
            (Sight, owner != -1 || station),
        ] {
            if member {
                let list = &mut self.lists[roster as usize];
                // Spawns append. Converted actors and packed camps keep their old ID.
                if list.last().is_none_or(|&last| last < id) {
                    list.push(id);
                } else if let Err(at) = list.binary_search(&id) {
                    list.insert(at, id);
                }
            }
        }
    }

    pub(super) fn ids(&self, group: Roster) -> &[u32] {
        &self.lists[group as usize]
    }
}

impl Entity {
    pub(super) fn captured(&self) -> bool {
        self.sacred_owner_id.is_some() || self.waystation_owner_id.is_some()
    }
}

impl EntityStore {
    /// Non-neutral entities in stable id order, without visiting static scenery.
    pub fn owned(&self) -> impl Iterator<Item = &Entity> {
        self.roster(Roster::Owned)
    }

    /// Same order as iter(), without visiting thousands of trees for each system.
    pub(crate) fn roster(&self, group: Roster) -> impl Iterator<Item = &Entity> {
        self.rosters.ids(group).iter().map(|&id| {
            let entity = self.get(id).expect("roster references a live slot");
            debug_assert_ne!(entity.action, EntityActionState::Dead);
            entity
        })
    }

    pub(super) fn rebuild_rosters(&mut self, definitions: &[EntityDef]) {
        let mut rebuilt = Rosters::default();
        for e in self.iter() {
            rebuilt.add(
                e.id,
                e.owner_id,
                &definitions[e.definition_index as usize],
                e.captured(),
            );
        }
        self.rosters = rebuilt;
    }
}

#[cfg(test)]
mod tests {
    use super::Roster::*;
    use crate::engine::{Engine, World, audit::desktop, setup::placement};

    fn check(w: &World) {
        let mut rebuilt = w.entities.clone();
        rebuilt.rebuild_rosters(&w.indexed_definitions);
        assert_eq!(w.entities.rosters.lists, rebuilt.rosters.lists);
        let expected: Vec<_> = w
            .entities
            .iter()
            .filter(|e| e.owner_id != -1)
            .map(|e| e.id)
            .collect();
        assert_eq!(
            w.entities.roster(Owned).map(|e| e.id).collect::<Vec<_>>(),
            expected
        );
    }

    #[test]
    fn defending_requires_an_active_enemy_even_when_the_area_index_takes_over() {
        use crate::economy::{AuraFrame, InfluenceFrame};
        let mut engine = desktop(&["aegis_kingdom", "steppe_khanate"]);
        let w = engine.world_mut();
        let fort = w
            .spawn_entity_at_tile(&placement("town_center", 0, 9, 9), true)
            .unwrap();
        let guard = w
            .spawn_entity_at_tile(&placement("spearman", 0, 8, 9), true)
            .unwrap();
        let enemy = w
            .spawn_entity_at_tile(&placement("spearman", 1, 8, 10), true)
            .unwrap();
        let x = w.entities.get(fort).unwrap().x;
        let y = w.entities.get(fort).unwrap().y;
        let auras = AuraFrame::default();
        let mut influence = InfluenceFrame::default();
        for count in [0, 130] {
            for _ in 0..count {
                w.spawn_entity_at_tile(&placement("spearman", 0, 2, 2), true)
                    .unwrap();
            }
            let e = w.entities.get_mut(enemy).unwrap();
            e.x = x + 7000;
            e.y = y;
            influence.refresh(w, &auras);
            assert!(influence.bonuses[&guard] > 0);
            w.entities.get_mut(enemy).unwrap().x += 1;
            influence.refresh(w, &auras);
            assert!(!influence.bonuses.contains_key(&guard));
            let e = w.entities.get_mut(enemy).unwrap();
            e.x -= 1;
            e.garrisoned_in_id = Some(fort);
            influence.refresh(w, &auras);
            assert!(!influence.bonuses.contains_key(&guard));
            w.entities.get_mut(enemy).unwrap().garrisoned_in_id = None;
        }
    }

    #[test]
    fn aura_filters_match_before_and_after_switching_to_cell_lookup() {
        use crate::economy::{AuraEffect, AuraFrame};
        let mut engine = desktop(&["aegis_kingdom", "steppe_khanate"]);
        let w = engine.world_mut();
        let id = w
            .spawn_entity_at_tile(&placement("spearman", 0, 10, 10), true)
            .unwrap();
        let mut auras = AuraFrame::default();
        let mut sources = Vec::new();
        for j in 0..13 {
            let source = w
                .spawn_entity_at_tile(&placement("chapter_house", 0, j % 5 * 4, j / 5 * 4), true)
                .unwrap();
            sources.push(source);
            if j != 0 && j != 12 {
                continue;
            }
            auras.refresh(w);
            let e = w.entities.get(source).unwrap();
            let def = w.get_def_for_entity(e).building_aura.as_ref().unwrap();
            let bonus = def.farm_bonus_pct.unwrap();
            let (x, y) = (e.x, e.y + def.radius_tiles * 1000);
            let target = w.entities.get_mut(id).unwrap();
            (target.x, target.y) = (x, y);
            assert_eq!(auras.bonus(target, AuraEffect::FarmYield), bonus);
            target.y += 1;
            assert_eq!(auras.bonus(target, AuraEffect::FarmYield), 0);
            target.y -= 1;
            w.change_entity_owner(id, 1);
            assert_eq!(
                auras.bonus(w.entities.get(id).unwrap(), AuraEffect::FarmYield),
                0
            );
            w.change_entity_owner(id, 0);
        }
        for id in sources {
            w.entities.get_mut(id).unwrap().is_complete = false;
        }
        auras.refresh(w);
        assert_eq!(
            auras.bonus(w.entities.get(id).unwrap(), AuraEffect::FarmYield),
            0
        );
    }

    #[test]
    fn inert_resources_are_skipped_but_neutral_actors_survive() {
        let mut engine = desktop(&["aegis_kingdom"]);
        let w = engine.world_mut();
        let tree = w
            .spawn_entity_at_tile(&placement("pine_tree", -1, 4, 4), true)
            .unwrap();
        let boar = w
            .spawn_entity_at_tile(&placement("wild_boar", -1, 7, 7), true)
            .unwrap();
        assert!(!w.entities.roster(Actors).any(|e| e.id == tree));
        assert!(w.entities.roster(Actors).any(|e| e.id == boar));
        w.change_entity_owner(tree, 0);
        assert!(w.entities.roster(Actors).any(|e| e.id == tree));
        check(w);
    }

    #[test]
    fn stable_membership_across_transfers_transforms_deaths_and_restore() {
        let mut engine = desktop(&["aegis_kingdom"]);
        let w = engine.world_mut();
        let a = w
            .spawn_entity_at_tile(&placement("spearman", 0, 4, 4), true)
            .unwrap();
        let b = w
            .spawn_entity_at_tile(&placement("spearman", 0, 12, 12), true)
            .unwrap();
        check(w);
        w.change_entity_owner(a, -1);
        check(w);
        w.change_entity_owner(a, 0);
        check(w);
        assert!(w.change_resident_definition(a, "trade_cart"));
        assert!(w.entities.roster(Traders).any(|e| e.id == a));
        check(w);
        assert!(w.change_resident_definition(a, "spearman"));
        assert!(w.entities.roster(Traders).all(|e| e.id != a));
        check(w);
        assert!(w.transform_camp(a, "house", (4, 4)));
        assert!(w.entities.roster(Mobile).all(|e| e.id != a));
        w.kill_entity(b);
        check(w);
        let registry = w.registry.clone();
        // Only the slot array and count survive serialization. Other save
        // systems contain non-string map keys and use MessagePack in the host.
        let bytes = serde_json::to_vec(&w.entities).unwrap();
        w.entities = serde_json::from_slice(&bytes).unwrap();
        assert!(w.entities.rosters.lists.iter().all(Vec::is_empty));
        let mut loaded = Engine::from_save(registry, engine.capture_save().unwrap()).unwrap();
        check(loaded.world());
        loaded.world_mut().entities.remove(a);
        check(loaded.world());
    }
}
