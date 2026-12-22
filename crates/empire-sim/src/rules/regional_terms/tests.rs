use std::sync::Arc;

use empire_contracts::generated::{
    MapEntityPlacement, MapRegion, MapRegionBlockers, MapTerritory, PlayerStartSlot,
    RegionBlockerKind, RegionValue, RegionValueKind, RulesetId, SimCommand,
    SimCommandProposeTermsKind, SimEvent, TerrainType, Vec2i,
};
use serde_json::Value;

use crate::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig, World},
    rules::{terms, territory, victory},
};

fn spear(owner_id: i32, tile_x: i32, tile_y: i32) -> MapEntityPlacement {
    MapEntityPlacement {
        def_id: "spearman".into(),
        owner_id,
        tile_x,
        tile_y,
        facing_milli_deg: 0,
        footprint_tiles_x: None,
        footprint_tiles_y: None,
    }
}

#[test]
fn resignation_cannot_gift_treasury_force_the_other_seat_out_or_erase_the_last_team() {
    let mut e = fixture(3, false);
    let w = e.world_mut();
    w.config.diplomacy_locked = Some(true);
    for id in 0..3 {
        w.spawn_entity_at_tile(&spear(id, 5 + 10 * id, 8), true)
            .unwrap();
    }
    let resign = |player_id| SimCommand::Resign {
        player_id,
        queued: None,
    };
    let balances: Vec<_> = w.players.values().map(|p| p.resources.clone()).collect();
    assert!(!w.can_resign(7));
    assert!(w.can_resign(1));
    for id in [1, 1, 7] {
        assert!(terms::command(w, &resign(id)));
    }
    assert!(w.players[&1].defeated);
    assert!(!w.players[&0].defeated && !w.players[&2].defeated);
    assert!(w.terms_offers.is_empty());
    assert_eq!(
        w.events
            .iter()
            .filter(|e| matches!(e, SimEvent::PlayerDefeated { .. }))
            .count(),
        1
    );
    victory::step(w);
    assert!(w.game_over.is_none());
    assert!(terms::command(w, &resign(0)));
    assert!(!w.can_resign(2));
    assert!(terms::command(w, &resign(2)));
    victory::step(w);
    assert!(matches!(
        w.game_over,
        Some(SimEvent::GameOver { winner_team: 2, .. })
    ));
    assert_eq!(
        balances,
        w.players
            .values()
            .map(|p| p.resources.clone())
            .collect::<Vec<_>>()
    );
}

fn fixture(seats: i32, blocked: bool) -> Engine {
    let mut fixture: Value =
        serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
    let registry = ContentRegistry::from_json(include_bytes!(
        "../../../../empire-client/src/host/registry.generated.json"
    ))
    .unwrap();
    let mut config: MatchConfig = serde_json::from_value(fixture["config"].take()).unwrap();
    config.ruleset = Some(RulesetId::DesktopV1);
    config.diplomacy_locked = Some(false);
    let base = config.players[0].clone();
    config.players = (0..seats)
        .map(|player_id| {
            let mut player = base.clone();
            player.player_id = player_id;
            player.team = player_id;
            player
        })
        .collect();
    let map = &mut config.map;
    map.width = 32;
    map.height = 32;
    map.elevation = vec![0; 1024];
    map.terrain = vec![TerrainType::Grass; 1024];
    map.placements.clear();
    map.player_starts = (0..seats)
        .map(|player_index| PlayerStartSlot {
            player_index,
            tile_x: (2 * player_index + 1) * 32 / (2 * seats),
            tile_y: 8,
        })
        .collect();
    map.territory = Some(MapTerritory {
        tile_region_indices: (0..1024).map(|i| (i % 32) * seats / 32).collect(),
        regions: map
            .player_starts
            .iter()
            .map(|start| {
                let tile = Vec2i {
                    x: start.tile_x,
                    y: start.tile_y,
                };
                MapRegion {
                    id: format!("region-{}", start.player_index),
                    name: format!("边境{}", start.player_index + 1),
                    capture_tile: tile.clone(),
                    values: vec![RegionValue {
                        kind: RegionValueKind::StrategicPass,
                        tile,
                    }],
                    blockers: (blocked && start.player_index == 1).then(|| {
                        vec![MapRegionBlockers {
                            kind: RegionBlockerKind::BanditCamp,
                            placement_indices: vec![0],
                        }]
                    }),
                }
            })
            .collect(),
    });
    if blocked {
        map.placements
            .push(spear(-1, map.player_starts[1].tile_x, 10));
    }
    Engine::new(Arc::new(registry), config).unwrap()
}

