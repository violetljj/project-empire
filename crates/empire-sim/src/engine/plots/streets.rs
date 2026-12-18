use super::*;
use crate::{
    content::ContentRegistry,
    engine::setup::placement,
    engine::{Engine, MatchConfig},
};
use empire_contracts::generated::{RulesetId, SimCommand, Vec2i};
use std::sync::Arc;

fn street(vertical: bool) -> (Engine, Arc<ContentRegistry>, u32, u32, u32) {
    let fixture: serde_json::Value =
        serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
    let mut config: MatchConfig = serde_json::from_value(fixture["config"].clone()).unwrap();
    config.ruleset = Some(RulesetId::DesktopV1);
    let mut rival = config.players[0].clone();
    rival.player_id = 1;
    rival.team = 1;
    rival.civ_id = "frostwolf_jarldom".into();
    config.players.push(rival);
    config.map.player_starts.clear();
    config.map.placements.clear();
    let registry = Arc::new(
        ContentRegistry::from_json(include_bytes!(
            "../../../../empire-client/src/host/registry.generated.json"
        ))
        .unwrap(),
    );
    let mut engine = Engine::new(registry.clone(), config).unwrap();
    engine.install_gameplay_systems();
    let w = engine.world_mut();
    let square = &w.definition(0, "market").unwrap().footprint;
    assert!(accepts(square, 3, 3) && accepts(square, 4, 3) && accepts(square, 3, 4));
    assert!(!accepts(square, 4, 1) && !accepts(square, 4, 4));
    let mut shop = placement("market", 0, 9, 9);
    let (width, height) = if vertical { (4, 3) } else { (3, 4) };
    shop.footprint_tiles_x = Some(width);
    shop.footprint_tiles_y = Some(height);
    let id = w.spawn_entity_at_tile(&shop, true).unwrap();
    let base = w
        .spawn_entity_at_tile(&placement("market", 1, 16, 16), true)
        .unwrap();
    let trade = w
        .spawn_entity_at_tile(&placement("trade_cart", 0, 3, 3), true)
        .unwrap();
    let moving = w
        .spawn_entity_at_tile(&placement("knight", 1, 4, 5), true)
        .unwrap();
    for (who, across, along) in [(trade, 10500, 5500), (moving, 11500, 16500)] {
        let e = w.entities.get_mut(who).unwrap();
        (e.x, e.y) = if vertical {
            (across, along)
        } else {
            (along, across)
        };
    }
    let b = w.entities.get(base).unwrap();
    assert_eq!(historical_size(w.get_def_for_entity(b)), Some((3, 3)));
    assert!(!w.nav.is_walkable(17, 17, 3, Some(1), None));
    (engine, registry, id, trade, moving)
}

#[test]
fn a_covered_street_is_public_but_not_a_second_building_lot() {
    for vertical in [true, false] {
        let (engine, registry, id, _, _) = street(vertical);
        let snapshot = engine.capture_save().unwrap();
        let mut after = Engine::from_save(registry, snapshot).unwrap();
        let w = after.world_mut();
        let check = |w: &World, removed: bool| {
            for x in 0..4 {
                for y in 0..3 {
                    let (a, b) = if vertical {
                        (9 + x, 9 + y)
                    } else {
                        (9 + y, 9 + x)
                    };
                    for seat in 0..2 {
                        assert_eq!(
                            w.nav.is_walkable(a, b, 3, Some(seat), None),
                            removed || x == 1 || x == 2,
                            "wrong street cell {a}:{b} seat {seat}"
                        );
                    }
                    assert_eq!(w.nav.can_place_building(a, b, 1, 1, None), removed);
                }
            }
        };
        check(w, false);
        w.change_entity_owner(id, 1);
        check(w, false);
        w.kill_entity(id);
        check(w, true);
        let square = w
            .spawn_entity_at_tile(&placement("market", 0, 9, 9), true)
            .unwrap();
        assert!(!w.nav.is_walkable(10, 10, 3, Some(0), None));
        w.kill_entity(square);
        check(w, true);
    }
}

