//! A second, isolated bridge. These are the two real drag endpoints from
//! a 1280x720 native probe, not a route assembled with hidden waypoints.
use super::*;
use empire_contracts::generated::{EntityActionState, SimCommand, SimEvent};
use empire_sim::nav::{TravelProfile, clear_sweep, plan_route};

fn fixture(bank: i32) -> MatchConfig {
    let mut terrain = Vec::new();
    let mut elevation = Vec::new();
    for y in 0..40i32 {
        for x in 0..40i32 {
            let water = (17..22).contains(&y);
            elevation.push(if water { 0 } else { bank });
            terrain.push(if water {
                "deep_water"
            } else if matches!((x - 2 * y).rem_euclid(17), 0 | 1 | 9) {
                "meadow"
            } else {
                "grass"
            });
        }
    }
    let actor = |def: &str, owner: i32, x: i32, y: i32| {
        json!({
            "defId":def,"ownerId":owner,"tileX":x,"tileY":y,"facingMilliDeg":0
        })
    };
    let mut placements = Vec::new();
    for y in [22, 23] {
        for x in [19, 20, 18, 21, 17, 22, 16] {
            if placements.len() < 12 {
                let def = ["knight", "archer", "spearman"][placements.len() % 3];
                placements.push(actor(def, 0, x, y));
            }
        }
    }
    placements.extend([actor("castle", 0, 2, 34), actor("castle", 1, 33, 3)]);
    serde_json::from_value(json!({
        "ruleset":"desktop_v1","seed":1221,"maxPopulationCap":250,"retainHistory":true,
        "revealMode":"visible","startingAge":"feudal","map":{
            "formatVersion":1,"id":"qa_draw_bridge","templateId":"qa_draw_bridge","name":"回归场",
            "seed":1221,"width":40,"height":40,"terrain":terrain,"elevation":elevation,
            "placements":placements,"playerStarts":[],"triggers":[],
            "bridges":[{"id":"formation","style":"wood","startTileX":19,"endTileX":19,
                "startTileY":16,"endTileY":22,"widthTiles":3,"deckHeightOffset":0.15}]
        },"players":[
            {"playerId":0,"name":"席位 1","civId":"aegis_kingdom","team":1,"colorIndex":0,"isAI":false},
            {"playerId":1,"name":"席位 2","civId":"aurelian_empire","team":2,"colorIndex":1,"isAI":false}
        ]
    })).unwrap()
}

#[test]
fn a_bridge_mouth_on_a_chunk_seam_keeps_both_banks_connected() {
    let content = registry();
    for horizontal in [false, true] {
        let mut cfg = fixture(1);
        if horizontal {
            for y in 0..40 {
                for x in 0..y {
                    cfg.map.terrain.swap(y * 40 + x, x * 40 + y);
                    cfg.map.elevation.swap(y * 40 + x, x * 40 + y);
                }
            }
            for bridge in cfg.map.bridges.iter_mut().flatten() {
                std::mem::swap(&mut bridge.start_tile_x, &mut bridge.start_tile_y);
                std::mem::swap(&mut bridge.end_tile_x, &mut bridge.end_tile_y);
            }
            for unit in &mut cfg.map.placements {
                std::mem::swap(&mut unit.tile_x, &mut unit.tile_y);
            }
        }
        let game = launch(&content, cfg);
        let grid = &game.world().nav;
        let tile = |x, y| {
            if horizontal {
                center(y, x)
            } else {
                center(x, y)
            }
        };
        let profile = TravelProfile {
            team: Some(1),
            mask: MASK,
            radius: 380,
            excluded_tiles: None,
        };
        // On the tile boundary 15/16 every step across the seam is legal.
        // The bridge rail divides the run at 17/18 and at 20/21. Reaching
        // either side from the deck therefore requires leaving along its axis.
        for (a, b) in [
            (tile(16, 22), tile(15, 16)),
            (tile(19, 17), tile(21, 16)),
            (tile(19, 18), tile(23, 16)),
            (tile(19, 16), tile(17, 16)),
        ] {
            for (start, goal) in [(&a, &b), (&b, &a)] {
                assert!(!clear_sweep(grid, start, goal, profile));
                let raw = grid.find_path(start, goal, MASK, None, Some(1), false);
                assert!(!raw.is_empty(), "{start:?} → {goal:?}: no portal");
                let route = plan_route(grid, start, goal, profile, None);
                assert_eq!(route.last(), Some(goal), "{start:?} → {goal:?}");
                let mut previous = start;
                for point in &route {
                    assert!(clear_sweep(grid, previous, point, profile));
                    previous = point;
                }
            }
        }
    }
}

