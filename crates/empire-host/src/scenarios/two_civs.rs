use std::{io, sync::Arc};

use empire_contracts::{
    generated::{
        AdvancingAge, AgeId, CombatStance, RevealMode, RulesetId, SimCommand,
        StartingResourcesMode, TickCommandBundle, Vec2i, VictoryMode,
    },
    map::TerrainType,
};
use empire_sim::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig, World},
};

use crate::EngineRunner;

use super::Home;

const AEGIS: Home = Home { x: 14, y: 15 };
const STEPPE: Home = Home { x: 36, y: 32 };
const RAID_FARMS: [(i32, i32); 2] = [(12, 0), (12, 5)];
const PACK_HOUSE: (i32, i32) = (-2, -7);
const NEW_CAMP: (i32, i32) = (-10, -5);

fn prepare(mut config: MatchConfig) -> MatchConfig {
    config.ruleset = Some(RulesetId::DesktopV1);
    config.starting_age = Some(AgeId::Dark);
    config.starting_resources_mode = Some(StartingResourcesMode::High);
    config.reveal_mode = Some(RevealMode::Visible);
    config.retain_history = Some(true);
    config.victory_mode = Some(VictoryMode::Conquest);
    for player in &mut config.players {
        player.is_ai = false;
        player.ai_difficulty = None;
    }
    let map = &mut config.map;
    map.width = 52;
    map.height = 48;
    let cells = (map.width * map.height) as usize;
    map.terrain = vec![TerrainType::Grass; cells];
    map.elevation = vec![1; cells];
    for x in 4..33 {
        map.terrain[(20 * map.width + x) as usize] = TerrainType::Dirt;
    }
    map.placements.clear();
    map.bridges = None;
    map.territory = None;
    map.id = "two_civs".into();
    map.name = "圣盾与苍穹".into();
    map.template_id = "two_civs".into();
    for (start, home) in map.player_starts.iter_mut().zip([AEGIS, STEPPE]) {
        start.tile_x = home.x;
        start.tile_y = home.y;
    }
    for (id, x, y) in [
        ("house", -9, 0),
        ("house", -7, 0),
        ("house", -5, 0),
        ("house", -9, 3),
        ("estate_manor", 3, 0),
        ("chapter_house", 3, -4),
        ("market", -6, 3),
        ("farm", 3, 3),
        ("farm", 6, 3),
        ("farm", 6, -4),
        ("barracks", -7, -5),
        ("farm", RAID_FARMS[0].0, RAID_FARMS[0].1),
        ("farm", RAID_FARMS[1].0, RAID_FARMS[1].1),
    ] {
        AEGIS.place(map, id, 0, x, y);
    }
    for (id, x, y) in [
        ("house", PACK_HOUSE.0, PACK_HOUSE.1),
        ("house", 3, -6),
        ("house", -6, -3),
        ("house", 5, 4),
        ("steppe_pasture", 5, 0),
        ("steppe_slaughter_site", 5, -3),
        ("steppe_herd_sheep", 7, -1),
        ("steppe_herd_sheep", 8, -1),
        ("steppe_pasture", -6, 1),
        ("steppe_slaughter_site", -5, 5),
        ("stable", 0, 5),
    ] {
        STEPPE.place(map, id, 1, x, y);
    }
    for (x, y) in [(14, -1), (14, -2), (15, -2), (16, -2), (16, -1), (15, -1)] {
        AEGIS.place(map, "scout_cavalry", 1, x, y);
    }
    for (home, dx, dy) in [(AEGIS, -10, -7), (STEPPE, 9, 5)] {
        for (x, y) in [(0, 0), (1, 1), (2, 0), (3, 1), (0, 3), (2, 3)] {
            home.place(map, "oak_tree", -1, dx + x, dy + y);
        }
    }
    config
}

fn position(home: Home, dx: i32, dy: i32) -> Vec2i {
    Vec2i {
        x: (home.x + dx) * 1000 + 500,
        y: (home.y + dy) * 1000 + 500,
    }
}

