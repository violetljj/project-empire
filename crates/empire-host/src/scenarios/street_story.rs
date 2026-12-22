//! Blackwood's market street: a single, uninterrupted review match.
//! The fixture provides the terrain and both garrisons. Once the clock
//! starts, even the ceasefire and the return to trading use player commands.
use std::{io, sync::Arc};

use empire_contracts::generated::{
    CombatStance, DiplomaticStance, MapDocument, MapRegion, MapTerritory, RegionValue,
    RegionValueKind, RevealMode, SIM_TPS, SimCommand, SimCommandProposeTermsKind, TerrainType,
    Vec2i, VictoryMode,
};
use empire_sim::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig, World},
    math::MILLI_TILE,
};

use super::{Home, city_life};
use crate::EngineRunner;

const TRADE: u32 = 40 * SIM_TPS;
const RAID: u32 = 76 * SIM_TPS;
const RELIEF: u32 = 82 * SIM_TPS;
const OFFER: u32 = 94 * SIM_TPS;
const ACCEPT: u32 = 101 * SIM_TPS;
const RETURN: u32 = 106 * SIM_TPS;

fn market_road(map: &mut MapDocument, home: Home) {
    map.id = "street_story".into();
    map.template_id.clone_from(&map.id);
    map.name = "黑林隘口 · 西市街".into();
    // Only the town patrol raids the street, not the distant homestead.
    map.placements
        .retain(|e| e.owner_id != 1 || e.def_id != "knight");
    for offset in 0..4 {
        home.place(map, "knight", 1, 18, 1 + offset);
        home.place(map, "spearman", 0, -8, 2 + offset);
        home.place(map, "spearman", 0, -7, 7 + offset);
    }
    for x in [-1, 1] {
        home.place(map, "trade_cart", 0, x, 4);
    }
    home.place(map, "neutral_market", -1, 13, 3);
    for y in home.y + 3..=home.y + 4 {
        for x in home.x - 8..=home.x + 17 {
            map.terrain[(y * map.width + x) as usize] = TerrainType::Dirt;
        }
    }

    let areas = [
        (
            "west_market",
            "西市街",
            RegionValueKind::CoreResource,
            -7,
            0,
        ),
        (
            "forest_post",
            "黑林驿",
            RegionValueKind::TradeChokepoint,
            16,
            6,
        ),
    ];
    let regions = areas
        .into_iter()
        .map(|(id, name, kind, dx, dy)| {
            let tile = Vec2i {
                x: home.x + dx,
                y: home.y + dy,
            };
            MapRegion {
                id: id.into(),
                name: name.into(),
                capture_tile: tile.clone(),
                values: vec![RegionValue { kind, tile }],
                blockers: None,
            }
        })
        .collect();
    map.territory = Some(MapTerritory {
        regions,
        tile_region_indices: (0..map.width * map.height)
            .map(|cell| i32::from(cell % map.width >= home.x + 9))
            .collect(),
    });
}

fn company(world: &World, seat: i32, def: &str) -> Vec<u32> {
    world
        .entities
        .iter()
        .filter(|e| e.owner_id == seat && e.def_id == def && e.hp > 0)
        .map(|e| e.id)
        .collect()
}

fn stance(player_id: i32, troops: &[u32], stance: CombatStance) -> SimCommand {
    SimCommand::SetStance {
        player_id,
        queued: None,
        entity_ids: troops.to_vec(),
        stance,
    }
}

fn rally(home: Home, x: i32, y: i32) -> Vec2i {
    Vec2i {
        x: (home.x + x) * MILLI_TILE + MILLI_TILE / 2,
        y: (home.y + y) * MILLI_TILE + MILLI_TILE / 2,
    }
}

fn advance(player_id: i32, troops: &[u32], target: Vec2i) -> SimCommand {
    SimCommand::AttackMove {
        player_id,
        queued: None,
        entity_ids: troops.to_vec(),
        target,
        formation: None,
        line_end: None,
        facing_milli_deg: None,
    }
}

