use std::time::Duration;

use bevy::{
    camera::{CameraProjection, ComputedCameraValues, RenderTargetInfo, ScalingMode},
    input::{
        mouse::{MouseScrollUnit, MouseWheel},
        touch::TouchPhase,
    },
    prelude::*,
    time::TimeUpdateStrategy,
    window::{PrimaryWindow, WindowResolution},
};
use empire_contracts::generated::{SimCommand, Vec2i};
use serde_json::json;

use empire_client_core::HostRuntime;
use empire_host::SimSpeed;

use super::{
    BattlefieldCursor, BattlefieldFocus, BattlefieldInput, InputPlugin, InputPresentation,
    OrderEcho, OrderEchoKind, OrderEchoMode, Selection, TargetOrder, screen_projection, view_ray,
};

const RESOLUTION: UVec2 = UVec2::new(1_200, 800);

mod field;
mod interrupt;
mod rescue;

fn camera() -> (Camera, Transform) {
    look_camera(Vec3::new(64.0, 0.0, 30.0), 110.0)
}

fn look_camera(focus: Vec3, viewport_height: f32) -> (Camera, Transform) {
    let mut projection = OrthographicProjection {
        scaling_mode: ScalingMode::FixedVertical { viewport_height },
        ..OrthographicProjection::default_3d()
    };
    projection.update(RESOLUTION.x as f32, RESOLUTION.y as f32);
    let camera = Camera {
        computed: ComputedCameraValues {
            clip_from_view: projection.get_clip_from_view(),
            target_info: Some(RenderTargetInfo {
                physical_size: RESOLUTION,
                scale_factor: 1.0,
            }),
            ..default()
        },
        ..default()
    };
    let transform =
        Transform::from_translation(focus + Vec3::splat(40.0)).looking_at(focus, Vec3::Y);
    (camera, transform)
}

#[test]
fn risk_scene_camera_projects_and_picks_the_same_ground_point() {
    let (camera, pose) = look_camera(Vec3::ZERO, 34.0);
    let pose = GlobalTransform::from(pose);
    let projection = screen_projection(&camera, &pose).expect("risk scene camera");
    let point = Vec3::new(4.25, 0.0, 7.5);
    let cursor = projection.project(point).expect("point in front of camera");
    assert!(projection.viewport.contains(cursor));
    let ray = camera
        .viewport_to_world(&pose, cursor)
        .expect("orthographic ray");
    let hit = super::picking::plane_hit(view_ray(ray), 0.0).expect("y=0 plane");
    assert!(hit.distance(point) < 0.001);
}

fn fake_app(count: usize) -> App {
    let mut app = App::new();
    let runtime =
        empire_host::fake::spawn(count, SimSpeed::Normal, true).expect("start paused fake match");
    app.add_plugins((MinimalPlugins, TransformPlugin, InputPlugin))
        .insert_resource(HostRuntime::from(runtime))
        .init_resource::<ButtonInput<KeyCode>>()
        .init_resource::<ButtonInput<MouseButton>>();
    app.world_mut().spawn((
        PrimaryWindow,
        Window {
            focused: true,
            resolution: WindowResolution::new(RESOLUTION.x, RESOLUTION.y),
            ..default()
        },
    ));
    let (camera, transform) = camera();
    app.world_mut()
        .spawn((Camera3d::default(), camera, transform));
    app.update();
    app
}

fn set_cursor(app: &mut App, point: Vec2) {
    let mut query = app
        .world_mut()
        .query_filtered::<&mut Window, With<PrimaryWindow>>();
    query
        .single_mut(app.world_mut())
        .expect("test window")
        .set_cursor_position(Some(point));
}

