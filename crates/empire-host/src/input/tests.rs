use std::{sync::Arc, time::Instant};

use empire_contracts::generated::{EntityDef, EntityKind, SimCommand, Vec2i};
use glam::{IVec2, Vec2, Vec3};
use serde_json::{Value, json};

use crate::{
    clock::SimSpeed,
    fake,
    runner::{EntityView, WorldView},
    view::ViewSample,
};

use super::{
    BattlefieldContext, BattlefieldCursor, Modifiers, Selection, TargetOrder,
    frame::Frame,
    orders::{context_orders, cursor},
    picking::{PickGrid, PickShape, ScreenProjection, ScreenRect, ViewRay},
    placement_shapes::{gate_site, wall_path},
};

#[test]
fn marquee_benchmark_on_published_fake_units() {
    for count in [2_000, 4_000] {
        let host = fake::spawn(count, SimSpeed::Normal, true).expect("start paused fake match");
        let sample = host.sample_view();
        let context = BattlefieldContext::default();
        let frame = Frame::new(&sample.current, &context);
        let focus = Vec3::new(64.0, 0.0, 30.0);
        let view = glam::camera::rh::view::look_at_mat4(focus + Vec3::splat(40.0), focus, Vec3::Y);
        let clip =
            glam::camera::rh::proj::directx::orthographic(-82.5, 82.5, -55.0, 55.0, 1_000.0, 0.0);
        let viewport = ScreenRect::from_corners(Vec2::ZERO, Vec2::new(1_200.0, 800.0));
        let projection = ScreenProjection::new(clip * view, viewport);
        let mut selection = Selection::default();
        let mut samples = Vec::with_capacity(200);
        for round in 0..220 {
            let start = Instant::now();
            selection.marquee(
                &frame,
                &sample,
                &projection,
                projection.viewport,
                // Measure the full roster, not just the military subset.
                Modifiers {
                    ctrl: true,
                    ..Default::default()
                },
            );
            if round >= 20 {
                samples.push(start.elapsed());
            }
            assert_eq!(selection.ids.len(), count / 2);
        }
        samples.sort_unstable();
        let p99 = samples[197];
        eprintln!(
            "marquee total={count} selected={} p99_us={} max_us={}",
            count / 2,
            p99.as_micros(),
            samples[199].as_micros()
        );
    }
}

#[test]
fn gate_drag_direction_and_wall_bend_match_the_browser() {
    let start = IVec2::new(7, 9);
    let backward = gate_site(start, start - IVec2::X * 12, None, None);
    assert_eq!(backward.tile, IVec2::new(3, 9));
    assert_eq!(backward.size, IVec2::new(5, 1));
    let vertical = gate_site(start, start, Some(false), None);
    assert_eq!(vertical.tile, IVec2::new(7, 8));
    assert_eq!(vertical.size, IVec2::new(1, 3));
    assert_eq!(
        wall_path(IVec2::ZERO, IVec2::new(2, 2), true),
        [
            IVec2::ZERO,
            IVec2::X,
            IVec2::new(2, 0),
            IVec2::new(2, 1),
            IVec2::new(2, 2),
        ]
    );
    assert_eq!(wall_path(start, start + IVec2::Y * 50, false).len(), 20);
}

fn entity(id: u32, owner_id: i32, model_index: u32, x: i32, y: i32) -> EntityView {
    EntityView {
        id,
        owner_id,
        model_index,
        x,
        y,
        z: 0,
        radius_milli: 275,
        facing_milli_deg: 0,
        ..EntityView::default()
    }
}

