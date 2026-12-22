//! One late-start tactical branch, four orders. Leave terrain, flag capture,
//! stance, pursuit, visibility and damage to the normal desktop simulation.
use super::{crossings::deploy, *};
use empire_contracts::generated::{CombatStance, SimCommand, SimEvent};

fn aim(player_id: i32, ids: &[u32], x: i32, y: i32) -> SimCommand {
    SimCommand::Move {
        player_id,
        entity_ids: ids.into(),
        queued: None,
        target: center(x, y),
        line_end: None,
        facing_milli_deg: None,
        formation: None,
    }
}

fn strike(ids: &[u32], target: u32) -> SimCommand {
    SimCommand::AttackTarget {
        player_id: 0,
        entity_ids: ids.into(),
        queued: None,
        target_entity_id: target,
    }
}

/// A picket occupies the southern approach, not the flag. An unescorted
/// trade cart is crossing behind it; this is not a paying trade contract.
fn branch(game: &mut Engine, plan: &str) -> Value {
    let w = game.world();
    let flag = w
        .map
        .territory
        .as_ref()
        .unwrap()
        .regions
        .iter()
        .min_by_key(|r| {
            (r.capture_tile.x - w.map.width / 2).pow(2)
                + (r.capture_tile.y - w.map.height / 2).pow(2)
        })
        .unwrap();
    let name = flag.name.clone();
    let tile = flag.capture_tile.clone();
    let (x, y) = (tile.x, tile.y);
    let positions = |dx, dy| {
        w.nav
            .find_nearest_walkable_tile(x + dx, y + dy, MASK, 4, None)
            .expect("near marker")
    };
    let ours: Vec<_> = (-1..=1).map(|dx| positions(dx, 11)).collect();
    let theirs: Vec<_> = (-3..=3).map(|dx| positions(dx, 6)).collect();
    let convoy = positions(5, 11);
    // This is a previously cleared junction. Use a common setup in all four
    // branches and keep the opposing military intact.
    let sentries: Vec<_> = w.visible_region_blockers(-1).collect();
    for id in sentries {
        game.world_mut().kill_entity(id);
    }
    let ours: Vec<_> = ours
        .into_iter()
        .map(|p| deploy(game, 0, "knight", p))
        .collect();
    let theirs: Vec<_> = theirs
        .into_iter()
        .map(|p| deploy(game, 1, "spearman", p))
        .collect();
    let cart = deploy(game, 1, "trade_cart", convoy);
    game.world_mut().update_fog();
    let mut orders = vec![
        SimCommand::SetStance {
            player_id: 1,
            entity_ids: theirs.clone(),
            queued: None,
            stance: CombatStance::StandGround,
        },
        aim(1, &[cart], x + 15, y + 9),
    ];
    match plan {
        "charge" => orders.push(strike(&ours, theirs[3])),
        "screen" => {
            orders.push(strike(&ours[1..2], theirs[3]));
            orders.push(aim(0, &[ours[0], ours[2]], x, y + 19));
        }
        "intercept" => orders.push(strike(&ours, cart)),
        "flank" => orders.push(aim(0, &ours, x - 7, y + 6)),
        _ => unreachable!(),
    }
    let held = |w: &World| {
        w.region_views(-1)
            .unwrap()
            .into_iter()
            .find(|r| r.name == name)
            .unwrap()
            .controller_player_id
            == Some(0)
    };
    let hp = |w: &World, id| w.entities.get(id).map_or(0, |e| e.hp.max(0));
    let squad = |w: &World, ids: &[u32]| ids.iter().map(|&id| hp(w, id)).sum::<i32>();
    let own_start = squad(game.world(), &ours);
    let their_start = squad(game.world(), &theirs);
    let cart_start = hp(game.world(), cart);
    let mut capture = None;
    let mut casualties = None;
    let mut defects = 0;
    for tick in 1..=600 {
        if tick == 120 && plan == "flank" {
            orders.push(aim(0, &ours, x - 8, y - 2));
        }
        if tick == 235 && plan == "flank" {
            orders.push(SimCommand::SetStance {
                player_id: 0,
                entity_ids: ours.clone(),
                queued: None,
                stance: CombatStance::StandGround,
            });
            orders.push(aim(0, &ours, x, y));
        }
        game.step(&orders);
        orders.clear();
        let w = game.world();
        defects += w
            .events
            .iter()
            .filter(|e| matches!(e, SimEvent::CommandRejected { .. }))
            .count();
        if casualties.is_none() && squad(w, &ours) < own_start {
            casualties = Some(tick);
        }
        if capture.is_none() && held(w) {
            capture = Some(tick);
        }
    }
    let w = game.world();
    let traces: Vec<_> = ours
        .iter()
        .filter_map(|&id| {
            let e = w.entities.get(id)?;
            Some((id, e.x, e.y, e.hp))
        })
        .collect();
    json!({"plan":plan,"flag":name,"tile":tile,"duration":600,"ours":ours,"theirs":theirs,"cart":cart,
        "firstLoss":casualties,"lost":own_start-squad(w,&ours),"remaining":squad(w,&ours),"traces":traces,
        "theirLoss":their_start-squad(w,&theirs),"cartLoss":cart_start-hp(w,cart),"cartAlive":hp(w,cart)>0,
        "capturedAt":capture,"hold":held(w),"rejected":defects})
}

