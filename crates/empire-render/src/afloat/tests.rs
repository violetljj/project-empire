use super::*;
use crate::vat::Playback;
use std::time::Duration;

fn mark(z: f32) -> Mark {
    Mark {
        stern: Vec3::Z * z,
        bow: Vec3::Z * (z + 1.),
        right: Vec3::X, sailed: z, at: 0., beam: 0.25, strength: 1.,
    }
}

#[test]
fn an_anchored_boat_never_uploads_a_zero_vertex_mesh() {
    let mut app = App::new();
    app.init_resource::<Playback>()
        .init_resource::<Time>()
        .init_resource::<Assets<Mesh>>()
        .init_resource::<WakeKit>()
        .add_systems(Update, draw_wakes);
    let hull = Hull { half_length: 1., half_beam: 0.45 };
    let owner = app.world_mut().spawn_empty().id();
    let id = app.world_mut().spawn(Wake::new(owner, &hull, Vec3::ZERO)).id();
    app.world_mut().entity_mut(owner).insert(Afloat {
        last: Vec3::ZERO, last_yaw: 0., speed: 0., turn: 0., phase: 0., wake: id, line: Entity::PLACEHOLDER,
    });
    app.update();
    assert!(app.world().get::<Mesh3d>(id).is_none());
    app.world_mut().get_mut::<Wake>(id).unwrap().marks.push_back(mark(0.));
    app.update();
    assert!(app.world().get::<Mesh3d>(id).is_none());
    app.world_mut().get_mut::<Wake>(id).unwrap().marks.push_back(mark(0.2));
    app.update();
    let mesh = app.world().get::<Mesh3d>(id).unwrap().0.clone();
    assert_eq!(app.world().resource::<Assets<Mesh>>().get(&mesh).unwrap().count_vertices(), 12);

    // A long pause neither erases the trail nor adds marks. Only elapsed
    // action time counts towards the bubbles' lifetime.
    app.world_mut().resource_mut::<Playback>().switch(Duration::ZERO);
    app.world_mut().resource_mut::<Time>().advance_by(Duration::from_secs(5));
    app.update();
    assert_eq!(app.world().get::<Mesh3d>(id).unwrap().0, mesh);
    assert_eq!(app.world().get::<Wake>(id).unwrap().marks.len(), 2);
    app.world_mut().resource_mut::<Playback>().switch(Duration::from_secs(5));
    app.world_mut().resource_mut::<Time>().advance_by(Duration::from_secs(2));
    app.update();
    assert!(app.world().get::<Mesh3d>(id).is_none());
    assert!(app.world().get::<MeshMaterial3d<StandardMaterial>>(id).is_none());
    assert!(app.world().get::<Wake>(id).unwrap().marks.is_empty());
    app.world_mut().despawn(owner);
    app.update();
    assert!(app.world().get::<Wake>(id).is_none());
}

#[test]
fn waterline_follows_only_the_visible_root_and_retires_on_land() {
    use bevy::{
        app::TaskPoolPlugin, camera::visibility::VisibilityPlugin,
        mesh::skinning::SkinnedMeshInverseBindposes,
    };
    use empire_contracts::map::{MapDocument, TerrainType};
    use empire_host::battlefield::BattlefieldMap as Map;
    let document = MapDocument {
        format_version: 1,
        id: "jetty".into(),
        name: String::new(),
        template_id: String::new(),
        seed: 3,
        width: 2,
        height: 1,
        elevation: vec![0; 2],
        terrain: vec![TerrainType::ShallowWater, TerrainType::Dirt],
        player_starts: vec![],
        placements: vec![],
        bridges: None,
        territory: None,
        triggers: vec![],
    };
    let mut app = App::new();
    // VisibilityPlugin supplies Mesh3d's visibility contract and propagates
    // the actor's fog state to its contact patch, as in the desktop client.
    app.add_plugins((TaskPoolPlugin::default(), VisibilityPlugin))
        .init_resource::<Assets<Mesh>>()
        .init_resource::<Assets<SkinnedMeshInverseBindposes>>();
    app.insert_resource(BattlefieldMap::from(Map {
        document: document.into(),
        water_areas: vec![],
        cliffs: vec![],
        rock_cells: vec![],
        decorations: vec![],
        seats: vec![],
        resource_points: vec![],
        placed_count: 0,
        initial_entities: vec![],
        forest_entities: vec![],
    }))
    .init_resource::<Time>()
    .init_resource::<Playback>()
    .init_resource::<WakeKit>()
    .add_systems(Update, float_hulls);
    let hull = Hull {
        half_length: 1.,
        half_beam: 0.58,
    };
    let vessel = app
        .world_mut()
        .spawn((hull, Transform::from_xyz(0.5, 0., 0.5), Visibility::Visible))
        .with_child((MeshTag::new(0), Transform::IDENTITY))
        .id();
    app.update();
    let line = app.world().get::<Afloat>(vessel).unwrap().line;
    assert_eq!(app.world().get::<ChildOf>(line).unwrap().parent(), vessel);
    assert_eq!(
        app.world().get::<Visibility>(line),
        Some(&Visibility::Inherited)
    );
    let patch = *app.world().get::<Transform>(line).unwrap();
    assert!(patch.translation.y > 0. && patch.translation.y < LIFT);
    assert!(patch.scale.x < 0.58);
    assert!(app.world().get::<InheritedVisibility>(line).unwrap().get());
    app.world_mut()
        .entity_mut(vessel)
        .insert(Visibility::Hidden);
    app.update();
    assert!(!app.world().get::<InheritedVisibility>(line).unwrap().get());
    assert_eq!(app.world().get::<Transform>(line), Some(&patch));
    app.world_mut()
        .get_mut::<Transform>(vessel)
        .unwrap()
        .translation
        .x = 1.5;
    app.update();
    assert!(app.world().get::<Afloat>(vessel).is_none());
    assert!(app.world().get_entity(line).is_err());
}