#[test]
fn wheel_over_the_hud_is_discarded_and_page_keys_zoom_with_keyboard_focus() {
    let mut app = fake_app(2);
    app.insert_resource(TimeUpdateStrategy::ManualDuration(Duration::from_millis(
        16,
    )));
    let world = app.world_mut();
    let window = world
        .query_filtered::<Entity, With<PrimaryWindow>>()
        .single(world)
        .unwrap();
    let camera = world
        .query_filtered::<Entity, With<Camera3d>>()
        .single(world)
        .unwrap();
    world
        .entity_mut(camera)
        .insert(Projection::Orthographic(OrthographicProjection {
            scaling_mode: ScalingMode::FixedVertical {
                viewport_height: 34.0,
            },
            ..OrthographicProjection::default_3d()
        }));
    set_cursor(&mut app, Vec2::new(700.0, 300.0));
    let height = |app: &App| {
        let Projection::Orthographic(orthographic) = app.world().get::<Projection>(camera).unwrap()
        else {
            panic!("expected orthographic camera");
        };
        let ScalingMode::FixedVertical { viewport_height } = orthographic.scaling_mode else {
            panic!("expected fixed height");
        };
        viewport_height
    };
    let scroll = |app: &mut App| {
        app.world_mut().write_message(MouseWheel {
            unit: MouseScrollUnit::Pixel,
            x: 0.0,
            y: 25.0,
            window,
            phase: TouchPhase::Moved,
        });
        app.update();
    };

    app.world_mut().resource_mut::<BattlefieldFocus>().pointer = true;
    scroll(&mut app);
    app.world_mut().resource_mut::<BattlefieldFocus>().pointer = false;
    app.update();
    assert_eq!(height(&app), 34.0);
    app.world_mut()
        .get_mut::<Window>(window)
        .unwrap()
        .set_cursor_position(None);
    app.world_mut()
        .resource_mut::<BattlefieldFocus>()
        .cursor_pixels = Some(Vec2::new(700.0, 300.0));
    scroll(&mut app);
    let after_wheel = height(&app);
    assert!((34.0 * 0.88_f32.powf(0.25)..34.0).contains(&after_wheel));

    app.world_mut()
        .resource_mut::<ButtonInput<KeyCode>>()
        .press(KeyCode::PageDown);
    app.update();
    assert!(height(&app) > after_wheel);
}

#[test]
fn edge_pan_uses_physical_pixels_and_requires_the_pointer_inside_the_window() {
    let size = RESOLUTION.as_vec2();
    assert_eq!(
        super::edge_pan_axes(Vec2::new(10.0, 790.0), size),
        Vec2::new(-1.0, 1.0)
    );
    assert_eq!(
        super::edge_pan_axes(Vec2::new(11.0, 789.0), size),
        Vec2::ZERO
    );
    assert_eq!(
        super::edge_pan_axes(Vec2::new(1200.0, 5.0), size),
        Vec2::ZERO
    );
}

fn mouse_button(app: &mut App, button: MouseButton, down: bool) {
    let mut buttons = app.world_mut().resource_mut::<ButtonInput<MouseButton>>();
    if down {
        buttons.press(button);
    } else {
        buttons.release(button);
    }
    app.update();
    let mut buttons = app.world_mut().resource_mut::<ButtonInput<MouseButton>>();
    buttons.clear_just_pressed(button);
    buttons.clear_just_released(button);
}

#[test]
fn native_hit_survives_a_missing_winit_cursor_but_never_clicks_through_a_modal() {
    let mut app = fake_app(2_000);
    let (camera, pose) = camera();
    let pose = GlobalTransform::from(pose);
    let projection = screen_projection(&camera, &pose).expect("camera setup");
    let first = app
        .world()
        .resource::<HostRuntime>()
        .sample_view()
        .current
        .entities[0];
    let point = Vec3::new(first.x as f32 / 1_000.0, 0.0, first.y as f32 / 1_000.0);
    // A field release followed by entry into the webview leaves Window's
    // cursor empty. The native hook still carries the field coordinates.
    {
        let mut focus = app.world_mut().resource_mut::<BattlefieldFocus>();
        focus.cursor_pixels = Some(projection.project(point).expect("unit on screen"));
        focus.modal = true;
    }
    mouse_button(&mut app, MouseButton::Left, true);
    mouse_button(&mut app, MouseButton::Left, false);
    assert!(
        app.world()
            .resource::<InputPresentation>()
            .selected_ids()
            .is_empty()
    );

    app.world_mut().resource_mut::<BattlefieldFocus>().modal = false;
    mouse_button(&mut app, MouseButton::Left, true);
    mouse_button(&mut app, MouseButton::Left, false);
    assert_eq!(
        app.world().resource::<InputPresentation>().selected_ids(),
        &[first.id]
    );
    let destination = Vec3::new(20.25, 0.0, 60.0);
    app.world_mut()
        .resource_mut::<BattlefieldFocus>()
        .cursor_pixels = Some(projection.project(destination).expect("target on screen"));
    mouse_button(&mut app, MouseButton::Right, true);
    mouse_button(&mut app, MouseButton::Right, false);
    let echoes = app.world().resource::<InputPresentation>().order_echoes();
    assert_eq!(echoes.len(), 1);
    assert_eq!(echoes[0].kind, OrderEchoKind::Move);
    assert_eq!(echoes[0].point, Vec2::new(destination.x, destination.z));
    assert_eq!(
        app.world()
            .resource::<HostRuntime>()
            .sample_view()
            .current
            .tick,
        0
    );
}