fn tape(world: &World) -> io::Result<Vec<TickCommandBundle>> {
    let find = |owner, def_id: &str, home: Home, x, y| {
        world
            .entities
            .iter()
            .find(|e| {
                e.owner_id == owner
                    && e.def_id == def_id
                    && e.tile_x == Some(home.x + x)
                    && e.tile_y == Some(home.y + y)
            })
            .map(|e| e.id)
            .ok_or_else(|| {
                io::Error::other(format!("two_civs fixture missing {def_id} at {x},{y}"))
            })
    };
    let town = |owner| {
        world
            .entities
            .iter()
            .find(|e| e.owner_id == owner && e.def_id == "town_center")
            .map(|e| e.id)
            .ok_or_else(|| io::Error::other("two_civs missing town centre"))
    };
    let a = town(0)?;
    let s = town(1)?;
    let target = RAID_FARMS.map(|(x, y)| find(0, "farm", AEGIS, x, y));
    let [first, second] = target;
    let riders: Vec<_> = world
        .entities
        .iter()
        .filter(|e| e.owner_id == 1 && e.def_id == "scout_cavalry" && e.y < 16_000)
        .map(|e| e.id)
        .collect();
    let animals: Vec<_> = world
        .entities
        .iter()
        .filter(|e| e.owner_id == 1 && e.def_id == "steppe_herd_sheep")
        .map(|e| e.id as i32)
        .collect();
    let slaughter = find(1, "steppe_slaughter_site", STEPPE, 5, -3)?;
    let pack = find(1, "house", STEPPE, PACK_HOUSE.0, PACK_HOUSE.1)?;
    let stable = find(1, "stable", STEPPE, 0, 5)?;
    let age = |player_id, building_id, target_age| SimCommand::AdvanceAge {
        player_id,
        queued: None,
        building_id,
        target_age,
        branch_id: None,
        landmark_tile: None,
        builder_ids: None,
    };
    let movement = |ids, target| SimCommand::Move {
        player_id: 1,
        queued: None,
        entity_ids: ids,
        target,
        formation: None,
        line_end: None,
        facing_milli_deg: None,
    };
    let attack = |target_entity_id| SimCommand::AttackTarget {
        player_id: 1,
        queued: None,
        entity_ids: riders.clone(),
        target_entity_id,
    };
    let tick = |tick, commands| TickCommandBundle { tick, commands };
    Ok(vec![
        tick(0, vec![attack(first?)]),
        tick(
            900,
            vec![SimCommand::SlaughterHerd {
                player_id: 1,
                queued: None,
                building_id: slaughter,
                livestock_ids: animals,
            }],
        ),
        tick(
            1600,
            vec![age(0, a, AgeId::Feudal), age(1, s, AgeId::Feudal)],
        ),
        tick(
            1700,
            vec![SimCommand::PackBuilding {
                player_id: 1,
                queued: None,
                entity_id: pack,
            }],
        ),
        tick(
            1880,
            vec![movement(
                vec![pack],
                position(STEPPE, NEW_CAMP.0, NEW_CAMP.1),
            )],
        ),
        tick(2000, vec![attack(second?)]),
        tick(
            2380,
            vec![SimCommand::UnpackBuilding {
                player_id: 1,
                queued: None,
                entity_id: pack,
                tile_x: STEPPE.x + NEW_CAMP.0,
                tile_y: STEPPE.y + NEW_CAMP.1,
            }],
        ),
        tick(
            2860,
            vec![
                SimCommand::SetStance {
                    player_id: 1,
                    queued: None,
                    entity_ids: riders.clone(),
                    stance: CombatStance::NoAttack,
                },
                movement(riders.clone(), position(STEPPE, -7, -4)),
            ],
        ),
        tick(
            5200,
            vec![
                age(1, s, AgeId::Castle),
                SimCommand::SelectAgeBranch {
                    player_id: 0,
                    queued: None,
                    target_age: AdvancingAge::Castle,
                    branch_id: "knightly_order".into(),
                },
            ],
        ),
        tick(
            5500,
            vec![SimCommand::Train {
                player_id: 1,
                queued: None,
                building_id: stable,
                unit_def_id: "scout_cavalry".into(),
                count: 1,
            }],
        ),
    ])
}

pub(super) fn showcase(
    registry: ContentRegistry,
    config: MatchConfig,
    viewer: i32,
) -> io::Result<EngineRunner> {
    let mut engine =
        Engine::new_live(Arc::new(registry), prepare(config)).map_err(io::Error::other)?;
    let commands = tape(engine.world())?;
    // Every order in the viewer's scenario is serializable by the same contract as a regular match.
    let world = engine.world_mut();
    world.update_fog();
    let mut runner = EngineRunner::new(engine, viewer);
    for bundle in commands {
        runner.schedule_commands(bundle.tick, bundle.commands);
    }
    Ok(runner)
}

#[cfg(test)]
mod tests;
