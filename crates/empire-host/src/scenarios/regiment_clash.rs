//! Two authored engagements for the desktop camera and a seeded, mirrored duel for headless review.
use std::{io, sync::Arc};

use empire_contracts::generated::{
    CombatStance, MapDocument, MapEntityPlacement, RegimentArchetype as Kind,
    ReplayPlayer, RevealMode, RulesetId, SIM_TPS, SimCommand, TerrainType, Vec2i,
};
use empire_sim::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig},
    math::SeededRng,
    regiments::RegimentRules,
};

use crate::EngineRunner;

fn field(registry: &ContentRegistry, seed: u32, tiles: i32) -> io::Result<MatchConfig> {
    let civ = registry
        .table("civilizations")
        .and_then(|all| all.first())
        .and_then(|civ| civ["id"].as_str())
        .ok_or_else(|| io::Error::other("regiment field requires a playable civilization"))?;
    let cells = (tiles * tiles) as usize;
    let map = MapDocument {
        format_version: 1,
        id: "regiment_clash".into(),
        template_id: "regiment_clash".into(),
        name: "编队交锋".into(),
        seed: seed.into(),
        width: tiles,
        height: tiles,
        elevation: vec![0; cells],
        terrain: vec![TerrainType::Grass; cells],
        placements: Vec::new(),
        player_starts: Vec::new(),
        bridges: None,
        territory: None,
        triggers: Vec::new(),
    };
    Ok(MatchConfig {
        ruleset: Some(RulesetId::DesktopV1),
        seed: seed.into(),
        map,
        players: (0..2)
            .map(|id| ReplayPlayer {
                player_id: id,
                civ_id: civ.into(),
                team: id + 1,
                name: ["西军", "东军"][id as usize].into(),
                color_index: id,
                is_ai: false,
                ai_difficulty: None,
            })
            .collect(),
        max_population_cap: None,
        victory_mode: None,
        diplomacy_locked: None,
        starting_age: None,
        starting_resources_mode: None,
        reveal_mode: Some(RevealMode::Visible),
        treaty_minutes: None,
        seasons_enabled: None,
        retain_history: Some(true),
    })
}

struct Company {
    owner: i32,
    first: u32,
    x: i32,
    y: i32,
}

impl Company {
    fn deploy(
        map: &mut MapDocument,
        rules: &RegimentRules,
        kind: Kind,
        owner: i32,
        x: i32,
        y: i32,
        file_spacing: i32,
    ) -> Self {
        let profile = rules.profile(kind);
        let size = profile.regiment.size;
        let first = map.placements.len() as u32 + 1;
        for file in 0..size {
            map.placements.push(MapEntityPlacement {
                def_id: profile.def_id.clone(),
                owner_id: owner,
                tile_x: x,
                tile_y: y + (file - size / 2) * file_spacing,
                facing_milli_deg: if owner == 0 { 0 } else { 180_000 },
                footprint_tiles_x: None,
                footprint_tiles_y: None,
            });
        }
        Self { owner, first, x, y }
    }

    fn stance(&self, stance: CombatStance) -> SimCommand {
        SimCommand::SetStance {
            player_id: self.owner,
            entity_ids: vec![self.first],
            queued: None,
            stance,
        }
    }

    fn approach(&self, other: &Self) -> SimCommand {
        SimCommand::AttackMove {
            player_id: self.owner,
            entity_ids: vec![self.first],
            queued: None,
            target: Vec2i {
                x: other.x * 1000 + 500,
                y: other.y * 1000 + 500,
            },
            formation: None,
            line_end: None,
            facing_milli_deg: None,
        }
    }
}

