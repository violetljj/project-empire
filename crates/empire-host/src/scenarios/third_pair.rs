use std::{io, sync::Arc};

use empire_contracts::generated::{
    AgeId, CombatStance, MapDocument, RevealMode, RulesetId, SimCommand, StartingResourcesMode,
    TerrainType, Vec2i,
};
use empire_sim::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig, World},
    math::MILLI_TILE,
};

use super::Home;
use crate::EngineRunner;

#[derive(Clone, Copy)]
pub(super) enum Scene {
    Raid,
    Altar,
}

impl Scene {
    pub(super) fn named(id: &str) -> Option<Self> {
        match id {
            "longship_raid" => Some(Self::Raid),
            "capture_altar" => Some(Self::Altar),
            _ => None,
        }
    }

    pub(super) fn showcase(
        self,
        registry: ContentRegistry,
        mut config: MatchConfig,
    ) -> io::Result<EngineRunner> {
        let wolf = ("frostwolf_jarldom", "霜狼公国");
        let sun = ("solaris_dominion", "曦阳神国");
        let (id, title, seats) = match self {
            Self::Raid => ("longship_raid", "长船渡湾", [wolf, sun]),
            Self::Altar => ("capture_altar", "梯田与献俘祭坛", [sun, wolf]),
        };
        config.ruleset = Some(RulesetId::DesktopV1);
        config.reveal_mode = Some(RevealMode::Explored);
        config.starting_age = Some(AgeId::Dark);
        config.starting_resources_mode = Some(StartingResourcesMode::High);
        config.retain_history = Some(true);
        for (player, (civ, name)) in config.players.iter_mut().zip(seats) {
            player.civ_id = civ.into();
            player.name = name.into();
            player.is_ai = false;
            player.ai_difficulty = None;
        }

        let map = &mut config.map;
        map.id = id.into();
        map.template_id = id.into();
        map.name = title.into();
        map.width = 48;
        map.height = 36;
        let cells = (map.width * map.height) as usize;
        map.terrain = vec![TerrainType::Grass; cells];
        map.elevation = vec![1; cells];
        map.placements.clear();
        map.bridges = None;
        map.territory = None;
        map.triggers.clear();
        for (slot, (x, y)) in map.player_starts.iter_mut().zip([(8, 11), (41, 28)]) {
            slot.tile_x = x;
            slot.tile_y = y;
        }
        match self {
            Self::Raid => raid_map(map),
            Self::Altar => altar_map(map),
        }
        let engine = Engine::new_live(Arc::new(registry), config).map_err(io::Error::other)?;
        let mut runner = EngineRunner::new(engine, 0);
        match self {
            Self::Raid => queue_raid(&mut runner)?,
            Self::Altar => queue_capture(&mut runner)?,
        }
        Ok(runner)
    }
}

const ORIGIN: Home = Home { x: 0, y: 0 };
const CREW: [(i32, i32); 2] = [(12, 15), (12, 17)];

fn raid_map(map: &mut MapDocument) {
    // Two genuine, walkable shores separated by an unfordable stretch of deep water.
    for y in 0..map.height {
        for x in 12..=25 {
            let i = (y * map.width + x) as usize;
            map.terrain[i] = match x {
                12 | 25 => TerrainType::Sand,
                13 | 24 => TerrainType::ShallowWater,
                _ => TerrainType::DeepWater,
            };
            map.elevation[i] = 0;
        }
    }
    for (id, side, x, y) in [
        ("mead_hall", 0, 5, 17),
        ("dock", 0, 11, 9),
        ("viking_longboat", 0, 13, 16),
        ("house", 1, 28, 16),
        ("mill", 1, 31, 18),
        ("fishing_boat", 0, 14, 6),
    ] {
        ORIGIN.place(map, id, side, x, y);
    }
    for (x, y) in CREW {
        ORIGIN.place(map, "militia", 0, x, y);
    }
}

fn altar_map(map: &mut MapDocument) {
    // The northern farm spans a step, the southern one is flat and has the same definition.
    for y in 4..=10 {
        for x in 14..=22 {
            let i = (y * map.width + x) as usize;
            map.elevation[i] = if y <= 6 { 3 } else { 2 };
        }
    }
    for (id, side, x, y) in [
        ("sun_pyramid", 0, 12, 12),
        ("farm", 0, 16, 5),
        ("farm", 0, 16, 18),
        ("mining_camp", 0, 10, 20),
        ("stone_mine", -1, 14, 22),
        ("eagle_scout", 0, 17, 12),
        ("eagle_scout", 0, 17, 14),
        ("militia", 1, 19, 13),
        ("militia", 1, 29, 21),
    ] {
        ORIGIN.place(map, id, side, x, y);
    }
}

