use super::{AgeId, SimCommand, Sites, network, opening, place_for};
use crate::engine::PlayerView;
use empire_contracts::generated::{
    DesktopHudNetwork, EntityActionState, ProductionQueueItemView, ProductionQueueItemViewKind,
};

#[test]
fn a_local_depot_counts_its_partners_paid_cart_but_can_use_the_idle_one() {
    let mut engine = opening("mercenary");
    let seed = engine.world().desktop_player_view(0).unwrap();
    let market = &seed
        .desktop_city
        .as_ref()
        .unwrap()
        .rules
        .as_ref()
        .unwrap()
        .mercenary
        .as_ref()
        .unwrap()
        .market_def_id;
    let home = place_for(&mut engine, market, 0, 4, 6);
    let remote = place_for(&mut engine, market, 0, 15, 6);
    let cart = place_for(&mut engine, "trade_cart", 0, 5, 6);
    let mut view = engine.world().desktop_player_view(0).unwrap();
    view.age = AgeId::Feudal;
    view.resources.wood = 400;
    view.resources.gold = 200;
    view.population_cap = view.population + 3;
    view.desktop_city
        .as_mut()
        .unwrap()
        .mechanics
        .as_mut()
        .unwrap()
        .networks = Some(vec![DesktopHudNetwork {
        entity_ids: vec![home, remote],
    }]);
    let index = |id| view.own_entities.iter().position(|e| e.id == id).unwrap();
    let (depot, driver) = (index(remote), index(cart));
    let ask =
        |v: &PlayerView| network::caravan(&Sites::observe(v, v.desktop_city.as_ref().unwrap()));
    view.own_entities[driver].action = EntityActionState::Trading;
    let item = ProductionQueueItemView {
        kind: ProductionQueueItemViewKind::Unit,
        id: "trade_cart".to_owned(),
        branch_id: None,
        progress_ticks: 72,
        total_ticks: 720,
    };
    assert!(
        matches!(ask(&view),Some(SimCommand::Train { building_id, .. }) if building_id == home)
    );
    view.own_entities[depot].production_queue.push(item);
    assert!(ask(&view).is_none());
    view.own_entities[driver].action = EntityActionState::Idle;
    assert!(
        matches!(ask(&view),Some(SimCommand::Trade { entity_ids, target_market_id, .. })
        if entity_ids==[cart] && target_market_id==remote as i32)
    );
    view.own_entities[driver].action = EntityActionState::Trading;
    view.own_entities[depot].production_queue[0].kind = ProductionQueueItemViewKind::Tech;
    assert!(matches!(ask(&view), Some(SimCommand::Train { .. })));
    view.own_entities[depot].production_queue.clear();
    assert!(matches!(ask(&view), Some(SimCommand::Train { .. })));
}