#[test]
fn the_cart_and_an_enemy_rider_can_pass_in_opposite_directions_on_both_axes() {
    for vertical in [true, false] {
        let (mut engine, _, _, cart, rider) = street(vertical);
        let march = |player_id, id, across, along| {
            let (x, y) = if vertical {
                (across, along)
            } else {
                (along, across)
            };
            SimCommand::Move {
                player_id,
                queued: None,
                entity_ids: vec![id],
                target: Vec2i { x, y },
                formation: None,
                line_end: None,
                facing_milli_deg: None,
            }
        };
        engine.step(&[march(0, cart, 10500, 16500), march(1, rider, 11500, 5500)]);
        let mut passed = [false; 2];
        let mut nearest = [i32::MAX; 2];
        for _ in 0..380 {
            engine.step(&[]);
            for (i, id) in [cart, rider].into_iter().enumerate() {
                let e = engine.world().entities.get(id).unwrap();
                let (x, y) = if vertical { (e.x, e.y) } else { (e.y, e.x) };
                let remaining = (y - [16500, 5500][i]).abs() + (x - [10500, 11500][i]).abs();
                nearest[i] = nearest[i].min(remaining);
                if nearest[i] <= 750 {
                    continue;
                }
                if (9_000..12_000).contains(&y) {
                    assert!(
                        (10_000..12_000).contains(&x),
                        "actor {id} outside aisle: {x} at {y}"
                    );
                    passed[i] = true;
                }
            }
        }
        assert_eq!(passed, [true, true]);
        // The hostile knight can reacquire the enemy stall once the
        // march ends. Require actually reaching both destinations, rather
        // than staying there for several seconds with no explicit orders.
        assert!(
            nearest.into_iter().all(|d| d <= 750),
            "unreached: {nearest:?}"
        );
    }
}

#[test]
fn melee_closes_on_a_shop_not_the_empty_arch_but_arrows_can_hit_the_roof() {
    for vertical in [true, false] {
        let (mut engine, _, hall, _, rider) = street(vertical);
        let w = engine.world_mut();
        let at = if vertical {
            Vec2i { x: 11000, y: 8700 }
        } else {
            Vec2i { x: 8700, y: 11000 }
        };
        let e = w.entities.get_mut(rider).unwrap();
        (e.x, e.y) = (at.x, at.y);
        w.update_fog();
        let shop = w.entities.get(hall).unwrap();
        let fp = &w.get_def_for_entity(shop).footprint;
        let size = (fp.tiles_x.unwrap(), fp.tiles_y.unwrap());
        let center = Vec2i {
            x: shop.x,
            y: shop.y,
        };
        let in_range = |speed| crate::nav::frontage::in_range(&at, &center, size, fp, speed, 510);
        assert!(in_range(200));
        assert!(!in_range(0));
        let hp = shop.hp;
        engine.step(&[SimCommand::AttackTarget {
            player_id: 1,
            queued: None,
            entity_ids: vec![rider],
            target_entity_id: hall,
        }]);
        assert_eq!(engine.world().entities.get(hall).unwrap().hp, hp);
        for _ in 0..120 {
            if engine.world().entities.get(hall).unwrap().hp < hp {
                break;
            }
            engine.step(&[]);
        }
        let w = engine.world();
        let rider = w.entities.get(rider).unwrap();
        assert!(w.entities.get(hall).unwrap().hp < hp, "no reachable stall");
        assert!(((if vertical { rider.x } else { rider.y }) - 11000).abs() >= 490);
    }
}

#[test]
fn builders_and_repair_crews_leave_the_street_centre_before_doing_work() {
    for vertical in [true, false] {
        for repair in [false, true] {
            let (mut engine, _, hall, _, rider) = street(vertical);
            let w = engine.world_mut();
            w.kill_entity(rider);
            let stock = &mut w.players.get_mut(&0).unwrap().resources;
            stock.wood = 500;
            stock.stone = 500;
            let shop = w.entities.get_mut(hall).unwrap();
            shop.hp = shop.max_hp / 2;
            shop.is_complete = repair;
            shop.construction_work_done = 0;
            let (x, y) = (shop.x, shop.y);
            let worker = w
                .spawn_entity_at_tile(&placement("villager", 0, 4, 5), true)
                .unwrap();
            let e = w.entities.get_mut(worker).unwrap();
            (e.x, e.y) = (x, y);
            w.update_fog();
            let order = if repair {
                SimCommand::Repair {
                    player_id: 0,
                    queued: None,
                    entity_ids: vec![worker],
                    target_entity_id: hall,
                }
            } else {
                SimCommand::Gather {
                    player_id: 0,
                    queued: None,
                    entity_ids: vec![worker],
                    resource_entity_id: hall,
                }
            };
            let worked = |w: &World| {
                let b = w.entities.get(hall).unwrap();
                if repair {
                    b.hp > b.max_hp / 2
                } else {
                    b.construction_work_done > 0
                }
            };
            engine.step(&[order]);
            assert!(!worked(engine.world()));
            for _ in 0..120 {
                if worked(engine.world()) {
                    break;
                }
                engine.step(&[]);
            }
            assert!(
                worked(engine.world()),
                "did not reach the stall: repair={repair}"
            );
            let worker = engine.world().entities.get(worker).unwrap();
            assert!(((if vertical { worker.x } else { worker.y }) - 11000).abs() >= 268);
        }
    }
}
