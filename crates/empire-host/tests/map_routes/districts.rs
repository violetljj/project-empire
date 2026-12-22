//! Desktop-specific interactions that a static graph can't certify. Move the
//! beasts in the fixture, not the capture meter; advance actual systems on
//! both sides of the guard radius. Mining runs use residents and workplaces,
//! never the obsolete direct-gather command for desktop villagers.
use super::{crossings::deploy, *};
use empire_contracts::generated::{RegionBlockerKind, ResourceType, SimCommand, SimEvent};
use empire_sim::economy::TileRect;
use std::collections::BTreeSet;

#[test]
fn blackwood_a_living_beast_returning_to_its_flag_cancels_progress() {
    let catalog = catalog(PACKAGED_CATALOG).unwrap();
    let map = catalog.iter().find(|m| m.id == "blackwood_pass").unwrap();
    let mut game = opening(&registry(), map, 2, 3775, false, BASE);
    let w = game.world();
    let region = w
        .map
        .territory
        .as_ref()
        .unwrap()
        .regions
        .iter()
        .filter(|r| {
            r.blockers.as_ref().is_some_and(|b| {
                !b.is_empty() && b.iter().all(|x| x.kind == RegionBlockerKind::WildBeasts)
            })
        })
        .min_by_key(|r| (r.capture_tile.x - 43).pow(2) + (r.capture_tile.y - 43).pow(2))
        .expect("a wildlife marker in the regression seed");
    let flag = region.capture_tile.clone();
    let name = region.id.clone();
    let middle = center(flag.x, flag.y);
    // The authored den may already be outside the guard radius. Identify
    // the matching *placed* beasts; don't assume they currently bar a flag.
    let guards: BTreeSet<_> = region
        .blockers
        .iter()
        .flatten()
        .flat_map(|b| b.placement_indices.iter())
        .map(|&index| {
            let p = &w.map.placements[index as usize];
            let at = center(p.tile_x, p.tile_y);
            w.entities
                .iter()
                .filter(|e| e.owner_id == p.owner_id && e.def_id == p.def_id)
                .min_by_key(|e| i64::from(e.x - at.x).pow(2) + i64::from(e.y - at.y).pow(2))
                .expect("placed beast")
                .id
        })
        .collect();
    assert!(!guards.is_empty());
    let progress = |g: &Engine| {
        g.world()
            .region_views(-1)
            .unwrap()
            .into_iter()
            .find(|r| r.id == name)
            .unwrap()
            .capture
            .unwrap()
            .progress_permille
    };
    let post = w
        .nav
        .find_nearest_walkable_tile(flag.x + 3, flag.y + 1, MASK, 2, None)
        .unwrap();
    let den = w
        .nav
        .find_nearest_walkable_tile(42, 70, MASK, 5, None)
        .unwrap();
    let put = |g: &mut Engine, t: &Vec2i| {
        let p = center(t.x, t.y);
        for &id in &guards {
            let beast = g.world_mut().entities.get_mut(id).unwrap();
            (beast.x, beast.y) = (p.x, p.y);
        }
        g.world_mut().update_fog();
    };
    let id = deploy(&mut game, 0, "spearman", flag);
    put(&mut game, &post);
    assert!(
        game.world()
            .visible_region_blockers(-1)
            .any(|id| guards.contains(&id))
    );
    for _ in 0..4 {
        game.step(&[]);
    }
    assert_eq!(progress(&game), 0);
    put(&mut game, &den);
    game.step(&[SimCommand::Stop {
        player_id: 0,
        entity_ids: vec![id],
        queued: None,
    }]);
    for _ in 0..8 {
        game.step(&[]);
    }
    let reached = progress(&game);
    assert!(reached > 0, "guard left, meter stalled: {name}, {middle:?}");
    assert!(
        !game
            .world()
            .visible_region_blockers(0)
            .any(|id| guards.contains(&id))
    );
    put(&mut game, &post);
    for _ in 0..4 {
        game.step(&[]);
    }
    assert_eq!(progress(&game), 0);
    assert!(
        game.world()
            .visible_region_blockers(-1)
            .any(|id| guards.contains(&id))
    );
    println!(
        "BEAST {}",
        json!({"seed":3775,"flag":name,"guardIds":guards,"progress":[0,reached,0]})
    );
}

/// First legal, reachable 2x2 opening next to the nearest rich deposit.
/// Do not install a workplace on the mine or under a blocked approach.
pub(super) fn place_mine(w: &World, seat: i32, rich: bool) -> (u32, Vec2i, i32) {
    let survey = Survey::paths(w, seat, Passage::Any);
    let (dist, id, x, y) = w
        .entities
        .iter()
        .filter(|e| e.def_id == if rich { "rich_gold_mine" } else { "gold_mine" })
        .filter_map(|e| {
            let x = e.x / 1000;
            let y = e.y / 1000;
            let i = survey.near(x, y, 1, 1)?;
            Some((survey.costs[i], e.id, x, y))
        })
        .min()
        .expect("reachable deposit");
    let mut sites = Vec::new();
    for j in y - 5..=y + 4 {
        for i in x - 5..=x + 4 {
            if w.nav.can_place_building(i, j, 2, 2, None)
                && let Some(a) = survey.near(i, j, 2, 2)
            {
                let radius = (2 * (x - i) - 1).pow(2) + (2 * (y - j) - 1).pow(2);
                sites.push((radius, survey.costs[a], i, j));
            }
        }
    }
    let (_, _, x, y) = sites.into_iter().min().expect("reachable mining camp");
    (id, Vec2i { x, y }, dist)
}