#[test]
fn a_fight_across_a_work_site_does_not_conscript_the_workers() {
    let current = Arc::new(WorldView {
        model_ids: vec!["villager".into(), "spearman".into()].into(),
        entities: vec![
            entity(1, 1, 0, -500, 0),
            entity(2, 1, 1, 500, 0),
            entity(3, 2, 1, -500, 0),
            entity(4, 1, 1, 1500, 0), // projects beyond the right edge
        ],
        ..WorldView::default()
    });
    let sample = ViewSample {
        previous: current.clone(),
        current,
        alpha: 1.0,
    };
    let context = BattlefieldContext::default();
    let frame = Frame::new(&sample.current, &context);
    let full = ScreenRect::from_corners(Vec2::ZERO, Vec2::splat(100.));
    let workers = ScreenRect::from_corners(Vec2::ZERO, Vec2::new(49., 100.));
    let projection = ScreenProjection::new(glam::Mat4::IDENTITY, full);
    let drag = |rect, ctrl, alt| {
        let mut selection = Selection::default();
        let keys = Modifiers {
            ctrl,
            alt,
            ..Default::default()
        };
        selection.marquee(&frame, &sample, &projection, rect, keys);
        selection.ids
    };
    assert_eq!(drag(full, false, false), [2].into());
    assert_eq!(drag(full, false, true), [1].into());
    assert_eq!(drag(full, true, false), [1, 2].into());
    assert_eq!(drag(full, true, true), [2].into());
    assert_eq!(drag(workers, false, false), [1].into());
    assert!(drag(workers, true, true).is_empty());
    let beyond = ScreenRect::from_corners(Vec2::splat(-50.), Vec2::splat(150.));
    assert_eq!(drag(beyond, true, false), [1, 2].into());
    let mut selection = Selection::default();
    for time in [0.0, 0.2] {
        selection.click(
            Some(2),
            &frame,
            &sample,
            &projection,
            Modifiers::default(),
            time,
        );
    }
    assert_eq!(selection.ids, [2].into());
}

#[test]
fn tab_projects_only_the_actual_recipients_and_wraps_back_to_the_army() {
    let mut view = WorldView {
        model_ids: vec!["villager".into(), "spearman".into(), "scout_cavalry".into()].into(),
        entities: vec![
            entity(1, 1, 0, 0, 0),
            entity(2, 1, 1, 0, 0),
            entity(3, 1, 1, 0, 0),
            entity(4, 1, 2, 0, 0),
        ],
        map_width_tiles: 20,
        map_height_tiles: 20,
        ..Default::default()
    };
    let ctx = BattlefieldContext::default();
    let frame = Frame::new(&view, &ctx);
    let mut selection = Selection::default();
    selection.ids.extend(1..=4);
    selection.group(
        0,
        Modifiers {
            ctrl: true,
            ..Default::default()
        },
        0.,
        &frame,
    );
    for expected in [vec![1], vec![2, 3], vec![4], vec![1, 2, 3, 4]] {
        assert!(selection.cycle_subgroup(&frame));
        let command =
            super::targeting::minimap_move(&frame, &selection, Vec2::splat(8.), false).unwrap();
        let SimCommand::Move { entity_ids, .. } = command else {
            panic!("expected a move")
        };
        assert_eq!(entity_ids, expected);
        assert_eq!(selection.ids.iter().copied().collect::<Vec<_>>(), expected);
    }
    assert!(selection.cycle_subgroup(&frame));
    view.entities[0].death_tick = Some(2);
    let frame = Frame::new(&view, &ctx);
    selection.retain_live(&frame);
    assert!(selection.ids.is_empty());
    assert!(!selection.cycle_subgroup(&frame));
    selection.group(0, Modifiers::default(), 1., &frame);
    assert_eq!(selection.ids, [2, 3, 4].into());
    assert!(selection.cycle_subgroup(&frame));
    assert_eq!(selection.ids, [2, 3].into());
    selection.clear();
    assert!(!selection.cycle_subgroup(&frame));
}

