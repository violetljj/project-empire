use super::*;
use crate::{
    desktop_ai::economy::{
        Controller,
        signature_tests::{opening_with_rival, place_for},
        town,
    },
    engine::PlayerView,
};

fn bid(view: &PlayerView) -> Option<SimCommand> {
    let sites = Sites::observe(view, view.desktop_city.as_ref()?);
    Relief::default().rebuild(&sites, town(view)?)
}

fn wood_order(order: &SimCommand) -> bool {
    matches!(
        order,
        SimCommand::MarketTrade {
            action: SimCommandMarketTradeAction::Buy,
            resource: ResourceType::Wood,
            amount: 100,
            ..
        }
    )
}

#[test]
fn relief_charges_the_undiscounted_quote_once_then_builds_from_delivered_stock() {
    let engine = opening_with_rival("plunder", false);
    let mut view = engine.world().desktop_player_view(0).unwrap();
    view.resources.wood = 25;
    view.resources.gold = 129;
    assert!(bid(&view).is_none());
    let city = view.desktop_city.as_mut().unwrap();
    city.city.wood_rebuild = true;
    city.city.relief_wood_gold = Some(130);
    city.quotes.wood = 115;
    assert!(bid(&view).is_none());
    view.resources.gold = 130;
    let mut ai = Controller::default();
    let orders = ai.decide(&view);
    assert!(matches!(orders.as_slice(), [order] if wood_order(order)));
    let city = view.desktop_city.as_ref().unwrap();
    assert_eq!(city.order_cost(&orders[0]).unwrap().gold, 130);
    assert!(!ai.decide(&view).iter().any(wood_order));
    view.resources.gold = 0;
    view.resources.wood += 100;
    view.tick += 24;
    let city = view.desktop_city.as_mut().unwrap();
    city.city.wood_rebuild = false;
    city.city.relief_wood_gold = None;
    assert!(
        matches!(ai.decide(&view).as_slice(), [SimCommand::Build { building_def_id, .. }] if building_def_id == "lumber_camp")
    );
}

#[test]
fn a_real_market_avoids_double_buying_timber_already_on_foot_or_wheels() {
    let mut game = opening_with_rival("plunder", false);
    place_for(&mut game, "villager", 0, 4, 5);
    let observe = |game: &crate::engine::Engine| {
        let mut view = game.world().desktop_player_view(0).unwrap();
        view.resources.wood = 25;
        view.resources.gold = 100;
        let city = view.desktop_city.as_mut().unwrap();
        city.city.wood_rebuild = true;
        city.quotes.wood = 100;
        view
    };
    assert!(bid(&observe(&game)).is_none());
    place_for(&mut game, "market", 0, 14, 9);
    let mut view = observe(&game);
    assert!(bid(&view).as_ref().is_some_and(wood_order));
    view.desktop_city.as_mut().unwrap().cart_wood = 67;
    let carrier = view
        .own_entities
        .iter_mut()
        .find(|e| e.def_id == "villager")
        .unwrap();
    carrier.carry_type = Some(ResourceType::Wood);
    carrier.carry_amount = 8;
    assert!(bid(&view).is_none());
    view.desktop_city.as_mut().unwrap().cart_wood = 66;
    assert!(bid(&view).as_ref().is_some_and(wood_order));
    let site = place_for(&mut game, "lumber_camp", 0, 3, 13);
    let mut rebuilding = observe(&game);
    rebuilding
        .own_entities
        .iter_mut()
        .find(|e| e.id == site)
        .unwrap()
        .is_complete = false;
    assert!(bid(&rebuilding).is_none());
}
