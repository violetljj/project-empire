use super::*;
use empire_contracts::generated::{MarketReceipt, MarketReceiptBenefit};
use std::sync::Arc;

fn observe(a: &WorldView, b: &WorldView, cues: &mut Vec<Signal>) {
    let mut bells = Bells::default();
    bells.read(b);
    super::observe(a, b, &bells, cues);
}

#[test]
fn bells_do_not_shut_all_cities_at_once() {
    let bells = Bells(vec![(1000, 1500), (49500, 41500)]);
    assert!(bells.at(15000, 1500));
    assert!(bells.at(49600, 41000));
    assert!(!bells.at(15000, 1501));
    assert!(!bells.at(25000, 25000));
}

#[test]
fn same_shops_only_sound_on_arrival_and_new_receipts_while_open() {
    let (host, _) = empire_host::scenarios::spawn(
        "market_street",
        include_bytes!("../../../../empire-client/src/host/registry.generated.json"),
        empire_host::SimSpeed::Normal,
        true,
    )
    .unwrap();
    let mut a = host.sample_view().current.as_ref().clone();
    drop(host);
    a.paused = false;
    let seat = a.player_view.as_ref().unwrap();
    let actor = |kind| seat.own_entities.iter().find(|e| e.def_id == kind).unwrap();
    let market = actor("market");
    let house = actor("house").id;
    let mut b = a.clone();
    b.tick += 1;
    let seat = Arc::make_mut(b.player_view.as_mut().unwrap());
    let cart = seat
        .own_entities
        .iter_mut()
        .find(|e| e.def_id == "trade_cart")
        .unwrap();
    (cart.x, cart.y) = (market.x, market.y);
    b.city_entities.entry(house).or_default().market_receipt = Some(MarketReceipt {
        building_id: market.id,
        tick: b.tick,
        advanced_ticks: 7,
        benefit: MarketReceiptBenefit::Tax,
    });
    let mut cues = Vec::new();
    observe(&a, &b, &mut cues);
    assert_eq!(
        cues.iter().map(|p| p.id).collect::<Vec<_>>(),
        ["street.receipt", "street.passage"]
    );
    assert!(cues.iter().all(|p| p.source == market.id && p.at.is_some()));

    cues.clear();
    // Real settlements use the tick being executed, not the tick of
    // the publication after it. Three credited houses still mean one desk.
    let mut paid = b.clone();
    let receipt = paid
        .city_entities
        .get_mut(&house)
        .unwrap()
        .market_receipt
        .as_mut()
        .unwrap();
    receipt.tick = a.tick;
    let receipt = receipt.clone();
    for n in [8001, 8002] {
        paid.city_entities.entry(n).or_default().market_receipt = Some(receipt.clone());
    }
    observe(&a, &paid, &mut cues);
    assert_eq!(cues.iter().filter(|c| c.id == "street.receipt").count(), 1);
    cues.clear();
    let mut c = b.clone();
    c.tick += 1;
    observe(&b, &c, &mut cues);
    assert!(cues.is_empty());
    let seat = Arc::make_mut(b.player_view.as_mut().unwrap());
    seat.own_entities
        .iter_mut()
        .find(|e| e.def_id == "town_center")
        .unwrap()
        .town_bell_active = true;
    observe(&a, &b, &mut cues);
    observe(&b, &c, &mut cues);
    assert_eq!(
        cues.iter().map(|p| p.id).collect::<Vec<_>>(),
        ["street.shut", "street.open"]
    );
    cues.clear();
    let mut closed = c.clone();
    closed.tick = a.tick + 1;
    closed.city_entities.clear();
    let seat = Arc::make_mut(closed.player_view.as_mut().unwrap());
    let hall = seat
        .own_entities
        .iter_mut()
        .find(|e| e.id == market.id)
        .unwrap();
    hall.footprint_tiles_x = Some(3);
    hall.footprint_tiles_y = Some(3);
    observe(&a, &closed, &mut cues);
    assert!(cues.is_empty());
    c.player_view = None;
    observe(&b, &c, &mut cues);
    assert!(cues.is_empty());
}
