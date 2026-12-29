//! Bootstrapping old maps must not treat their authored base squares as
//! new build orders. Only the saved actors determine the restored layout.
use super::{ContentRegistry, Engine, EngineError, MatchConfig};
use std::sync::Arc;

pub(super) fn bootstrap(
    registry: Arc<ContentRegistry>,
    mut config: MatchConfig,
) -> Result<Engine, EngineError> {
    let map = &mut config.map;
    let mut explicit = Vec::new();
    for (index, site) in map.placements.iter_mut().enumerate() {
        if site.footprint_tiles_x.is_none() && site.footprint_tiles_y.is_none() {
            continue;
        }
        let Some(def) = registry.find_entity(&site.def_id) else {
            continue;
        };
        let fp = &def.footprint;
        if fp.tiles_x == fp.tiles_y
            && !fp.fields.contains_key("variableSpan")
            && site.footprint_tiles_x.unwrap_or(fp.tiles_x) == fp.tiles_x
            && site.footprint_tiles_y.unwrap_or(fp.tiles_y) == fp.tiles_y
            && fp.tiles_x <= map.width - site.tile_x
            && fp.tiles_y <= map.height - site.tile_y
        {
            explicit.push((
                index,
                site.footprint_tiles_x.take(),
                site.footprint_tiles_y.take(),
            ));
        }
    }
    let mut engine = Engine::new(registry, config)?;
    let w = engine.world_mut();
    for (index, x, y) in explicit {
        let site = &mut w.config.map.placements[index];
        site.footprint_tiles_x = x;
        site.footprint_tiles_y = y;
        Arc::make_mut(&mut w.map).placements[index].clone_from(site);
    }
    Ok(engine)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::engine::setup::placement;
    use empire_contracts::generated::{REPLAY_SIMULATION_VERSION, RulesetId, TerrainType};
    use serde_json::{Value, json};

    fn config(id: &str, width: i32) -> MatchConfig {
        let mut fixture: Value =
            serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
        let mut config: MatchConfig = serde_json::from_value(fixture["config"].take()).unwrap();
        config.ruleset = Some(RulesetId::DesktopV1);
        config.map.player_starts.clear();
        config.map.terrain.fill(TerrainType::Grass);
        config.map.elevation.fill(0);
        let mut site = placement(id, 0, 9, 9);
        site.footprint_tiles_x = Some(width);
        site.footprint_tiles_y = Some(3);
        config.map.placements = vec![site];
        config
    }

    fn rows() -> Value {
        serde_json::from_slice(include_bytes!(
            "../../../../empire-client/src/host/registry.generated.json"
        ))
        .unwrap()
    }

    fn registry(rows: &Value) -> Arc<ContentRegistry> {
        Arc::new(ContentRegistry::from_json(&serde_json::to_vec(rows).unwrap()).unwrap())
    }

    #[test]
    fn old_region_race_is_verified_against_its_pack_and_survives_resaving() {
        let mut map = config("market", 3);
        map.map.template_id = "blackwood_pass".into();
        map.map.placements.clear();
        map.map.player_starts = serde_json::from_value(json!([
            {"playerIndex":0,"tileX":4,"tileY":10}
        ]))
        .unwrap();
        map.map.territory = Some(
            serde_json::from_value(json!({
                "tileRegionIndices": vec![0; (map.map.width * map.map.height) as usize],
                "regions": [{"id":"pass","name":"Pass","captureTile":{"x":4,"y":10},
                    "values":[{"kind":"strategic_pass","tile":{"x":4,"y":10}}]}]
            }))
            .unwrap(),
        );
        let mut data = rows();
        let current = registry(&data);
        let mut rules = crate::rules::limited_war_params(&current).unwrap();
        rules["inwardMuster"] = false.into();
        rules["maps"]["blackwood_pass"]
            .as_object_mut()
            .unwrap()
            .remove("wildGuardRadiusTiles");
        // This snapshot predates both campaign credit and the longer
        // commercial race. Do not inherit either from today's bundled pack.
        rules["hegemony"].as_object_mut().unwrap().remove("battle");
        rules["hegemony"]["economy"] = json!({
            "minGuardedTradeRoutes": 1, "minWealth": 14000, "holdTicks": 2400
        });
        rules["hegemony"]["diplomaticHoldTicks"] = 26_400.into();
        rules["hegemony"]["diplomaticLeadDecay"] = Value::Null;
        rules["hegemony"]["diplomaticCouncilTick"] = Value::Null;
        data["triggers"] = json!([{"id":"original","event":"onTick","actions":[
            {"type":"limited_war","params":rules}
        ]}]);
        let old = Engine::new(registry(&data), map).unwrap();
        // Only the territory record predates the rules field. Other save
        // sections use tuple map keys (legal in MessagePack, not JSON).
        let mut region = serde_json::to_value(old.capture_save().unwrap().world.territory).unwrap();
        region.as_object_mut().unwrap().remove("rules").unwrap();
        let image = || {
            let mut saved = old.capture_save().unwrap();
            saved.world.territory = serde_json::from_value(region.clone()).unwrap();
            saved.replay.simulation_version = Some(REPLAY_SIMULATION_VERSION.into());
            saved
        };
        let mut broken = image();
        broken.state_hash ^= 1;
        assert!(Engine::from_save(current.clone(), broken).is_err());
        let live = Engine::from_save(current.clone(), image()).unwrap();
        assert_eq!(live.state_hash(), old.state_hash());
        let resumed = Engine::from_save(current.clone(), live.capture_save().unwrap()).unwrap();
        assert_eq!(live.state_hash(), resumed.state_hash());
        let goals = resumed.world().hegemony_targets().unwrap();
        assert_eq!(goals.battle, None);
        assert_eq!(goals.wealth, Some(14_000));
        assert_eq!(goals.economy_hold_ticks, Some(2400));
        assert_eq!(goals.diplomacy_hold_ticks, Some(26_400));
        assert_eq!(goals.council_tick, None);
        assert_eq!(goals.lead_decay, None);
        // Today's campaign must still start at the revised pace.
        let fresh = Engine::new(current, live.world().config.clone()).unwrap();
        let latest = fresh.world().hegemony_targets().unwrap();
        assert_eq!(latest.council_tick, Some(50_400));
        assert!(latest.battle.is_some());
        assert_eq!(latest.wealth, Some(26_000));
        assert_eq!(latest.economy_hold_ticks, Some(7200));
    }

    #[test]
    fn explicit_square_survives_an_old_map_load_and_resave_only() {
        let config = config("barracks", 3);
        let mut data = rows();
        let current = registry(&data);
        assert!(Engine::new(current.clone(), config.clone()).is_err());
        // Use the old square rule to produce an actual unturned map entity.
        data["triggers"] = json!([{"id":"old_rules","actions":[{
            "type":"civilization_mechanics","params":{"civilizations":{}}
        }]}]);
        let old = Engine::new(registry(&data), config.clone()).unwrap();
        let mut saved = old.capture_save().unwrap();
        saved.replay.simulation_version = Some(REPLAY_SIMULATION_VERSION.into());
        for _ in 0..2 {
            let game = Engine::from_save(current.clone(), saved).unwrap();
            assert_eq!(game.state_hash(), old.state_hash());
            let w = game.world();
            assert_eq!(*w.map, config.map);
            assert_eq!(w.config.map, config.map);
            assert!(!w.nav.is_walkable(11, 10, 3, Some(0), None));
            assert!(w.nav.is_walkable(12, 10, 3, Some(0), None));
            saved = game.capture_save().unwrap();
        }
    }

    #[test]
    fn map_street_is_not_counted_twice_when_saved_ids_move() {
        let mut data = rows();
        let game = Engine::new(registry(&data), config("market", 4)).unwrap();
        let saved = game.capture_save().unwrap();
        let defs = data["entities"].as_array_mut().unwrap();
        let mut extra = defs[0].clone();
        extra["id"] = "a_before_market".into();
        defs.push(extra);
        let loaded = Engine::from_save(registry(&data), saved).unwrap();
        assert_eq!(loaded.state_hash(), game.state_hash());
        let w = loaded.world();
        assert!(!w.nav.is_walkable(9, 10, 3, Some(0), None));
        assert!(w.nav.is_walkable(10, 10, 3, Some(0), None));
        assert!(!w.nav.can_place_building(10, 10, 1, 1, None));
    }
}
