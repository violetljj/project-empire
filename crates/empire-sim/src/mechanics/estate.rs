use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::generated::{
    DesktopMechanicEvent, EntityActionState, EntityKind, EstateMechanic, ResourceType,
};
use serde::Deserialize;
use serde_json::Value;

use crate::{
    engine::{EngineError, Entity, World},
    math::{MILLI_TILE, StateHasher},
};

const BPS: i64 = 10_000;

#[derive(Default)]
pub(crate) struct EstateState {
    pub configs: BTreeMap<i32, EstateMechanic>,
    remainders: BTreeMap<u32, [i32; 4]>,
}

impl EstateState {
    pub fn read_config(world: &World, civ: &Value) -> Result<Option<EstateMechanic>, EngineError> {
        let Some(config) = civ.pointer("/mechanics/estate") else {
            return Ok(None);
        };
        let config = EstateMechanic::deserialize(config)?;
        let is_building = |id: &str| {
            world
                .base_defs
                .get(id)
                .is_some_and(|def| def.kind == EntityKind::Building)
        };
        if !is_building(&config.manor_def_id)
            || config.beneficiary_def_ids.is_empty()
            || config
                .beneficiary_def_ids
                .iter()
                .collect::<BTreeSet<_>>()
                .len()
                != config.beneficiary_def_ids.len()
            || config.beneficiary_def_ids.iter().any(|id| !is_building(id))
            || config.radius_tiles <= 0
            || config.gather_bonus_bps < 0
            || config.tithe.as_ref().is_some_and(|tithe| {
                !is_building(&tithe.collector_def_id)
                    || !(0..=BPS as i32).contains(&tithe.share_bps)
            })
        {
            return Err(EngineError(format!(
                "invalid estate configuration for civilization {}",
                civ["id"]
            )));
        }
        Ok(Some(config))
    }

    fn settle(&mut self, manor: u32, resource: ResourceType, amount: i32, rate: i32) -> i32 {
        let slot = match resource {
            ResourceType::Food => 0,
            ResourceType::Wood => 1,
            ResourceType::Gold => 2,
            ResourceType::Stone => 3,
        };
        let fractions = self.remainders.entry(manor).or_default();
        let scaled = i64::from(amount) * i64::from(rate) + i64::from(fractions[slot]);
        fractions[slot] = (scaled % BPS) as i32;
        if *fractions == [0; 4] {
            self.remainders.remove(&manor);
        }
        (scaled / BPS) as i32
    }

    pub fn forget_manor(&mut self, id: u32) {
        self.remainders.remove(&id);
    }

    pub fn hash(&self, hash: &mut StateHasher) {
        if self.remainders.is_empty() {
            return;
        }
        hash.write_string("estate_tithe");
        hash.write_int(self.remainders.len() as i32);
        for (&manor, fractions) in &self.remainders {
            hash.write_int(manor as i32);
            for &fraction in fractions {
                hash.write_int(fraction);
            }
        }
    }
}

/// Candidate buildings are collected once per worker phase. Each lookup checks
/// that the site is still usable after earlier workers in the same phase.
#[derive(Default)]
pub(crate) struct EstateSites {
    by_owner: BTreeMap<i32, Vec<u32>>,
}

#[derive(Clone, Copy)]
pub(crate) struct EstateBenefit {
    manor: u32,
    pub gather_bonus_bps: i32,
}

pub(crate) struct TithePayment {
    pub amount: i32,
    pub resource: ResourceType,
}

impl EstateSites {
    pub fn refresh(&mut self, world: &World) {
        self.by_owner.clear();
        if world.estate.configs.is_empty() {
            return;
        }
        for site in world.entities.iter() {
            if let Some(config) = world.estate.configs.get(&site.owner_id)
                && usable(site)
                && (site.def_id == config.manor_def_id
                    || config
                        .tithe
                        .as_ref()
                        .is_some_and(|tithe| site.def_id == tithe.collector_def_id))
            {
                self.by_owner
                    .entry(site.owner_id)
                    .or_default()
                    .push(site.id);
            }
        }
    }

