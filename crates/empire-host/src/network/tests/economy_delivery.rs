//! A real placement, barracks order and cancellation crossing a lost link.
//! Count paid effects on the published player view, not just transport receipts.
use super::*;
use crate::{
    hud::{CancelGate, HudAction, HudState},
    input::{BattlefieldContext, BuildRequest, Placement, frame::Frame},
    runner::WorldView,
};
use empire_contracts::generated::DesktopHudActionRequest;
use glam::Vec3;

fn training(view: &WorldView) -> (u32, SimCommand) {
    let barracks = view
        .player_view
        .as_ref()
        .unwrap()
        .own_entities
        .iter()
        .find(|e| e.def_id == "barracks")
        .expect("castle-age barracks");
    let card = HudState::for_frame(view, &[barracks.id], None).unwrap();
    let id = &card
        .payload()
        .actions
        .iter()
        .find(|a| a.id.starts_with("train/") && a.enabled)
        .expect("trainable soldier")
        .id;
    let request = DesktopHudActionRequest {
        action_id: id.clone(),
        slot: None,
        name: None,
    };
    let Some(HudAction::Command(order)) = card.resolve(&request, &mut CancelGate::default()) else {
        panic!("no order for enabled train card")
    };
    (barracks.id, order.clone())
}

fn build(view: &WorldView) -> SimCommand {
    let context = BattlefieldContext::default();
    let frame = Frame::new(view, &context);
    let home = view
        .player_view
        .as_ref()
        .unwrap()
        .own_entities
        .iter()
        .find(|e| e.def_id == "town_center")
        .unwrap();
    let at = Vec3::new(home.x as f32 / 1000., 0., home.y as f32 / 1000.);
    let mut ghost = Placement::default();
    ghost.start(BuildRequest::Construct("house".into()));
    for dy in -7..=7 {
        for dx in -7..=7 {
            ghost.update(
                &frame,
                Some(at + Vec3::new(dx as f32, 0., dy as f32)),
                false,
            );
            if ghost.preview.first().is_some_and(|p| p.issue.is_none()) {
                return ghost.commit(&frame, &[], false).pop().unwrap();
            }
        }
    }
    panic!("no valid house site");
}

fn ledger(host: &HostRuntime, producer: u32) -> (usize, usize, i32) {
    let frame = host.sample_view().current;
    let view = frame.player_view.as_ref().unwrap();
    let houses = view
        .own_entities
        .iter()
        .filter(|e| e.def_id == "house")
        .count();
    let queue = &view
        .own_entities
        .iter()
        .find(|e| e.id == producer)
        .unwrap()
        .production_queue;
    (houses, queue.len(), view.resources.wood)
}

#[test]
#[ignore = "requires a disposable relay and a cut-control proxy"]
fn paid_orders_across_reclaim() -> io::Result<()> {
    let endpoint = env_value("EMPIRE_257_RELAY", "ws://127.0.0.1:8787/");
    let proxy = env_value("EMPIRE_257_CUT_PROXY", "ws://127.0.0.1:8788/");
    let (a, b, _) = co_rule(&endpoint, &proxy, Shared::Recovery);
    check_local_route(&b, "direct");
    let author = b.lan_status().unwrap().you;
    let (camp, train) = training(&a.sample_view().current);
    a.submit(train.clone()).unwrap();
    wait(Duration::from_secs(6), || ledger(&b, camp).1 == 1);
    a.set_paused(true).unwrap();
    wait(Duration::from_secs(6), || {
        [&a, &b]
            .iter()
            .all(|peer| peer.lan_status().unwrap().room.paused == Some(true))
    });
    let before = ledger(&a, camp);
    assert_eq!(before, ledger(&b, camp));
    let frame = b.sample_view().current;
    let price = frame.player_view.as_ref().unwrap().resolved_defs["house"]
        .cost
        .as_ref()
        .unwrap()
        .wood;
    assert!(price > 0);
    let cancel = SimCommand::CancelTrain {
        player_id: 0,
        queued: None,
        building_id: camp,
        queue_index: 0,
    };
    let batch = [build(&frame), train, cancel];
    let issue = || {
        // Two clicks on the same lot and queue index must not affect the
        // next queue entry. Training itself intentionally remains stackable.
        for index in [0, 0, 1, 2, 2] {
            b.submit(batch[index].clone()).unwrap();
        }
    };
    issue();
    wait(Duration::from_secs(4), || {
        live(&b)["delivery"]["merged"] == 2
    });
    assert_eq!(live(&b)["delivery"]["pending"], 3);
    TcpStream::connect(env_value("EMPIRE_257_CUT_CONTROL", "127.0.0.1:8790"))?;
    wait(Duration::from_secs(20), || {
        live(&b)["delivery"]["expired"] == 3
    });
    check_local_route(&b, "relay");
    assert_eq!(ledger(&a, camp), before);
    assert_eq!(ledger(&b, camp), before);
    issue();
    wait(Duration::from_secs(4), || {
        live(&b)["delivery"]["merged"] == 4
    });
    a.set_paused(false).unwrap();
    wait(Duration::from_secs(6), || {
        live(&b)["delivery"]["confirmed"] == 3
    });
    wait(Duration::from_secs(4), || {
        ledger(&a, camp).0 == before.0 + 1
    });
    for peer in [&a, &b] {
        assert_eq!(ledger(peer, camp), (before.0 + 1, 1, before.2 - price));
    }
    let (left, right) = (tape(&a), tape(&b));
    let turns = compare(&left, &right);
    for replay in [&left, &right] {
        let orders = replay.lockstep_turns[..turns]
            .iter()
            .flat_map(|turn| &turn.commands)
            .filter(|order| order.client_id.as_deref() == Some(&author))
            .map(|order| &order.command);
        assert!(orders.eq(&batch));
    }
    println!(
        "NETWORK PASS paid orders turns={turns} houses=1 queue=1 wood={price} expired=3 merged=4"
    );
    Ok(())
}