fn entity_at(world: &World, owner: i32, def: &str, x: i32, y: i32) -> io::Result<u32> {
    world
        .entities
        .iter()
        .find(|e| {
            e.owner_id == owner
                && e.def_id == def
                && e.tile_x.unwrap_or(e.x / MILLI_TILE) == x
                && e.tile_y.unwrap_or(e.y / MILLI_TILE) == y
        })
        .map(|e| e.id)
        .ok_or_else(|| io::Error::other(format!("missing sandbox {def} at {x},{y}")))
}

fn queue_raid(runner: &mut EngineRunner) -> io::Result<()> {
    let world = runner.engine().world();
    let ship = entity_at(world, 0, "viking_longboat", 13, 16)?;
    let crew = CREW
        .into_iter()
        .map(|(x, y)| entity_at(world, 0, "militia", x, y))
        .collect::<io::Result<Vec<_>>>()?;
    let target = entity_at(world, 1, "house", 28, 16)?;
    runner.schedule_commands(
        0,
        vec![SimCommand::Garrison {
            player_id: 0,
            queued: None,
            entity_ids: crew.clone(),
            building_id: ship,
        }],
    );
    runner.schedule_commands(
        80,
        vec![SimCommand::Ungarrison {
            player_id: 0,
            queued: None,
            building_id: ship,
            target: Some(Vec2i {
                x: 25 * MILLI_TILE + 500,
                y: 16 * MILLI_TILE + 500,
            }),
        }],
    );
    runner.schedule_commands(
        250,
        vec![SimCommand::AttackTarget {
            player_id: 0,
            queued: None,
            entity_ids: crew,
            target_entity_id: target,
        }],
    );
    Ok(())
}

fn queue_capture(runner: &mut EngineRunner) -> io::Result<()> {
    let world = runner.engine().world();
    let target = entity_at(world, 1, "militia", 19, 13)?;
    let party = vec![
        entity_at(world, 0, "eagle_scout", 17, 12)?,
        entity_at(world, 0, "eagle_scout", 17, 14)?,
    ];
    // The opponent stands still for the demonstration. The actual damage, capture and escort
    // are all normal game rules; the player decides how to use the captive at the altar.
    runner.schedule_commands(
        0,
        vec![
            SimCommand::SetStance {
                player_id: 1,
                queued: None,
                entity_ids: vec![target],
                stance: CombatStance::NoAttack,
            },
            SimCommand::AttackTarget {
                player_id: 0,
                queued: None,
                entity_ids: party,
                target_entity_id: target,
            },
        ],
    );
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{blackwood, runner::SimRunner};

    fn fixture(id: &str) -> EngineRunner {
        let (registry, config) = blackwood::opening(blackwood::TEST_REGISTRY).unwrap();
        super::super::create_runner(id, registry, config).unwrap()
    }

    #[test]
    fn longship_takes_its_two_raiders_to_the_other_shore() {
        let mut runner = fixture("longship_raid");
        let world = runner.engine().world();
        let ship = entity_at(world, 0, "viking_longboat", 13, 16).unwrap();
        assert_eq!(world.players[&0].civ_id, "frostwolf_jarldom");
        for _ in 0..80 {
            runner.tick(&[]);
        }
        let crew = runner
            .engine()
            .world()
            .entities
            .get(ship)
            .unwrap()
            .garrisoned_ids
            .clone();
        assert_eq!(crew.len(), CREW.len());
        for _ in 80..250 {
            runner.tick(&[]);
        }
        let world = runner.engine().world();
        let hud = empire_sim::mechanics::hud(world, 0).unwrap();
        assert_eq!(hud.landing_buffs.unwrap().len(), CREW.len());
        for id in crew {
            let raider = world.entities.get(id).unwrap();
            assert!(raider.garrisoned_in_id.is_none() && raider.x >= 24 * MILLI_TILE);
        }
    }

    #[test]
    fn altar_reopens_with_the_same_ambush_and_terrace() {
        let mut first = fixture("capture_altar");
        let mut repeat = fixture("capture_altar");
        let world = first.engine().world();
        assert_eq!(world.players[&0].civ_id, "solaris_dominion");
        assert!(entity_at(world, 0, "sun_pyramid", 12, 12).is_ok());
        assert_ne!(
            world.map.elevation[(5 * world.map.width + 16) as usize],
            world.map.elevation[(7 * world.map.width + 16) as usize]
        );
        for _ in 0..500 {
            first.tick(&[]);
            repeat.tick(&[]);
        }
        let hud = empire_sim::mechanics::hud(first.engine().world(), 0).unwrap();
        let totals = hud.capture_totals.unwrap();
        assert!(totals.captured >= 1 && totals.delivered >= 1, "{totals:?}");
        assert_eq!(first.engine().state_hash(), repeat.engine().state_hash());
    }
}