fn drag(n: u32, north: bool) -> SimCommand {
    let west = Vec2i { x: 17183, y: 20188 };
    let east = Vec2i { x: 23196, y: 20191 };
    let (target, end, angle) = if north {
        (east, west, 270_021)
    } else {
        (west, east, 90_021)
    };
    SimCommand::Move {
        player_id: 0,
        entity_ids: (1..=n).collect(),
        queued: Some(false),
        target,
        formation: None,
        line_end: Some(end),
        facing_milli_deg: Some(angle),
    }
}

fn snapshot(w: &World, id: u32, trace: bool) -> Value {
    let e = w.entities.get(id).unwrap();
    let at = Vec2i { x: e.x, y: e.y };
    let def = w.get_def_for_entity(e);
    let p = TravelProfile {
        team: Some(w.players[&0].team),
        mask: def.footprint.passability_mask,
        radius: def.footprint.radius_milli.unwrap_or(300),
        excluded_tiles: None,
    };
    let reroute = e
        .march_goal
        .as_ref()
        .filter(|_| trace || e.action == EntityActionState::Moving)
        .map(|goal| {
            let plain = plan_route(&w.nav, &at, goal, p, None);
            let raw = w.nav.find_path(&at, goal, p.mask, None, p.team, false);
            json!({"legal":clear_sweep(&w.nav,goal,goal,p),"direct":clear_sweep(&w.nav,&at,goal,p),
            "canStart":clear_sweep(&w.nav,&at,&at,p),"raw":raw,
            "onBridge":w.nav.is_bridge_tile(w.nav.index(goal.x/1000,goal.y/1000)),"ownRoute":plain})
        });
    json!({"id":id,"def":e.def_id,"radius":p.radius,"p":at,"facing":e.facing_milli_deg,
        "action":e.action,"target":e.march_goal,"route":e.waypoints,"check":reroute,
        "bridge":w.nav.is_bridge_tile(w.nav.index(e.x/1000,e.y/1000))})
}

#[test]
#[ignore = "known bridge friction: first and reversed line, and below group-field threshold"]
fn two_line_commands_on_the_same_bridge() {
    single_threaded(|| {
        let content = registry();
        for bank in [0, 1] {
            for n in [11, 12] {
                let mut game = launch(&content, fixture(bank));
                for _ in 1..50 {
                    game.step(&[]);
                }
                let mut refused = 0;
                for north in [true, false] {
                    let cmd = drag(n, north);
                    for tick in 1..=620 {
                        game.step(if tick == 1 {
                            std::slice::from_ref(&cmd)
                        } else {
                            &[]
                        });
                        let w = game.world();
                        refused += w
                            .events
                            .iter()
                            .filter(|e| matches!(e, SimEvent::CommandRejected { .. }))
                            .count();
                        if !matches!(tick, 1 | 10 | 30 | 90 | 180 | 400 | 620) {
                            continue;
                        }
                        let units = (1..=n)
                            .map(|id| snapshot(w, id, tick == 1))
                            .collect::<Vec<_>>();
                        println!(
                            "SPAN {}",
                            json!({"bank":bank,"n":n,"north":north,"t":tick,
                            "global":w.tick,"refusals":refused,"units":units})
                        );
                    }
                }
                assert_eq!(refused, 0);
            }
        }
    });
}
