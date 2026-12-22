use super::*;
use crate::{BattlefieldUiShortcut, ProbeWindowFocus};
use bevy::{
    input::{
        ButtonState,
        keyboard::{Key, KeyboardInput},
    },
    window::{WindowEvent, WindowFocused},
};

fn window(app: &mut App) -> Entity {
    let world = app.world_mut();
    world
        .query_filtered::<Entity, With<PrimaryWindow>>()
        .single(world)
        .unwrap()
}

fn focus(app: &mut App, focused: bool) {
    let window = window(app);
    app.world_mut().get_mut::<Window>(window).unwrap().focused = focused;
    app.world_mut()
        .write_message(WindowEvent::WindowFocused(WindowFocused {
            window,
            focused,
        }));
}

fn primary() -> App {
    let mut app = fake_app(10);
    app.insert_resource(ProbeWindowFocus(false));
    app.world_mut()
        .resource_mut::<Selection>()
        .ids
        .extend([1, 3, 5]);
    app
}

#[test]
fn losing_focus_or_expiring_removes_the_demolition_prompt_and_its_authority() {
    let mut app = primary();
    let next = |app: &mut App| {
        app.world_mut()
            .resource_mut::<Messages<BattlefieldUiShortcut>>()
            .drain()
            .collect::<Vec<_>>()
    };
    for interrupt in [true, false] {
        app.world_mut()
            .resource_mut::<ButtonInput<KeyCode>>()
            .press(KeyCode::Delete);
        app.update();
        app.world_mut()
            .resource_mut::<ButtonInput<KeyCode>>()
            .reset_all();
        assert_eq!(next(&mut app), [BattlefieldUiShortcut::ConfirmRemoval]);
        if interrupt {
            focus(&mut app, false);
        } else {
            app.insert_resource(TimeUpdateStrategy::ManualDuration(Duration::from_millis(
                3501,
            )));
        }
        app.update();
        assert_eq!(next(&mut app), [BattlefieldUiShortcut::DismissRemoval]);
        assert_eq!(app.world().resource::<Selection>().ids.len(), 3);
        if interrupt {
            focus(&mut app, true);
            app.update();
        }
        assert!(next(&mut app).is_empty());
    }
}

#[test]
fn a_focus_roundtrip_drops_pending_formation_and_minimap_without_destroying_groups() {
    let mut app = primary();
    let key = |app: &mut App, k| {
        app.world_mut()
            .resource_mut::<ButtonInput<KeyCode>>()
            .press(k);
        app.update();
        app.world_mut()
            .resource_mut::<ButtonInput<KeyCode>>()
            .reset_all();
    };
    app.world_mut()
        .resource_mut::<ButtonInput<KeyCode>>()
        .press(KeyCode::ControlLeft);
    key(&mut app, KeyCode::Digit1);
    let (camera, pose) = camera();
    let projection = screen_projection(&camera, &pose.into()).unwrap();
    let start = projection.project(Vec3::new(20.25, 0., 60.)).unwrap();
    let end = projection.project(Vec3::new(26.25, 0., 60.)).unwrap();
    set_cursor(&mut app, start);
    app.world_mut()
        .resource_mut::<BattlefieldInput>()
        .start_targeting(TargetOrder::DeployLine);
    mouse_button(&mut app, MouseButton::Left, true);
    mouse_button(&mut app, MouseButton::Left, false);
    set_cursor(&mut app, end);
    app.update();
    let mut input = app.world_mut().resource_mut::<BattlefieldInput>();
    assert!(input.formation_line.is_some() && input.line_anchor.is_some());
    input.move_from_minimap(Vec2::new(28., 60.), Some(true));
    input.narrow_selection(1);
    focus(&mut app, false);
    focus(&mut app, true);
    key(&mut app, KeyCode::KeyS);
    let input = app.world().resource::<BattlefieldInput>();
    assert!(input.formation_line.is_none() && input.line_anchor.is_none());
    assert!(input.overlay_requests.is_empty());
    assert_eq!(input.target_order, TargetOrder::Context);
    let view = app.world().resource::<InputPresentation>();
    assert!(view.order_echoes().is_empty());
    assert_eq!(view.selected_ids(), [1, 3, 5]);
    key(&mut app, KeyCode::Escape);
    assert!(app.world().resource::<Selection>().ids.is_empty());
    key(&mut app, KeyCode::Digit1);
    assert_eq!(
        app.world().resource::<InputPresentation>().selected_ids(),
        [1, 3, 5]
    );
}

