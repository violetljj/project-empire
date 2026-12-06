use std::sync::Arc;

use crate::{
    SimSpeed,
    blackwood::TEST_REGISTRY,
    hud::{CancelGate, HudAction, HudState},
    runner::WorldView,
    scenarios,
};
use empire_contracts::generated::{
    AgeId, DesktopHudActionRequest, DesktopHudCaptiveStatus, SimCommand,
    SimCommandRedeemCaptiveMode,
};

fn command(card: &HudState, id: &str) -> Option<SimCommand> {
    let request = DesktopHudActionRequest {
        action_id: id.into(),
        slot: None,
        name: None,
    };
    if let Some(HudAction::Command(order)) = card.resolve(&request, &mut CancelGate::default()) {
        Some(order.clone())
    } else {
        None
    }
}

fn seat_entity(frame: &WorldView, def: &str) -> u32 {
    frame
        .player_view
        .as_ref()
        .unwrap()
        .own_entities
        .iter()
        .find(|e| e.def_id == def)
        .unwrap()
        .id
}

#[test]
fn longship_hero_card_charges_available_fame_not_lifetime_earnings() {
    let (host, _) =
        scenarios::spawn("longship_raid", TEST_REGISTRY, SimSpeed::Normal, true).unwrap();
    let mut frame = (*host.sample_view().current).clone();
    let hall = seat_entity(&frame, "mead_hall");
    let rule = frame
        .local_civilization
        .as_ref()
        .unwrap()
        .mechanics
        .as_ref()
        .unwrap()
        .fame
        .as_ref()
        .unwrap()
        .clone();
    let id = format!("train/{hall}/{}", rule.hero_def_id);
    // Exercise the local projection just either side of the affordability boundary, with
    // the real hall, real hero price and all other requirements satisfied in both cases.
    Arc::make_mut(frame.player_view.as_mut().unwrap()).age = AgeId::Feudal;
    for available in [rule.hero_fame_cost - 1, rule.hero_fame_cost] {
        let fame = frame.mechanics.as_mut().unwrap().fame.as_mut().unwrap();
        fame.earned = rule.hero_fame_cost + 1;
        fame.balance = available;
        let card = HudState::for_frame(&frame, &[hall], None).unwrap();
        let state: serde_json::Value = serde_json::from_str(&card.wire()).unwrap();
        assert_eq!(state["mechanics"]["fame"]["balance"], available);
        assert!(state["mechanics"].get("veterans").is_some());
        assert!(state["mechanics"].get("captives").is_none());
        let action = card
            .payload()
            .actions
            .iter()
            .find(|act| act.id == id)
            .unwrap();
        assert!(action.label.contains(&rule.hero_fame_cost.to_string()));
        assert_eq!(
            matches!(command(&card,&id),Some(SimCommand::Train { building_id,.. }) if building_id==hall),
            available >= rule.hero_fame_cost
        );
    }
}

#[test]
fn altar_card_offers_only_its_delivered_prisoners_and_starts_the_actual_layer() {
    let (host, _) =
        scenarios::spawn("capture_altar", TEST_REGISTRY, SimSpeed::Normal, true).unwrap();
    let before = host.sample_view().current;
    let altar = seat_entity(&before, "sun_pyramid");
    let town = seat_entity(&before, "town_center");
    let card = HudState::for_frame(&before, &[altar], None).unwrap();
    let id = format!("advance/{altar}/Feudal/temple");
    assert!(command(&card, &id).is_none());
    let wire: serde_json::Value = serde_json::from_str(&card.wire()).unwrap();
    assert_eq!(wire["mechanics"]["temples"][0]["level"], 0);
    assert!(
        wire["mechanics"]["solarPhase"]["remainingTicks"]
            .as_u64()
            .unwrap()
            > 0
    );
    assert!(wire["mechanics"].get("fame").is_none());

    // The sandbox issues genuine attack orders at tick zero. Deliver, then exercise the
    // selected altar's buttons. Replays requested in the FIFO are a publication barrier.
    for _ in 0..500 {
        host.step().unwrap();
    }
    host.request_replay().unwrap().recv().unwrap();
    let held = host.sample_view().current;
    let captive = held
        .mechanics
        .as_ref()
        .unwrap()
        .captives
        .as_ref()
        .unwrap()
        .iter()
        .find(|e| e.status == DesktopHudCaptiveStatus::Held && e.building_id == Some(altar))
        .expect("ambush delivered a captive");
    let redeem = format!("redeem/{altar}/{}/resources", captive.entity_id);
    let other = HudState::for_frame(&held, &[town], None).unwrap();
    assert!(
        other
            .payload()
            .actions
            .iter()
            .all(|b| !b.id.starts_with("advance/"))
    );
    assert!(command(&other, &redeem).is_none());
    let card = HudState::for_frame(&held, &[altar], None).unwrap();
    assert!(
        matches!(command(&card,&redeem),Some(SimCommand::RedeemCaptive {entity_id,mode:SimCommandRedeemCaptiveMode::Resources,..}) if entity_id==captive.entity_id)
    );
    host.submit(command(&card, &id).expect("funded tribute with held captive"))
        .unwrap();
    host.step().unwrap();
    host.request_replay().unwrap().recv().unwrap();
    let active = host.sample_view().current;
    let card = HudState::for_frame(&active, &[altar], None).unwrap();
    assert!(command(&card, &redeem).is_none() && command(&card, &id).is_none());
    assert!(
        card.payload()
            .mechanics
            .as_ref()
            .unwrap()
            .temples
            .as_ref()
            .unwrap()[0]
            .remaining_ticks
            .is_some_and(|n| n > 0)
    );
}