fn propose_and_accept(world: &mut World, kind: SimCommandProposeTermsKind) {
    terms::command(
        world,
        &SimCommand::ProposeTerms {
            player_id: 1,
            queued: None,
            target_player_id: 0,
            kind,
            subject_id: 1,
        },
    );
    let offer_id = world
        .terms_offers
        .values()
        .next()
        .expect("proposed terms")
        .id;
    terms::command(
        world,
        &SimCommand::RespondTerms {
            player_id: 0,
            queued: None,
            offer_id,
            accept: true,
        },
    );
}

#[test]
fn treaty_receipts_are_private_and_distinguish_late_invalid_and_declined_answers() {
    for expected in ["accepted", "rejected", "expired", "changed"] {
        let mut engine = fixture(3, false);
        let w = engine.world_mut();
        let brief = serde_json::to_value(w.treaty_brief(0)).unwrap();
        assert_eq!(
            brief["tributeGold"],
            w.territory.as_ref().unwrap().config.tribute_gold
        );
        assert!(brief.get("peaceGold").is_none());
        terms::command(
            w,
            &SimCommand::ProposeTerms {
                player_id: 1,
                target_player_id: 0,
                subject_id: 0,
                queued: None,
                kind: SimCommandProposeTermsKind::Peace,
            },
        );
        let offer = w.terms_offers.values().next().unwrap();
        let offer_id = offer.id;
        assert_eq!(
            offer.expires_tick as u32 - w.tick,
            brief["offerTicks"].as_u64().unwrap() as u32
        );
        match expected {
            "expired" => w.tick = offer.expires_tick as u32,
            "changed" => w.territory.as_mut().unwrap().cede("region-0", 2),
            _ => {}
        }
        terms::command(
            w,
            &SimCommand::RespondTerms {
                player_id: 0,
                offer_id,
                accept: expected != "rejected",
                queued: None,
            },
        );
        for seat in [0, 1, 2] {
            let private = w.treaty_brief(seat);
            assert_eq!(private.receipt(offer_id).is_some(), seat != 2);
            assert!(private.receipt(-1).is_none());
            let brief = serde_json::to_value(private).unwrap();
            if seat == 2 {
                assert!(brief.get("receipts").is_none());
            } else {
                let result = &brief["receipts"][0];
                assert_eq!(result["id"], offer_id);
                assert_eq!(result["decision"], expected);
                assert_eq!(result["rival"], 1 - seat);
                assert_eq!(result["incoming"], seat == 0);
            }
        }
    }
}

#[test]
fn regional_tribute_pays_on_schedule_and_ends_on_independence() {
    let mut engine = fixture(3, false);
    let world = engine.world_mut();
    let territory = world.territory.as_ref().expect("territory enabled");
    let interval = territory.config.tribute_interval_ticks;
    let amount = territory.config.tribute_gold;
    world.players.get_mut(&1).unwrap().resources.gold = 20_000;
    propose_and_accept(world, SimCommandProposeTermsKind::Vassalage);
    assert_eq!(world.players[&1].overlord_id, Some(0));

    let starting_gold = world.players[&0].resources.gold;
    world.tick = interval - 1;
    terms::step(world);
    assert_eq!(world.players[&0].resources.gold, starting_gold);
    world.tick = interval;
    terms::step(world);
    assert_eq!(world.players[&0].resources.gold, starting_gold + amount);
    assert_eq!(world.players[&1].resources.gold, 20_000 - amount);

    world.players.get_mut(&0).unwrap().war_weariness = 60;
    terms::command(
        world,
        &SimCommand::DeclareIndependence {
            player_id: 1,
            queued: None,
        },
    );
    assert_eq!(world.players[&1].overlord_id, None);
    world.tick = interval * 2;
    terms::step(world);
    assert_eq!(world.players[&0].resources.gold, starting_gold + amount);
}

#[test]
fn regional_conquest_waits_for_surrender_or_fealty() {
    for kind in [
        SimCommandProposeTermsKind::Surrender,
        SimCommandProposeTermsKind::Vassalage,
    ] {
        let mut engine = fixture(2, false);
        let world = engine.world_mut();
        victory::step(world);
        assert!(world.game_over.is_none());
        propose_and_accept(world, kind);
        if kind == SimCommandProposeTermsKind::Surrender {
            let regions = world.territory.as_ref().unwrap().regions();
            assert_eq!(regions[1].owner, Some(0));
        }
        victory::step(world);
        assert!(matches!(
            &world.game_over,
            Some(SimEvent::GameOver { winner_team: 0, reason, .. }) if reason == "conquest"
        ));
    }
}