#[test]
#[ignore = "four tactical branches per seed; no autonomous AI"]
fn weaker_force_can_change_the_fight_instead_of_buying_a_larger_one() {
    single_threaded(|| {
        let content = registry();
        let atlas = catalog(PACKAGED_CATALOG).unwrap();
        let map = atlas.iter().find(|m| m.id == "grass_sea").unwrap();
        let mut defects = Vec::new();
        for seed in PAIRS {
            for plan in ["charge", "screen", "intercept", "flank"] {
                let mut game = opening(&content, map, 2, seed, false, BASE);
                let mut result = branch(&mut game, plan);
                result["seed"] = seed.into();
                println!("TACTIC {result}");
                if result["rejected"] != 0 {
                    defects.push((seed, plan));
                }
            }
        }
        assert!(defects.is_empty(), "rejected {defects:?}");
    });
}

/// Use only the actual trade account, never total wallet changes from taxes.
fn caravan_receipts(w: &World) -> i64 {
    w.analytics
        .as_ref()
        .and_then(|a| a.treasury(1))
        .map_or(0, |t| t.caravans.gold)
}

fn market_site(w: &World, x: i32, y: i32, side: i32) -> Vec2i {
    let (_, i, j) = (x - 4..=x + 4)
        .flat_map(|i| (y - 4..=y + 4).map(move |j| (i, j)))
        .filter(|&(i, j)| w.nav.can_place_building(i, j, side, side, None))
        .map(|(i, j)| ((i - x).pow(2) + (j - y).pow(2), i, j))
        .min()
        .expect("space for the market");
    Vec2i { x: i, y: j }
}

/// Place one neutral post and one legal market. Run the economy until the
/// same vehicle has credited the seller, driven back and loaded again.
fn road(game: &mut Engine) -> u32 {
    let sentries: Vec<_> = game.world().visible_region_blockers(-1).collect();
    for id in sentries {
        game.world_mut().kill_entity(id);
    }
    let w = game.world();
    let (x, y) = (w.map.width / 2, w.map.height / 2);
    let post = market_site(w, x + 4, y + 4, 2);
    let seller = deploy(game, -1, "neutral_market", post.clone());
    let approach = game
        .world()
        .nav
        .find_nearest_walkable_tile(post.x + 2, post.y, MASK, 3, None)
        .expect("post approach");
    let home = market_site(game.world(), x + 25, y + 4, 3);
    deploy(game, 1, "market", home);
    let cart = deploy(game, 1, "trade_cart", approach);
    game.world_mut().update_fog();
    game.step(&[SimCommand::Trade {
        player_id: 1,
        entity_ids: vec![cart],
        target_market_id: seller as i32,
        queued: None,
    }]);
    for _ in 0..2200 {
        let w = game.world();
        assert!(
            !w.events
                .iter()
                .any(|e| matches!(e, SimEvent::CommandRejected { .. })),
            "trade rejected"
        );
        if caravan_receipts(w) > 0 && w.entities.get(cart).unwrap().trade_gold_carried > 0 {
            return cart;
        }
        game.step(&[]);
    }
    panic!("cart {cart} never completed its first return and next loading");
}

