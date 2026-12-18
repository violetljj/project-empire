use super::*;
use bevy::asset::RenderAssetUsages;
use bevy::mesh::PrimitiveTopology;
use std::f32::consts::{FRAC_PI_2, PI};

const COURT: Vec2 = Vec2::new(2., 1.5);
const TIPS: [[f32; 3]; 6] = [
    [2., 0., 1.5],
    [-2.30, 2., 1.71],
    [0., 2.7, 0.],
    [2.26, 2.2, -1.8],
    [2., 1.39, 1.5],
    [1.2, 2.1, -0.56],
];

fn scene() -> (App, Handle<Mesh>) {
    let mut app = App::new();
    app.init_resource::<Assets<Mesh>>()
        .add_systems(PostUpdate, fit);
    let mut source = Mesh::new(
        PrimitiveTopology::TriangleList,
        RenderAssetUsages::default(),
    );
    source.insert_attribute(Mesh::ATTRIBUTE_POSITION, TIPS.to_vec());
    source.insert_attribute(Mesh::ATTRIBUTE_COLOR, vec![[0.3_f32, 0.5, 0.9, 1.]; 6]);
    let full = app.world_mut().resource_mut::<Assets<Mesh>>().add(source);
    (app, full)
}

fn lot(app: &mut App, half: Vec2, x: f32, z: f32) -> Entity {
    let mut plot = Plot::new("barracks", 0, 1, half.max_element());
    plot.half = half;
    app.world_mut()
        .spawn((plot, Transform::from_xyz(x, 0., z)))
        .id()
}

fn attach(app: &mut App, actor: Entity, full: &Handle<Mesh>) -> Entity {
    let roof = app
        .world_mut()
        .spawn((
            Mesh3d(full.clone()),
            Eave {
                actor,
                model_scale: Vec2::ONE,
                full: full.clone(),
            },
        ))
        .id();
    app.world_mut().entity_mut(actor).add_child(roof);
    roof
}

fn shown(app: &App, roof: Entity) -> AssetId<Mesh> {
    app.world().get::<Mesh3d>(roof).unwrap().0.id()
}

fn positions(app: &App, id: AssetId<Mesh>) -> &[[f32; 3]] {
    let source = app.world().resource::<Assets<Mesh>>().get(id).unwrap();
    match source.attribute(Mesh::ATTRIBUTE_POSITION) {
        Some(VertexAttributeValues::Float32x3(data)) => data,
        _ => panic!("missing positions"),
    }
}

#[test]
fn adjoining_then_razing_restores_the_painted_mesh_and_reuses_the_profile() {
    let (mut app, full) = scene();
    let owner = lot(&mut app, COURT, 0., 0.);
    let roof = attach(&mut app, owner, &full);
    let remote = lot(&mut app, COURT, 16., 0.);
    let other = attach(&mut app, remote, &full);
    app.update();
    assert_eq!(shown(&app, roof), full.id());
    assert_eq!(app.world().resource::<Assets<Mesh>>().len(), 1);

    let next = lot(&mut app, Vec2::ONE, 3., 0.);
    app.update();
    let narrow = shown(&app, roof);
    assert_ne!(narrow, full.id());
    assert_eq!(shown(&app, other), full.id());
    assert_eq!(positions(&app, full.id()), &TIPS);
    let p = positions(&app, narrow);
    for i in [0, 2, 5] {
        assert_eq!(p[i], TIPS[i]);
    }
    for i in [1, 3] {
        assert!((p[i][0].abs() - 1.988).abs() < 1e-5);
        assert!((p[i][2].abs() - 1.488).abs() < 1e-5);
    }
    assert!(p[4][0] < 2. && p[4][0] > 1.8);
    assert_eq!(p[4][1], TIPS[4][1]);
    let meshes = app.world().resource::<Assets<Mesh>>();
    let fitted = meshes.get(narrow).unwrap();
    assert!(tucked(fitted, COURT).is_none());
    assert!(matches!(fitted.attribute(Mesh::ATTRIBUTE_COLOR),
        Some(VertexAttributeValues::Float32x4(data)) if data[0] == [0.3, 0.5, 0.9, 1.]));

    app.world_mut().entity_mut(next).despawn();
    app.update();
    assert_eq!(shown(&app, roof), full.id());
    lot(&mut app, Vec2::ONE, 16., -2.5);
    app.update();
    assert_eq!(shown(&app, other), narrow);
    assert_eq!(app.world().resource::<Assets<Mesh>>().len(), 2);
}