#[test]
fn regional_capture_waits_for_blockers_and_contest_then_preserves_legal_title() {
    let mut engine = fixture(2, true);
    let world = engine.world_mut();
    let territory = world.territory.as_ref().unwrap();
    let capture_ticks = territory.config.capture_ticks;
    let loss = territory.config.region_loss_weariness;
    let x = world.map.player_starts[1].tile_x;
    let blocker = world.entities.iter().find(|e| e.owner_id == -1).unwrap().id;
    let opening_armies: Vec<_> = world
        .entities
        .iter()
        .filter(|e| e.owner_id >= 0 && territory::military(world, e))
        .map(|e| e.id)
        .collect();
    for unit in opening_armies {
        world.kill_entity(unit);
    }
    world
        .spawn_entity_at_tile(&spear(0, x - 1, 8), true)
        .unwrap();
    let tick = |world: &mut World| {
        territory::step(world);
        world.tick += 1;
    };
    let observe = |world: &World| world.region_views(-1).unwrap().remove(1);
    tick(world);
    assert_eq!(observe(world).capture.unwrap().progress_permille, 0);
    world.kill_entity(blocker);
    let defender = world
        .spawn_entity_at_tile(&spear(1, x + 1, 8), true)
        .unwrap();
    tick(world);
    let contested = observe(world).capture.unwrap();
    assert!(contested.contested);
    assert_eq!(contested.progress_permille, 0);
    world.kill_entity(defender);
    for _ in 0..capture_ticks {
        tick(world);
    }
    let captured = observe(world);
    assert_eq!(captured.controller_player_id, Some(0));
    assert_eq!(captured.owner_player_id, Some(1));
    assert_eq!(world.players[&1].war_weariness, loss);
}

#[test]
fn audit_i_p0_3_eliminated_territorial_seat_cannot_prevent_conquest() {
    let mut e = fixture(2, false);
    let w = e.world_mut();
    let x = w.map.player_starts[0].tile_x;
    w.spawn_entity_at_tile(&spear(0, x, 12), true).unwrap();
    let fallen: Vec<_> = w
        .entities
        .iter()
        .filter(|e| e.owner_id == 1)
        .map(|e| e.id)
        .collect();
    for id in fallen {
        w.kill_entity(id);
    }
    victory::step(w);
    assert!(w.players[&1].defeated);
    assert!(matches!(
        w.game_over,
        Some(SimEvent::GameOver { winner_team: 0, .. })
    ));
}

#[test]
fn audit_i_p0_3_losing_a_town_center_counts_toward_regional_weariness() {
    let mut e = fixture(2, false);
    let w = e.world_mut();
    let tc = w.definition(0, "town_center").unwrap().clone();
    let seat = w.players.get_mut(&0).unwrap();
    assert!(seat.regional_war);
    crate::rules::record_war_loss(seat, &tc);
    assert!(seat.war_weariness > 0);
}

#[test]
fn audit_i_p1_16_surviving_occupier_inherits_a_defeated_seats_region() {
    let mut e = fixture(2, false);
    let w = e.world_mut();
    let x = w.map.player_starts[1].tile_x;
    let victims: Vec<_> = w
        .entities
        .iter()
        .filter(|e| e.owner_id == 1)
        .map(|e| e.id)
        .collect();
    for id in victims {
        w.kill_entity(id);
    }
    w.spawn_entity_at_tile(&spear(0, x, 8), true).unwrap();
    for _ in 0..w.territory.as_ref().unwrap().config.capture_ticks {
        territory::step(w);
        w.tick += 1;
    }
    let region = |w: &World| w.region_views(-1).unwrap().remove(1);
    assert_eq!(region(w).controller_player_id, Some(0));
    assert_eq!(region(w).owner_player_id, Some(1));
    victory::defeat_player(
        w,
        1,
        empire_contracts::generated::SimEventPlayerDefeatedReason::Conquest,
        Some(0),
    );
    assert_eq!(region(w).owner_player_id, Some(0));
}

#[test]
fn audit_i_p1_19_unpaid_tribute_is_collected_when_stock_recovers() {
    let mut e = fixture(3, false);
    let w = e.world_mut();
    let territory = w.territory.as_ref().unwrap();
    let interval = territory.config.tribute_interval_ticks;
    let amount = territory.config.tribute_gold;
    w.players.get_mut(&1).unwrap().resources.gold = 0;
    propose_and_accept(w, SimCommandProposeTermsKind::Vassalage);
    let starting_gold = w.players[&0].resources.gold;
    w.tick = interval;
    terms::step(w);
    assert_eq!(w.players[&0].resources.gold, starting_gold);
    w.tick += 1;
    w.players.get_mut(&1).unwrap().resources.gold = amount;
    terms::step(w);
    assert_eq!(w.players[&0].resources.gold, starting_gold + amount);
    assert_eq!(w.players[&1].resources.gold, 0);
}

