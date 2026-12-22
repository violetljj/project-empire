//! Mixed-order receipt audit. Read the order, live actor states and the
//! actual path separately: none of those alone proves that everybody got out.
use super::*;
use empire_contracts::generated::{
    AgeId, EntityActionState as Action, MapDocument, MapEntityPlacement, RegimentState, RevealMode,
    SimCommand, SimEvent, TerrainType,
};
use std::collections::BTreeMap;

fn arena(rout: bool) -> (Engine, Vec<u32>) {
    let mut line = Vec::new();
    let mut files = |def: &str, seat: i32, x: i32, y: i32, count: i32| {
        let at = line.len() as u32 + 1;
        line.extend((0..count).map(|i| MapEntityPlacement {
            owner_id: seat,
            def_id: def.into(),
            tile_x: x,
            tile_y: y + i,
            facing_milli_deg: seat * 180_000,
            footprint_tiles_x: None,
            footprint_tiles_y: None,
        }));
        (at..at + count as u32).collect::<Vec<_>>()
    };
    let mut ours = if rout {
        files("archer", 0, 20, 16, 8)
    } else {
        files("scout_cavalry", 0, 16, 17, 6)
    };
    ours.extend(files("spearman", 0, if rout { 16 } else { 14 }, 16, 8));
    ours.extend(files("battering_ram", 0, if rout { 14 } else { 12 }, 19, 1));
    if rout {
        files("scout_cavalry", 1, 25, 17, 6)
    } else {
        files("spearman", 1, 34, 16, 8)
    };
    files("castle", 0, 2, 33, 1);
    files("castle", 1, 34, 3, 1);
    let config = MatchConfig {
        seed: 1221,
        ruleset: Some(RulesetId::DesktopV1),
        map: MapDocument {
            format_version: 1,
            id: "mixed-turn".into(),
            template_id: "mixed-turn".into(),
            name: "改令场".into(),
            seed: 1221,
            width: 40,
            height: 40,
            terrain: (0..1600_i32)
                .map(|t| {
                    if matches!((t % 40 - 2 * (t / 40)).rem_euclid(17), 0 | 1 | 9) {
                        TerrainType::Meadow
                    } else {
                        TerrainType::Grass
                    }
                })
                .collect(),
            elevation: vec![0; 1600],
            player_starts: vec![],
            placements: line,
            bridges: None,
            territory: None,
            triggers: vec![],
        },
        players: (0..2)
            .map(|i| ReplayPlayer {
                player_id: i,
                name: format!("seat-{i}"),
                civ_id: BASE.into(),
                team: i + 1,
                color_index: i,
                is_ai: false,
                ai_difficulty: None,
            })
            .collect(),
        max_population_cap: Some(250),
        victory_mode: None,
        diplomacy_locked: None,
        starting_age: Some(AgeId::Dark),
        starting_resources_mode: None,
        reveal_mode: Some(RevealMode::Visible),
        treaty_minutes: None,
        seasons_enabled: None,
        retain_history: Some(true),
    };
    (Engine::new_live(registry(), config).unwrap(), ours)
}

fn walk(player_id: i32, units: &[u32], target: Vec2i, queued: bool) -> SimCommand {
    SimCommand::Move {
        player_id,
        entity_ids: units.into(),
        queued: Some(queued),
        target,
        formation: None,
        line_end: None,
        facing_milli_deg: None,
    }
}

fn advance(player_id: i32, units: &[u32], target: Vec2i) -> SimCommand {
    SimCommand::AttackMove {
        player_id,
        entity_ids: units.into(),
        queued: None,
        target,
        formation: None,
        line_end: None,
        facing_milli_deg: None,
    }
}

fn alive(w: &World, ids: &[u32]) -> Vec<u32> {
    ids.iter()
        .copied()
        .filter(|&id| {
            w.entities
                .get(id)
                .is_some_and(|e| e.hp > 0 && e.action != Action::Dead)
        })
        .collect()
}

fn phase(game: &Engine) -> Option<RegimentState> {
    game.player_view(0)
        .unwrap()
        .regiments
        .iter()
        .find(|r| r.id == 1)
        .map(|r| r.state)
}

fn record(game: &Engine, all: &[u32]) -> Value {
    let w = game.world();
    let units:Vec<_>=all.iter().map(|&id|{
        w.entities.get(id).map_or_else(||json!({"id":id,"missing":true}),|e|json!({
            "id":id,"hp":e.hp,"unit":e.def_id,"action":e.action,"x":e.x,"y":e.y,"goal":e.march_goal,
            "queue":e.command_queue.len(),"tail":e.waypoints.last(),"ready":e.charge_ready,"pace":e.charge_dist_milli,
            "foe":e.target_entity_id,"attack":e.attack_move_target,
        }))
    }).collect();
    json!({"tick":w.tick,"phase":phase(game),"units":units})
}

#[derive(Default)]
struct Observation {
    losses: Vec<(u32, u32)>,
    refused: Vec<(u32, i32, String)>,
    checks: Vec<Value>,
}
impl Observation {
    fn step(&mut self, game: &mut Engine, all: &[u32], orders: &[SimCommand]) {
        let old = game.world().events.len();
        game.step(orders);
        let w = game.world();
        self.refused
            .extend(w.events.iter().skip(old).filter_map(|e| match e {
                SimEvent::CommandRejected {
                    tick,
                    player_id,
                    reason,
                } => Some((*tick, *player_id, reason.clone())),
                _ => None,
            }));
        let survivors = alive(w, all);
        for &id in all {
            if !survivors.contains(&id) && !self.losses.iter().any(|&(i, _)| i == id) {
                self.losses.push((id, w.tick));
            }
        }
    }
}

