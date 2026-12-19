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
        .insert_resource(WakeKit { material: Handle::default() })
        .add_systems(Update, draw_wakes);
    let hull = Hull { half_length: 1., half_beam: 0.45 };
    let owner = app.world_mut().spawn_empty().id();
    let id = app.world_mut().spawn(Wake::new(owner, &hull, Vec3::ZERO)).id();
    app.world_mut().entity_mut(owner).insert(Afloat {
        last: Vec3::ZERO, last_yaw: 0., speed: 0., turn: 0., phase: 0., wake: id,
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
