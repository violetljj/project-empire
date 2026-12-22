//! Observe a border occupation and negotiated peace using the ordinary command tape.
use std::{io, sync::Arc};

use empire_contracts::generated::{
    CombatStance, DiplomaticStance, MapDocument, MapRegion, MapTerritory, PlayerStartSlot,
    RegionValue, RegionValueKind, RevealMode, RulesetId, SIM_TPS, SimCommand,
    SimCommandProposeTermsKind, TerrainType, Vec2i, VictoryMode,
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
const CROSSING: i32 = 22;
const LANE_Y: i32 = 20;
const OFFER_TICK: u32 = 21 * SIM_TPS;
const ACCEPT_TICK: u32 = 25 * SIM_TPS;

fn field(seed: i64) -> MapDocument {
    use RegionValueKind::*;
    let regions = [
        ("west_bank", "西岸林地", CoreResource, 9, LANE_Y),
        (
            "east_gate",
            "东岸关口",
            TradeChokepoint,
            CROSSING + 1,
            LANE_Y,
        ),
        ("north_mine", "北坡矿区", RichMine, 16, 7),
        ("south_field", "南岸牧场", CoreResource, 29, 33),
    ]
    .into_iter()
    .map(|(id, name, kind, x, y)| MapRegion {
        id: id.into(),
        name: name.into(),
        capture_tile: Vec2i { x, y },
        values: vec![RegionValue {
            kind,
            tile: Vec2i { x, y },
        }],
        blockers: None,
    })
    .collect();
    let mut tile_region_indices = Vec::new();
    let mut terrain = Vec::new();
    for y in 0..HEIGHT {
        for x in 0..WIDTH {
            tile_region_indices.push(match y {
                0..=10 => 2,
                30.. => 3,
                _ => i32::from(x > CROSSING),
            });
            terrain.push(if x == CROSSING && !(17..=24).contains(&y) {
                TerrainType::ShallowWater
            } else {
                TerrainType::Grass
            });
        }
    }
    let mut map = MapDocument {
        format_version: 1,
        id: "border_war".into(),
        template_id: "border_war".into(),
        name: "边境议和".into(),
        seed,
        width: WIDTH,
        height: HEIGHT,
        elevation: vec![0; (WIDTH * HEIGHT) as usize],
        terrain,
        placements: Vec::new(),
        player_starts: [(10, LANE_Y), (39, LANE_Y)]
            .into_iter()
            .enumerate()
            .map(|(i, (x, y))| PlayerStartSlot {
                player_index: i as i32,
                tile_x: x,
                tile_y: y,
            })
            .collect(),
        bridges: None,
        territory: Some(MapTerritory {
            regions,
            tile_region_indices,
        }),
        triggers: Vec::new(),
    };
    let origin = Home { x: 0, y: 0 };
    for (side, x) in [(0, 15), (1, 29)] {
        for y in (18..=22).step_by(2) {
            origin.place(&mut map, "spearman", side, x, y);
        }
    }
    for (def, x, y) in [
        ("oak_tree", 7, 24),
        ("oak_tree", 8, 24),
        ("oak_tree", 8, 25),
        ("gold_mine", 16, 7),
        ("gold_mine", 40, 15),
        ("berry_bush", 29, 33),
    ] {
        origin.place(&mut map, def, -1, x, y);
    }
    map
}

fn march(player_id: i32, entity_ids: Vec<u32>, x: i32, y: i32) -> SimCommand {
    SimCommand::Move {
        player_id,
        entity_ids,
        queued: None,
        target: Vec2i {
            x: x * MILLI_TILE + MILLI_TILE / 2,
            y: y * MILLI_TILE + MILLI_TILE / 2,
        },
        formation: None,
        line_end: None,
        facing_milli_deg: None,
    }
}

pub(super) fn showcase(
    registry: ContentRegistry,
    mut config: MatchConfig,
    exchange: bool,
) -> io::Result<EngineRunner> {
    config.map = field(config.seed);
    if exchange {
        config.map.id = "border_exchange".into();
        config.map.name = "隔岸换地".into();
        // Swap the two patrols' approaches, not their seats, flags or deeds.
        // Standard occupation then generates the actual reciprocal treaty.
        for troop in config
            .map
            .placements
            .iter_mut()
            .filter(|e| e.def_id == "spearman")
        {
            troop.tile_x = if troop.owner_id == 1 { 6 } else { 27 };
        }
    }
    config.ruleset = Some(RulesetId::DesktopV1);
    config.victory_mode = Some(VictoryMode::Conquest);
    config.diplomacy_locked = Some(false);
    config.reveal_mode = Some(RevealMode::Visible);
    config.retain_history = Some(true);
    for player in &mut config.players {
        player.is_ai = false;
        player.ai_difficulty = None;
    }
    let engine = Engine::new_live(Arc::new(registry), config).map_err(io::Error::other)?;
    let companies = [0, 1].map(|player_id| {
        engine
            .world()
            .entities
            .iter()
            .filter(|actor| actor.owner_id == player_id && actor.def_id == "spearman")
            .map(|actor| actor.id)
            .collect::<Vec<_>>()
    });
    let kickoff = [0, 1]
        .into_iter()
        .zip(&companies)
        .flat_map(|(seat, company)| {
            [
                SimCommand::SetDiplomacy {
                    player_id: seat,
                    target_player_id: 1 - seat,
                    stance: DiplomaticStance::Enemy,
                    queued: None,
                },
                SimCommand::SetStance {
                    player_id: seat,
                    entity_ids: company.clone(),
                    stance: CombatStance::Defensive,
                    queued: None,
                },
            ]
        })
        .collect();
    let [west, east] = companies;
    let mut runner = EngineRunner::new(engine, 0);
    runner.schedule_commands(0, kickoff);
    let retreat = if exchange {
        march(1, east, 9, LANE_Y)
    } else {
        march(1, east, 35, 25)
    };
    runner.schedule_commands(
        2 * SIM_TPS,
        vec![retreat, march(0, west, CROSSING + 1, LANE_Y)],
    );
    runner.schedule_commands(
        OFFER_TICK,
        vec![SimCommand::ProposeTerms {
            player_id: 1,
            target_player_id: 0,
            kind: SimCommandProposeTermsKind::Peace,
            subject_id: 1,
            queued: None,
        }],
    );
    // In the interactive exchange the local reply belongs exclusively to the
    // player. The original autoplay regression has a scripted reply.
    if exchange {
        return Ok(runner);
    }
    runner.schedule_commands(
        ACCEPT_TICK,
        vec![SimCommand::RespondTerms {
            player_id: 0,
            offer_id: 1,
            accept: true,
            queued: None,
        }],
    );
    Ok(runner)
}

#[cfg(test)]
mod tests;