/// The rear company and ram are included in every redirection. Check each
/// actor against its assigned berth, not the clicked formation center.
fn reverse(
    game: &mut Engine,
    all: &[u32],
    trial: &str,
    target: Vec2i,
    mut report: Observation,
) -> Value {
    let listed = alive(game.world(), all);
    let turn = game.world().tick;
    let before = record(game, all);
    report.step(game, all, &[walk(0, &listed, target.clone(), false)]);
    let first = record(game, all);
    let mut reached = BTreeMap::new();
    let mut goals: BTreeMap<u32, (Vec2i, i32)> = BTreeMap::new();
    let mut overlaps = Vec::new();
    for &id in &listed {
        let e = game.world().entities.get(id).unwrap();
        let Some(at) = e.march_goal.as_ref() else {
            continue;
        };
        let radius = game
            .world()
            .get_def_for_entity(e)
            .footprint
            .radius_milli
            .unwrap_or(300);
        for (&other, (p, r)) in &goals {
            let sep = (i64::from(at.x - p.x).pow(2) + i64::from(at.y - p.y).pow(2)).isqrt() as i32;
            if sep < radius + *r {
                overlaps.push((other, id, sep, radius + *r));
            }
        }
        goals.insert(id, (at.clone(), radius));
    }
    // The rejection path is a separate order, one tick later. It must
    // not cancel the valid one or leak a pending shift command.
    let invalid = [walk(0, &listed, Vec2i { x: -1, y: 15000 }, false)];
    for dt in 1..=720 {
        let w = game.world();
        for &id in &listed {
            if let Some(e) = w.entities.get(id)
                && let Some((p, _)) = goals.get(&id)
                && e.action == Action::Idle
                && e.hp > 0
                && e.command_queue.is_empty()
                && i64::from(e.x - p.x).pow(2) + i64::from(e.y - p.y).pow(2) <= 100_i64.pow(2)
            {
                reached.entry(id).or_insert(w.tick);
            }
        }
        if matches!(dt, 2 | 12 | 30 | 60 | 100 | 160 | 240 | 360 | 540 | 720) {
            report.checks.push(record(game, all));
        }
        if dt < 720 {
            report.step(game, all, if dt == 1 { &invalid } else { &[] });
        }
    }
    let end = record(game, all);
    json!({"case":trial,"ids":all,"turn":turn,"target":target,"before":before,"listed":listed,
       "first":first,"goals":goals,"overlap":overlaps,"losses":report.losses,"refused":report.refused,"samples":report.checks,
       "idle":reached,"end":end,"hash":game.state_hash()})
}

// These commands reproduce the desktop clicks, including the queued tail.
// Check the order while a rider is gathering speed and at full charge.
fn charged(turn: u32) -> Value {
    let (mut game, group) = arena(false);
    let mut log = Observation::default();
    for t in 0..turn {
        let cmds = match t {
            39 => vec![advance(0, &group, Vec2i { x: 30520, y: 20503 })],
            47 => vec![walk(0, &group, Vec2i { x: 29503, y: 23493 }, true)],
            _ => vec![],
        };
        log.step(&mut game, &group, &cmds);
    }
    assert_eq!(phase(&game), Some(RegimentState::Charging));
    if turn == 63 {
        assert!(
            group[..6]
                .iter()
                .all(|&id| game.world().entities.get(id).unwrap().charge_ready)
        );
    }
    reverse(
        &mut game,
        &group,
        &format!("charge-{turn}"),
        Vec2i { x: 10516, y: 17509 },
        log,
    )
}

/// Natural contact. No edits to cohesion, hp or positions. The two
/// surviving archers turn first during the warning, then after the break.
fn retreat(turn: u32) -> Value {
    let (mut game, group) = arena(true);
    let mut log = Observation::default();
    for _ in 0..turn {
        log.step(&mut game, &group, &[]);
    }
    let state = if turn < 80 {
        RegimentState::Wavering
    } else {
        RegimentState::Routing
    };
    assert_eq!(phase(&game), Some(state));
    assert_eq!(log.losses.len(), 6);
    reverse(
        &mut game,
        &group,
        if turn < 80 { "warning" } else { "routing" },
        Vec2i { x: 11483, y: 17494 },
        log,
    )
}

#[test]
#[ignore = "mixed platoons: active charge, losing archers and a slow battering ram"]
fn charge_and_route_change_order_with_their_siege_support() {
    single_threaded(|| {
        for (trial, moment) in [
            (charged as fn(u32) -> Value, 52u32),
            (charged, 63),
            (retreat, 51),
            (retreat, 87),
        ] {
            let row = trial(moment);
            println!("REISSUE {row}");
            assert_eq!(row["refused"], json!([[moment + 1, 0, "outside_map"]]));
            for unit in row["first"]["units"].as_array().unwrap() {
                if row["listed"].as_array().unwrap().contains(&unit["id"]) {
                    assert_eq!(unit["queue"], 0);
                }
            }
        }
    })
}