fn move_to(player_id: i32, troops: &[u32], target: Vec2i) -> SimCommand {
    SimCommand::Move {
        player_id,
        queued: None,
        entity_ids: troops.to_vec(),
        target,
        formation: None,
        line_end: None,
        facing_milli_deg: None,
    }
}

pub(super) fn showcase(
    registry: ContentRegistry,
    mut config: MatchConfig,
) -> io::Result<EngineRunner> {
    let start = config
        .map
        .player_starts
        .first()
        .ok_or_else(|| io::Error::other("missing Blackwood town"))?;
    let home = Home {
        x: start.tile_x,
        y: start.tile_y,
    };
    city_life::prepare(&mut config, home);
    config.victory_mode = Some(VictoryMode::Conquest);
    config.diplomacy_locked = Some(false);
    config.reveal_mode = Some(RevealMode::Visible);
    market_road(&mut config.map, home);
    let engine = Engine::new_live(Arc::new(registry), config).map_err(io::Error::other)?;
    let world = engine.world();
    let mut build = city_life::construction(world, home)?;
    let guards = company(world, 0, "spearman");
    let riders = company(world, 1, "knight");
    let carts = company(world, 0, "trade_cart");
    let [first, second] = carts.as_slice() else {
        return Err(io::Error::other("expected two market carts"));
    };
    let post = world
        .entities
        .iter()
        .find(|e| {
            e.def_id == "neutral_market"
                && e.x / MILLI_TILE == home.x + 14
                && e.y / MILLI_TILE == home.y + 4
        })
        .ok_or_else(|| io::Error::other("missing Blackwood post"))?
        .id;
    let trade = |id| SimCommand::Trade {
        player_id: 0,
        queued: None,
        entity_ids: vec![id],
        target_market_id: post as i32,
    };
    for (player_id, troops) in [(0, &guards), (1, &riders)] {
        build.push(SimCommand::SetDiplomacy {
            player_id,
            target_player_id: 1 - player_id,
            stance: DiplomaticStance::Enemy,
            queued: None,
        });
        build.push(stance(player_id, troops, CombatStance::NoAttack));
    }

    let mut runner = EngineRunner::new(engine, 0);
    runner.schedule_commands(0, build);
    runner.schedule_commands(TRADE, vec![trade(*first)]);
    runner.schedule_commands(TRADE + 5 * SIM_TPS, vec![trade(*second)]);
    runner.schedule_commands(
        RAID,
        vec![
            stance(1, &riders, CombatStance::Aggressive),
            // Ambush the trailing wagon, not a road tile that it may
            // already have left. Normal combat and player orders decide
            // whether the raiders reach it before the relief column.
            SimCommand::AttackTarget {
                player_id: 1,
                entity_ids: riders,
                target_entity_id: *second,
                queued: None,
            },
        ],
    );
    // Withdraw the lead wagon while the rear guard rushes the ambush.
    runner.schedule_commands(
        RELIEF,
        vec![
            move_to(0, &[*first], rally(home, -7, 3)),
            stance(0, &guards, CombatStance::Aggressive),
            advance(0, &guards, rally(home, 4, 4)),
        ],
    );
    runner.schedule_commands(
        OFFER,
        vec![SimCommand::ProposeTerms {
            player_id: 1,
            target_player_id: 0,
            kind: SimCommandProposeTermsKind::Peace,
            subject_id: 1,
            queued: None,
        }],
    );
    runner.schedule_commands(
        ACCEPT,
        vec![
            SimCommand::RespondTerms {
                player_id: 0,
                offer_id: 1,
                accept: true,
                queued: None,
            },
            move_to(0, &guards, rally(home, 4, 4)),
        ],
    );
    runner.schedule_commands(RETURN, vec![trade(*first)]);
    Ok(runner)
}

#[cfg(test)]
mod tests;
