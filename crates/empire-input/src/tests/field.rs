use super::*;
use crate::{BattlefieldBindings, BattlefieldUiShortcut as Ui};
use bevy::{
    input::{ButtonState, mouse::MouseButtonInput},
    window::{WindowEvent, WindowFocused},
};

fn tap(app: &mut App, key: KeyCode) {
    app.world_mut()
        .resource_mut::<ButtonInput<KeyCode>>()
        .press(key);
    app.update();
    let mut keys = app.world_mut().resource_mut::<ButtonInput<KeyCode>>();
    keys.release(key);
    keys.clear_just_pressed(key);
    keys.clear_just_released(key);
}

fn events(app: &mut App) -> Vec<Ui> {
    app.world_mut()
        .resource_mut::<Messages<Ui>>()
        .drain()
        .collect()
}

#[test]
fn returning_to_an_old_selection_cannot_confirm_an_unseen_delete() {
    let mut app = fake_app(10);
    app.world_mut().resource_mut::<Selection>().ids.insert(3);
    tap(&mut app, KeyCode::Delete);
    assert_eq!(events(&mut app), [Ui::ConfirmRemoval]);
    app.world_mut().resource_mut::<Selection>().ids.insert(5);
    app.update();
    assert_eq!(events(&mut app), [Ui::DismissRemoval]);
    app.world_mut().resource_mut::<Selection>().ids.remove(&5);
    tap(&mut app, KeyCode::Delete);
    assert_eq!(events(&mut app), [Ui::ConfirmRemoval]);
    assert!(app.world().resource::<Selection>().ids.contains(&3));
    tap(&mut app, KeyCode::Delete);
    assert_eq!(events(&mut app), [Ui::DismissRemoval]);
    assert!(app.world().resource::<Selection>().ids.is_empty());
    app.update();
    assert!(events(&mut app).is_empty());
}

#[test]
fn a_unit_replaced_while_the_button_is_held_is_not_a_ground_order() {
    let mut app = fake_app(10);
    app.world_mut().resource_mut::<Selection>().ids.insert(3);
    let actor = app
        .world()
        .resource::<HostRuntime>()
        .sample_view()
        .current
        .entities[1];
    let (camera, pose) = camera();
    let point = Vec3::new(actor.x as f32 / 1_000., 0., actor.y as f32 / 1_000.);
    let cursor = screen_projection(&camera, &pose.into())
        .unwrap()
        .project(point)
        .unwrap();
    set_cursor(&mut app, cursor);
    mouse_button(&mut app, MouseButton::Right, true);
    assert_eq!(
        app.world().resource::<InputPresentation>().hovered_id(),
        Some(actor.id)
    );
    // FakeSim replaces entity 2 at tick 80. Its replacement has a different
    // identity at the same coordinates; neither it nor the ground is valid.
    let host = app.world().resource::<HostRuntime>();
    for _ in 0..80 {
        host.step().unwrap();
    }
    host.request_replay()
        .unwrap()
        .recv_timeout(Duration::from_secs(5))
        .unwrap();
    assert!(
        !host
            .sample_view()
            .current
            .entities
            .iter()
            .any(|e| e.id == actor.id)
    );
    mouse_button(&mut app, MouseButton::Right, false);
    let receipt = app
        .world()
        .resource::<BattlefieldInput>()
        .field_context()
        .receipt
        .unwrap();
    assert_eq!(receipt.phase, "lost");
    assert!(
        app.world()
            .resource::<InputPresentation>()
            .order_echoes()
            .is_empty()
    );
    let host = app.world().resource::<HostRuntime>();
    host.step().unwrap();
    let replay = host
        .request_replay()
        .unwrap()
        .recv_timeout(Duration::from_secs(5))
        .unwrap();
    assert!(replay.command_log.is_empty());
}