#[test]
fn fast_marquee_keeps_both_corners_even_when_one_update_receives_the_entire_drag() {
    fast_marquee(false, true);
    fast_marquee(false, false);
}

#[test]
fn leaving_the_window_after_release_does_not_lose_the_marquee() {
    fast_marquee(true, true);
}

fn fast_marquee(leave_after_release: bool, mixed: bool) {
    use bevy::{
        input::{ButtonState, mouse::MouseButtonInput},
        window::WindowEvent,
    };

    let mut app = fake_app(10);
    let world = app.world_mut();
    let window = world
        .query_filtered::<Entity, With<PrimaryWindow>>()
        .single(world)
        .unwrap();
    let sample = world.resource::<HostRuntime>().sample_view();
    let (camera, pose) = camera();
    let projection = screen_projection(&camera, &pose.into()).unwrap();
    let center = projection
        .project(super::picking::positions(&sample).next().unwrap().1)
        .unwrap();
    // The first four actors (alternating owners) fit in this box, not the fifth.
    if mixed {
        world
            .resource_mut::<ButtonInput<KeyCode>>()
            .press(KeyCode::ControlLeft);
    }
    let end = center + Vec2::splat(23.0);
    for (position, state) in [
        (center - Vec2::splat(36.0), ButtonState::Pressed),
        (end, ButtonState::Released),
    ] {
        world.write_message(WindowEvent::CursorMoved(CursorMoved {
            window,
            position,
            delta: None,
        }));
        world.write_message(WindowEvent::MouseButtonInput(MouseButtonInput {
            window,
            button: MouseButton::Left,
            state,
        }));
    }
    let mut buttons = world.resource_mut::<ButtonInput<MouseButton>>();
    buttons.press(MouseButton::Left);
    buttons.release(MouseButton::Left);
    let after = center + Vec2::splat(65.0);
    world.write_message(WindowEvent::CursorMoved(CursorMoved {
        window,
        position: after,
        delta: None,
    }));
    if leave_after_release {
        world.write_message(WindowEvent::CursorLeft(bevy::window::CursorLeft { window }));
        world
            .get_mut::<Window>(window)
            .unwrap()
            .set_cursor_position(None);
    } else {
        set_cursor(&mut app, after);
    }
    app.update();
    let selected = &app.world().resource::<Selection>().ids;
    if mixed {
        assert_eq!(selected, &[1, 3].into());
    } else {
        assert_eq!(selected, &[3].into());
    }
    assert!(app.world().resource::<BattlefieldInput>().marquee.is_none());
}

#[test]
fn paused_clock_update_keeps_selection_and_order_but_same_tick_reset_does_not() {
    let mut app = fake_app(4);
    app.world_mut()
        .resource_mut::<Selection>()
        .ids
        .extend([1, 3]);
    let target = Vec2::new(20.25, 60.0);
    app.world_mut()
        .resource_mut::<BattlefieldInput>()
        .move_from_minimap(target, None);

    // Exercise the same clock-only publication as pause/resume without a live clock race.
    let host = app.world().resource::<HostRuntime>();
    host.set_speed(SimSpeed::Double).unwrap();
    let view = host
        .subscribe_views()
        .unwrap()
        .recv_timeout(Duration::from_secs(2))
        .unwrap();
    assert_eq!(
        (view.tick, view.paused, view.speed),
        (0, true, SimSpeed::Double)
    );
    app.update();
    assert_eq!(app.world().resource::<Selection>().ids, [1, 3].into());
    let echoes = app.world().resource::<InputPresentation>().order_echoes();
    assert_eq!(echoes.len(), 1);
    assert_eq!(echoes[0].point, target);

    // A fresh sample pair at tick zero has the same shape as a save load.
    let replacement = empire_host::fake::spawn(4, SimSpeed::Double, true).unwrap();
    app.insert_resource(HostRuntime::from(replacement));
    app.update();
    assert!(app.world().resource::<Selection>().ids.is_empty());
}

