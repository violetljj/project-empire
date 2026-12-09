use std::{io, sync::Arc};

use empire_contracts::{
    generated::{AgeId, RevealMode, RulesetId, StartingResourcesMode},
    map::{MapDocument, TerrainType},
};
use empire_sim::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig},
};

use super::Home;
use crate::EngineRunner;

const ORIGIN: Home = Home { x: 0, y: 0 };

/// Both recipes start next to the local town centre. The remote seat is idle:
/// a player can experiment with the mechanism without surprise attacks or purchases.
pub(super) fn showcase(
    registry: ContentRegistry,
    mut config: MatchConfig,
    scene: &str,
) -> io::Result<EngineRunner> {
    let (civs, title, terrain) = match scene {
        "ward_city" => (
            [
                ("xuanyao_dynasty", "玄曜皇朝"),
                ("crescent_sultanate", "新月商邦"),
            ],
            "玄曜坊城",
            TerrainType::Grass,
        ),
        "mercenary_market" => (
            [
                ("crescent_sultanate", "新月商邦"),
                ("xuanyao_dynasty", "玄曜皇朝"),
            ],
            "新月雇佣市场",
            TerrainType::Sand,
        ),
        _ => {
            return Err(io::Error::other(format!(
                "unknown second-pair sandbox: {scene}"
            )));
        }
    };
    config.ruleset = Some(RulesetId::DesktopV1);
    config.starting_age = Some(AgeId::Feudal);
    config.starting_resources_mode = Some(StartingResourcesMode::High);
    config.reveal_mode = Some(RevealMode::Explored);
    config.retain_history = Some(true);
    for (seat, (id, name)) in config.players.iter_mut().zip(civs) {
        seat.civ_id = id.into();
        seat.name = name.into();
        seat.is_ai = false;
        seat.ai_difficulty = None;
    }

    let map = &mut config.map;
    map.id = scene.into();
    map.template_id = scene.into();
    map.name = title.into();
    map.width = 52;
    map.height = 36;
    let cells = (map.width * map.height) as usize;
    map.terrain = vec![terrain; cells];
    map.elevation = vec![1; cells];
    map.placements.clear();
    map.bridges = None;
    map.territory = None;
    for (start, (x, y)) in map.player_starts.iter_mut().zip([(10, 10), (46, 30)]) {
        start.tile_x = x;
        start.tile_y = y;
    }
    if scene == "ward_city" {
        ward_city(map);
    } else {
        mercenary_market(map);
    }
    let engine = Engine::new_live(Arc::new(registry), config).map_err(io::Error::other)?;
    Ok(EngineRunner::new(engine, 0))
}

fn ward_city(map: &mut MapDocument) {
    // Civilian block [12,24) × [12,24) and the neighbouring garrison.
    // Completed, populated blocks let a player see both bonuses and interrupt the patrol.
    for (id, x, y) in [
        ("house", 12, 12),
        ("ward_workshop", 16, 12),
        ("market", 20, 12),
        ("farm", 16, 16),
        ("ward_official", 15, 15),
        ("barracks", 24, 12),
        ("ward_drill", 28, 12),
        ("ward_arsenal", 32, 12),
        ("outpost", 14, 6),
        ("palisade_wall", 20, 6),
        // The marked defensive wall is not a relay. Connect the outposts directly.
        ("outpost", 21, 6),
    ] {
        ORIGIN.place(map, id, 0, x, y);
    }
}

fn mercenary_market(map: &mut MapDocument) {
    // A natural oasis supplies the town; the forward well supplies the second hub.
    for y in 7..=12 {
        for x in 14..=19 {
            let edge = x == 14 || x == 19 || y == 7 || y == 12;
            map.terrain[(y * map.width + x) as usize] = if edge {
                TerrainType::ShallowWater
            } else {
                TerrainType::DeepWater
            };
        }
    }
    for (id, x, y) in [
        ("market", 14, 15),
        ("house", 12, 5),
        ("house", 16, 4),
        ("mining_camp", 18, 15),
        ("trade_cart", 17, 18),
        ("oasis_well", 26, 13),
        ("caravanserai_palace", 28, 16),
    ] {
        ORIGIN.place(map, id, 0, x, y);
    }
    ORIGIN.place(map, "gold_mine", -1, 21, 16);
    ORIGIN.place(map, "neutral_market", -1, 37, 21);
}

#[cfg(test)]
mod tests {
    use crate::{blackwood, runner::SimRunner};

    #[test]
    fn sandbox_routes_preserve_both_the_local_seat_and_replay() {
        for (name, civ, landmark) in [
            ("ward_city", "xuanyao_dynasty", "ward_official"),
            ("mercenary_market", "crescent_sultanate", "oasis_well"),
        ] {
            let start = || {
                let (registry, config) = blackwood::opening(blackwood::TEST_REGISTRY).unwrap();
                super::super::create_runner(name, registry, config).unwrap()
            };
            let mut first = start();
            let world = first.engine().world();
            assert_eq!(world.map.id, name);
            assert_eq!(world.players[&0].civ_id, civ);
            assert!(
                world
                    .entities
                    .iter()
                    .any(|e| e.owner_id == 0 && e.def_id == landmark)
            );
            let mut repeat = start();
            for _ in 0..20 {
                first.tick(&[]);
                repeat.tick(&[]);
                assert_eq!(first.engine().state_hash(), repeat.engine().state_hash());
            }
        }
    }
}
