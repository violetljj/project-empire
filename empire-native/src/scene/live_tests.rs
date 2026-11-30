use super::*;
use serde_json::json;

#[test]
fn authoritative_deltas_spawn_and_remove_instances_and_replace_the_view_on_reset() {
    let keys = ["villager", "house", "stone_mine"];
    let templates: Vec<_> = keys
        .iter()
        .enumerate()
        .map(|(i, key)| {
            json!({
                "id":key,"key":key,"primitives":[{"first_index":3*i,"index_count":3,"material":0}],
                "animations":{},"scale":1,"radius":1,"bottom":0,"top":2
            })
        })
        .collect();
    let catalog = serde_json::from_value(json!({"teams":[[0.1,0.2,0.3]],"neutral":[1,1,1],
        "templates":templates}))
    .unwrap();
    let mut world = World::new(catalog, None).unwrap();
    let ground = Draw {
        first_index: 0,
        index_count: 3,
        material: 0,
        first_instance: 0,
        instance_count: 1,
        bounds_min: [0.; 3],
        bounds_max: [32.; 3],
    };
    let heights = Heights {
        range: [0., 0.],
        grid: None,
        width: 32,
        height: 32,
        elevation: vec![0.; 32 * 32],
    };
    let mut instances = vec![Instance::zeroed()];
    let mut draws = vec![ground];
    let mut bones = vec![IDENTITY];
    let unit = LiveEntity {
        id: 7,
        model: "villager".into(),
        def_id: "villager".into(),
        kind: "unit".into(),
        action: "moving".into(),
        x: 2.,
        z: 6.,
        yaw: 1.,
        team: 0,
    };
    let fallback = LiveEntity {
        id: 8,
        kind: "building".into(),
        model: "unpacked_variant".into(),
        def_id: "house".into(),
        ..unit.clone()
    };
    let mut delta = LiveSnapshot {
        entities: vec![unit.clone(), fallback],
        ..Default::default()
    };
    assert!(world.apply(&delta, true, &mut instances));
    world.rebuild(&heights, &[], &mut instances, &mut draws, &mut bones);
    assert_eq!((instances.len(), world.missing), (3, 1));
    assert_eq!(
        instances[world.members[&7].instance].yaw_team,
        [1., 0.1, 0.2, 0.3]
    );

    delta.entities = vec![LiveEntity {
        x: 21.,
        z: 11.,
        ..unit.clone()
    }];
    delta.removed = vec![8];
    assert!(world.apply(&delta, false, &mut instances));
    world.rebuild(&heights, &[], &mut instances, &mut draws, &mut bones);
    world.sample(&heights, &[], &[], &mut instances, &mut bones, true);
    assert_eq!((instances.len(), draws.len(), world.missing), (2, 2, 0));
    assert_eq!(instances[1].position_scale, [21., 0., 11., 1.]);

    delta.entities = vec![LiveEntity { id: 9, ..unit }];
    delta.removed.clear();
    assert!(world.apply(&delta, true, &mut instances));
    world.rebuild(&heights, &[], &mut instances, &mut draws, &mut bones);
    assert_eq!(instances.len(), 2);
    assert!(!world.members.contains_key(&7));
    assert_eq!(
        instances[world.members[&9].instance].position_scale,
        [2., 0., 6., 1.]
    );
}

use bytemuck::Zeroable;
