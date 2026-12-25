//! Repeatable desktop review matches on the built-in Blackwood Pass seed.
mod battle;
mod border_war;
mod city_life;
mod economy;
mod fog;
mod fourth_pair;
mod hearthford;
mod hegemony;
pub use hearthford::{challenge_catalog, spawn_challenge};
mod market_street;
mod naval_review;
pub mod regiment_clash;
mod second_pair;
mod slice_match;
mod street_story;
mod third_pair;
mod town;
mod two_civs;

use std::io;

use empire_contracts::map::{MapDocument, MapEntityPlacement, TerrainType};
use empire_sim::{content::ContentRegistry, engine::MatchConfig};

use crate::{
    SimSpeed, battlefield::BattlefieldMap, blackwood, engine_runner::EngineRunner, match_files,
    runtime::HostRuntime,
};

/// Starts the named scene with the same home town and camera anchor as the normal opening.
pub fn spawn(
    name: &str,
    registry: &[u8],
    speed: SimSpeed,
    paused: bool,
) -> io::Result<(HostRuntime, BattlefieldMap)> {
    if name.starts_with("hearthford_") {
        return spawn_challenge(name, registry, speed, paused);
    }
    if let Some(scene) = hegemony::Scene::named(name) {
        let runner = scene.showcase(registry)?;
        return match_files::spawn_runner(runner, speed, paused);
    }
    if matches!(
        name,
        "regiment_clash" | "regiment_recovery" | "market_street" | "oath_street"
    ) {
        let registry = ContentRegistry::from_json(registry).map_err(io::Error::other)?;
        let registry = std::sync::Arc::new(registry);
        let runner = match name {
            "market_street" | "oath_street" => {
                market_street::showcase(registry, name == "oath_street")
            }
            "regiment_recovery" => regiment_clash::recovery(registry),
            _ => regiment_clash::showcase(registry),
        }?;
        return match_files::spawn_runner(runner, speed, paused);
    }
    if name == "slice_match" {
        let seed = crate::skeleton_match::SkeletonMatch::from_env()?.seed;
        let (registry, config) = slice_match::opening(registry, seed)?;
        let (engine, viewer) = match_files::create_engine(registry, config)?;
        return match_files::spawn_runner(EngineRunner::new(engine, viewer), speed, paused);
    }
    let (registry, config) = blackwood::opening(registry)?;
    let runner = match name {
        "fog" => fog::fog_runner(registry, config)?,
        _ => create_runner(name, registry, config)?,
    };
    match_files::spawn_runner(runner, speed, paused)
}

fn create_runner(
    name: &str,
    registry: ContentRegistry,
    mut config: MatchConfig,
) -> io::Result<EngineRunner> {
    if name == "street_story" {
        return street_story::showcase(registry, config);
    }
    if matches!(name, "border_war" | "border_exchange") {
        return border_war::showcase(registry, config, name == "border_exchange");
    }
    if name == "naval_review" {
        return naval_review::showcase(registry, config);
    }
    if let Some(scene) = third_pair::Scene::named(name) {
        return scene.showcase(registry, config);
    }
    if let Some(scene) = fourth_pair::Scene::named(name) {
        return scene.showcase(registry, config);
    }
    if matches!(name, "ward_city" | "mercenary_market") {
        return second_pair::showcase(registry, config, name);
    }
    if name == "two_civs" {
        return two_civs::showcase(registry, config, 0);
    }
    // The same match seen from the steppe seat, for its camps, herds and plunder.
    if name == "two_civs_steppe" {
        return two_civs::showcase(registry, config, 1);
    }
    if name != "opening" {
        // These review fixtures rearrange placements. The generated region layer indexes the
        // opening map and belongs to that map alone.
        config.map.territory = None;
    }
    let start = config
        .map
        .player_starts
        .first()
        .ok_or_else(|| io::Error::other("Blackwood home town missing"))?;
    let home = Home {
        x: start.tile_x,
        y: start.tile_y,
    };
    match name {
        "opening" => (),
        "city_life" => city_life::prepare(&mut config, home),
        "economy" => economy::prepare(&mut config.map, home),
        "battle" => battle::prepare(&mut config.map, home),
        "town" => town::prepare(&mut config, home),
        _ => {
            return Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                format!(
                    "unknown desktop scenario {name:?}; expected opening, economy, battle, town, city_life, market_street, oath_street, regiment_clash, regiment_recovery, border_war, naval_review, two_civs, two_civs_steppe, ward_city, mercenary_market, longship_raid, capture_altar, cistern_walls, forge_line, slice_match, fog, hegemony_economy or hegemony_diplomacy (also available with _loss)"
                ),
            ));
        }
    }
    crate::skeleton_match::chart_opening(&mut config);
    let (engine, viewer) = if name == "city_life" {
        // Observers watch the same command tape as players, with both autonomous AIs disabled.
        let engine = empire_sim::engine::Engine::new_live(std::sync::Arc::new(registry), config)
            .map_err(io::Error::other)?;
        (engine, 0)
    } else {
        match_files::create_engine(registry, config)?
    };
    let orders = match name {
        "economy" => economy::orders(engine.world(), home)?,
        "battle" => battle::orders(engine.world())?,
        _ => Vec::new(),
    };
    let mut runner = EngineRunner::new(engine, viewer);
    runner.schedule_commands(0, orders);
    if name == "city_life" {
        city_life::install(&mut runner, home)?;
    }
    Ok(runner)
}

