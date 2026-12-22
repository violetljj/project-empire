use std::io;

use empire_contracts::generated::{
    AgeId, CombatStance, RulesetId, SIM_TPS, SimCommand, StartingResourcesMode, Vec2i,
};
use empire_sim::{
    engine::{MatchConfig, World},
    math::MILLI_TILE,
};

use super::Home;
use crate::EngineRunner;

const SITES: [(&str, i32, i32); 6] = [
    ("house", -6, 0),
    ("farm", 3, 0),
    ("lumber_camp", 5, 5),
    ("mining_camp", 1, 7),
    ("market", -5, 4),
    // This frontier household can be reached by the mounted raiders before it reaches the keep.
    ("house", 13, 16),
];
const RAID_START: u32 = 5 * 60 * SIM_TPS;
const WITHDRAW: u32 = RAID_START + 20 * SIM_TPS;
const RAID_CAMP: (i32, i32) = (20, 2);
const FRONTIER_CAMP: (i32, i32) = (22, 7);
const RIDERS_PER_CAMP: i32 = 4;

pub(super) fn prepare(config: &mut MatchConfig, home: Home) {
    config.ruleset = Some(RulesetId::DesktopV1);
    config.starting_age = Some(AgeId::Feudal);
    config.starting_resources_mode = Some(StartingResourcesMode::High);
    config.retain_history = Some(true);
    for player in &mut config.players {
        player.is_ai = false;
        player.ai_difficulty = None;
    }

    // Keep the home forest and its terrain, with an opposing encampment across the clearing.
    // The separate map identity keeps scenario recordings distinct from ordinary Blackwood games.
    let map = &mut config.map;
    let width = 48;
    let crop = |rows: usize| (0..width).flat_map(move |y| y * rows..y * rows + width);
    let source_width = map.width as usize;
    map.terrain = crop(source_width).map(|i| map.terrain[i]).collect();
    map.elevation = crop(source_width).map(|i| map.elevation[i]).collect();
    map.width = width as i32;
    map.height = width as i32;
    map.name = "居民与工位".into();
    map.id = "city_life".into();
    map.template_id = "city_life".into();
    map.placements
        .retain(|p| p.tile_x < map.width - 2 && p.tile_y < map.height - 2);
    map.bridges = None;
    // Keep everyday traffic from the opposing town out of the southern frontier household.
    let opponent = Home { x: 41, y: 6 };
    map.player_starts[1].tile_x = opponent.x;
    map.player_starts[1].tile_y = opponent.y;
    opponent.clear(map, -4, -4, 4, 6);
    home.clear(map, -9, -5, FRONTIER_CAMP.0, 19);
    // The frontier house is outside the town centre's influence in desktop_v1.
    home.place(map, "estate_manor", 0, 8, 11);
    for (_, x, y) in SITES {
        home.place(map, "villager", 0, x - 1, y);
    }
    for (x, y) in [RAID_CAMP, FRONTIER_CAMP] {
        for file in 0..RIDERS_PER_CAMP {
            home.place(map, "knight", 1, x, y + file);
        }
    }
    for (id, x, y) in [
        ("oak_tree", 8, 7),
        ("oak_tree", 9, 8),
        ("oak_tree", 9, 7),
        ("gold_mine", 1, 10),
    ] {
        home.place(map, id, -1, x, y);
    }
}

fn builder(world: &World, home: Home, x: i32, y: i32) -> io::Result<u32> {
    world
        .entities
        .iter()
        .find(|e| {
            e.owner_id == 0
                && e.def_id == "villager"
                && e.x / MILLI_TILE == home.x + x
                && e.y / MILLI_TILE == home.y + y
        })
        .map(|e| e.id)
        .ok_or_else(|| io::Error::other(format!("missing city builder at ({x}, {y})")))
}

fn ground(home: Home, x: i32, y: i32) -> Vec2i {
    Vec2i {
        x: (home.x + x) * MILLI_TILE + MILLI_TILE / 2,
        y: (home.y + y) * MILLI_TILE + MILLI_TILE / 2,
    }
}

pub(super) fn construction(world: &World, home: Home) -> io::Result<Vec<SimCommand>> {
    let mut opening = Vec::new();
    for (id, x, y) in SITES {
        opening.push(SimCommand::Build {
            player_id: 0,
            queued: None,
            builder_ids: vec![builder(world, home, x - 1, y)?],
            building_def_id: id.into(),
            tile_x: home.x + x,
            tile_y: home.y + y,
            footprint_tiles_x: None,
            footprint_tiles_y: None,
        });
    }
    Ok(opening)
}

pub(super) fn install(runner: &mut EngineRunner, home: Home) -> io::Result<()> {
    let world = runner.engine().world();
    let mut opening = construction(world, home)?;
    let regiments = world
        .regiments
        .as_ref()
        .ok_or_else(|| io::Error::other("city raid requires regiments"))?;
    let company = |(x, y): (i32, i32)| -> io::Result<Vec<u32>> {
        let id = world
            .entities
            .iter()
            .find(|e| {
                e.owner_id == 1
                    && e.def_id == "knight"
                    && e.x / MILLI_TILE == home.x + x
                    && e.y / MILLI_TILE == home.y + y
            })
            .and_then(|e| regiments.id_for(e.id))
            .ok_or_else(|| io::Error::other("city raid camp has no registered company"))?;
        let riders: Vec<_> = world
            .entities
            .iter()
            .filter(|e| regiments.id_for(e.id) == Some(id))
            .map(|e| e.id)
            .collect();
        if riders.len() != RIDERS_PER_CAMP as usize {
            return Err(io::Error::other(
                "city raid camp requires one full mounted company",
            ));
        }
        Ok(riders)
    };
    let town = company(RAID_CAMP)?;
    let frontier = company(FRONTIER_CAMP)?;
    if town == frontier {
        return Err(io::Error::other(
            "town and frontier raids need independent companies",
        ));
    }
    let mut attacks = Vec::new();
    let mut returns = Vec::new();
    for (riders, camp, target) in [
        (town, RAID_CAMP, (4, 5)),
        (frontier, FRONTIER_CAMP, (13, 15)),
    ] {
        let stance = |stance| SimCommand::SetStance {
            player_id: 1,
            queued: None,
            entity_ids: riders.clone(),
            stance,
        };
        opening.push(stance(CombatStance::NoAttack));
        attacks.push(stance(CombatStance::Aggressive));
        returns.push(stance(CombatStance::NoAttack));
        attacks.push(SimCommand::AttackMove {
            player_id: 1,
            queued: None,
            entity_ids: riders.clone(),
            target: ground(home, target.0, target.1),
            formation: None,
            line_end: None,
            facing_milli_deg: None,
        });
        returns.push(SimCommand::Move {
            player_id: 1,
            queued: None,
            entity_ids: riders,
            target: ground(home, camp.0, camp.1),
            formation: None,
            line_end: None,
            facing_milli_deg: None,
        });
    }
    runner.schedule_commands(0, opening);
    runner.schedule_commands(RAID_START, attacks);
    runner.schedule_commands(WITHDRAW, returns);
    Ok(())
}

#[cfg(test)]
mod tests;