#[test]
fn a_roster_click_only_narrows_live_own_units_in_the_displayed_group() {
    let mut view = WorldView {
        model_ids: vec!["foot".into(), "escort".into()].into(),
        entities: (1..=9).map(|id| entity(id, 1, 0, 0, 0)).collect(),
        ..WorldView::default()
    };
    view.entities[0].regiment_id = Some(3);
    view.entities[1].regiment_id = Some(3);
    view.entities[1].model_index = 1;
    view.entities[2].regiment_id = Some(4);
    view.entities[5].owner_id = 2;
    view.entities[6].death_tick = Some(0);
    view.entities[7].model_index = 1;
    let context = BattlefieldContext::default();
    let frame = Frame::new(&view, &context);
    let mut selection = Selection::default();
    selection.ids.extend(1..=8);
    for stale in [6, 7, 9, 42] {
        assert!(!selection.narrow_to(stale, &frame));
        assert_eq!(selection.ids.len(), 8);
    }
    assert!(selection.narrow_to(2, &frame));
    assert_eq!(selection.ids, [1, 2].into());
    selection.ids.extend(3..=8);
    selection.subgroup_model = Some(1);
    assert!(selection.narrow_to(4, &frame));
    assert_eq!(selection.ids, [4, 5].into());
    assert_eq!(selection.subgroup_model, None);
    assert!(!selection.narrow_to(2, &frame));
}

#[test]
fn picking_follows_interpolation_and_preserves_unit_priority_over_a_gate() {
    let current = Arc::new(WorldView {
        entities: vec![entity(1, 1, 0, 7_000, 5_000), entity(2, 1, 1, 5_000, 5_000)],
        ..WorldView::default()
    });
    let previous = Arc::new(WorldView {
        entities: vec![entity(1, 1, 0, 3_000, 5_000)],
        ..WorldView::default()
    });
    let sample = ViewSample {
        current,
        previous,
        alpha: 0.5,
    };
    let mut grid = PickGrid::default();
    grid.rebuild(&sample, |entity| {
        Some(if entity.id == 1 {
            PickShape::UNIT
        } else {
            PickShape {
                kind: EntityKind::Building,
                width_tiles: 3,
                height_tiles: 1,
                gate: true,
            }
        })
    });
    let ray = ViewRay::new(Vec3::new(5.0, 10.0, 5.0), Vec3::NEG_Y);
    assert_eq!(grid.cast(ray, 0.5), Some(1));
    assert_eq!(grid.cast(ray, 1.0), Some(2));
}

