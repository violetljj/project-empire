//! Can each faction pay for, finish, staff and receive timber from a real
//! first workplace? A reachable tree alone proves none of those four things.
use super::*;
use empire_contracts::generated::{ResourceType, SimCommand, SimEvent};
use empire_sim::{
    economy::TileRect,
    mechanics::{BuildInfluence, civilization_mechanics, ward},
};

#[path = "timber/raids.rs"]
mod raids;

const LUMBER: &str = "lumber_camp";

#[derive(Default)]
struct Trial {
    initial: i32,
    price: i32,
    collected: i32,
    id: Option<u32>,
    completed: Option<i32>,
    loaded: Option<i32>,
    delivered: Option<i32>,
    carrier_ticks: u32,
    path: i32,
    tree_gap: Option<i32>,
    first_wood: Option<i32>,
    x: i32,
    y: i32,
}

fn trees(w: &World) -> impl Iterator<Item = (i32, i32, i32)> + '_ {
    w.entities
        .iter()
        .filter(|e| w.get_def_for_entity(e).tags.iter().any(|tag| tag == "tree"))
        .map(|e| {
            (
                e.tile_x.unwrap_or(e.x / 1000),
                e.tile_y.unwrap_or(e.y / 1000),
                e.resource_remaining.unwrap_or(0),
            )
        })
}

/// Only visible trees and buildable, visible sites. The survey of all
/// resources is an independent retrospective metric, never a target.
fn plan(w: &World, seat: i32, building: &str, at_tree: bool) -> Option<Trial> {
    let known = trees(w)
        .filter(|&(x, y, _)| w.is_visible(seat, x, y))
        .collect::<Vec<_>>();
    let path = Survey::paths(w, seat, Passage::Any);
    let def = w.definition(seat, building).unwrap();
    assert_eq!(
        (def.footprint.tiles_x, def.footprint.tiles_y),
        (Some(2), Some(2))
    );
    let mechanics = civilization_mechanics(w, seat);
    let grid = mechanics.as_ref().and_then(|v| v.ward.as_ref());
    let mut influence = mechanics
        .as_ref()
        .and_then(|v| v.influence.as_ref())
        .map(BuildInfluence::new);
    if let Some(zone) = &mut influence {
        for e in w
            .entities
            .owned()
            .filter(|e| e.owner_id == seat && e.is_complete && e.hp > 0)
        {
            zone.add_anchor(&e.def_id, e.x, e.y);
        }
    }
    let mut sites = Vec::new();
    for y in path.origin.y - 12..=path.origin.y + 12 {
        for x in path.origin.x - 12..=path.origin.x + 12 {
            let rect = TileRect {
                x,
                y,
                width: 2,
                height: 2,
            };
            if !w.nav.in_bounds(x, y)
                || !w.nav.in_bounds(x + 1, y + 1)
                || grid.is_some_and(|g| ward::snap_tile(g, def, x, y) != (x, y))
                || !w
                    .nav
                    .can_place_building(x, y, 2, 2, def.footprint.placement_rule)
                || !rect.tiles().all(|(tx, ty)| w.is_visible(seat, tx, ty))
                || influence.as_ref().is_some_and(|zone| {
                    !zone.exempt(building)
                        && !zone.covers(rect, |tx, ty| {
                            w.nav
                                .in_bounds(tx, ty)
                                .then(|| w.map.terrain[w.nav.index(tx, ty)])
                        })
                })
            {
                continue;
            }
            let Some(i) = path.near(x, y, 2, 2) else {
                continue;
            };
            let gap = known
                .iter()
                .map(|&(tx, ty, _)| {
                    // Number of empty steps from an edge; a corner is not an edge.
                    (tx - tx.clamp(x, x + 1)).abs() + (ty - ty.clamp(y, y + 1)).abs() - 1
                })
                .min();
            let key = if at_tree { gap.unwrap_or_default() } else { 0 };
            sites.push((key, path.costs[i], x, y, gap));
        }
    }
    let (_, distance, x, y, gap) = sites.into_iter().min()?;
    Some(Trial {
        initial: w.players[&seat].resources.wood,
        x,
        y,
        path: distance,
        tree_gap: gap,
        first_wood: path.nearest("tree"),
        ..Trial::default()
    })
}

