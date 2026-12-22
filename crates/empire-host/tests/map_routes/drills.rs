//! Compare the local, visible, pre-order slots with the actual manoeuvre.
//! A wall across the cursor line is not a verdict on all the formation's
//! orders, and a repaired slot is not promised by the preview.
use super::{crossings::deploy, *};
use empire_contracts::generated::{CombatStance, EntityActionState, SimCommand, SimEvent};
use empire_host::{
    EngineRunner,
    input::{
        BattlefieldContext,
        frame::Frame,
        routes::{Access, KnownGround, line_slots},
        targeting::FormationLine,
    },
    runner::{SimRunner, WorldView},
};
use glam::{IVec2, Vec2, Vec3};

#[derive(Clone, Copy)]
struct Site {
    middle: IVec2,
    across: IVec2,
    approach: IVec2,
    rise: i32,
    bridge_width: i32,
}

fn choose(w: &World, deck: bool) -> Site {
    let survey = Survey::paths(w, 0, Passage::Any);
    let idx = |p: IVec2| w.nav.index(p.x, p.y);
    if deck {
        let map_bridges = w.map.bridges.as_ref().expect("Twin River bridges");
        let location = |b: &empire_contracts::generated::MapBridge| {
            IVec2::new(
                (b.start_tile_x + b.end_tile_x) / 2,
                (b.start_tile_y + b.end_tile_y) / 2,
            )
        };
        let b = map_bridges
            .iter()
            .min_by_key(|b| survey.costs[idx(location(b))])
            .unwrap();
        let middle = location(b);
        assert!(w.nav.is_bridge_tile(idx(middle)));
        let (across, approach) = if b.start_tile_y == b.end_tile_y {
            (IVec2::Y, IVec2::NEG_X)
        } else {
            (IVec2::X, IVec2::Y)
        };
        return Site {
            middle,
            across,
            approach,
            rise: 0,
            bridge_width: b.width_tiles,
        };
    }
    // Search for a clear ridge with a lower approach, not a flat patch
    // sold as a hill. Keep the actual terrain, gradients and obstacles.
    let height = |p: IVec2| w.map.elevation[idx(p)];
    let mut best = None;
    for x in 10..w.map.width - 10 {
        for y in 10..w.map.height - 10 {
            let middle = IVec2::new(x, y);
            for approach in [IVec2::Y, IVec2::NEG_Y] {
                let rise = height(middle) - height(middle + approach * 4);
                if rise <= 0 || best.is_some_and(|s: Site| s.rise >= rise) {
                    continue;
                }
                if (-3..=3).all(|dx| {
                    (-2..=5).all(|dy| {
                        let cell = middle + IVec2::X * dx + approach * dy;
                        survey.costs[idx(cell)] != UNREACHED
                    })
                }) {
                    best = Some(Site {
                        middle,
                        across: IVec2::X,
                        approach,
                        rise,
                        bridge_width: 0,
                    });
                }
            }
        }
    }
    best.expect("a reachable climb leading to a seven-tile frontage")
}

fn deploy_column(game: &mut Engine, site: Site) -> Vec<u32> {
    let mut ids = Vec::new();
    for distance in 3..=8 {
        for side in [0, 1, -1, 2, -2, 3, -3] {
            let p = site.middle + site.approach * distance + site.across * side;
            let w = game.world();
            if !w
                .nav
                .is_walkable(p.x, p.y, MASK, Some(w.players[&0].team), None)
            {
                continue;
            }
            let def = ["knight", "archer", "spearman"][ids.len() % 3];
            ids.push(deploy(game, 0, def, Vec2i { x: p.x, y: p.y }));
            if ids.len() == 12 {
                return ids;
            }
        }
    }
    panic!("too few starting pads")
}
fn milli(p: Vec2) -> [i32; 2] {
    (p * 1000.).round().as_ivec2().to_array()
}
fn ordered(
    game: &mut EngineRunner,
    ids: &[u32],
    site: Site,
    reverse: bool,
) -> (Vec<Value>, i32, bool) {
    let mut visible = WorldView {
        tick: game.engine().world().tick,
        ..Default::default()
    };
    game.write_view(&mut visible);
    let ctx = BattlefieldContext::default();
    let frame = Frame::new(&visible, &ctx);
    let point = |side: i32| {
        let p = site.middle + site.across * side;
        let w = game.engine().world();
        Vec3::new(
            p.x as f32 + 0.5,
            w.map.elevation[w.nav.index(p.x, p.y)] as f32,
            p.y as f32 + 0.5,
        )
    };
    let extent = if reverse { -3 } else { 3 };
    let line = FormationLine::from_drag(&frame, point(-extent), point(extent)).unwrap();
    let (a, b) = line.endpoints();
    let slots = line_slots(&visible, ids, a, b);
    assert_eq!(slots.len(), ids.len());
    let ground = KnownGround::new(&visible).unwrap().for_selection(ids);
    let crossed = ground.crosses_visible_obstacle(a, b);
    let traces = slots
        .iter()
        .map(|&(id, aim)| {
            let actor = frame.by_id(id).unwrap();
            let radius = actor.def.unwrap().footprint.radius_milli.unwrap_or(300) as f32 / 1000.;
            let access = ground.access(aim, radius);
            let alternative = if access == Access::Blocked {
                ground.alternative(aim, radius).map(|p| {
                    assert_eq!(ground.access(p, radius), Access::Clear);
                    milli(p)
                })
            } else {
                None
            };
            json!({"id":id,"def":actor.def_id,"from":[actor.view.x,actor.view.y],
            "aim":milli(aim),"known":format!("{access:?}"),"alternate":alternative})
        })
        .collect::<Vec<_>>();
    let cmd = line.order(0, ids.to_vec(), false, false);
    let SimCommand::Move {
        facing_milli_deg: Some(facing),
        ..
    } = &cmd
    else {
        panic!("missing line facing")
    };
    let heading = *facing;
    game.tick(&[cmd]);
    (traces, heading, crossed)
}