/// The ordinary desktop scenario starts at tick zero. All staging orders are recorded by the host.
pub fn showcase(registry: Arc<ContentRegistry>) -> io::Result<EngineRunner> {
    let mut config = field(&registry, 245, 40)?;
    let rules = RegimentRules::from_registry(&registry).map_err(io::Error::other)?;
    // Keep the two skirmishes independent even after their first enemy company falls.
    for y in 9..=10 {
        let start = (y * config.map.width) as usize;
        config.map.terrain[start..start + config.map.width as usize].fill(TerrainType::DeepWater);
    }
    // Stay in the opening camera's view without start slots, which would spawn a town economy.
    let mut groups = Vec::new();
    for (defender, attacker, y) in [
        (Kind::Spear, Kind::HeavyCavalry, 5),
        (Kind::Archer, Kind::LightCavalry, 15),
    ] {
        let left = Company::deploy(&mut config.map, &rules, defender, 0, 6, y, 1);
        let right = Company::deploy(&mut config.map, &rules, attacker, 1, 15, y, 1);
        groups.push((left, right));
    }
    // Rear keeps each supply 25 population and sit outside the two engagements.
    for (owner_id, tile_x) in [(0, 2), (1, 33)] {
        config.map.placements.push(MapEntityPlacement {
            def_id: "castle".into(),
            owner_id,
            tile_x,
            tile_y: 29,
            facing_milli_deg: 0,
            footprint_tiles_x: None,
            footprint_tiles_y: None,
        });
    }
    let engine = Engine::new_live(registry, config).map_err(io::Error::other)?;
    let hold = [0, 1].map(|owner| SimCommand::SetStance {
        player_id: owner,
        queued: None,
        stance: CombatStance::NoAttack,
        entity_ids: engine
            .world()
            .entities
            .iter()
            .filter(|e| e.owner_id == owner)
            .map(|e| e.id)
            .collect(),
    });
    let mut runner = EngineRunner::new(engine, 0);
    runner.schedule_commands(0, hold.into());
    for (left, right) in groups {
        runner.schedule_commands(
            2 * SIM_TPS,
            vec![
                left.stance(CombatStance::StandGround),
                right.stance(CombatStance::Aggressive),
                right.approach(&left),
            ],
        );
    }
    Ok(runner)
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Encounter {
    HeadOn,
    RearGuard,
}

/// Seed-matched runs share a deployment. The return leg swaps both seats and ID initiative.
pub fn duel(
    registry: Arc<ContentRegistry>,
    rules: &RegimentRules,
    pair: [Kind; 2],
    seed: u32,
    return_leg: bool,
    encounter: Encounter,
) -> io::Result<EngineRunner> {
    let mut config = field(&registry, seed, 32)?;
    let mut rng = SeededRng::new(seed);
    let gap = match encounter {
        Encounter::HeadOn => rng.next_int(2, 5),
        Encounter::RearGuard => rng.next_int(1, 3),
    };
    let west = rng.next_int(10, 13);
    let y = rng.next_int(13, 18);
    let file_spacing = rng.next_int(1, 2);
    let offset = rng.next_int(-1, 1);
    let first_seat = usize::from((seed % 2 == 1) ^ return_leg);
    for seat in [first_seat, 1 - first_seat] {
        let kind = pair[seat ^ usize::from(return_leg)];
        if encounter == Encounter::RearGuard {
            // A deployed line contacts the rear of an equal, forward-facing march column.
            // Rotate the whole field for the other five seeds, keeping both companies free to fight.
            let rotated = seed.is_multiple_of(2);
            let pursuing = seat == usize::from(rotated);
            let profile = rules.profile(kind);
            for file in 0..profile.regiment.size {
                let (mut x, mut y) = if pursuing {
                    (west, y + file - profile.regiment.size / 2)
                } else {
                    (west + gap + file, y + offset)
                };
                if rotated {
                    x = config.map.width - 1 - x;
                    y = config.map.height - 1 - y;
                }
                config.map.placements.push(MapEntityPlacement {
                    def_id: profile.def_id.clone(),
                    owner_id: seat as i32,
                    tile_x: x,
                    tile_y: y,
                    facing_milli_deg: if rotated { 180_000 } else { 0 },
                    footprint_tiles_x: None,
                    footprint_tiles_y: None,
                });
            }
            continue;
        }
        let x = if seat == 0 { west } else { west + gap };
        Company::deploy(
            &mut config.map,
            rules,
            kind,
            seat as i32,
            x,
            y,
            file_spacing,
        );
    }
    let engine = Engine::new_live(registry, config).map_err(io::Error::other)?;
    // No target or attack order singles out any unit. Both full formations acquire on the same tick.
    Ok(EngineRunner::new(engine, i32::from(return_leg)))
}
