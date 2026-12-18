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
                Modifiers::default(),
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
        ],
        region_blockers: [8].into(),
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
        ],
        [],
    );
    let player = |id| {
        json!({ "playerId": id, "name": "seat", "civId":"fixture", "archStyle":"west_europe", "team": id,
        "colorIndex": 0, "age":"dark", "resources": {"food":100}, "population":1, "populationCap":10, "idleVillagerIds":[],
        "researchedTechIds":[], "score":0, "defeated":false })
    };
    let fog_grid = (0..16)
        .map(|index| (index.to_string(), json!(2)))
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
        ], "projectiles":[],"fogGrid": fog_grid,"events":[] })).expect("wire snapshot"));
    let frame = Frame::new(&view, &context);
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
