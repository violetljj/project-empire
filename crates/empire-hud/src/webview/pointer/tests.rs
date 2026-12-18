use super::*;

#[test]
fn mouse_keeps_its_receiver_during_drags_across_the_panel_edge() {
    let mut router = PointerRoute {
        regions: Arc::new(Mutex::new(vec![[10, 10, 100, 100]])),
        ..PointerRoute::default()
    };
    let inside = POINT { x: 99, y: 20 };
    let outside = POINT { x: 100, y: 20 };
    assert!(!router.route(outside, WM_LBUTTONDOWN, 1).to_hud);
    assert!(!router.route(inside, WM_MOUSEMOVE, 1).to_hud);
    assert!(!router.route(inside, WM_LBUTTONUP, 0).to_hud);
    assert!(router.route(inside, WM_LBUTTONDOWN, 1).capture);
    assert!(router.route(outside, WM_MOUSEMOVE, 1).to_hud);
    assert!(router.route(outside, WM_LBUTTONUP, 0).release);
    assert!(router.route(outside, WM_MOUSEMOVE, 0).leave);
}

#[test]
fn capture_release_keeps_button_hover_but_not_a_hud_drag_ending_on_the_field() {
    let mut router = PointerRoute::default();
    router.regions.lock().unwrap().push([10, 10, 100, 100]);
    let panel = POINT { x: 30, y: 30 };
    let field = POINT { x: 160, y: 30 };
    assert!(router.route(panel, WM_LBUTTONDOWN, 1).capture);
    assert!(router.route(panel, WM_LBUTTONUP, 0).release);
    assert!(!router.capture_changed(true));
    assert_eq!(router.client_point, Some(panel));
    assert!(!router.route(panel, WM_MOUSEMOVE, 0).enter);
    router.route(panel, WM_LBUTTONDOWN, 1);
    assert!(router.route(field, WM_MOUSEMOVE, 1).to_hud);
    assert!(router.route(field, WM_LBUTTONUP, 0).to_hud);
    assert!(router.capture_changed(true));
    assert_eq!(router.take_field_gesture(), None);
    assert!(!router.route(field, WM_LBUTTONDOWN, 1).to_hud);
    assert_eq!(router.take_field_gesture(), Some(field));
}

#[test]
fn field_release_survives_a_same_frame_hud_entry_but_not_lost_capture() {
    let mut router = PointerRoute::default();
    router.regions.lock().unwrap().push([10, 10, 100, 100]);
    let field = POINT { x: 160, y: 30 };
    let panel = POINT { x: 30, y: 30 };
    router.route(field, WM_RBUTTONDOWN, 2);
    assert!(!router.route(panel, WM_MOUSEMOVE, 2).to_hud);
    assert_eq!(router.take_field_gesture(), Some(panel));
    assert!(!router.route(field, WM_RBUTTONUP, 0).to_hud);
    assert!(!router.capture_changed(true));
    assert!(router.route(panel, WM_MOUSEMOVE, 0).enter);
    assert_eq!(router.take_field_gesture(), Some(field));
    assert_eq!(router.take_field_gesture(), None);
    router.route(field, WM_LBUTTONDOWN, 1);
    router.capture_changed(false);
    assert_eq!(router.take_field_gesture(), None);
    assert_eq!(router.client_point, None);
}

#[test]
fn field_click_without_mousemove_still_has_a_physical_position() {
    let mut router = PointerRoute::default();
    let field = POINT { x: 160, y: 30 };
    for _ in 0..2 {
        router.route(field, WM_LBUTTONDOWN, 1);
        router.route(field, WM_LBUTTONUP, 0);
        router.capture_changed(true);
        assert_eq!(router.take_field_gesture(), Some(field));
        assert_eq!(router.take_field_gesture(), None);
    }
}

#[test]
fn probe_cursor_tracks_the_posted_client_point_even_over_the_hud() {
    let mut router = PointerRoute::default();
    router.regions.lock().unwrap().push([10, 10, 100, 100]);
    let field = POINT { x: 873, y: 429 };
    let panel = POINT { x: 29, y: 42 };
    assert_eq!(router.client_point, None);
    assert!(!router.route(field, WM_MOUSEMOVE, 0).to_hud);
    assert_eq!(router.client_point, Some(field));
    assert!(router.route(panel, WM_MOUSEMOVE, 0).to_hud);
    assert_eq!(router.client_point, Some(panel));
    assert!(router.leave());
    assert_eq!(router.client_point, None);
}

#[test]
fn a_release_outside_the_window_does_not_pin_the_next_click() {
    let mut router = PointerRoute {
        regions: Arc::new(Mutex::new(vec![[10, 10, 100, 100]])),
        ..PointerRoute::default()
    };
    let panel = POINT { x: 50, y: 50 };
    let field = POINT { x: 300, y: 300 };
    // A battlefield drag whose button-up happened outside the window.
    router.route(field, WM_LBUTTONDOWN, 1);
    router.route(panel, WM_MOUSEMOVE, 0);
    assert!(router.route(panel, WM_LBUTTONDOWN, 1).to_hud);
    // A HUD drag released outside: the stale capture is released on the next plain move.
    router.route(panel, WM_LBUTTONUP, 0);
    router.route(panel, WM_LBUTTONDOWN, 1);
    assert!(router.route(field, WM_MOUSEMOVE, 0).release);
    assert!(!router.route(field, WM_LBUTTONDOWN, 1).to_hud);
}