fn build(seat: i32, kind: &str, t: &Trial) -> SimCommand {
    SimCommand::Build {
        player_id: seat,
        builder_ids: Vec::new(),
        building_def_id: kind.into(),
        tile_x: t.x,
        tile_y: t.y,
        footprint_tiles_x: None,
        footprint_tiles_y: None,
        queued: None,
    }
}

/// When dry land has no water coverage, the prerequisite well must also
/// be paid for, built by residents and included in the opening clock.
fn prepare(game: &mut Engine) -> (i32, Vec<i32>) {
    let w = game.world();
    let before: Vec<_> = (0..w.players.len() as i32)
        .map(|i| w.players[&i].resources.wood)
        .collect();
    let mut plans = Vec::new();
    let mut orders = Vec::new();
    for seat in 0..before.len() as i32 {
        if plan(w, seat, LUMBER, false).is_some() {
            continue;
        }
        let rule = civilization_mechanics(w, seat)
            .and_then(|v| v.influence)
            .unwrap_or_else(|| panic!("no visible opening for {}", w.players[&seat].civ_id));
        let anchor = rule
            .anchors
            .iter()
            .find(|a| rule.exempt_building_def_ids.contains(&a.building_def_id))
            .expect("independent anchor");
        let id = &anchor.building_def_id;
        let site = plan(w, seat, id, false).expect("open ground for a well");
        orders.push(build(seat, id, &site));
        plans.push((seat, id.clone(), site.x, site.y));
    }
    if orders.is_empty() {
        return (0, vec![0; before.len()]);
    }
    for t in 1..=650 {
        game.step(&orders);
        orders.clear();
        let w = game.world();
        assert!(
            !w.events
                .iter()
                .any(|e| matches!(e, SimEvent::CommandRejected { .. }))
        );
        if plans.iter().all(|(seat, id, x, y)| {
            w.entities.owned().any(|e| {
                e.owner_id == *seat
                    && e.def_id == *id
                    && e.tile_x == Some(*x)
                    && e.tile_y == Some(*y)
                    && e.is_complete
            })
        }) {
            return (
                t,
                before
                    .iter()
                    .enumerate()
                    .map(|(i, v)| v - w.players[&(i as i32)].resources.wood)
                    .collect(),
            );
        }
    }
    panic!("unfinished well {plans:?}");
}