#[test]
fn angled_pick_selects_the_worker_in_a_one_tile_lane_but_still_deposits_at_the_granary() {
    let current = Arc::new(WorldView {
        entities: vec![
            entity(1, 1, 0, 5_500, 6_000),
            entity(2, 1, 0, 5_720, 6_520),
            entity(3, 1, 1, 4_000, 6_000),
            entity(4, 1, 1, 7_000, 6_000),
            entity(5, 2, 0, 5_500, 5_280),
            entity(6, 1, 0, 8_500, 6_000),
            entity(7, 2, 1, 10_000, 6_000),
            entity(8, 1, 0, 8_500, 3_000),
            entity(9, 2, 1, 10_000, 3_000),
            entity(10, 1, 0, 2_000, 2_000),
            entity(11, -1, 2, 2_420, 2_420),
            entity(12, 1, 0, 4_000, 2_000),
            entity(13, -1, 2, 4_420, 2_420),
            entity(14, 2, 0, 6_000, 2_000),
            entity(15, -1, 2, 6_420, 2_420),
        ],
        ..WorldView::default()
    });
    let sample = ViewSample {
        previous: current.clone(),
        current,
        alpha: 1.0,
    };
    let mut context = BattlefieldContext::default();
    context.set_definitions(
        [
            def("worker", "unit", &["villager"], json!({})),
            def("ram", "unit", &["military", "siege"], json!({})),
            def("oak", "resource", &["tree", "wood"], json!({})),
            def(
                "wall",
                "building",
                &["wall"],
                json!({"footprint":{"shape":"grid","tilesX":2,"tilesY":2,"passabilityMask":1}}),
            ),
            def(
                "granary",
                "building",
                &[],
                json!({
                    "footprint":{"shape":"grid","tilesX":2,"tilesY":2,"passabilityMask":1},
                    "dropOffResources":["food"]
                }),
            ),
        ],
        [],
    );
    context.publish_snapshot(
        serde_json::from_value(json!({
            "tick":0, "stateHash":0, "mapWidth":12, "mapHeight":10, "viewerPlayerId":1,
            "players":[], "projectiles":[], "fogGrid":{}, "events":[], "entities":[
                entity_state(1,1,"worker","unit",100,json!({"carryType":"food","carryAmount":5})),
                entity_state(2,1,"worker","unit",100,json!({})),
                entity_state(3,1,"granary","building",100,json!({})),
                entity_state(4,1,"granary","building",100,json!({})),
                entity_state(5,2,"worker","unit",100,json!({})),
                entity_state(6,1,"worker","unit",100,json!({})),
                entity_state(7,2,"granary","building",100,json!({})),
                entity_state(8,1,"ram","unit",100,json!({})),
                entity_state(9,2,"wall","building",100,json!({})),
                entity_state(10,1,"ram","unit",100,json!({})),
                entity_state(11,-1,"oak","resource",100,json!({})),
                entity_state(12,1,"worker","unit",100,json!({})),
                entity_state(13,-1,"oak","resource",100,json!({})),
                entity_state(14,2,"ram","unit",100,json!({})),
                entity_state(15,-1,"oak","resource",100,json!({})),
            ]
        }))
        .expect("wire snapshot"),
    );
    let frame = Frame::new(&sample.current, &context);
    let mut grid = PickGrid::default();
    grid.rebuild(&sample, |e| Some(frame.entity(e).shape()));
    let ray = |x, z| {
        ViewRay::new(
            Vec3::new(x, 0.475, z) + Vec3::splat(10.),
            -Vec3::ONE.normalize(),
        )
    };
    let pick = |x, z| grid.pick(ray(x, z), sample.alpha, &frame).expect("hit");
    let hit = pick(5.5, 6.0);
    assert_eq!((hit.selection, hit.target), (1, 4));
    assert_eq!(grid.cast(ray(5.5, 6.0), sample.alpha), Some(4));
    assert_eq!(pick(5.72, 6.52).selection, 2);
    assert_eq!(pick(5.32, 6.18).selection, 4); // grazing the worker's box
    assert_eq!(pick(7.0, 6.0).selection, 4);
    assert_eq!(pick(5.5, 5.28).selection, 4); // other player's unit
    assert_eq!(pick(8.5, 6.0).selection, 7); // other player's granary
    let siege = pick(8.5, 3.0);
    assert_eq!((siege.selection, siege.target), (8, 9));
    assert_eq!(pick(8.32, 3.18).selection, 9); // grazing the ram
    let woods = pick(2., 2.);
    assert_eq!((woods.selection, woods.target), (10, 11));
    assert_eq!(grid.cast(ray(2., 2.), sample.alpha), Some(11));
    assert_eq!(pick(2.18, 1.82).selection, 11); // grazing the soldier
    assert_eq!(pick(4., 2.).selection, 13); // no outline for a forester
    assert_eq!(pick(6., 2.).selection, 15); // never expose a hostile patrol
    assert!(grid.pick(ray(1.0, 1.0), sample.alpha, &frame).is_none());

    let worker = [frame.by_id(1).expect("worker")];
    let target = frame.by_id(hit.target);
    let ground = || Some(Vec2i { x: 5025, y: 5525 });
    assert_eq!(
        cursor(
            &frame,
            &worker,
            target,
            ground(),
            TargetOrder::Context,
            false
        ),
        BattlefieldCursor::Deposit
    );
    assert!(matches!(
        &context_orders(&frame, &worker, target, ground(), false)[..],
        [SimCommand::Gather {
            resource_entity_id: 4,
            ..
        }]
    ));
}

fn def(id: &str, kind: &str, tags: &[&str], attach: Value) -> EntityDef {
    let mut data = json!({ "id": id, "kind": kind, "name": id, "displayName": id, "visualAssetKey": id, "tags": tags,
        "footprint": { "shape": if kind == "unit" { "circle" } else { "grid" }, "passabilityMask": 1 } });
    data.as_object_mut()
        .expect("object")
        .extend(attach.as_object().expect("object").clone());
    serde_json::from_value(data).expect("valid fixture definition")
}