    fn nearest(
        &self,
        world: &World,
        origin: &Entity,
        definition: &str,
        radius_tiles: i32,
    ) -> Option<u32> {
        let range_sq = (i128::from(radius_tiles) * i128::from(MILLI_TILE)).pow(2);
        self.by_owner
            .get(&origin.owner_id)?
            .iter()
            .filter_map(|&id| {
                let site = world.entities.get(id)?;
                if site.owner_id != origin.owner_id || site.def_id != definition || !usable(site) {
                    return None;
                }
                let distance_sq = (i128::from(site.x) - i128::from(origin.x)).pow(2)
                    + (i128::from(site.y) - i128::from(origin.y)).pow(2);
                (distance_sq <= range_sq).then_some((distance_sq, id))
            })
            .min()
            .map(|(_, id)| id)
    }

    pub fn benefit(&self, world: &World, worker: &Entity, node: &Entity) -> Option<EstateBenefit> {
        let config = world.estate.configs.get(&worker.owner_id)?;
        if node.owner_id != worker.owner_id || !config.beneficiary_def_ids.contains(&node.def_id) {
            return None;
        }
        Some(EstateBenefit {
            manor: self.nearest(world, node, &config.manor_def_id, config.radius_tiles)?,
            gather_bonus_bps: config.gather_bonus_bps,
        })
    }

    pub fn tithe(
        &self,
        world: &mut World,
        benefit: EstateBenefit,
        resource: ResourceType,
        gross: i32,
    ) -> Option<TithePayment> {
        let manor = world.entities.get(benefit.manor)?;
        let owner = manor.owner_id;
        let config = world.estate.configs.get(&owner)?;
        let tithe = config
            .tithe
            .as_ref()
            .filter(|tithe| tithe.source_resource == resource && tithe.share_bps > 0)?;
        let collector = self.nearest(world, manor, &tithe.collector_def_id, config.radius_tiles)?;
        let target_resource = tithe.target_resource;
        let amount = world
            .estate
            .settle(manor.id, resource, gross, tithe.share_bps);
        if amount == 0 {
            return None;
        }
        world
            .mechanic_events
            .push(DesktopMechanicEvent::EstateTithePaid {
                tick: world.tick,
                player_id: owner,
                manor_id: manor.id as i32,
                collector_id: collector as i32,
                resource: target_resource,
                amount,
            });
        Some(TithePayment {
            amount,
            resource: target_resource,
        })
    }
}