#[test]
fn mouse_selection_and_shift_order_reach_the_next_fake_sim_tick() {
    let mut app = fake_app(2_000);
    let (camera, pose) = camera();
    let pose = GlobalTransform::from(pose);
    let projection = screen_projection(&camera, &pose).expect("camera setup");
    let initial = app.world().resource::<HostRuntime>().sample_view();
    assert_eq!(initial.current.entities.len(), 2_000);
    let first = initial.current.entities[0];
    let point = Vec3::new(first.x as f32 / 1_000.0, 0.0, first.y as f32 / 1_000.0);
    set_cursor(
        &mut app,
        projection.project(point).expect("first unit visible"),
    );
    mouse_button(&mut app, MouseButton::Left, true);
    mouse_button(&mut app, MouseButton::Left, false);
    assert_eq!(
        app.world()
            .resource::<Selection>()
            .ids
            .iter()
            .copied()
            .collect::<Vec<_>>(),
        [first.id]
    );

    let destination = Vec3::new(20.25, 0.0, 60.0);
    set_cursor(
        &mut app,
        projection.project(destination).expect("target visible"),
    );
    app.world_mut()
        .resource_mut::<ButtonInput<KeyCode>>()
        .press(KeyCode::ShiftLeft);
    mouse_button(&mut app, MouseButton::Right, true);
    mouse_button(&mut app, MouseButton::Right, false);
    assert_eq!(
        app.world().resource::<BattlefieldInput>().cursor,
        BattlefieldCursor::Move
    );
    assert_eq!(
        app.world().resource::<InputPresentation>().order_echoes(),
        &[OrderEcho {
            seq: 1,
            kind: OrderEchoKind::Move,
            point: Vec2::new(destination.x, destination.z),
            target: None,
        }]
    );

    let host = app.world().resource::<HostRuntime>();
    assert_eq!(host.sample_view().current.tick, 0);
    host.step().expect("advance once");
    let replay = host
        .request_replay()
        .expect("replay channel")
        .recv_timeout(Duration::from_secs(5))
        .expect("advanced replay");
    let replay = serde_json::to_value(replay).expect("serialize replay");
    assert_eq!(replay["finalTick"], 1);
    assert_eq!(replay["commandLog"][0]["tick"], 0);
    assert_eq!(
        replay["commandLog"][0]["commands"][0],
        json!({
            "type": "move", "playerId": first.owner_id, "entityIds": [first.id],
            "target": { "x": 20250, "y": 60000 }, "queued": true,
        })
    );
    let current = host.sample_view().current;
    assert_eq!(current.tick, 1);
    assert_eq!(current.entities[0].x, first.x + 50);
    assert_eq!(current.entities[0].y, first.y + 50);
}