#[test]
fn a_queued_drag_cannot_be_issued_to_a_new_subgroup() {
    let mut app = fake_app(10);
    app.world_mut()
        .resource_mut::<Selection>()
        .ids
        .extend([1, 3, 5]);
    let (camera, pose) = camera();
    let projection = screen_projection(&camera, &pose.into()).unwrap();
    let from = projection.project(Vec3::new(20., 0., 60.)).unwrap();
    let to = projection.project(Vec3::new(26., 0., 60.)).unwrap();
    set_cursor(&mut app, from);
    app.world_mut()
        .resource_mut::<ButtonInput<KeyCode>>()
        .press(KeyCode::ShiftLeft);
    mouse_button(&mut app, MouseButton::Right, true);
    set_cursor(&mut app, to);
    app.update();
    assert!(
        app.world()
            .resource::<InputPresentation>()
            .formation_line()
            .is_some()
    );
    app.world_mut().resource_mut::<Selection>().ids.remove(&5);
    mouse_button(&mut app, MouseButton::Right, false);
    let receipt = app
        .world()
        .resource::<BattlefieldInput>()
        .field_context()
        .receipt
        .unwrap();
    assert_eq!(receipt.phase, "changed");
    assert!(
        app.world()
            .resource::<InputPresentation>()
            .order_echoes()
            .is_empty()
    );
    assert!(
        app.world()
            .resource::<InputPresentation>()
            .formation_line()
            .is_none()
    );
}

#[test]
fn two_click_line_and_held_drag_submit_the_same_military_front() {
    let run = |two_click: bool| {
        let mut app = fake_app(10);
        app.world_mut()
            .resource_mut::<Selection>()
            .ids
            .extend([1, 3, 5]);
        let (camera, pose) = camera();
        let projection = screen_projection(&camera, &pose.into()).unwrap();
        let start = projection.project(Vec3::new(20.25, 0., 60.)).unwrap();
        let end = projection.project(Vec3::new(26.25, 0., 60.)).unwrap();
        set_cursor(&mut app, start);
        if two_click {
            app.world_mut()
                .resource_mut::<BattlefieldInput>()
                .start_targeting(TargetOrder::DeployLine);
            mouse_button(&mut app, MouseButton::Left, true);
            mouse_button(&mut app, MouseButton::Left, false);
            assert_eq!(
                app.world()
                    .resource::<BattlefieldInput>()
                    .field_context()
                    .target,
                "deploy_end"
            );
        } else {
            mouse_button(&mut app, MouseButton::Right, true);
        }
        set_cursor(&mut app, end);
        app.update();
        assert!(
            app.world()
                .resource::<InputPresentation>()
                .formation_line()
                .is_some()
        );
        if two_click {
            mouse_button(&mut app, MouseButton::Left, true);
            mouse_button(&mut app, MouseButton::Left, false);
        } else {
            mouse_button(&mut app, MouseButton::Right, false);
        }
        assert!(
            app.world()
                .resource::<InputPresentation>()
                .formation_line()
                .is_none()
        );
        let host = app.world().resource::<HostRuntime>();
        host.step().unwrap();
        let replay = host
            .request_replay()
            .unwrap()
            .recv_timeout(Duration::from_secs(5))
            .unwrap();
        serde_json::to_value(replay).unwrap()["commandLog"][0]["commands"][0].clone()
    };
    let issued = run(true);
    assert_eq!(issued["entityIds"], json!([3, 5]));
    assert_eq!(issued["facingMilliDeg"], 90_000);
    assert_eq!(issued, run(false));
}