pub(super) fn market_site(w: &World, site: &Vec2i) -> Vec2i {
    let (x, y) = (site.x, site.y);
    for i in x - 3..=x + 2 {
        for j in y - 3..=y + 2 {
            let shares_side = (i + 3 == x || x + 2 == i) && j < y + 2 && j + 3 > y
                || (j + 3 == y || y + 2 == j) && i < x + 2 && i + 3 > x;
            if shares_side && w.nav.can_place_building(i, j, 3, 3, None) {
                return Vec2i { x: i, y: j };
            }
        }
    }
    panic!("no adjacent depot for {site:?}");
}

#[test]
fn a_rich_camp_has_to_share_an_edge_and_debits_at_loading_not_deposit() {
    single_threaded(|| {
        let content = registry();
        let atlas = catalog(PACKAGED_CATALOG).unwrap();
        let map = atlas
            .iter()
            .find(|m| m.id == "golden_basin_highlands")
            .unwrap();
        let mut game = opening(&content, map, 2, PAIRS[0], false, BASE);
        let (id, site, _) = place_mine(game.world(), 0, true);
        let plan = game
            .world()
            .residents
            .as_ref()
            .unwrap()
            .player_view(0)
            .extraction["mining_camp"];
        let rect = TileRect {
            x: site.x,
            y: site.y,
            width: 2,
            height: 2,
        };
        let mut fogged = game.world().host_player_view(0).unwrap();
        let camp = deploy(&mut game, 0, "mining_camp", site.clone());
        game.world_mut().update_fog();
        let seat = game.world().host_player_view(0).unwrap();
        let visible = plan
            .visible(&seat, rect)
            .expect("rich ore bordering the completed site");
        assert_eq!(
            (visible.id, visible.rate_pct, visible.remaining),
            (id, 180, 5400)
        );
        let ore = seat
            .discovered_resources
            .iter()
            .find(|e| e.id == id)
            .unwrap();
        let (x, y) = (ore.x / 1000, ore.y / 1000);
        assert!(!fogged.is_visible(x, y));
        fogged.discovered_resources.push(ore.clone());
        assert!(plan.visible(&fogged, rect).is_none());
        let mut one = seat.clone();
        one.discovered_resources.retain(|e| e.id == id);
        assert!(
            plan.visible(
                &one,
                TileRect {
                    x: x + 1,
                    y: y + 1,
                    ..rect
                }
            )
            .is_none()
        );
        let mut rest = 0;
        let batch: Vec<_> = (0..5)
            .map(|_| {
                let (amount, r) = plan.batch(visible, rest);
                rest = r;
                amount
            })
            .collect();
        assert_eq!(batch, [14, 14, 15, 14, 15]);
        let before = game.world().players[&0].resources.gold;
        game.world_mut()
            .entities
            .get_mut(id)
            .unwrap()
            .resource_remaining = Some(17);
        game.step(&[SimCommand::SetWorkerSlots {
            player_id: 0,
            building_id: camp,
            slots: 1,
            queued: None,
        }]);
        let stock = |g: &Engine| {
            g.world()
                .entities
                .get(id)
                .and_then(|e| e.resource_remaining)
                .unwrap_or(0)
        };
        for _ in 0..1200 {
            game.step(&[]);
            if stock(&game) < 17 {
                break;
            }
        }
        assert_eq!(stock(&game), 3);
        assert_eq!(game.world().players[&0].resources.gold, before);
        // A neighbouring second vein never amplifies the first one. Let
        // this worker finish the last three units at the original vein,
        // then observe exactly one 14-unit load on the new deposit.
        let mut extra =
            Engine::from_save(Arc::clone(&content), game.capture_save().unwrap()).unwrap();
        let next = [
            (-1, 0),
            (-1, 1),
            (2, 0),
            (2, 1),
            (0, -1),
            (1, -1),
            (0, 2),
            (1, 2),
        ]
        .into_iter()
        .map(|(x, y)| Vec2i {
            x: rect.x + x,
            y: rect.y + y,
        })
        .find(|p| extra.world().nav.can_place_building(p.x, p.y, 1, 1, None))
        .unwrap();
        let next_id = deploy(&mut extra, -1, "rich_gold_mine", next);
        let market = market_site(extra.world(), &site);
        deploy(&mut extra, 0, "market", market);
        extra.world_mut().update_fog();
        let seen = |g: &Engine| {
            plan.visible(&g.world().host_player_view(0).unwrap(), rect)
                .unwrap()
        };
        assert_eq!(seen(&extra).id, id);
        let mut switched = false;
        for _ in 0..6000 {
            extra.step(&[]);
            let remaining = extra
                .world()
                .entities
                .get(next_id)
                .unwrap()
                .resource_remaining
                .unwrap();
            if stock(&extra) == 0 && !switched {
                switched = true;
                assert_eq!(remaining, 5400);
                assert_eq!(seen(&extra).id, next_id);
            }
            if remaining < 5400 {
                assert_eq!(remaining, 5386);
                break;
            }
        }
        assert!(switched);
        assert_eq!(seen(&extra).remaining, 5386);
        let save = game.capture_save().unwrap();
        let mut resumed = Engine::from_save(content, save).unwrap();
        assert_eq!(game.state_hash(), resumed.state_hash());
        for _ in 0..2450 {
            game.step(&[]);
            resumed.step(&[]);
        }
        assert_eq!(game.state_hash(), resumed.state_hash());
        assert_eq!(stock(&game), 0);
        assert!(game.world().players[&0].resources.gold >= before + 17);
        assert!(
            plan.visible(&game.world().host_player_view(0).unwrap(), rect)
                .is_none()
        );
    });
}

