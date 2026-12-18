use super::*;
use crate::{
    desktop_ai::economy::{
        signature_tests::{opening_with_rival, place_for},
        town,
    },
    engine::PlayerView,
};
use empire_contracts::generated::AdvancingAge;

fn raid(view: &PlayerView) -> Option<SimCommand> {
    raiding(
        &Sites::observe(view, view.desktop_city.as_ref().unwrap()),
        town(view).unwrap(),
        false,
    )
}

#[test]
fn late_plunder_only_borrows_one_free_company_for_the_actual_next_bill() {
    let mut engine = opening_with_rival("plunder", true);
    let player = engine.world_mut().players.get_mut(&0).unwrap();
    player.age = AgeId::Castle;
    player.diplomacy.insert(1, DiplomaticStance::Enemy);
    let first = place_for(&mut engine, "scout_cavalry", 0, 13, 8);
    let mate = place_for(&mut engine, "scout_cavalry", 0, 13, 9);
    let further = place_for(&mut engine, "scout_cavalry", 0, 10, 6);
    let farm = place_for(&mut engine, "farm", 1, 16, 8);
    engine.world_mut().update_fog();
    let mut view = engine.world().desktop_player_view(0).unwrap();
    for rider in view
        .own_entities
        .iter_mut()
        .filter(|e| [first, mate, further].contains(&e.id))
    {
        rider.regiment_id = (rider.id != further).then_some(1);
        rider.action = EntityActionState::Idle;
        rider.stance = CombatStance::Defensive;
    }
    assert!(matches!(
        raid(&view),
        Some(SimCommand::AttackTarget { entity_ids, target_entity_id, .. })
            if entity_ids == [first, mate] && target_entity_id == farm
    ));
    // One guard order reserves both riders, not merely the addressed member.
    view.own_entities
        .iter_mut()
        .find(|e| e.id == mate)
        .unwrap()
        .guard_target_id = Some(first);
    assert!(matches!(
        raid(&view),
        Some(SimCommand::AttackTarget { entity_ids, .. }) if entity_ids == [further]
    ));
    view.other_players[0].has_truce = true;
    assert!(raid(&view).is_none());
    view.other_players[0].has_truce = false;
    let city = view.desktop_city.as_mut().unwrap();
    let prices = &city.plunder_gap().unwrap().age_costs;
    let due = prices
        .iter()
        .find(|c| c.target_age == AdvancingAge::Imperial)
        .unwrap()
        .plunder;
    let hud = city.mechanics.as_mut().unwrap();
    hud.plunder_balance = due;
    assert!(city.plunder_gap().is_none());
    assert!(raid(&view).is_none());
}
