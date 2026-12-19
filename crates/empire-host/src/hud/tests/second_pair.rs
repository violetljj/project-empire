use std::{collections::BTreeSet, time::Duration};

use empire_contracts::generated::{DesktopHudActionKind, DesktopHudActionRequest, SimCommand};

use crate::{
    SimSpeed,
    blackwood::TEST_REGISTRY,
    hud::{CancelGate, HudAction, HudContext, HudState},
    scenarios,
};

#[test]
fn inland_opening_offers_a_well_and_explains_missing_water_for_farmland() {
    use crate::skeleton_match::{self, PACKAGED_CATALOG, SkeletonMatch};
    use empire_contracts::generated::DesktopHudStateInfluenceAnchorState as Anchor;

    let settings = SkeletonMatch {
        seed: 742342,
        civs: vec![Some("crescent_sultanate".into()), None],
        ..Default::default()
    };
    let (host, _) = skeleton_match::spawn(
        TEST_REGISTRY,
        PACKAGED_CATALOG,
        &settings,
        SimSpeed::Normal,
        true,
    )
    .unwrap();
    let frames = host.subscribe_views().unwrap();
    let next = || frames.recv_timeout(Duration::from_secs(2)).unwrap();
    let frame = next();
    let hud = HudState::for_frame(&frame, &[], None).unwrap();
    assert_eq!(hud.payload().influence_anchor_state, Some(Anchor::Missing));
    assert!(
        hud.payload()
            .actions
            .iter()
            .any(|a| a.id == "build/oasis_well" && a.enabled)
    );
    let view = frame.player_view.as_deref().unwrap();
    let town = view
        .own_entities
        .iter()
        .find(|e| e.def_id == "town_center")
        .unwrap();
    let order = |id: &str| SimCommand::Build {
        player_id: view.player_id,
        building_def_id: id.into(),
        builder_ids: vec![],
        tile_x: town.x / 1000 + 3,
        tile_y: town.y / 1000,
        footprint_tiles_x: None,
        footprint_tiles_y: None,
        queued: None,
    };
    host.submit(order("farm")).unwrap();
    host.step().unwrap();
    let rejected = HudState::for_frame(&next(), &[], None).unwrap();
    assert!(
        rejected
            .payload()
            .notices
            .iter()
            .any(|n| n.text.contains("商路水井"))
    );
    host.submit(order("oasis_well")).unwrap();
    host.step().unwrap();
    let building = HudState::for_frame(&next(), &[], None).unwrap();
    assert_eq!(
        building.payload().influence_anchor_state,
        Some(Anchor::Building)
    );
}

#[test]
fn ward_city_hud_shows_combo_progress_officials_and_network_members_of_its_seat() {
    let (host, _) = scenarios::spawn("ward_city", TEST_REGISTRY, SimSpeed::Normal, true).unwrap();
    let frame = host.sample_view().current;
    let own_ids: BTreeSet<_> = frame
        .player_view
        .as_deref()
        .unwrap()
        .own_entities
        .iter()
        .map(|entity| entity.id)
        .collect();
    let hud = HudState::for_frame(&frame, &[], None).unwrap();
    let wire: serde_json::Value = serde_json::from_str(&hud.wire()).unwrap();
    assert!(wire["mechanics"].get("mercenary").is_none());
    let state = hud.payload().mechanics.as_ref().unwrap();
    assert!(
        state
            .wards
            .as_ref()
            .unwrap()
            .iter()
            .any(|ward| ward.building_count > 0
                && ward
                    .combinations
                    .iter()
                    .any(|combo| !combo.matched_tags.is_empty()
                        && combo
                            .matched_tags
                            .iter()
                            .all(|tag| combo.required_tags.contains(tag))))
    );
    let officials = state.officials.as_ref().unwrap();
    assert!(!officials.is_empty());
    assert!(officials.iter().all(|official| {
        own_ids.contains(&official.entity_id)
            && official
                .target_entity_id
                .is_none_or(|id| own_ids.contains(&id))
    }));
    let networks = state.networks.as_ref().unwrap();
    assert!(networks.iter().any(|network| network.entity_ids.len() > 1));
    assert!(
        networks
            .iter()
            .flat_map(|network| &network.entity_ids)
            .all(|id| own_ids.contains(id))
    );
}

