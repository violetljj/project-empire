use super::*;
use empire_contracts::generated::{EntityActionState, ResourceType, Vec2i};

#[test]
fn a_loaded_wood_queue_without_a_market_can_release_builders_and_finish_their_foundation() {
    let mut engine = opening("rail");
    let carrier = place_for(&mut engine, "villager", 0, 14, 14);
    let builder = place_for(&mut engine, "villager", 0, 15, 14);
    let helper = place_for(&mut engine, "villager", 0, 20, 14);
    let foundation = place_for(&mut engine, "house", 0, 19, 16);
    let world = engine.world_mut();
    world.entities.get_mut(foundation).unwrap().is_complete = false;
    let hauling = world.entities.get_mut(carrier).unwrap();
    hauling.action = EntityActionState::Moving;
    hauling.carry_type = Some(ResourceType::Wood);
    hauling.carry_amount = 8;
    let old = world.entities.get_mut(builder).unwrap();
    old.action = EntityActionState::Building;
    old.target_entity_id = Some(foundation);
    let mut view = world.desktop_player_view(0).unwrap();
    view.age = AgeId::Imperial;
    view.resources.wood = 1;
    view.desktop_city.as_mut().unwrap().stopped_workers.push((
        carrier,
        Vec2i {
            x: 13_500,
            y: 14_500,
        },
    ));
    let mut relief = timber::Relief::default();
    let orders = |relief: &mut timber::Relief, view: &PlayerView| {
        relief.orders(&Sites::observe(view, view.desktop_city.as_ref().unwrap()))
    };
    assert!(orders(&mut relief, &view).is_empty());
    view.tick += 3 * 60 * empire_contracts::generated::SIM_TPS;
    let relief = orders(&mut relief, &view);
    assert!(relief.iter().any(
        |c| matches!(c,SimCommand::Gather{entity_ids,resource_entity_id,..}
        if entity_ids==&[helper] && *resource_entity_id==foundation)
    ));
    assert!(
        relief
            .iter()
            .any(|c| matches!(c,SimCommand::Move{entity_ids,..} if entity_ids == &[carrier]))
    );
    assert!(
        !relief
            .iter()
            .any(|c| matches!(c, SimCommand::MarketTrade { .. }))
    );
    assert_eq!(world.entities.get(carrier).unwrap().carry_amount, 8);
}