fn play(game: &mut Engine, mode: &str) -> Vec<Value> {
    let (prepared, anchor_costs) = prepare(game);
    let w = game.world();
    let mut trials = (0..w.players.len() as i32)
        .map(|seat| plan(w, seat, LUMBER, mode == "grove").expect("visible site after preparation"))
        .collect::<Vec<_>>();
    let initial_stock: i32 = trees(w).map(|(_, _, v)| v).sum();
    let mut orders: Vec<_> = trials
        .iter()
        .enumerate()
        .filter(|_| mode != "control")
        .map(|(i, t)| build(i as i32, LUMBER, t))
        .collect();
    let mut refused = 0;
    for tick in prepared + 1..=1600 {
        game.step(&orders);
        orders.clear();
        let w = game.world();
        refused += w
            .events
            .iter()
            .filter(|event| matches!(event, SimEvent::CommandRejected { .. }))
            .count();
        for (i, t) in trials.iter_mut().enumerate() {
            let seat = i as i32;
            let wood = w.players[&seat].resources.wood;
            if tick == prepared + 1 {
                t.id = w
                    .entities
                    .owned()
                    .find(|e| {
                        e.owner_id == seat
                            && e.def_id == LUMBER
                            && e.tile_x == Some(t.x)
                            && e.tile_y == Some(t.y)
                    })
                    .map(|e| e.id);
                t.price = t.initial - wood;
            }
            if t.id
                .and_then(|id| w.entities.get(id))
                .is_some_and(|e| e.is_complete)
            {
                t.completed.get_or_insert(tick);
            }
            let carriers = w
                .entities
                .owned()
                .filter(|e| {
                    e.owner_id == seat
                        && e.carry_type == Some(ResourceType::Wood)
                        && e.carry_amount > 0
                })
                .count();
            if carriers > 0 {
                t.loaded.get_or_insert(tick);
                t.carrier_ticks += carriers as u32;
            }
            // Construction rewards can raise a wallet before any resident
            // carries wood. Watch the simulation's deposit ledger instead.
            let collected = w
                .analytics
                .as_ref()
                .unwrap()
                .seat_totals(seat)
                .unwrap()
                .resources_collected
                .wood;
            if collected > t.collected && t.loaded.is_some() {
                t.delivered.get_or_insert(tick);
            }
            t.collected = collected;
        }
    }
    let w = game.world();
    let delta = initial_stock - trees(w).map(|(_, _, v)| v).sum::<i32>();
    trials
        .into_iter()
        .enumerate()
        .map(|(i, t)| {
            let end = w.players[&(i as i32)].resources.wood;
            json!({
                "seat":i,"initial":t.initial,"price":t.price,"building":t.id,
                "complete":t.completed,"end":end,"loaded":t.loaded,"firstDrop":t.delivered,
                "receipts":t.collected,"carryTicks":t.carrier_ticks,"depletedAllSeats":delta,
                "prep":prepared,"anchorWood":anchor_costs[i],
                "ordersRefusedAllSeats":refused,"mode":mode,"site":[t.x,t.y],
                "path":t.path,"treeGap":t.tree_gap,"firstWood":t.first_wood,
            })
        })
        .collect()
}

#[test]
#[ignore = "all eight civilizations pay and build on the longest surveyed Grass Sea openings"]
fn grass_sea_first_wood_is_produced_not_just_reachable() {
    check_timber(
        &[
            (2, 991321, false),
            (2, 991213, true),
            (4, 991321, false),
            (4, 991109, true),
        ],
        192,
    );
}

#[test]
#[ignore = "six independent openings per civilization, normal and mirrored resource draws"]
fn grass_sea_six_first_wood_reaches_all_six_treasuries() {
    // Farthest nearest tree in a 1000..=1099 survey in each mode, breaking ties
    // by the sum of all six radial distances. Production uses visible sites only.
    check_timber(&[(6, 1003, false), (6, 1077, true)], 192);
}

fn check_timber(cases: &[(i32, i64, bool)], expected_builds: usize) {
    single_threaded(|| {
        let content = registry();
        let catalog = catalog(PACKAGED_CATALOG).unwrap();
        let map = catalog.iter().find(|m| m.id == "grass_sea").unwrap();
        let mut failures = Vec::new();
        let mut seats_played = 0;
        for &(seats, seed, competitive) in cases {
            for id in content
                .table("civilizations")
                .unwrap()
                .iter()
                .filter_map(|v| v["id"].as_str())
            {
                for mode in ["control", "home", "grove"] {
                    let mut game = opening(&content, map, seats, seed, competitive, id);
                    let hash = game.state_hash();
                    for mut result in play(&mut game, mode) {
                        result["seed"] = seed.into();
                        result["civ"] = id.into();
                        result["seats"] = seats.into();
                        result["competitive"] = competitive.into();
                        result["openingHash"] = json!(hash);
                        println!("TIMBER {result}");
                        if mode != "control" {
                            seats_played += 1;
                            if !result["building"].is_number()
                                || !result["complete"].is_number()
                                || !result["loaded"].is_number()
                                || !result["firstDrop"].is_number()
                                || result["ordersRefusedAllSeats"] != 0
                            {
                                failures.push(result);
                            }
                        }
                    }
                }
            }
        }
        assert_eq!(seats_played, expected_builds);
        assert!(failures.is_empty(), "{failures:?}");
    });
}