#[test]
#[ignore = "fixed camp start, measured extraction vs an early raid; run with --nocapture"]
fn basin_both_banks_do_the_workers_reach_the_loaded_mine() {
    single_threaded(|| {
        let content = registry();
        let atlas = catalog(PACKAGED_CATALOG).unwrap();
        let map = atlas
            .iter()
            .find(|m| m.id == "golden_basin_highlands")
            .unwrap();
        for seed in PAIRS {
            for seat in 0..2 {
                for (mode, raid) in [
                    ("control", false),
                    ("local", false),
                    ("rich", false),
                    ("rich", true),
                    ("local_market", false),
                    ("rich_market", false),
                    ("rich_market", true),
                ] {
                    let mut game = opening(&content, map, 2, seed, false, BASE);
                    let (deposit, site, access) =
                        place_mine(game.world(), seat, mode.starts_with("rich"));
                    let camp = if mode == "control" {
                        0
                    } else {
                        deploy(&mut game, seat, "mining_camp", site.clone())
                    };
                    if mode.ends_with("_market") {
                        let market = market_site(game.world(), &site);
                        deploy(&mut game, seat, "market", market);
                    }
                    let gold = |g: &Engine| {
                        g.world()
                            .entities
                            .get(deposit)
                            .and_then(|e| e.resource_remaining)
                            .unwrap_or(0)
                    };
                    let initial = gold(&game);
                    let mut first = None;
                    let mut transported = 0;
                    let mut rejected = 0;
                    let mut loads = 0;
                    let mut prior = BTreeSet::new();
                    let mut first_batch = None;
                    let mut first_deposit = None;
                    let start = game.world().players[&seat].resources.gold;
                    for tick in 0..4400 {
                        let mut command = Vec::new();
                        if tick == 1800 && raid {
                            let w = game.world();
                            let staging = w
                                .nav
                                .find_nearest_walkable_tile(
                                    site.x - 3,
                                    site.y + 3,
                                    MASK,
                                    8,
                                    Some(w.players[&(1 - seat)].team),
                                )
                                .unwrap();
                            let rider = deploy(&mut game, 1 - seat, "knight", staging);
                            game.world_mut().update_fog();
                            command.push(SimCommand::AttackTarget {
                                player_id: 1 - seat,
                                entity_ids: vec![rider],
                                target_entity_id: camp,
                                queued: None,
                            });
                        }
                        game.step(&command);
                        let w = game.world();
                        if first.is_none() && gold(&game) < initial {
                            first = Some(tick + 1);
                        }
                        rejected += w
                            .events
                            .iter()
                            .filter(|e| matches!(e, SimEvent::CommandRejected { .. }))
                            .count();
                        let mut now = BTreeSet::new();
                        for e in w.entities.iter().filter(|e| {
                            e.owner_id == seat
                                && e.carry_amount > 0
                                && e.carry_type == Some(ResourceType::Gold)
                                && e.def_id == "villager"
                        }) {
                            if !prior.contains(&e.id) {
                                loads += e.carry_amount;
                                first_batch.get_or_insert(tick + 1);
                            }
                            now.insert(e.id);
                        }
                        if w.players[&seat].resources.gold > start {
                            first_deposit.get_or_insert(tick + 1);
                        }
                        transported += now.len();
                        prior = now;
                    }
                    let w = game.world();
                    let hp = w.entities.get(camp).map_or(0, |e| e.hp.max(0));
                    println!(
                        "BASIN {}",
                        json!({"seed":seed,"seat":seat,"site":site,"distance":access,"raid":raid,"mode":mode,"mine":deposit,
                "firstExtract":first,"extracted":initial-gold(&game),"haulingPersonTicks":transported,
                "loaded":loads,"firstBatch":first_batch,"firstDeposit":first_deposit,
                "treasuryDelta":w.players[&seat].resources.gold-start,"campHp":hp,"rejected":rejected})
                    );
                    assert_eq!(rejected, 0);
                }
            }
        }
    });
}