#[test]
fn market_card_buys_an_advertised_group_and_retires_its_quote() {
    let (host, _) =
        scenarios::spawn("mercenary_market", TEST_REGISTRY, SimSpeed::Normal, true).unwrap();
    let frames = host.subscribe_views().unwrap();
    let next = || frames.recv_timeout(Duration::from_secs(2)).unwrap();
    let before = next();
    let view = before.player_view.as_deref().unwrap();
    let rules = before
        .local_civilization
        .as_ref()
        .unwrap()
        .mechanics
        .as_ref()
        .unwrap();
    let market_rule = rules.mercenary.as_ref().unwrap();
    let market = view
        .own_entities
        .iter()
        .find(|e| e.def_id == market_rule.market_def_id)
        .unwrap();
    let town = view
        .own_entities
        .iter()
        .find(|e| e.def_id == "town_center")
        .unwrap();
    let town_card = HudState::for_frame(&before, &[town.id], None).unwrap();
    assert_eq!(
        town_card.payload().influence_anchor_state,
        Some(empire_contracts::generated::DesktopHudStateInfluenceAnchorState::Ready)
    );
    let age_button = town_card
        .payload()
        .actions
        .iter()
        .find(|button| button.kind == DesktopHudActionKind::AdvanceAge)
        .unwrap();
    let age = town_card
        .payload()
        .mechanics
        .as_ref()
        .unwrap()
        .age_progress
        .as_ref()
        .unwrap();
    let price = rules
        .age_progress
        .as_ref()
        .unwrap()
        .transitions
        .iter()
        .find(|stage| stage.target_age == age.target_age)
        .unwrap()
        .gold_cost
        .unwrap();
    assert_eq!(
        age_button.cost.as_ref().map(|c| (c.gold, c.food)),
        Some((price, 0))
    );

    let selection = [market.id];
    let hud = HudState::for_frame(&before, &selection, None).unwrap();
    let wire: serde_json::Value = serde_json::from_str(&hud.wire()).unwrap();
    assert!(wire["mechanics"].get("officials").is_none());
    let quotes = hud
        .payload()
        .mechanics
        .as_ref()
        .unwrap()
        .mercenary
        .as_ref()
        .unwrap();
    assert_eq!(quotes.offers.len(), 3);
    assert_eq!(quotes.ticks_until_refresh, market_rule.refresh_ticks);
    let offer = &quotes.offers[0];
    let id = format!("hire/{}/{}/{}", market.id, quotes.round, offer.id);
    let request = DesktopHudActionRequest {
        action_id: id.clone(),
        slot: None,
        name: None,
    };
    let button = hud
        .payload()
        .actions
        .iter()
        .find(|button| button.id == id)
        .expect("market quote action");
    assert_eq!(button.cost.as_ref().map(|c| c.gold), Some(offer.gold_cost));
    let mut gate = CancelGate::default();
    let Some(HudAction::Command(command @ SimCommand::HireMercenaries { .. })) =
        hud.resolve(&request, &mut gate)
    else {
        panic!("opening quote should be purchasable");
    };
    assert!(town_card.resolve(&request, &mut gate).is_none());
    let spectator = HudState::for_frame(
        &before,
        &selection,
        Some(HudContext {
            read_only: true,
            local_player_id: None,
        }),
    )
    .unwrap();
    assert!(spectator.resolve(&request, &mut gate).is_none());
    host.submit(command.clone()).unwrap();
    host.step().unwrap();
    let after = next();
    let after_hud = HudState::for_frame(&after, &selection, None).unwrap();
    assert!(after_hud.resolve(&request, &mut gate).is_none());
    let remaining = after_hud
        .payload()
        .mechanics
        .as_ref()
        .unwrap()
        .mercenary
        .as_ref()
        .unwrap();
    assert_eq!(remaining.offers.len(), 2);
    assert_eq!(
        remaining.ticks_until_refresh,
        quotes.ticks_until_refresh - 1
    );
    let updated = after.player_view.as_deref().unwrap();
    assert_eq!(
        updated.resources.gold,
        view.resources.gold - offer.gold_cost
    );
    assert_eq!(
        updated
            .own_entities
            .iter()
            .find(|e| e.id == market.id)
            .unwrap()
            .production_queue,
        market.production_queue
    );
    for group in &offer.units {
        let count = |v: &empire_sim::engine::PlayerView| {
            v.own_entities
                .iter()
                .filter(|e| e.def_id == group.unit_def_id)
                .count()
        };
        assert_eq!(count(updated), count(view) + group.count as usize);
    }
}