#[test]
fn a_loaded_generation_drops_old_groups_echoes_camera_overlay_and_same_frame_edges() {
    let mut app = fake_app(10);
    app.world_mut()
        .resource_mut::<Selection>()
        .ids
        .extend([1, 3]);
    app.world_mut()
        .resource_mut::<ButtonInput<KeyCode>>()
        .press(KeyCode::ControlLeft);
    tap(&mut app, KeyCode::Digit1);
    app.world_mut()
        .resource_mut::<ButtonInput<KeyCode>>()
        .release(KeyCode::ControlLeft);
    let mut input = app.world_mut().resource_mut::<BattlefieldInput>();
    input.move_from_minimap(Vec2::new(20., 60.), None);
    input.focus_on(Vec3::new(44., 0., 23.));
    app.update();
    assert_eq!(
        app.world()
            .resource::<InputPresentation>()
            .order_echoes()
            .len(),
        1
    );
    let mut input = app.world_mut().resource_mut::<BattlefieldInput>();
    input.start_building("house".into());
    input.move_from_minimap(Vec2::new(7., 8.), None);
    // Model the previous published generation with the same tick and IDs.
    // Nothing about the view's identity can reveal this boundary.
    input.load_generation = u64::MAX;
    tap(&mut app, KeyCode::F3);
    assert!(events(&mut app).is_empty());
    tap(&mut app, KeyCode::Digit1);
    assert!(app.world().resource::<Selection>().ids.is_empty());
    let input = app.world().resource::<BattlefieldInput>();
    assert!(input.pending_build().is_none() && input.overlay_requests.is_empty());
    assert!(!input.field_context().can_return);
    assert!(input.field_context().receipt.is_none());
    let view = app.world().resource::<InputPresentation>();
    assert!(view.order_echoes().is_empty() && view.latest_order_recipients().is_empty());
}

#[test]
fn editing_preserves_modifiers_and_protected_keys_and_resets_the_binding_table() {
    let mut app = fake_app(10);
    let mut keys = app.world_mut().resource_mut::<BattlefieldBindings>();
    for protected in [
        "Tab", "KeyA", "Digit2", "Delete", "Escape", "KeyS", "F5", "F8", "F10",
    ] {
        assert!(
            !keys.set_shortcut("jump_to_attack", protected),
            "{protected}"
        );
    }
    assert!(keys.set_shortcut("jump_to_attack", "KeyL"));
    assert!(!keys.set_shortcut("stop", "KeyL"));
    assert!(!keys.set_shortcut("no_such_action", "KeyY"));
    keys.set_camera_controls(0, false);
    assert_eq!(keys.speed, 0.5);
    assert!(!keys.edge_pan);
    keys.set_camera_controls(400, true);
    assert_eq!(keys.speed, 2.);
    tap(&mut app, KeyCode::F3);
    assert!(events(&mut app).is_empty());
    tap(&mut app, KeyCode::KeyL);
    assert_eq!(events(&mut app), [Ui::JumpToAttack]);
    app.world_mut()
        .resource_mut::<ButtonInput<KeyCode>>()
        .press(KeyCode::ControlLeft);
    tap(&mut app, KeyCode::KeyL);
    assert_eq!(events(&mut app), [Ui::Archive]);
    app.world_mut()
        .resource_mut::<ButtonInput<KeyCode>>()
        .release(KeyCode::ControlLeft);
    app.world_mut()
        .resource_mut::<BattlefieldBindings>()
        .reset_shortcuts();
    tap(&mut app, KeyCode::F3);
    assert_eq!(events(&mut app), [Ui::JumpToAttack]);
}

#[test]
fn tab_changes_the_replayed_ids_but_attack_shortcut_keeps_the_subgroup() {
    let mut app = fake_app(10);
    app.world_mut()
        .resource_mut::<Selection>()
        .ids
        .extend([1, 3]);
    tap(&mut app, KeyCode::Tab);
    assert!(events(&mut app).is_empty());
    let context = app.world().resource::<BattlefieldInput>().field_context();
    assert!(context.subgroup);
    assert_eq!(context.tab, "cycle");
    tap(&mut app, KeyCode::F3);
    assert_eq!(events(&mut app), [Ui::JumpToAttack]);
    assert_eq!(app.world().resource::<Selection>().ids, [1].into());
    app.world_mut()
        .resource_mut::<BattlefieldInput>()
        .move_from_minimap(Vec2::new(20., 60.), None);
    app.update();
    let receipt = app
        .world()
        .resource::<BattlefieldInput>()
        .field_context()
        .receipt
        .unwrap();
    assert_eq!((receipt.phase, receipt.count), ("sent", 1));
    tap(&mut app, KeyCode::Tab);
    assert_eq!(app.world().resource::<Selection>().ids, [3].into());
    tap(&mut app, KeyCode::Tab);
    assert_eq!(app.world().resource::<Selection>().ids, [1, 3].into());
    let host = app.world().resource::<HostRuntime>();
    host.step().unwrap();
    let log = host
        .request_replay()
        .unwrap()
        .recv_timeout(Duration::from_secs(5))
        .unwrap();
    let replay = serde_json::to_value(log).unwrap();
    assert_eq!(
        replay["commandLog"][0]["commands"][0]["entityIds"],
        json!([1])
    );
}