fn usable(site: &Entity) -> bool {
    site.is_complete && site.hp > 0 && site.action != EntityActionState::Dead
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{content::ContentRegistry, economy::EconomySystem, engine::Engine};
    use empire_contracts::{generated::SimCommand, map::MapEntityPlacement};
    use serde_json::json;
    use std::sync::Arc;

    fn fixture() -> Value {
        let mut fixture: Value =
            serde_json::from_str(include_str!("../economy/fixtures/settlement.json"))
                .expect("settlement fixture");
        let civ = &mut fixture["registry"]["civilizations"][0];
        civ["modifiers"] = json!([]);
        civ["mechanics"] = json!({
            "estate": {
                "manorDefId": "house",
                "beneficiaryDefIds": ["farm"],
                "radiusTiles": 6,
                "gatherBonusBps": 2500,
                "tithe": {
                    "collectorDefId": "mill",
                    "sourceResource": "food",
                    "targetResource": "gold",
                    "shareBps": 800
                }
            }
        });
        for def in fixture["registry"]["entities"]
            .as_array_mut()
            .expect("fixture definitions")
        {
            if def["id"] == "villager" {
                def["gatherer"]["gatherPerTickMilli"]["food"] = json!(1000);
                def["gatherer"]["carryCapacity"] = json!(100);
            }
        }
        fixture["config"]["map"]["placements"] = json!([]);
        fixture["registry"]["economicPolicies"] = json!([]);
        fixture
    }

    fn engine(fixture: Value) -> Result<Engine, EngineError> {
        let registry = ContentRegistry::from_json(&serde_json::to_vec(&fixture["registry"])?)?;
        let config = serde_json::from_value(fixture["config"].clone())?;
        let mut engine = Engine::new(Arc::new(registry), config)?;
        engine.add_system(EconomySystem::default());
        Ok(engine)
    }

    fn spawn(engine: &mut Engine, id: &str, x: i32, y: i32, complete: bool) -> u32 {
        engine
            .world_mut()
            .spawn_entity_at_tile(
                &MapEntityPlacement {
                    def_id: id.into(),
                    owner_id: 0,
                    tile_x: x,
                    tile_y: y,
                    facing_milli_deg: 0,
                    footprint_tiles_x: None,
                    footprint_tiles_y: None,
                },
                complete,
            )
            .expect("estate fixture entity spawns")
    }

    fn advance(engine: &mut Engine, ticks: u32) {
        for _ in 0..ticks {
            engine.step(&[]);
        }
    }

    #[test]
    fn nearest_manor_uses_id_to_break_ties_and_tithes_only_with_a_usable_collector() {
        let mut engine = engine(fixture()).expect("valid estate configuration");
        let left = spawn(&mut engine, "house", 7, 9, true);
        let right = spawn(&mut engine, "house", 14, 9, true);
        let mill = spawn(&mut engine, "mill", 16, 7, true);
        let farm = spawn(&mut engine, "farm", 10, 11, true);
        let right_farm = spawn(&mut engine, "farm", 15, 11, true);
        let worker = spawn(&mut engine, "villager", 11, 11, true);
        let world = engine.world();
        let mut sites = EstateSites::default();
        sites.refresh(world);
        let get = |id| world.entities.get(id).expect("fixture entity exists");
        assert_eq!(
            sites
                .benefit(world, get(worker), get(farm))
                .map(|b| b.manor),
            Some(left)
        );
        assert_eq!(
            sites
                .benefit(world, get(worker), get(right_farm))
                .map(|b| b.manor),
            Some(right)
        );

        let initial_gold = world.players[&0].resources.gold;
        let initial_food = get(farm).resource_remaining.expect("farm amount");
        let amounts = |engine: &Engine| {
            let world = engine.world();
            let crop = world.entities.get(farm).expect("farm exists");
            let worker = world.entities.get(worker).expect("worker exists");
            (
                initial_food - crop.resource_remaining.expect("farm amount"),
                worker.carry_amount,
                world.players[&0].resources.gold - initial_gold,
            )
        };
        engine.step(&[SimCommand::Gather {
            player_id: 0,
            queued: None,
            entity_ids: vec![worker],
            resource_entity_id: farm,
        }]);
        advance(&mut engine, 7);
        // 900 milli/tick x 125%, with one manor despite overlapping coverage.
        assert_eq!(amounts(&engine), (9, 9, 0));

        engine.world_mut().kill_entity(left);
        advance(&mut engine, 11);
        assert_eq!(amounts(&engine), (21, 21, 0));
        assert_eq!(engine.world().estate.remainders[&right][0], 9600);

        engine.world_mut().kill_entity(mill);
        let unfinished = spawn(&mut engine, "mill", 16, 7, false);
        advance(&mut engine, 8);
        assert_eq!(amounts(&engine), (30, 30, 0));
        assert_eq!(engine.world().estate.remainders[&right][0], 9600);
        assert!(engine.world().mechanic_events().is_empty());

        engine.world_mut().kill_entity(unfinished);
        let collector = spawn(&mut engine, "mill", 16, 7, true);
        advance(&mut engine, 1);
        assert_eq!(amounts(&engine), (31, 30, 1));
        assert_eq!(
            engine.world().mechanic_events(),
            &[DesktopMechanicEvent::EstateTithePaid {
                tick: 27,
                player_id: 0,
                manor_id: right as i32,
                collector_id: collector as i32,
                resource: ResourceType::Gold,
                amount: 1,
            }]
        );
        advance(&mut engine, 24);
        assert_eq!(amounts(&engine), (58, 55, 3));
        assert_eq!(engine.world().estate.remainders[&right][0], 2000);
    }

    #[test]
    fn registry_rejects_missing_or_incompatible_estate_definitions() {
        let mut fixture = fixture();
        fixture["registry"]["civilizations"][0]["mechanics"]["estate"]["manorDefId"] =
            json!("villager");
        let error = engine(fixture).err().expect("a manor must be a building");
        assert!(error.to_string().contains("invalid estate configuration"));
    }
}
