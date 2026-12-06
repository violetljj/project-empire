use crate::{
    SimSpeed,
    blackwood::TEST_REGISTRY,
    hud::{CancelGate, HudAction, HudState},
    scenarios,
};
use empire_contracts::generated::{DesktopHudActionRequest, SimCommand};

#[test]
fn district_card_publishes_a_real_order_and_its_local_boundary() {
    let (host, _) =
        scenarios::spawn("cistern_walls", TEST_REGISTRY, SimSpeed::Normal, true).unwrap();
    let frame = host.sample_view().current;
    let rules = frame
        .local_civilization
        .as_ref()
        .unwrap()
        .mechanics
        .as_ref()
        .unwrap();
    let data = frame.mechanics.as_ref().unwrap();
    let district = &data.districts.as_ref().unwrap()[0];
    assert_eq!(
        district.radius_tiles,
        rules.district.as_ref().unwrap().radius_tiles
    );
    let state = HudState::for_frame(&frame, &[district.entity_id], None).unwrap();
    let payload = state.payload().mechanics.as_ref().unwrap();
    assert!(payload.fortification_tier.is_some() && payload.subvert.is_some());
    let id = format!("district/{}", district.entity_id);
    let action = state.payload().actions.iter().find(|a| a.id == id).unwrap();
    assert_eq!(action.cost.as_ref(), Some(&district.cost));
    if action.enabled {
        let request = DesktopHudActionRequest {
            action_id: id,
            slot: None,
            name: None,
        };
        assert!(
            matches!(state.resolve(&request, &mut CancelGate::default()),
            Some(HudAction::Command(SimCommand::LevyDistrict { building_id, .. }))
                if *building_id == district.entity_id)
        );
    }
}

#[test]
fn forge_frame_distinguishes_empty_stock_from_a_civilization_without_a_chain() {
    let (host, _) = scenarios::spawn("forge_line", TEST_REGISTRY, SimSpeed::Normal, true).unwrap();
    let frame = host.sample_view().current;
    let state = HudState::for_frame(&frame, &[], None).unwrap();
    let payload = state.payload().mechanics.as_ref().unwrap();
    let chain = payload.chain.as_ref().unwrap();
    assert!(!chain.foundries.is_empty());
    assert!(payload.rails.is_some() && payload.refits.is_some() && payload.patents.is_some());
    assert!(payload.subvert.is_none() && payload.districts.is_none());
}