#[test]
fn an_unfocused_drag_is_never_completed_on_return_and_a_fresh_click_works() {
    let mut app = primary();
    set_cursor(&mut app, Vec2::new(250., 300.));
    mouse_button(&mut app, MouseButton::Left, true);
    set_cursor(&mut app, Vec2::new(675., 490.));
    app.update();
    assert!(app.world().resource::<BattlefieldInput>().marquee.is_some());
    focus(&mut app, false);
    app.update();
    let mut input = app.world_mut().resource_mut::<BattlefieldInput>();
    assert!(input.marquee.is_none() && !input.pointer.active());
    input.start_building("house".into());
    input.move_from_minimap(Vec2::new(23., 60.), None);
    app.update();
    focus(&mut app, true);
    mouse_button(&mut app, MouseButton::Left, false);
    assert!(
        app.world()
            .resource::<BattlefieldInput>()
            .pending_build()
            .is_none()
    );
    let view = app.world().resource::<InputPresentation>();
    assert_eq!(view.selected_ids(), [1, 3, 5]);
    assert!(view.order_echoes().is_empty());
    app.world_mut()
        .resource_mut::<BattlefieldInput>()
        .move_from_minimap(Vec2::new(23., 60.), None);
    app.update();
    assert_eq!(
        app.world()
            .resource::<InputPresentation>()
            .order_echoes()
            .len(),
        1
    );
}

#[test]
fn held_pan_edge_and_orphan_hotkey_repeat_wait_for_new_input() {
    let mut app = primary();
    app.insert_resource(TimeUpdateStrategy::ManualDuration(Duration::from_millis(
        16,
    )));
    let camera = app.world().resource::<BattlefieldInput>().camera().unwrap();
    let position = |app: &App| app.world().get::<Transform>(camera).unwrap().translation;
    let original = position(&app);
    set_cursor(&mut app, Vec2::new(1., 300.));
    focus(&mut app, false);
    app.world_mut()
        .resource_mut::<ButtonInput<KeyCode>>()
        .press(KeyCode::ArrowUp);
    app.world_mut()
        .resource_mut::<BattlefieldInput>()
        .focus_on(Vec3::new(80., 0., 4.));
    app.update();
    focus(&mut app, true);
    let window = window(&mut app);
    // Typematic F3 after the OS auto-released keys: only this new repeat
    // appears in ButtonInput, but this is not a fresh physical press.
    app.world_mut()
        .resource_mut::<ButtonInput<KeyCode>>()
        .press(KeyCode::F3);
    app.world_mut()
        .write_message(WindowEvent::KeyboardInput(KeyboardInput {
            key_code: KeyCode::F3,
            logical_key: Key::F3,
            state: ButtonState::Pressed,
            text: None,
            repeat: true,
            window,
        }));
    for _ in 0..3 {
        app.update();
        assert_eq!(position(&app), original);
        assert!(
            app.world_mut()
                .resource_mut::<Messages<BattlefieldUiShortcut>>()
                .drain()
                .next()
                .is_none()
        );
    }
    app.world_mut()
        .resource_mut::<ButtonInput<KeyCode>>()
        .reset_all();
    set_cursor(&mut app, Vec2::new(600., 300.));
    app.update();
    app.world_mut()
        .resource_mut::<ButtonInput<KeyCode>>()
        .press(KeyCode::F3);
    set_cursor(&mut app, Vec2::new(1., 300.));
    app.update();
    assert_ne!(position(&app), original);
    assert_eq!(
        app.world_mut()
            .resource_mut::<Messages<BattlefieldUiShortcut>>()
            .drain()
            .next(),
        Some(BattlefieldUiShortcut::JumpToAttack)
    );
}

#[test]
fn webview_child_focus_and_explicit_background_probe_are_not_alt_tab() {
    for probe in [false, true] {
        let mut app = primary();
        let id = window(&mut app);
        app.world_mut().get_mut::<Window>(id).unwrap().focused = false;
        if probe {
            app.insert_resource(ProbeWindowFocus(true));
        } else {
            app.world_mut()
                .resource_mut::<BattlefieldFocus>()
                .application_active = Some(true);
        }
        let mut input = app.world_mut().resource_mut::<BattlefieldInput>();
        input.move_from_minimap(Vec2::new(23., 60.), None);
        input.start_building("house".into());
        app.update();
        assert_eq!(
            app.world().resource::<BattlefieldInput>().pending_build(),
            Some("house")
        );
        assert_eq!(
            app.world()
                .resource::<InputPresentation>()
                .order_echoes()
                .len(),
            1
        );
    }
}