#[test]
fn audit_i_p1_19_peace_resolves_both_sides_occupied_regions() {
    let mut e = fixture(2, false);
    let w = e.world_mut();
    let defenders: Vec<_> = w
        .entities
        .iter()
        .filter(|e| territory::military(w, e))
        .map(|e| e.id)
        .collect();
    for id in defenders {
        w.kill_entity(id);
    }
    let west = w.map.player_starts[0].tile_x;
    let east = w.map.player_starts[1].tile_x;
    w.spawn_entity_at_tile(&spear(1, west, 8), true).unwrap();
    w.spawn_entity_at_tile(&spear(0, east, 8), true).unwrap();
    for _ in 0..w.territory.as_ref().unwrap().config.capture_ticks {
        territory::step(w);
        w.tick += 1;
    }
    let view = w.region_views(-1).unwrap();
    assert_eq!(
        (view[0].controller_player_id, view[1].controller_player_id),
        (Some(1), Some(0))
    );
    propose_and_accept(w, SimCommandProposeTermsKind::Peace);
    let view = w.region_views(-1).unwrap();
    assert_eq!(
        (view[0].owner_player_id, view[1].owner_player_id),
        (Some(1), Some(0))
    );
}

#[test]
fn audit_i_p1_19_administrative_reclaim_does_not_add_casualty_weariness() {
    let mut e = fixture(2, false);
    let w = e.world_mut();
    let armies: Vec<_> = w
        .entities
        .iter()
        .filter(|e| territory::military(w, e))
        .map(|e| e.id)
        .collect();
    for id in armies {
        w.kill_entity(id);
    }
    let east = w.map.player_starts[1].tile_x;
    let invader = w.spawn_entity_at_tile(&spear(0, east, 8), true).unwrap();
    let ticks = w.territory.as_ref().unwrap().config.capture_ticks;
    for _ in 0..ticks {
        territory::step(w);
        w.tick += 1;
    }
    assert_eq!(w.region_views(-1).unwrap()[1].controller_player_id, Some(0));
    w.kill_entity(invader);
    let original_weariness = w.players[&0].war_weariness;
    for _ in 0..ticks * 4 {
        territory::step(w);
        w.tick += 1;
    }
    assert_eq!(w.region_views(-1).unwrap()[1].controller_player_id, Some(1));
    assert_eq!(w.players[&0].war_weariness, original_weariness);
}

#[test]
fn audit_i_p1_19_nonregiment_military_expeditions_are_not_free() {
    let mut e = fixture(2, false);
    let w = e.world_mut();
    let armies: Vec<_> = w
        .entities
        .iter()
        .filter(|e| territory::military(w, e))
        .map(|e| e.id)
        .collect();
    for id in armies {
        w.kill_entity(id);
    }
    let east = w.map.player_starts[1].tile_x;
    let mut unit = spear(0, east, 8);
    unit.def_id = "shield_swordsman".into();
    let id = w.spawn_entity_at_tile(&unit, true).unwrap();
    assert!(w.regiments.as_ref().unwrap().id_for(id).is_none());
    w.tick = 599;
    assert!(
        w.expedition_weariness_due()
            .get(&0)
            .is_some_and(|loss| *loss > 0)
    );
}

#[test]
fn audit_ii_p1_7_terms_display_uses_explored_regions_without_rewriting_the_offer() {
    use empire_contracts::generated::RevealMode;

    let mut e = fixture(2, false);
    let w = e.world_mut();
    terms::command(
        w,
        &SimCommand::ProposeTerms {
            player_id: 1,
            queued: None,
            target_player_id: 0,
            subject_id: 1,
            kind: SimCommandProposeTermsKind::Vassalage,
        },
    );
    let offer = w.terms_offers.values().next().unwrap().clone();
    assert!(offer.regional_terms.is_some());
    assert!(w.visible_terms(0, offer.clone()).regional_terms.is_none());
    w.fog = crate::rules::FogOfWar::new(w.map.width, w.map.height, RevealMode::Explored);
    w.update_fog();
    assert_eq!(w.visible_terms(0, offer.clone()), offer);
}
