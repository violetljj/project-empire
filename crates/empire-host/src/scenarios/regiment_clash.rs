//! Two authored engagements for the desktop camera and a seeded, mirrored duel for headless review.
use std::{io, sync::Arc};

use empire_contracts::generated::{
    CombatStance, MapDocument, MapEntityPlacement, RegimentArchetype as Kind, ReplayPlayer,
    RevealMode, RulesetId, SIM_TPS, SimCommand, TerrainType, Vec2i,
};
use empire_sim::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig},
    math::SeededRng,
    regiments::RegimentRules,
};

use crate::EngineRunner;

pub(super) fn field(registry: &ContentRegistry, seed: u32, tiles: i32) -> io::Result<MatchConfig> {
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
    engagements(registry, None)
}

pub(super) fn recovery(registry: Arc<ContentRegistry>) -> io::Result<EngineRunner> {
    engagements(
        registry,
        Some(Drill {
            screen: true,
            recall: 86,
        }),
    )
}

struct Drill {
    screen: bool,
    recall: u32,
}

const RIVER_OFFSET: i32 = 16;

fn riverbank(map: &mut MapDocument) {
    // All landmarks are beyond the two companies' open firing ground.
    for y in 0..map.height {
        for x in 0..map.width {
            let bank = (x - 24).abs();
            let shift = if bank < 11 {
                0
            } else {
                ((bank - 10) / 4).min(3)
            };
            let z = y - shift;
            let i = (y * map.width + x) as usize;
            map.terrain[i] = if (25..=26).contains(&z) {
                TerrainType::DeepWater
            } else if (x * 19 + y * 13) % 17 < 4 || (x + 2 * y) % 13 == 0 {
                TerrainType::Meadow
            } else if (x - 22).abs() <= 1 && (z - 26).abs() < 10 {
                TerrainType::Dirt
            } else {
                TerrainType::Grass
            };
        }
    }
    for (x, y) in [
        (12, 24),
        (13, 22),
        (13, 23),
        (14, 24),
        (14, 29),
        (15, 29),
        (19, 14),
        (21, 14),
        (20, 13),
        (18, 13),
        (23, 37),
        (22, 38),
        (25, 37),
        (24, 39),
        (34, 17),
        (36, 16),
        (35, 16),
        (37, 20),
        (36, 22),
        (40, 22),
        (39, 23),
        (34, 35),
        (36, 34),
        (35, 33),
        (35, 36),
        (13, 34),
        (14, 35),
        (12, 37),
        (15, 37),
    ] {
        map.placements.push(MapEntityPlacement {
            def_id: if (x + y) % 3 == 0 {
                "pine_tree"
            } else {
                "oak_tree"
            }
            .into(),
            owner_id: -1,
            tile_x: x,
            tile_y: y,
            facing_milli_deg: 0,
            footprint_tiles_x: None,
            footprint_tiles_y: None,
        });
    }
}

fn engagements(registry: Arc<ContentRegistry>, drill: Option<Drill>) -> io::Result<EngineRunner> {
    let offset = if drill.is_some() { RIVER_OFFSET } else { 0 };
    let mut config = field(&registry, 245, if drill.is_some() { 64 } else { 40 })?;
    let rules = RegimentRules::from_registry(&registry).map_err(io::Error::other)?;
    // Keep the two skirmishes independent even after their first enemy company falls.
    for y in 9 + offset..=10 + offset {
        let start = (y * config.map.width) as usize;
        config.map.terrain[start..start + config.map.width as usize].fill(TerrainType::DeepWater);
    }
    // Stay in the opening camera's view without start slots, which would spawn a town economy.
    let mut groups = Vec::new();
    let mut commands = Vec::new();
    for y in [5, 15] {
        let (defender, attacker) = if y == 5 && drill.is_none() {
            (Kind::Spear, Kind::HeavyCavalry)
        } else {
            (Kind::Archer, Kind::LightCavalry)
        };
        let y = y + offset;
        let left = Company::deploy(&mut config.map, &rules, defender, 0, offset + 6, y, 1);
        let right = Company::deploy(&mut config.map, &rules, attacker, 1, offset + 15, y, 1);
        commands.extend([
            left.stance(CombatStance::StandGround),
            right.stance(CombatStance::Aggressive),
            right.approach(&left),
        ]);
        if drill.as_ref().is_some_and(|d| d.screen) {
            let spears = Company::deploy(&mut config.map, &rules, Kind::Spear, 0, offset + 4, y, 1);
            commands.push(spears.stance(CombatStance::StandGround));
        }
        groups.push(left);
    }
    // Rear keeps each supply 25 population and sit outside the two engagements.
    for (owner_id, tile_x) in [(0, 2), (1, 33)] {
        for tile_y in [29, 35]
            .into_iter()
            .take(if drill.is_some() { 2 } else { 1 })
        {
            config.map.placements.push(MapEntityPlacement {
                def_id: "castle".into(),
                owner_id,
                tile_x: tile_x + offset,
                tile_y: tile_y + offset,
                facing_milli_deg: owner_id * 180_000,
                footprint_tiles_x: None,
                footprint_tiles_y: None,
            });
        }
    }
    if drill.is_some() {
        riverbank(&mut config.map);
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
    // Same opening as the control; the only difference is one player move.
    runner.schedule_commands(2 * SIM_TPS, commands);
    if let Some(Drill { recall: tick, .. }) = drill {
        let archers = &groups[1];
        runner.schedule_commands(
            tick,
            vec![SimCommand::Move {
                player_id: archers.owner,
                entity_ids: vec![archers.first],
                queued: None,
                target: Vec2i {
                    x: offset * 1000 + 1_500,
                    y: offset * 1000 + 15_500,
                },
                formation: None,
                line_end: None,
                facing_milli_deg: None,
            }],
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

#[test]
fn withdrawing_to_spears_saves_archers_but_open_ground_does_not() {
    use crate::runner::SimRunner;
    use empire_contracts::generated::RegimentState as State;
    let registry = Arc::new(ContentRegistry::from_json(crate::blackwood::TEST_REGISTRY).unwrap());
    let survivors =
        |screen, recall| {
            let mut runner = engagements(registry.clone(), Some(Drill { screen, recall })).unwrap();
            let mut states = Vec::new();
            for _ in 1..=240 {
                runner.tick(&[]);
                let view = runner.engine().player_view(0).unwrap();
                if let Some(archers) = view.regiments.iter().find(|r| {
                    r.archetype == Kind::Archer && r.center.y > (10 + RIVER_OFFSET) * 1000
                }) && states.last() != Some(&archers.state)
                {
                    states.push(archers.state);
                }
            }
            if recall == 102 {
                assert!(states.contains(&State::Wavering), "{states:?}");
                assert!(
                    states
                        .windows(2)
                        .any(|s| s == [State::Withdrawing, State::Moving]),
                    "{states:?}"
                );
            }
            let mut alive = [0; 2];
            for r in runner.engine().player_view(0).unwrap().regiments {
                if r.archetype == Kind::Archer {
                    alive[usize::from(r.center.y > (10 + RIVER_OFFSET) * 1000)] += r.members.len();
                }
            }
            alive
        };
    assert_eq!(survivors(false, 102), [0, 0]);
    // Same light cavalry, same two-tile screen. Holding and withdrawing too late both cost lives.
    let [holding, late] = survivors(true, 102);
    let [control, early] = survivors(true, 86);
    assert_eq!(holding, control);
    assert!(
        holding < late && late < early,
        "holding={holding}, late={late}, early={early}"
    );
}