#[test]
fn camera_return_swaps_the_last_focus_and_never_steals_a_text_edit() {
    let mut app = fake_app(10);
    let camera = app.world().resource::<BattlefieldInput>().camera().unwrap();
    let position = |app: &App| app.world().get::<Transform>(camera).unwrap().translation;
    let original = position(&app);
    app.world_mut()
        .resource_mut::<BattlefieldInput>()
        .focus_on(Vec3::new(22., 0., 48.));
    app.update();
    let target = position(&app);
    assert!(target.distance(original) > 20.);
    app.world_mut().resource_mut::<BattlefieldFocus>().keyboard = true;
    tap(&mut app, KeyCode::Backspace);
    assert!(position(&app).distance(target) < 0.01);
    let mut input = app.world_mut().resource_mut::<BattlefieldFocus>();
    input.keyboard = false;
    input.modal = true;
    tap(&mut app, KeyCode::Backspace);
    assert!(position(&app).distance(target) < 0.01);
    app.world_mut().resource_mut::<BattlefieldFocus>().modal = false;
    tap(&mut app, KeyCode::Backspace);
    assert!(position(&app).distance(original) < 0.01);
    tap(&mut app, KeyCode::Backspace);
    assert!(position(&app).distance(target) < 0.01);
}

#[test]
fn a_right_click_uses_the_button_position_and_never_survives_focus_loss_or_a_hud_crossing() {
    let mut app = fake_app(10);
    let world = app.world_mut();
    let window = world
        .query_filtered::<Entity, With<PrimaryWindow>>()
        .single(world)
        .unwrap();
    world.resource_mut::<Selection>().ids.insert(1);
    let (camera, pose) = camera();
    let point = screen_projection(&camera, &pose.into())
        .unwrap()
        .project(Vec3::new(20.25, 0., 60.))
        .unwrap();
    set_cursor(&mut app, point);
    for modal in [true, false] {
        mouse_button(&mut app, MouseButton::Right, true);
        if modal {
            app.world_mut().resource_mut::<BattlefieldFocus>().pointer = true;
        } else {
            app.world_mut()
                .write_message(WindowEvent::WindowFocused(WindowFocused {
                    window,
                    focused: false,
                }));
            app.world_mut()
                .write_message(WindowEvent::WindowFocused(WindowFocused {
                    window,
                    focused: true,
                }));
        }
        mouse_button(&mut app, MouseButton::Right, false);
        app.world_mut().resource_mut::<BattlefieldFocus>().pointer = false;
        assert!(
            app.world()
                .resource::<InputPresentation>()
                .order_echoes()
                .is_empty()
        );
    }
    let world = app.world_mut();
    world.write_message(WindowEvent::CursorMoved(CursorMoved {
        window,
        position: point,
        delta: None,
    }));
    for state in [ButtonState::Pressed, ButtonState::Released] {
        world.write_message(WindowEvent::MouseButtonInput(MouseButtonInput {
            window,
            button: MouseButton::Right,
            state,
        }));
    }
    let after = point + Vec2::splat(47.);
    world.write_message(WindowEvent::CursorMoved(CursorMoved {
        window,
        position: after,
        delta: None,
    }));
    let mut buttons = world.resource_mut::<ButtonInput<MouseButton>>();
    buttons.press(MouseButton::Right);
    buttons.release(MouseButton::Right);
    set_cursor(&mut app, after);
    app.update();
    let echoes = app.world().resource::<InputPresentation>().order_echoes();
    assert_eq!(echoes.len(), 1);
    assert_eq!(echoes[0].point, Vec2::new(20.25, 60.));
}
