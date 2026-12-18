use super::*;
use crate::{
    content::ContentRegistry,
    engine::{MatchConfig, setup},
    regiments::spawn_tiles,
};
use empire_contracts::generated::{PlayerStartSlot, RulesetId};
use serde_json::{Value, json};
use std::sync::Arc;

#[test]
fn half_turn_preserves_the_footprint_files_and_herd_scan() {
    let reverse = |(x, y): Tile| (95 - x, 79 - y);
    let north = (17, 13);
    for size in [(4, 4), (3, 2), (2, 5)] {
        for (dx, dy) in [(19, 19), (12, 23), (29, 5), (-27, 4), (1, 0)] {
            let a = Yard::new(north, size, (dx, dy));
            let b = Yard::new(reverse(north), size, (-dx, -dy));
            assert_eq!(a.corner().0 + b.corner().0 + size.0, 96);
            assert_eq!(a.corner().1 + b.corner().1 + size.1, 80);
            assert_eq!(a.door().x + b.door().x, 96 * MILLI_TILE);
            assert_eq!(a.door().y + b.door().y, 80 * MILLI_TILE);
            assert_eq!(reverse(a.at(-2, -2)), b.at(-2, -2));
            for i in 0..8 {
                assert_eq!(a.recruit(i, |_| true).map(reverse), b.recruit(i, |_| true));
            }
        }
    }
}

#[test]
fn occupied_front_does_not_reintroduce_a_global_tile_order() {
    let a = Yard::new((7, 7), (4, 4), (8, 11));
    let b = Yard::new((16, 16), (4, 4), (-8, -11));
    let open = |(x, y): Tile| y == 10 && (x == 6 || x == 8);
    assert_eq!(a.recruit(1, open), Some((6, 10)));
    assert_eq!(
        b.recruit(1, |(x, y)| open((23 - x, 23 - y))),
        Some((17, 13))
    );
    assert_eq!(a.recruit(1, |_| false), None);
}

// Keep seat, civ and IDs fixed. Only move the starting tile between map halves.
fn fixture(at: i32, enabled: bool) -> World {
    let mut f: Value =
        serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
    let mut config: MatchConfig = serde_json::from_value(f["config"].take()).unwrap();
    config.ruleset = Some(RulesetId::DesktopV1);
    config.map.placements.clear();
    config.map.player_starts = vec![PlayerStartSlot {
        player_index: 0,
        tile_x: at,
        tile_y: at,
    }];
    config.map.territory = Some(
        serde_json::from_value(json!({
            "tileRegionIndices": vec![0; config.map.terrain.len()],
            "regions": [{"id":"home","name":"Home","captureTile":{"x":6,"y":6},
                "values":[{"kind":"strategic_pass","tile":{"x":6,"y":6}}]}]
        }))
        .unwrap(),
    );
    let reg = &mut f["registry"];
    let civ = &mut reg["civilizations"][0];
    civ["startingUnits"] = json!([{"defId":"villager", "count":4}]);
    civ["hooks"] = json!([{"event":"onMatchStart","params":{"bonusSheep":2}}]);
    let defs = reg["entities"].as_array_mut().unwrap();
    let catalog: Value = serde_json::from_str(include_str!("../../ai/fixtures/pure.json")).unwrap();
    let catalog = catalog["definitions"].as_array().unwrap();
    for id in ["militia", "lumber_camp", "mining_camp"] {
        defs.push(catalog.iter().find(|d| d["id"] == id).unwrap().clone());
    }
    let mut sheep = defs.iter().find(|d| d["id"] == "villager").unwrap().clone();
    sheep["id"] = json!("yard_sheep");
    sheep["tags"] = json!(["herdable"]);
    sheep["resourceNode"] = json!({"resourceType":"food","initialAmount":100,
        "maxGatherers":1,"clearsObstacleOnDeplete":false,"isFarm":false});
    defs.push(sheep);
    let mut params = json!({"captureTicks":100,"captureRadiusTiles":2,"regionLossWeariness":1,
        "tributeGold":1,"tributeIntervalTicks":100});
    if enabled {
        params["inwardMuster"] = json!(true);
    }
    reg["triggers"] =
        json!([{"event":"onTick","actions":[{"type":"limited_war","params":params}]}]);
    let registry = ContentRegistry::from_json(&serde_json::to_vec(reg).unwrap()).unwrap();
    setup::assemble(Arc::new(registry), config).unwrap()
}

#[test]
fn actual_town_workers_sheep_and_company_exits_rotate_without_changing_seats() {
    let mut a = fixture(6, true);
    let mut b = fixture(17, true);
    assert_eq!(a.entities.iter().count(), 7);
    assert_eq!(b.entities.iter().count(), 7);
    for (left, right) in a.entities.iter().zip(b.entities.iter()) {
        assert_eq!(left.def_id, right.def_id);
        assert_eq!((left.x + right.x, left.y + right.y), (24_000, 24_000));
        if left.def_id == "town_center" {
            let p = left.rally_point.as_ref().unwrap();
            let q = right.rally_point.as_ref().unwrap();
            assert_eq!((p.x + q.x, p.y + q.y), (24_000, 24_000));
        }
    }
    let exit = |w: &mut World, x, y| {
        let producer = w
            .spawn_entity_at_tile(&setup::placement("market", 0, x, y), true)
            .unwrap();
        spawn_tiles(
            w,
            producer,
            0,
            w.definition(0, "villager").unwrap(),
            8,
            4,
            &[],
        )
    };
    let left = exit(&mut a, 3, 14);
    let right = exit(&mut b, 18, 7);
    assert_eq!((left.len(), right.len()), (8, 8));
    for (p, q) in left.iter().zip(&right) {
        assert_eq!((p.x + q.x, p.y + q.y), (23, 23));
    }
}

#[test]
fn player_rally_wins_but_unconfigured_maps_keep_the_old_south_door() {
    for enabled in [false, true] {
        let mut w = fixture(17, enabled);
        if !enabled {
            let tc = w
                .entities
                .iter()
                .find(|e| e.def_id == "town_center")
                .unwrap();
            assert_eq!((tc.tile_x, tc.tile_y), (Some(15), Some(15)));
            assert_eq!(tc.rally_point, Some(center((20, 20))));
        }
        let producer = w
            .spawn_entity_at_tile(&setup::placement("market", 0, 3, 14), true)
            .unwrap();
        let first = |world: &World| {
            spawn_tiles(
                world,
                producer,
                0,
                world.definition(0, "villager").unwrap(),
                1,
                4,
                &[],
            )
            .remove(0)
        };
        let south = Vec2i { x: 4, y: 17 };
        assert_eq!(
            first(&w),
            if enabled {
                Vec2i { x: 6, y: 15 }
            } else {
                south.clone()
            }
        );
        w.entities.get_mut(producer).unwrap().rally_point = Some(center((0, 15)));
        assert_eq!(
            first(&w),
            if enabled {
                Vec2i { x: 2, y: 15 }
            } else {
                south
            }
        );
    }
}