#[derive(Clone, Copy)]
struct Home {
    x: i32,
    y: i32,
}

impl Home {
    /// Clear just the fixture footprint so generated resources cannot block a real build or order.
    fn clear(self, map: &mut MapDocument, min_x: i32, min_y: i32, max_x: i32, max_y: i32) {
        let xs = (self.x + min_x).max(0)..=(self.x + max_x).min(map.width - 1);
        let ys = (self.y + min_y).max(0)..=(self.y + max_y).min(map.height - 1);
        let height = map.elevation[(self.y * map.width + self.x) as usize];
        map.placements
            .retain(|p| !xs.contains(&p.tile_x) || !ys.contains(&p.tile_y));
        for y in ys {
            for x in xs.clone() {
                let i = (y * map.width + x) as usize;
                map.terrain[i] = TerrainType::Grass;
                map.elevation[i] = height;
            }
        }
    }

    fn place(self, map: &mut MapDocument, id: &str, owner: i32, dx: i32, dy: i32) {
        map.placements.push(MapEntityPlacement {
            def_id: id.into(),
            owner_id: owner,
            tile_x: self.x + dx,
            tile_y: self.y + dy,
            facing_milli_deg: 0,
            footprint_tiles_x: None,
            footprint_tiles_y: None,
        });
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::runner::SimRunner;
    use empire_contracts::generated::AgeId;

    fn fixture(name: &str) -> EngineRunner {
        let (registry, mut config) = blackwood::opening(blackwood::TEST_REGISTRY).unwrap();
        for player in &mut config.players {
            player.is_ai = false;
        }
        create_runner(name, registry, config).unwrap()
    }

    #[test]
    fn fixed_scenes_issue_real_orders_and_build_the_castle_town() {
        let mut economy = fixture("economy");
        let mut repeat = fixture("economy");
        let mut battle = fixture("battle");
        let troops = |side| {
            battle
                .engine()
                .world()
                .entities
                .iter()
                .filter(|e| {
                    e.owner_id == side && matches!(e.def_id.as_str(), "spearman" | "archer")
                })
                .count()
        };
        assert_eq!((troops(0), troops(1)), (20, 20));
        for _ in 0..20 {
            economy.tick(&[]);
            repeat.tick(&[]);
            battle.tick(&[]);
        }
        assert_eq!(economy.engine().state_hash(), repeat.engine().state_hash());
        let world = economy.engine().world();
        assert_eq!(
            world
                .entities
                .iter()
                .filter(|e| e.owner_id == 0
                    && e.def_id == "villager"
                    && e.gather_target_id.is_some()
                    && (e.carry_amount > 0 || e.gather_accum_milli > 0))
                .count(),
            10
        );
        assert!(world.entities.iter().any(|e| e.owner_id == 0
            && e.def_id == "house"
            && !e.is_complete
            && e.construction_work_done > 0));
        let armies = &battle.engine().world().entities;
        for side in [0, 1] {
            assert!(armies.history().any(|e| e.owner_id == side
                && matches!(e.def_id.as_str(), "spearman" | "archer")
                && e.hp < e.max_hp));
        }
        let town = fixture("town");
        let world = town.engine().world();
        assert_eq!(world.players[&0].age, AgeId::Castle);
        for id in [
            "town_center",
            "house",
            "barracks",
            "blacksmith",
            "castle",
            "siege_workshop",
            "archery_range",
            "stable",
            "market",
            "monastery",
            "university",
            "dock",
        ] {
            assert!(
                world
                    .entities
                    .iter()
                    .any(|e| e.owner_id == 0 && e.def_id == id && e.is_complete),
                "{id}"
            );
        }
    }
}
