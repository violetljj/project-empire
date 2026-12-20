use super::*;
use crate::hud::HudState;
use empire_contracts::generated::{DesktopDelegation, SimCommandSetDelegationModule};

#[test]
#[ignore = "requires the LAN relay on the configured loopback port"]
fn shared_military_delegation() {
    let endpoint = env_value("EMPIRE_257_RELAY", "ws://127.0.0.1:8787/");
    let (a, b, map) = co_rule(&endpoint, &endpoint, Shared::Deputy);
    let delegation = |host: &HostRuntime| {
        let frame = host.sample_view().current;
        HudState::for_frame(&frame, &[], None)
            .expect("local seat HUD")
            .payload()
            .delegation
            .clone()
            .expect("desktop rules active")
    };
    let military = |enabled| DesktopDelegation {
        military: enabled,
        economy: false,
        diplomacy: false,
    };
    assert_eq!(delegation(&a), military(false));
    assert_eq!(delegation(&b), military(false));
    // A scout already within 5.5 tiles of the town is on station. Give the
    // deputy a real assignment by marching the scout away before handing over.
    let unit = scout(&map);
    let [x, y, _] = unit.position;
    let position = |host: &HostRuntime| {
        let frame = host.sample_view().current;
        frame
            .entities
            .iter()
            .find(|actor| actor.id == unit.id)
            .unwrap()
            .x
    };
    a.submit(move_to(unit, Vec2i { x: x + 10_000, y })).unwrap();
    wait(Duration::from_secs(18), || {
        position(&a).min(position(&b)) > x + 7_000
    });
    let toggle = |delegated| SimCommand::SetDelegation {
        player_id: 0,
        queued: None,
        module: SimCommandSetDelegationModule::Military,
        delegated,
    };
    a.submit(toggle(true)).unwrap();
    wait(Duration::from_secs(8), || {
        delegation(&a) == military(true) && delegation(&b) == military(true)
    });
    let away = position(&a).min(position(&b));
    wait(Duration::from_secs(8), || {
        position(&a).max(position(&b)) < away - 500
    });
    b.submit(toggle(false)).unwrap();
    wait(Duration::from_secs(8), || {
        delegation(&a) == military(false) && delegation(&b) == military(false)
    });
    let returned = b
        .sample_view()
        .current
        .tick
        .max(a.sample_view().current.tick);
    wait(Duration::from_secs(8), || {
        a.sample_view()
            .current
            .tick
            .min(b.sample_view().current.tick)
            >= returned + 32
    });

    let (left, right) = (tape(&a), tape(&b));
    let turns = compare(&left, &right);
    let authors: Vec<_> = left
        .lockstep_turns
        .iter()
        .flat_map(|turn| &turn.commands)
        .filter_map(|order| order.client_id.clone())
        .collect();
    assert_eq!(
        authors,
        [
            a.lan_status().unwrap().you,
            a.lan_status().unwrap().you,
            b.lan_status().unwrap().you
        ]
    );
    let seat_orders: Vec<_> = left
        .replay
        .command_log
        .iter()
        .flat_map(|batch| {
            batch
                .commands
                .iter()
                .filter(|command| command.player_id() == 0)
                .map(|command| (batch.tick, command))
        })
        .collect();
    let toggles: Vec<_> = seat_orders
        .iter()
        .filter_map(|&(tick, order)| {
            matches!(order, SimCommand::SetDelegation { .. }).then_some(tick)
        })
        .collect();
    assert_eq!(toggles.len(), 2);
    assert!(seat_orders.iter().any(|&(tick, order)| tick > toggles[0]
        && tick < toggles[1]
        && matches!(order, SimCommand::Move { entity_ids, .. } if entity_ids.contains(&unit.id))));
    assert!(seat_orders.iter().any(|&(tick, order)| tick > toggles[1]
        && matches!(order, SimCommand::Stop { entity_ids, .. } if entity_ids.contains(&unit.id))));
    assert!(
        seat_orders.iter().all(|(tick, _)| *tick < returned),
        "no seat orders after the handback"
    );
    println!(
        "TASK257 PASS delegation both HUDs toggled, standing orders released by tick {returned}, {turns} matching turns"
    );
}