#[test]
fn order_echoes_keep_eight_local_destinations_and_skip_automatic_return_legs() {
    let mut app = fake_app(2);
    let host = app.world().resource::<HostRuntime>();
    let point = |x| Vec2i {
        x: x * 1_000,
        y: 6_250,
    };
    let rally = |player_id, x| SimCommand::SetRally {
        player_id,
        queued: None,
        building_ids: vec![3],
        target: point(x),
        target_entity_id: None,
    };
    for x in 0..9 {
        host.submit(rally(1, x)).unwrap();
    }
    host.submit(rally(2, 10)).unwrap();
    let patrol = |x, queued| SimCommand::AttackMove {
        player_id: 1,
        queued: Some(queued),
        entity_ids: vec![1],
        target: point(x),
        formation: None,
        line_end: None,
        facing_milli_deg: None,
    };
    host.submit_with_echo(patrol(12, false), OrderEchoMode::Patrol)
        .unwrap();
    host.submit_with_echo(patrol(1, true), OrderEchoMode::FollowUp)
        .unwrap();
    app.update();

    let echoes = app.world().resource::<InputPresentation>().order_echoes();
    assert_eq!(echoes.len(), 8);
    assert_eq!(echoes[0].point, Vec2::new(2.0, 6.25));
    assert_eq!(echoes[7].kind, OrderEchoKind::Patrol);
    assert_eq!(echoes[7].point, Vec2::new(12.0, 6.25));
    assert!(echoes.windows(2).all(|pair| pair[0].seq < pair[1].seq));
    let last_seq = echoes[7].seq;

    app.world()
        .resource::<HostRuntime>()
        .submit(rally(1, 14))
        .unwrap();
    app.update();
    let echoes = app.world().resource::<InputPresentation>().order_echoes();
    assert_eq!(echoes.len(), 8);
    assert_eq!(echoes[7].seq, last_seq + 1);
    assert_eq!(echoes[7].kind, OrderEchoKind::Rally);
    assert_eq!(echoes[7].point, Vec2::new(14.0, 6.25));
}

#[test]
fn cancel_dismisses_the_front_layer_before_the_selection() {
    use super::BattlefieldUiShortcut;

    let mut app = fake_app(2_000);
    app.world_mut().resource_mut::<Selection>().ids.insert(3);
    app.world_mut()
        .resource_mut::<BattlefieldFocus>()
        .dismiss_layer = true;
    app.world_mut()
        .resource_mut::<ButtonInput<KeyCode>>()
        .press(KeyCode::Escape);
    app.update();
    assert!(app.world().resource::<Selection>().ids.contains(&3));
    let shortcuts = app
        .world_mut()
        .resource_mut::<Messages<BattlefieldUiShortcut>>()
        .drain()
        .collect::<Vec<_>>();
    assert_eq!(shortcuts, [BattlefieldUiShortcut::DismissLayer]);

    app.world_mut()
        .resource_mut::<BattlefieldFocus>()
        .dismiss_layer = false;
    app.world_mut()
        .resource_mut::<ButtonInput<KeyCode>>()
        .release(KeyCode::Escape);
    app.update();
    app.world_mut()
        .resource_mut::<ButtonInput<KeyCode>>()
        .press(KeyCode::Escape);
    app.update();
    assert!(app.world().resource::<Selection>().ids.is_empty());
}

#[test]
fn focus_routes_keys_away_from_the_battlefield_until_released() {
    let mut app = fake_app(2_000);
    app.world_mut().resource_mut::<Selection>().ids.insert(3);
    app.world_mut().resource_mut::<BattlefieldFocus>().keyboard = true;
    app.world_mut()
        .resource_mut::<ButtonInput<KeyCode>>()
        .press(KeyCode::KeyA);
    app.update();
    assert_eq!(
        app.world().resource::<BattlefieldInput>().target_order,
        TargetOrder::Context
    );
    app.world_mut().resource_mut::<BattlefieldFocus>().keyboard = false;
    app.update();
    assert_eq!(
        app.world().resource::<BattlefieldInput>().target_order,
        TargetOrder::AttackMove
    );
}

#[test]
fn modal_allows_help_dismissal_but_blocks_orders() {
    use super::BattlefieldUiShortcut;

    let mut app = fake_app(2_000);
    app.world_mut().resource_mut::<Selection>().ids.insert(3);
    app.world_mut().resource_mut::<BattlefieldFocus>().modal = true;
    let mut keys = app.world_mut().resource_mut::<ButtonInput<KeyCode>>();
    keys.press(KeyCode::KeyA);
    keys.press(KeyCode::F1);
    app.update();
    let shortcuts = app
        .world_mut()
        .resource_mut::<Messages<BattlefieldUiShortcut>>()
        .drain()
        .collect::<Vec<_>>();
    assert_eq!(shortcuts, [BattlefieldUiShortcut::Help]);
    assert_eq!(
        app.world().resource::<BattlefieldInput>().target_order,
        TargetOrder::Context
    );
}