#[test]
fn exchange_buttons_settle_the_selected_markets_net_prices_and_block_invalid_orders() {
    use empire_contracts::generated::{ResourceType, SimCommandMarketTradeAction as Side};
    use std::sync::Arc;

    let (host, _) =
        scenarios::spawn("mercenary_market", TEST_REGISTRY, SimSpeed::Normal, true).unwrap();
    let frames = host.subscribe_views().unwrap();
    let next = || frames.recv_timeout(Duration::from_secs(2)).unwrap();
    let first = next();
    let seat = first.player_view.as_ref().unwrap();
    let id = seat
        .own_entities
        .iter()
        .find(|e| e.def_id == "market")
        .unwrap()
        .id;
    let card = |frame| HudState::for_frame(frame, &[id], None).unwrap();
    let request = |verb| DesktopHudActionRequest {
        action_id: format!("exchange/{id}/{verb}/stone"),
        slot: None,
        name: None,
    };
    let mut gate = CancelGate::default();
    let opening = card(&first);
    let wire = |hud: &HudState| serde_json::from_str::<serde_json::Value>(&hud.wire()).unwrap();
    let idle = HudState::for_frame(&first, &[], None).unwrap();
    assert!(wire(&idle).get("marketBid").is_none());
    let orders: Vec<_> = opening
        .payload()
        .actions
        .iter()
        .filter(|b| b.id.starts_with("exchange/"))
        .collect();
    assert_eq!(orders.len(), 6);
    assert!(orders.iter().all(|b| b.hotkey.is_none()));
    let buy = request("buy");
    let sell = request("sell");
    let price = orders
        .iter()
        .find(|b| b.id == buy.action_id)
        .unwrap()
        .cost
        .as_ref()
        .unwrap()
        .gold;
    let mut empty = (*first).clone();
    let wallet = &mut Arc::make_mut(empty.player_view.as_mut().unwrap()).resources;
    wallet.gold = price - 1;
    wallet.stone = 99;
    let poor = card(&empty);
    assert!(poor.resolve(&buy, &mut gate).is_none());
    assert!(poor.resolve(&sell, &mut gate).is_none());
    let mut site = (*first).clone();
    Arc::make_mut(site.player_view.as_mut().unwrap())
        .own_entities
        .iter_mut()
        .find(|e| e.id == id)
        .unwrap()
        .is_complete = false;
    assert!(card(&site).resolve(&buy, &mut gate).is_none());
    let spectator = HudState::for_frame(
        &first,
        &[id],
        Some(HudContext {
            read_only: true,
            local_player_id: None,
        }),
    )
    .unwrap();
    assert!(spectator.resolve(&buy, &mut gate).is_none());

    let Some(HudAction::Command(
        command @ SimCommand::MarketTrade {
            resource: ResourceType::Stone,
            action: Side::Buy,
            amount: 100,
            ..
        },
    )) = opening.resolve(&buy, &mut gate)
    else {
        panic!("buy stone")
    };
    host.submit(command.clone()).unwrap();
    host.step().unwrap();
    let second = next();
    let current = &second.player_view.as_ref().unwrap().resources;
    assert_eq!(current.gold, seat.resources.gold - price);
    assert_eq!(current.stone, seat.resources.stone + 100);
    let (ask, bid) = second.market_quotes.as_ref().unwrap();
    assert!(ask.stone > price && bid.stone < ask.stone);
    let repriced = card(&second);
    let offered = repriced
        .payload()
        .actions
        .iter()
        .find(|b| b.id == sell.action_id)
        .unwrap();
    assert_eq!(offered.cost.as_ref().unwrap().stone, 100);
    assert!(offered.label.contains(&format!("{} 金", bid.stone)));
    assert_eq!(wire(&repriced)["marketBid"]["stone"], bid.stone);
    let Some(HudAction::Command(
        command @ SimCommand::MarketTrade {
            resource: ResourceType::Stone,
            action: Side::Sell,
            amount: 100,
            ..
        },
    )) = repriced.resolve(&sell, &mut gate)
    else {
        panic!("sell stone")
    };
    host.submit(command.clone()).unwrap();
    host.step().unwrap();
    let last = next();
    let settled = &last.player_view.as_ref().unwrap().resources;
    assert_eq!(settled.gold, current.gold + bid.stone);
    assert_eq!(settled.stone, seat.resources.stone);
}