fn entity_state(id: i32, owner_id: i32, def_id: &str, kind: &str, hp: i32, extra: Value) -> Value {
    let mut data = json!({ "id": id, "defId": def_id, "kind": kind, "ownerId": owner_id,
        "archStyle": "west_europe", "age": "dark", "x": 1000, "y": 1000, "z": 0, "facingMilliDeg": 0,
        "hp": hp, "maxHp": 100, "action": "idle" });
    data.as_object_mut()
        .expect("object")
        .extend(extra.as_object().expect("object").clone());
    data
}

#[test]
fn specialist_workers_only_join_orders_for_their_resource() {
    let world = WorldView {
        model_ids: ["mason", "stone", "wood", "worker"]
            .map(String::from)
            .to_vec()
            .into(),
        entities: vec![
            entity(1, 1, 0, 1000, 1000),
            entity(2, -1, 1, 2000, 1000),
            entity(3, -1, 2, 1000, 2000),
            entity(4, 1, 3, 2000, 2000),
        ],
        ..WorldView::default()
    };
    let mut context = BattlefieldContext::default();
    context.set_definitions(
        [
            def(
                "mason",
                "unit",
                &["economic"],
                json!({"gatherer":{
                    "carryCapacity":16, "gatherPerTickMilli":{"stone":48,"wood":0}
                }}),
            ),
            def(
                "stone",
                "resource",
                &[],
                json!({"resourceNode":{"resourceType":"stone","initialAmount":80}}),
            ),
            def(
                "wood",
                "resource",
                &[],
                json!({"resourceNode":{"resourceType":"wood","initialAmount":80}}),
            ),
            def("worker", "unit", &["villager"], json!({})),
        ],
        [],
    );
    let frame = Frame::new(&world, &context);
    let crew = [
        frame.by_id(1).expect("mason"),
        frame.by_id(4).expect("villager"),
    ];
    let ground = || Some(Vec2i { x: 2000, y: 1000 });
    let ore = frame.by_id(2);
    let tree = frame.by_id(3);
    assert_eq!(
        cursor(
            &frame,
            &crew[..1],
            ore,
            ground(),
            TargetOrder::Context,
            false
        ),
        BattlefieldCursor::Mine
    );
    assert!(matches!(
        &context_orders(&frame, &crew[..1], ore, ground(), true)[..],
        [SimCommand::Gather { entity_ids, resource_entity_id: 2, queued: Some(true), .. }] if entity_ids == &[1]
    ));
    assert!(matches!(
        &context_orders(&frame, &crew[..1], tree, ground(), false)[..],
        [SimCommand::Move { .. }]
    ));
    assert!(matches!(
        &context_orders(&frame, &crew, tree, ground(), false)[..],
        [SimCommand::Gather { entity_ids, resource_entity_id: 3, .. }] if entity_ids == &[4]
    ));
}