/// The stronger side guards the central approach while its loaded cart
/// returns to market. Pursuing it should not also count as taking ground.
fn crossroads(game: &mut Engine, plan: &str) -> Value {
    let cart = road(game);
    let w = game.world();
    let loaded = w.entities.get(cart).unwrap();
    let paid = caravan_receipts(w);
    let cargo = loaded.trade_gold_carried;
    let (x, y) = (loaded.x / 1000 + 3, loaded.y / 1000 + 1);
    let nearest = |dx, dy| {
        w.nav
            .find_nearest_walkable_tile(x + dx, y + dy, MASK, 4, None)
            .expect("clear staging area")
    };
    let riders: Vec<_> = (-1..=1).map(|i| nearest(i, 0)).collect();
    let pikes: Vec<_> = (-3..=3).map(|i| nearest(i, -5)).collect();
    let flag = w
        .region_views(-1)
        .unwrap()
        .into_iter()
        .filter(|r| {
            // Pick an actually separate objective: not a flag our picket
            // can already capture just by waiting at the crossroads.
            r.controller_player_id.is_none() && r.capture_tile.x < x - 9 && r.capture_tile.y > y
        })
        .min_by_key(|r| (r.capture_tile.x - x).pow(2) + (r.capture_tile.y - y).pow(2))
        .expect("neutral flag outside the engagement");
    let ours: Vec<_> = riders
        .into_iter()
        .map(|p| deploy(game, 0, "knight", p))
        .collect();
    let theirs: Vec<_> = pikes
        .into_iter()
        .map(|p| deploy(game, 1, "spearman", p))
        .collect();
    game.world_mut().update_fog();
    let setup = game.state_hash();
    let mut orders = vec![SimCommand::SetStance {
        player_id: 1,
        entity_ids: theirs.clone(),
        queued: None,
        stance: CombatStance::StandGround,
    }];
    match plan {
        "charge" => orders.push(strike(&ours, theirs[3])),
        "screen" => {
            orders.push(strike(&ours[1..2], theirs[3]));
            orders.push(aim(0, &[ours[0], ours[2]], x, y + 9));
        }
        "intercept" => orders.push(strike(&ours, cart)),
        "exchange" => orders.push(aim(0, &ours, flag.capture_tile.x, flag.capture_tile.y)),
        _ => unreachable!(),
    }
    let hp = |w: &World, id| w.entities.get(id).map_or(0, |e| e.hp.max(0));
    let squad = |w: &World, ids: &[u32]| ids.iter().map(|&id| hp(w, id)).sum::<i32>();
    let held = |w: &World| {
        w.region_views(-1)
            .unwrap()
            .iter()
            .any(|r| r.id == flag.id && r.controller_player_id == Some(0))
    };
    let initial = squad(game.world(), &ours);
    let opposing = squad(game.world(), &theirs);
    let mut gain = None;
    let mut loss = None;
    let mut defects = 0;
    for tick in 1..=960 {
        game.step(&orders);
        orders.clear();
        let w = game.world();
        defects += w
            .events
            .iter()
            .filter(|e| matches!(e, SimEvent::CommandRejected { .. }))
            .count();
        if gain.is_none() && held(w) {
            gain = Some(tick);
        }
        if loss.is_none() && hp(w, cart) == 0 {
            loss = Some(tick);
        }
    }
    let w = game.world();
    json!({"plan":plan,"setup":setup,"flag":flag.name,"previouslyPaid":paid,"cargo":cargo,
      "credited":caravan_receipts(w)-paid,"cartLostAt":loss,"capturedAt":gain,"flagHeld":held(w),
      "survivors":ours.iter().filter(|&&id|hp(w,id)>0).count(),"damageTaken":initial-squad(w,&ours),
      "damageDealt":opposing-squad(w,&theirs),"rejected":defects})
}

#[test]
#[ignore = "four tactics against a loaded caravan, three seeded crossings; run with --nocapture"]
fn an_interception_costs_a_paid_trip_while_a_flag_exchange_takes_ground() {
    single_threaded(|| {
        let content = registry();
        let atlas = catalog(PACKAGED_CATALOG).unwrap();
        let map = atlas.iter().find(|m| m.id == "grass_sea").unwrap();
        let mut failures = Vec::new();
        for seed in PAIRS {
            let mut setup = None;
            for plan in ["charge", "screen", "intercept", "exchange"] {
                let mut game = opening(&content, map, 2, seed, false, BASE);
                let mut result = crossroads(&mut game, plan);
                result["seed"] = seed.into();
                println!("CONVOY {result}");
                assert_eq!(
                    setup.get_or_insert_with(|| result["setup"].clone()),
                    &result["setup"]
                );
                let delivered = result["credited"].as_i64().unwrap();
                let destroyed = result["cartLostAt"].as_u64().is_some();
                if result["rejected"] != 0
                    || match plan {
                        "intercept" => !destroyed || delivered != 0 || result["flagHeld"] != false,
                        "exchange" => destroyed || delivered <= 0 || result["flagHeld"] != true,
                        _ => false,
                    }
                {
                    failures.push((seed, plan));
                }
            }
        }
        assert!(failures.is_empty(), "check tactics: {failures:?}");
    });
}