#[test]
fn turning_a_lot_in_place_rechecks_its_corner_without_turning_the_mesh_twice() {
    let (mut app, full) = scene();
    let owner = lot(&mut app, COURT, 0., 0.);
    let neighbour = lot(&mut app, Vec2::ONE, 3., 2.5);
    app.update(); // The atlas can finish loading after the buildings were placed.
    let roof = attach(&mut app, owner, &full);
    app.update();
    let narrow = shown(&app, roof);
    assert_ne!(narrow, full.id());
    let turn = Quat::from_rotation_y(FRAC_PI_2);
    assert!(world_half(COURT, turn).abs_diff_eq(Vec2::new(1.5, 2.), 1e-5));
    assert!(world_half(COURT, Quat::from_rotation_y(PI)).abs_diff_eq(COURT, 1e-5));
    app.world_mut()
        .get_mut::<Transform>(owner)
        .unwrap()
        .rotation = turn;
    app.update();
    assert_eq!(shown(&app, roof), full.id());
    for (x, expected) in [(2.5, narrow), (3.5, full.id()), (2.5, narrow)] {
        app.world_mut()
            .entity_mut(neighbour)
            .insert(Transform::from_xyz(x, 0., 3.));
        app.update();
        assert_eq!(shown(&app, roof), expected);
    }
    assert_eq!(
        app.world().get::<Transform>(owner).unwrap().scale,
        Vec3::ONE
    );
    assert_eq!(app.world().resource::<Assets<Mesh>>().len(), 2);
}

#[test]
fn a_shared_fallback_in_a_different_local_plot_does_not_inherit_the_first_cut() {
    let (mut app, full) = scene();
    let owner = lot(&mut app, COURT, 0., 0.);
    let roof = attach(&mut app, owner, &full);
    lot(&mut app, Vec2::ONE, 0., 2.5);
    app.update();
    let narrow = shown(&app, roof);
    app.world_mut().get_mut::<Plot>(owner).unwrap().half.x = 2.5;
    app.update();
    let wider = shown(&app, roof);
    assert_ne!(wider, narrow);
    assert_eq!(positions(&app, wider)[1][0], TIPS[1][0]);
    assert!(positions(&app, wider)[1][2] < 1.5);
    app.world_mut().entity_mut(owner).remove::<Plot>();
    app.update();
    assert_eq!(shown(&app, roof), full.id());
}

#[test]
fn an_old_square_site_closes_at_the_kerb_but_bends_in_original_mesh_space() {
    let (mut app, full) = scene();
    let owner = lot(&mut app, Vec2::splat(1.5), 0., 0.);
    let roof = attach(&mut app, owner, &full);
    app.world_mut().get_mut::<Eave>(roof).unwrap().model_scale = Vec2::new(0.75, 1.);
    let neighbour = lot(&mut app, Vec2::ONE, 3., 0.);
    app.update();
    assert_eq!(shown(&app, roof), full.id());
    app.world_mut()
        .get_mut::<Transform>(neighbour)
        .unwrap()
        .translation
        .x = 2.5;
    app.update();
    let p = positions(&app, shown(&app, roof));
    assert!((p[3][0] * 0.75 - 1.491).abs() < 1e-5);
    assert_eq!(p[0], TIPS[0]);
}

#[test]
fn moving_units_and_turning_mill_parts_do_not_dirty_the_street() {
    let mut app = App::new();
    app.add_systems(PostUpdate, |changes: Query<(), LayoutChange>| {
        assert!(changes.is_empty());
    });
    let unit = app.world_mut().spawn(Transform::default()).id();
    let wheel = app.world_mut().spawn(Transform::default()).id();
    app.update();
    app.world_mut()
        .get_mut::<Transform>(unit)
        .unwrap()
        .translation
        .x = 8.;
    app.world_mut()
        .get_mut::<Transform>(wheel)
        .unwrap()
        .rotation = Quat::from_rotation_x(0.5);
    app.update();
}