#[test]
fn context_orders_preserve_target_precedence_and_command_wire_shape() {
    let view = WorldView {
        tick: 9,
        map_width_tiles: 4,
        map_height_tiles: 4,
        entities: vec![
            entity(1, 1, 0, 1000, 1000),
            entity(2, 1, 1, 1000, 1000),
            entity(3, -1, 2, 1000, 1000),
            entity(4, 1, 3, 1000, 1000),
            entity(5, 2, 4, 1000, 1000),
            entity(6, 1, 5, 1000, 1000),
            entity(7, -1, 6, 1000, 1000),
            entity(8, -1, 7, 1000, 1000),
            entity(9, 1, 6, 1000, 1000),
            entity(10, 2, 6, 1000, 1000),
            entity(11, -1, 8, 1000, 1000),
            entity(12, -1, 8, 1000, 1000),
            entity(13, -1, 8, 2000, 2000),
        ],
        region_blockers: [8, 11, 13].into(),
        ..WorldView::default()
    };
    let mut context = BattlefieldContext::default();
    context.set_definitions(
        [
            def("worker", "unit", &["villager"], json!({})),
            def(
                "town",
                "building",
                &["town_center"],
                json!({"garrison":{"capacity":1,"allowedTags":["villager"]},
            "production":{"trainableIds":["worker"]},"dropOffResources":["food"]}),
            ),
            def(
                "oak",
                "resource",
                &["tree"],
                json!({"resourceNode":{"resourceType":"wood","initialAmount":10}}),
            ),
            def("cart", "unit", &["trade"], json!({})),
            def("knight", "unit", &["military"], json!({})),
            def("priest", "unit", &["monk"], json!({})),
            def("station", "building", &["neutral_market"], json!({})),
            def("camp", "building", &[], json!({})),
            def("beast", "resource", &["wildlife"], json!({})),
        ],
        [],
    );
    let player = |id| {
        json!({ "playerId": id, "name": "seat", "civId":"fixture", "archStyle":"west_europe", "team": id,
        "colorIndex": 0, "age":"dark", "resources": {"food":100}, "population":1, "populationCap":10, "idleVillagerIds":[],
        "researchedTechIds":[], "score":0, "defeated":false })
    };
    let fog_grid = (0..16)
        .map(|index| (index.to_string(), json!(if index == 10 { 1 } else { 2 })))
        .collect::<serde_json::Map<_, _>>();
    context.publish_snapshot(serde_json::from_value(json!({ "tick":9, "stateHash":0, "mapWidth":4, "mapHeight":4,
        "viewerPlayerId":1, "players":[player(1),player(2)], "entities":[
            entity_state(1,1,"worker","unit",50,json!({"carryType":"food","carryAmount":5})),
            entity_state(2,1,"town","building",60,json!({})), entity_state(3,-1,"oak","resource",10,json!({"resourceRemaining":10})),
            entity_state(4,1,"cart","unit",100,json!({})), entity_state(5,2,"knight","unit",100,json!({})),
            entity_state(6,1,"priest","unit",100,json!({})), entity_state(7,-1,"station","building",100,json!({})),
            entity_state(8,-1,"camp","building",100,json!({})),
            entity_state(9,1,"station","building",100,json!({})),
            entity_state(10,2,"station","building",100,json!({})),
            entity_state(11,-1,"beast","resource",100,json!({})),
            entity_state(12,-1,"beast","resource",100,json!({})),
            entity_state(13,-1,"beast","resource",100,json!({"x":2000,"y":2000})),
        ], "projectiles":[],"fogGrid": fog_grid,"events":[] })).expect("wire snapshot"));
    let frame = Frame::new(&view, &context);
    assert!(!frame.wild_guard(8), "a fixed camp is not wildlife");
    assert!(frame.wild_guard(11));
    assert!(!frame.wild_guard(12), "visible, not guarding");
    assert!(!frame.wild_guard(13), "remembered only");
    let at = || Some(Vec2i { x: 1000, y: 1000 });
    let play = |ids: &[u32], target: u32, shift| {
        let selected = ids
            .iter()
            .filter_map(|id| frame.by_id(*id))
            .collect::<Vec<_>>();
        let hit = frame.by_id(target);
        (
            cursor(&frame, &selected, hit, at(), TargetOrder::Context, shift),
            context_orders(&frame, &selected, hit, at(), shift),
        )
    };
    assert!(
        matches!(play(&[1], 2, false), (BattlefieldCursor::Garrison, orders) if matches!(&orders[..], [SimCommand::Garrison { building_id: 2, .. }]))
    );
    assert!(
        matches!(play(&[1], 2, true), (BattlefieldCursor::Repair, orders) if matches!(&orders[..], [SimCommand::Repair { target_entity_id: 2, queued: Some(true), .. }]))
    );
    assert!(
        matches!(play(&[1], 3, true), (BattlefieldCursor::Chop, orders) if matches!(&orders[..], [SimCommand::Gather { resource_entity_id: 3, queued: Some(true), .. }]))
    );
    assert!(
        matches!(play(&[4], 7, false), (BattlefieldCursor::Trade, orders) if matches!(&orders[..], [SimCommand::Trade { target_market_id: 7, .. }]))
    );
    assert!(
        matches!(play(&[4], 9, false), (BattlefieldCursor::Trade, orders) if matches!(&orders[..], [SimCommand::Trade { target_market_id: 9, .. }]))
    );
    let (cursor, orders) = play(&[4], 10, false);
    assert!(!matches!(cursor, BattlefieldCursor::Trade));
    assert!(
        !orders
            .iter()
            .any(|order| matches!(order, SimCommand::Trade { .. }))
    );
    assert!(
        matches!(play(&[1], 8, false), (BattlefieldCursor::Attack, orders) if matches!(&orders[..], [SimCommand::AttackTarget { target_entity_id: 8, .. }]))
    );
    assert!(
        matches!(play(&[6], 1, false), (BattlefieldCursor::Heal, orders) if matches!(&orders[..], [SimCommand::Gather { resource_entity_id: 1, .. }]))
    );
    assert!(
        matches!(play(&[6], 5, false), (BattlefieldCursor::Convert, orders) if matches!(&orders[..], [SimCommand::AttackTarget { target_entity_id: 5, .. }]))
    );
    assert!(
        matches!(play(&[2], 3, false), (BattlefieldCursor::Rally, orders) if matches!(&orders[..], [SimCommand::SetRally { target_entity_id: Some(3), .. }]))
    );
    let mut selection = Selection::default();
    selection.ids.extend([1, 2, 4, 5]);
    assert!(
        matches!(super::targeting::minimap_move(&frame, &selection, Vec2::new(1.25, 2.5), true),
        Some(SimCommand::Move { entity_ids, target: Vec2i { x: 1250, y: 2500 }, queued: Some(true), .. })
            if entity_ids == [1, 4])
    );
    assert!(
        super::targeting::minimap_move(&frame, &selection, Vec2::new(4.0, 2.5), false).is_none()
    );
}