fn exercise(mut game: Engine, deck: bool, reverse: bool) -> Value {
    let site = choose(game.world(), deck);
    let ids = deploy_column(&mut game, site);
    game.world_mut().update_fog();
    game.step(&[SimCommand::SetStance {
        player_id: 0,
        entity_ids: ids.clone(),
        stance: CombatStance::NoAttack,
        queued: None,
    }]);
    let origin = game.state_hash();
    let mut runner = EngineRunner::new(game, 0);
    let (mut traces, heading, crossed) = ordered(&mut runner, &ids, site, reverse);
    let mut rejected = 0;
    let mut invalid = 0;
    let mut arrived = vec![None; ids.len()];
    for tick in 1..=1200 {
        if tick > 1 {
            runner.tick(&[]);
        }
        let w = runner.engine().world();
        rejected += w
            .events
            .iter()
            .filter(|e| matches!(e, SimEvent::CommandRejected { .. }))
            .count();
        for (i, t) in traces.iter_mut().enumerate() {
            let id = t["id"].as_u64().unwrap() as u32;
            let Some(unit) = w.entities.get(id).filter(|u| u.hp > 0) else {
                t["fallen"] = true.into();
                continue;
            };
            if !w.nav.is_walkable(
                unit.x / 1000,
                unit.y / 1000,
                MASK,
                Some(w.players[&0].team),
                None,
            ) {
                invalid += 1;
            }
            if tick == 1 {
                t["goal"] = json!(unit.march_goal.as_ref());
                t["radius"] = json!(w.get_def_for_entity(unit).footprint.radius_milli);
                t["progress"] = json!([]);
            }
            if unit.action == EntityActionState::Idle
                && unit.waypoints.is_empty()
                && unit.facing_milli_deg == heading
            {
                arrived[i].get_or_insert(tick);
            }
            if tick % 50 == 0 {
                let bridge = w
                    .nav
                    .is_bridge_tile(w.nav.index(unit.x / 1000, unit.y / 1000));
                t["progress"].as_array_mut().unwrap().push(json!({
                    "t":tick,"p":[unit.x,unit.y],"angle":unit.facing_milli_deg,
                    "action":unit.action,"bridge":bridge,"leg":unit.waypoints.last(),
                    "goal":unit.march_goal.as_ref()
                }));
            }
            if tick == 1200 {
                t["done"] = json!(arrived[i]);
                t["to"] = json!([unit.x, unit.y]);
                t["angle"] = unit.facing_milli_deg.into();
                t["path"] = json!(unit.waypoints.len());
                t["action"] = json!(unit.action);
            }
        }
    }
    json!({"seed":runner.engine().world().map.seed,"deck":deck,"rise":site.rise,
        "bridgeWidth":site.bridge_width,"site":site.middle.to_array(),"across":site.across.to_array(),
        "reverse":reverse,"target":heading,"warning":crossed,"begin":origin,
        "invalidTiles":invalid,"refused":rejected,"units":traces})
}

#[test]
#[ignore = "trace two-way line deployments on actual generated bridges and climbs"]
fn reverse_the_front_on_bridge_and_crest() {
    single_threaded(|| {
        let content = registry();
        let maps = catalog(PACKAGED_CATALOG).unwrap();
        let mut faults = Vec::new();
        for (id, deck) in [
            ("golden_basin_highlands", false),
            ("twin_river_crossings", true),
        ] {
            let map = maps.iter().find(|m| m.id == id).unwrap();
            for seed in PAIRS {
                let make =
                    |reverse| exercise(opening(&content, map, 2, seed, false, BASE), deck, reverse);
                let both = [make(false), make(true)];
                assert_eq!(both[0]["begin"], both[1]["begin"]);
                let face = |i: usize| both[i]["target"].as_i64().unwrap();
                assert_eq!((face(0) - face(1)).abs(), 180_000);
                for row in both {
                    println!("LINE {row}");
                    assert_eq!(row["invalidTiles"], 0);
                    assert_eq!(row["refused"], 0);
                    assert_eq!(row["warning"], deck);
                    // A narrow bridge permits compact ranks, not twelve
                    // exact endpoints across the river. However no member
                    // should keep walking in place facing the wrong way.
                    for unit in row["units"].as_array().unwrap() {
                        if unit["path"] != 0
                            || unit["action"] != "idle"
                            || unit["angle"] != row["target"]
                        {
                            faults.push(json!({
                                "map":id,"seed":seed,"unit":unit["id"],
                                "expected":row["target"],"actual":unit["angle"],
                                "to":unit["to"],"state":unit["action"]
                            }));
                        }
                    }
                }
            }
        }
        assert!(faults.is_empty(), "{faults:?}");
    });
}
