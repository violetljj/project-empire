//! A quiet crossing for comparing the two civilizations' hulls at rest and underway.
use std::{io, sync::Arc};

use empire_contracts::generated::{
    DiplomaticStance, MapDocument, PlayerStartSlot, RevealMode, SimCommand, TerrainType, Vec2i,
};
use empire_sim::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig},
    math::MILLI_TILE,
};

use super::Home;
use crate::EngineRunner;

const WIDTH: i32 = 48;
const HEIGHT: i32 = 40;
const DEPARTURE_X: i32 = 13;
const ARRIVAL_X: i32 = 35;
// For each hull one civilization sails it, the other shows it moored.
const SAILING: [[&str; 3]; 2] = [
    ["fishing_boat", "transport_ship", "war_galley"],
    ["fire_ship", "demolition_raft", "cannon_galleon"],
];

fn harbor(seed: i64) -> MapDocument {
    let shore_to_shore: Vec<_> = (0..WIDTH)
        .map(|x| match x.min(WIDTH - 1 - x) {
            0..=6 => TerrainType::Grass,
            7..=8 => TerrainType::Sand,
            9..=10 => TerrainType::ShallowWater,
            _ => TerrainType::DeepWater,
        })
        .collect();
    let mut map = MapDocument {
        format_version: 1,
        id: "naval_review".into(),
        template_id: "naval_review".into(),
        name: "双港阅舰".into(),
        seed,
        width: WIDTH,
        height: HEIGHT,
        terrain: shore_to_shore.repeat(HEIGHT as usize),
        elevation: vec![0; (WIDTH * HEIGHT) as usize],
        placements: Vec::new(),
        player_starts: Vec::new(),
        territory: None,
        bridges: None,
        triggers: Vec::new(),
    };
    let origin = Home { x: 0, y: 0 };
    for (side, town_x, dock_x, berth_x) in [(0, 4, 7, 10), (1, 43, 38, 37)] {
        // The opening camera tracks the first town: put it just inland of the dock.
        map.player_starts.push(PlayerStartSlot {
            player_index: side,
            tile_x: town_x,
            tile_y: 18,
        });
        origin.place(&mut map, "dock", side, dock_x, 17);
        for (slot, &hull) in SAILING[(1 - side) as usize].iter().enumerate() {
            origin.place(&mut map, hull, side, berth_x, 14 + 4 * slot as i32);
        }
        for (slot, &hull) in SAILING[side as usize].iter().enumerate() {
            let lane = 3 * side + slot as i32;
            origin.place(&mut map, hull, side, DEPARTURE_X, 10 + 3 * lane);
        }
    }
    map
}

pub(super) fn showcase(
    registry: ContentRegistry,
    mut config: MatchConfig,
) -> io::Result<EngineRunner> {
    config.map = harbor(config.seed);
    config.reveal_mode = Some(RevealMode::Visible);
    for player in &mut config.players {
        player.is_ai = false;
        player.ai_difficulty = None;
    }
    let engine = Engine::new_live(Arc::new(registry), config).map_err(io::Error::other)?;
    // Mutual neutrality avoids both auto-attacks and an immediate allied conquest victory.
    let mut orders = Vec::new();
    for (side, hulls) in SAILING.iter().enumerate() {
        let player_id = side as i32;
        orders.push(SimCommand::SetDiplomacy {
            player_id,
            target_player_id: 1 - player_id,
            stance: DiplomaticStance::Neutral,
            queued: None,
        });
        for ship in engine.world().entities.iter().filter(|entity| {
            entity.owner_id == player_id && hulls.contains(&entity.def_id.as_str())
        }) {
            orders.push(SimCommand::Move {
                player_id,
                entity_ids: vec![ship.id],
                target: Vec2i {
                    x: ARRIVAL_X * MILLI_TILE + MILLI_TILE / 2,
                    y: ship.y,
                },
                queued: None,
                formation: None,
                line_end: None,
                facing_milli_deg: None,
            });
        }
    }
    let mut runner = EngineRunner::new(engine, 0);
    runner.schedule_commands(0, orders);
    Ok(runner)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{blackwood, runner::SimRunner};
    use empire_contracts::generated::SIM_TPS;
    use empire_sim::engine::{open_replay, play_replay};

    #[test]
    fn both_fleets_cross_or_stay_moored_and_replay_twice() {
        let (registry, config) = blackwood::opening(blackwood::TEST_REGISTRY).unwrap();
        let mut runner = crate::scenarios::create_runner("naval_review", registry, config).unwrap();
        let world = runner.engine().world();
        let mut ships = Vec::new();
        for (side, civ) in [(0, "aegis_kingdom"), (1, "steppe_khanate")] {
            assert_eq!(world.players[&side].civ_id, civ);
            assert!(!world.config.players[side as usize].is_ai);
            let fleet = || {
                world
                    .entities
                    .iter()
                    .filter(|entity| entity.owner_id == side)
            };
            assert_eq!(fleet().filter(|e| e.def_id == "dock").count(), 1);
            for &hull in SAILING.iter().flatten() {
                let mut matching = fleet().filter(|e| e.def_id == hull);
                let ship = matching.next().expect(hull);
                assert!(matching.next().is_none(), "duplicate {hull}");
                ships.push((ship.id, ship.x, ship.y));
            }
        }
        assert_eq!(
            ships
                .iter()
                .filter(|(_, x, _)| x / MILLI_TILE == DEPARTURE_X)
                .count(),
            6
        );

        for _ in 0..15 * SIM_TPS {
            runner.tick(&[]);
        }
        let engine = runner.engine();
        let world = engine.world();
        assert!(world.game_over.is_none());
        for side in [0, 1] {
            assert_eq!(
                world.players[&side].stance(1 - side),
                DiplomaticStance::Neutral
            );
        }
        for (id, x, y) in ships {
            let ship = world.entities.get(id).expect("ship survived");
            assert_eq!(ship.hp, ship.max_hp);
            if x / MILLI_TILE == DEPARTURE_X {
                assert_eq!(
                    (ship.x / MILLI_TILE, ship.y / MILLI_TILE),
                    (ARRIVAL_X, y / MILLI_TILE),
                    "{}",
                    ship.def_id
                );
            } else {
                assert_eq!((ship.x, ship.y), (x, y), "{} left its berth", ship.def_id);
            }
        }
        let replay = engine.export_replay().unwrap();
        for _ in 0..2 {
            let mut playback =
                open_replay(Arc::clone(&world.registry), (*world.map).clone(), &replay).unwrap();
            playback.install_gameplay_systems();
            play_replay(&mut playback, &replay, world.tick).unwrap();
            assert_eq!(playback.state_hash(), engine.state_hash());
        }
    }
}