#[test]
fn prisoners_neither_take_marquee_priority_nor_receive_march_orders() {
    let captive = |id, kneeling| EntityView {
        look: crate::runner::ActorLook::Captive {
            kneeling,
            former_owner: 2,
        },
        ..entity(id, 1, 1, -500, 0)
    };
    let current = Arc::new(WorldView {
        model_ids: vec!["villager".into(), "spearman".into()].into(),
        entities: vec![
            entity(1, 1, 0, -500, 0),
            captive(2, false),
            captive(3, true),
            entity(4, 1, 1, 500, 0),
        ],
        map_width_tiles: 20,
        map_height_tiles: 20,
        ..WorldView::default()
    });
    let sample = ViewSample {
        previous: current.clone(),
        current,
        alpha: 1.0,
    };
    let context = BattlefieldContext::default();
    let frame = Frame::new(&sample.current, &context);
    let full = ScreenRect::from_corners(Vec2::ZERO, Vec2::splat(100.));
    let left = ScreenRect::from_corners(Vec2::ZERO, Vec2::new(49., 100.));
    let projection = ScreenProjection::new(glam::Mat4::IDENTITY, full);
    let mut selection = Selection::default();
    selection.marquee(&frame, &sample, &projection, left, Modifiers::default());
    assert_eq!(selection.ids, [1].into());
    selection.marquee(&frame, &sample, &projection, full, Modifiers::default());
    assert_eq!(selection.ids, [4].into());
    // Even a stale selection captured before the transition must be safe.
    selection.ids.extend([2, 3]);
    let command = super::targeting::minimap_move(&frame, &selection, Vec2::splat(8.), false);
    assert!(matches!(command, Some(SimCommand::Move { entity_ids, .. }) if entity_ids == [4]));
    selection.retain_live(&frame);
    assert_eq!(selection.ids, [4].into());
}

#[test]
fn held_corpse_cannot_be_selected_after_leaving_the_live_seat_view() {
    let view = EntityView {
        death_tick: Some(4),
        ..EntityView::default()
    };
    let actor = super::actor::Actor {
        view: &view,
        state: None,
        def: None,
        def_id: "villager",
    };
    assert!(!actor.live());
}
