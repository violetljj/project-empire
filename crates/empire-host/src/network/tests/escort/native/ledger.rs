//! Counterfactuals for the private convoy exercise, not a new game mechanic.
//! Replay the actual six inputs, branching only at the last common decision.
//! Do not export the original recording (it carries player identities).
use super::*;
use empire_contracts::generated::ResourceType;
use empire_sim::{
    content::ContentRegistry,
    engine::{Engine, open_replay, play_replay},
};
use std::sync::Arc;

fn gold(game: &Engine) -> i32 {
    game.world().players[&0].resources.gold
}

fn report(game: &Engine, route: &Stalled) -> Value {
    let w = game.world();
    let cart = w.entities.get(route.cart).unwrap();
    let escort = w.entities.get(route.guard).unwrap();
    let paid = w
        .analytics
        .as_ref()
        .unwrap()
        .treasury(0)
        .and_then(|t| t.last_trip);
    json!({
        "tick":w.tick, "world":game.state_hash(), "gold":gold(game),
        "cart":[cart.x,cart.y], "escort":[escort.x,escort.y],
        "assigned":escort.guard_target_id == Some(route.cart), "payment":paid,
    })
}

/// The caller has checked both authors, all targets and the exact guest
/// orders. Rebuild the session, not a designed substitute.
pub(super) fn compare_wallets(
    primary: &HostRuntime,
    tape: &LanReplay,
    route: &Stalled,
    receipt: &Value,
    arrival: u32,
) -> Value {
    let registry = Arc::new(ContentRegistry::from_json(TEST_REGISTRY).unwrap());
    let source = primary.sample_view().current;
    let map = source.native_map.as_deref().unwrap().clone();
    let doc = &tape.replay;
    let mut exact = open_replay(registry.clone(), map, doc).unwrap();
    exact.install_gameplay_systems();

    let events: Vec<_> = doc
        .command_log
        .iter()
        .flat_map(|row| row.commands.iter().map(move |cmd| (row.tick, cmd)))
        .collect();
    let wire = tape.lockstep_turns.iter().flat_map(|turn| {
        turn.commands
            .iter()
            .map(move |entry| (turn.start_tick, &entry.command))
    });
    assert_eq!(events.len(), 6);
    assert!(events.iter().copied().eq(wire));
    let guard_tick = events[4].0;
    let trade_tick = events[5].0;
    let unload = receipt["tick"].as_u64().unwrap() as u32;
    let end = doc.final_tick.unwrap();
    assert!(route.stop_tick < guard_tick && guard_tick < trade_tick && trade_tick < arrival);
    assert!(arrival < unload && unload < end);
    play_replay(&mut exact, doc, guard_tick).unwrap();
    let mut no_guard = Engine::from_save(registry.clone(), exact.capture_save().unwrap()).unwrap();
    let mut no_trade = Engine::from_save(registry, exact.capture_save().unwrap()).unwrap();
    let opening = report(&exact, route);
    assert_eq!(opening, report(&no_guard, route));
    assert_eq!(opening, report(&no_trade, route));
    assert!(opening["payment"].is_null());
    assert_eq!(opening["assigned"], false);
    assert_eq!(opening["cart"], json!([route.halted.x, route.halted.y]));

    let mut deposit = None;
    let mut at_post = None;
    for tick in guard_tick..end {
        let batch = if tick == guard_tick {
            std::slice::from_ref(events[4].1)
        } else if tick == trade_tick {
            std::slice::from_ref(events[5].1)
        } else {
            &[]
        };
        let before = [gold(&exact), gold(&no_trade)];
        exact.step(batch);
        no_guard.step(if tick == guard_tick { &[] } else { batch });
        no_trade.step(if tick == trade_tick { &[] } else { batch });
        if tick == unload {
            let after = [gold(&exact), gold(&no_trade)];
            // The same city may also collect unrelated tax on this tick.
            assert_eq!(
                i64::from(after[0] - before[0]) - i64::from(after[1] - before[1]),
                receipt["amount"].as_i64().unwrap()
            );
            deposit =
                Some(json!({"withTrade":[before[0],after[0]],"noTrade":[before[1],after[1]]}));
        }
        if exact.world().tick == arrival {
            at_post = Some(report(&exact, route));
        }
    }
    assert_eq!(Some(exact.state_hash()), tape.final_world_hash);
    let actual = report(&exact, route);
    let unaided = report(&no_guard, route);
    let stalled = report(&no_trade, route);
    let payment = exact
        .world()
        .analytics
        .as_ref()
        .unwrap()
        .treasury(0)
        .unwrap()
        .last_trip
        .unwrap();
    assert_eq!(payment.resource, ResourceType::Gold);
    assert_eq!(payment.tick, unload);
    assert_eq!(payment.cart, route.cart);
    assert_eq!(payment.home, route.home);
    assert_eq!(actual["payment"]["amount"], receipt["amount"]);
    assert!(stalled["payment"].is_null());
    assert_eq!(stalled["cart"], opening["cart"]);
    assert_eq!(
        no_trade.world().entities.get(route.cart).unwrap().action,
        Action::Idle
    );
    assert_eq!(unaided["assigned"], false);
    assert_eq!(stalled["assigned"], true);
    json!({"guardTick":guard_tick,"tradeTick":trade_tick,"opening":opening,
        "actual":actual, "withoutGuard":unaided, "withoutTrade":stalled,
        "atPost":at_post.unwrap(), "deposit":deposit.unwrap()})
}
