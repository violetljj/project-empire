use std::{
    cell::{Cell, RefCell},
    ffi::c_void,
    mem::size_of,
    sync::{Arc, Mutex},
};

use webview2_com::Microsoft::Web::WebView2::Win32::{
    COREWEBVIEW2_MOUSE_EVENT_KIND, COREWEBVIEW2_MOUSE_EVENT_KIND_LEAVE,
    COREWEBVIEW2_MOUSE_EVENT_VIRTUAL_KEYS, ICoreWebView2CompositionController,
};
use windows::{
    Win32::{
        Foundation::{HWND, LPARAM, LRESULT, POINT, WPARAM},
        Graphics::Gdi::ScreenToClient,
        UI::{
            Input::KeyboardAndMouse::{
                GetFocus, ReleaseCapture, SetCapture, SetFocus, TME_LEAVE, TRACKMOUSEEVENT,
                TrackMouseEvent,
            },
            Shell::{DefSubclassProc, RemoveWindowSubclass, SetWindowSubclass},
            WindowsAndMessaging::{
                GetCursorPos, IsChild, WM_CAPTURECHANGED, WM_LBUTTONDBLCLK, WM_LBUTTONDOWN,
                WM_LBUTTONUP, WM_MBUTTONDBLCLK, WM_MBUTTONDOWN, WM_MBUTTONUP, WM_MOUSEHWHEEL,
                WM_MOUSEMOVE, WM_MOUSEWHEEL, WM_NCDESTROY, WM_RBUTTONDBLCLK, WM_RBUTTONDOWN,
                WM_RBUTTONUP,
            },
        },
    },
    core::Result,
};

pub(super) type Rect = [i32; 4];
/// The HUD's hit regions in physical client pixels. The page publishes them whenever its layout
/// changes; the web-message handler writes them on this same UI thread, so the very next mouse
/// message is routed by the new layout without waiting for a game frame.
pub(super) type Regions = Arc<Mutex<Vec<Rect>>>;
const SUBCLASS_ID: usize = 4854;

#[link(name = "imm32")]
unsafe extern "system" {
    /// A null context with no flags detaches the window from any input method.
    fn ImmAssociateContextEx(hwnd: HWND, himc: isize, flags: u32) -> i32;
}
const WM_MOUSELEAVE: u32 = 0x02a3;

#[derive(Default)]
struct PointerRoute {
    regions: Regions,
    // This gesture's receiver stays fixed until all pressed buttons are released.
    gesture: Option<bool>,
    hovered: bool,
    client_point: Option<POINT>,
}

fn contains([left, top, right, bottom]: Rect, point: POINT) -> bool {
    left <= point.x && point.x < right && top <= point.y && point.y < bottom
}

struct Route {
    to_hud: bool,
    enter: bool,
    leave: bool,
    capture: bool,
    release: bool,
}

impl PointerRoute {
    fn leave(&mut self) -> bool {
        self.gesture = None;
        self.client_point = None;
        std::mem::take(&mut self.hovered)
    }

    fn route(&mut self, point: POINT, message: u32, key_bits: usize) -> Route {
        self.client_point = Some(point);
        let inside = self
            .regions
            .lock()
            .is_ok_and(|regions| regions.iter().any(|&rect| contains(rect, point)));
        // A release outside the window, or one another capture swallowed, never reached us: a move
        // with no button held ends the gesture, so the next click is routed afresh (audit 4 P1-7).
        let stale = message == WM_MOUSEMOVE && key_bits & 0x0013 == 0 && self.gesture.is_some();
        let stale_capture = stale && self.gesture.take() == Some(true);
        let had_gesture = self.gesture.is_some();
        if mouse_down(message) && !had_gesture {
            self.gesture = Some(inside);
        }
        let to_hud = self.gesture.unwrap_or(inside);
        let last_up =
            matches!(message, WM_LBUTTONUP | WM_RBUTTONUP | WM_MBUTTONUP) && key_bits & 0x0013 == 0; // MK_LBUTTON | MK_RBUTTON | MK_MBUTTON
        let capture = !had_gesture && self.gesture == Some(true);
        let release = last_up && self.gesture.take() == Some(true);
        let was_hovered = std::mem::replace(&mut self.hovered, to_hud);
        Route {
            to_hud,
            enter: to_hud && !was_hovered,
            leave: !to_hud && was_hovered,
            capture,
            release: release || stale_capture,
        }
    }
}

pub(super) struct PointerHook {
    hwnd: HWND,
    state: Box<HookState>,
    probe_input: bool,
}

struct HookState {
    composition: ICoreWebView2CompositionController,
    route: RefCell<PointerRoute>,
    editing: Cell<bool>,
    blur_requested: Cell<bool>,
    /// A press reached the battlefield since the page last heard: the page closes its open sheets.
    field_pressed: Cell<bool>,
    left_presses: Cell<u32>,
    attached: Cell<bool>,
}

impl PointerHook {
    pub(super) fn attach(
        hwnd: HWND,
        composition: ICoreWebView2CompositionController,
        regions: Regions,
    ) -> Result<Self> {
        let state = Box::new(HookState {
            composition,
            route: RefCell::new(PointerRoute {
                regions,
                ..PointerRoute::default()
            }),
            editing: Cell::new(false),
            blur_requested: Cell::new(false),
            field_pressed: Cell::new(false),
            left_presses: Cell::new(0),
            attached: Cell::new(false),
        });
        // The box has a stable address. The hook is installed and removed on the HWND's UI thread.
        unsafe {
            SetWindowSubclass(
                hwnd,
                Some(mouse_proc),
                SUBCLASS_ID,
                std::ptr::from_ref(state.as_ref()) as usize,
            )
            .ok()?;
        }
        state.attached.set(true);
        // Battlefield hotkeys are single letters: with a Chinese IME on, the candidate box would
        // swallow them (audit 4 P1-8). The game window gets no input context; WebView's own input
        // window keeps its IME for the HUD's text fields.
        unsafe {
            ImmAssociateContextEx(hwnd, 0, 0);
        }
        let probe_input = std::env::var("EMPIRE_PROBE_INPUT").as_deref() == Ok("1");
        Ok(Self {
            hwnd,
            state,
            probe_input,
        })
    }

    pub(super) fn hwnd(&self) -> HWND {
        self.hwnd
    }

    pub(super) fn cursor_in_client(&self) -> Option<POINT> {
        // Posted probe messages never move the system cursor. Mixing the two
        // lets another application's mouse pan our camera or block clicks.
        if self.probe_input {
            return self.state.route.borrow().client_point;
        }
        let mut point = POINT::default();
        // SAFETY: the hook and its HWND belong to this pump's window thread.
        if unsafe {
            GetCursorPos(&mut point).is_err() || !ScreenToClient(self.hwnd, &mut point).as_bool()
        } {
            return None;
        }
        Some(point)
    }

    pub(super) fn set_editing(&self, editing: bool) {
        self.state.editing.set(editing);
    }

    pub(super) fn take_blur_request(&self) -> bool {
        self.state.blur_requested.take()
    }

    pub(super) fn take_field_press(&self) -> bool {
        self.state.field_pressed.take()
    }

    pub(super) fn left_presses(&self) -> u32 {
        self.state.left_presses.get()
    }

    /// A click on the HUD hands Win32 focus to WebView's own child window, and the game then reads
    /// as unfocused: no battlefield clicks, drags or hotkeys. Outside text editing and mid-press,
    /// focus goes straight back to the game window. Called once per frame on the window thread.
    pub(super) fn reclaim_focus(&self) -> bool {
        if self.state.editing.get() || self.state.route.borrow().gesture.is_some() {
            return false;
        }
        reclaim(self.hwnd)
    }

    pub(super) fn focus_battlefield(&self) {
        self.state.editing.set(false);
        // Same UI thread, and only our game's HWND receives focus.
        unsafe {
            let _ = SetFocus(Some(self.hwnd));
        }
    }
}

impl Drop for PointerHook {
    fn drop(&mut self) {
        if self.state.attached.get() {
            // Unregister before releasing the callback's pointer, including on startup failure.
            unsafe {
                let _ = RemoveWindowSubclass(self.hwnd, Some(mouse_proc), SUBCLASS_ID);
            }
        }
    }
}

/// Takes focus back from a child of the game window (WebView's input window). Focus held by another
/// application, or already on the game window, is left alone.
fn reclaim(hwnd: HWND) -> bool {
    // SAFETY: plain Win32 focus queries and changes on the window's own UI thread.
    unsafe {
        let focus = GetFocus();
        if focus.is_invalid() || focus == hwnd || !IsChild(hwnd, focus).as_bool() {
            return false;
        }
        let _ = SetFocus(Some(hwnd));
    }
    true
}

fn mouse_down(message: u32) -> bool {
    matches!(
        message,
        WM_LBUTTONDOWN
            | WM_LBUTTONDBLCLK
            | WM_RBUTTONDOWN
            | WM_RBUTTONDBLCLK
            | WM_MBUTTONDOWN
            | WM_MBUTTONDBLCLK
    )
}

fn mouse_message(message: u32) -> bool {
    mouse_down(message)
        || matches!(
            message,
            WM_LBUTTONUP
                | WM_RBUTTONUP
                | WM_MBUTTONUP
                | WM_MOUSEMOVE
                | WM_MOUSEWHEEL
                | WM_MOUSEHWHEEL
        )
}

unsafe extern "system" fn mouse_proc(
    hwnd: HWND,
    message: u32,
    wparam: WPARAM,
    lparam: LPARAM,
    id: usize,
    data: usize,
) -> LRESULT {
    // SAFETY: PointerHook owns this allocation for the entire subclass registration. This callback
    // runs on the same thread and never holds a mutable borrow across a Win32 or COM call.
    let state = unsafe { &*std::ptr::with_exposed_provenance::<c_void>(data).cast::<HookState>() };
    match message {
        WM_NCDESTROY => {
            state.attached.set(false);
            unsafe {
                let _ = RemoveWindowSubclass(hwnd, Some(mouse_proc), id);
            }
        }
        WM_CAPTURECHANGED | WM_MOUSELEAVE => {
            // A release outside the window may not deliver a button-up.
            let was_hovered = state.route.borrow_mut().leave();
            if was_hovered {
                send_leave(state);
            }
        }
        _ if mouse_message(message) => {
            let mut point = POINT {
                x: lparam.0 as i16 as i32,
                y: (lparam.0 >> 16) as i16 as i32,
            };
            let wheel = matches!(message, WM_MOUSEHWHEEL | WM_MOUSEWHEEL);
            if wheel {
                // Wheel messages use screen coordinates, unlike the other mouse messages.
                unsafe {
                    let _ = ScreenToClient(hwnd, &mut point);
                }
            }
            let route = state.route.borrow_mut().route(point, message, wparam.0);
            if route.to_hud {
                if matches!(message, WM_LBUTTONDOWN | WM_LBUTTONDBLCLK) {
                    state.left_presses.set(state.left_presses.get() + 1);
                }
                if route.enter {
                    // The native pointer is now over the HUD instead of the battlefield.
                    unsafe {
                        DefSubclassProc(hwnd, WM_MOUSELEAVE, WPARAM(0), LPARAM(0));
                    }
                }
                forward_mouse(state, hwnd, message, route, wparam, point, wheel);
                return LRESULT(0);
            }
            if route.release {
                unsafe {
                    let _ = ReleaseCapture();
                }
            }
            if route.leave {
                send_leave(state);
            }
            if mouse_down(message) {
                state.field_pressed.set(true);
            }
            if mouse_down(message) {
                // Restore native focus before Winit sees the battlefield down event, whether a
                // text field or a plain HUD click took it.
                if state.editing.replace(false) {
                    state.blur_requested.set(true);
                    unsafe {
                        let _ = SetFocus(Some(hwnd));
                    }
                } else if reclaim(hwnd) {
                    state.blur_requested.set(true);
                }
            }
        }
        _ => {}
    }
    // Pass the original native message straight to Bevy/Winit for everything outside the HUD.
    unsafe { DefSubclassProc(hwnd, message, wparam, lparam) }
}

fn forward_mouse(
    state: &HookState,
    hwnd: HWND,
    message: u32,
    route: Route,
    wparam: WPARAM,
    point: POINT,
    wheel: bool,
) {
    // Mouse constants in the composition API correspond to the selected Win32 WM_* messages.
    let kind = COREWEBVIEW2_MOUSE_EVENT_KIND(message as i32);
    let keys = COREWEBVIEW2_MOUSE_EVENT_VIRTUAL_KEYS((wparam.0 & 0xffff) as i32);
    let mouse_data = if wheel {
        ((wparam.0 >> 16) as i16 as i32) as u32
    } else {
        0
    };
    unsafe {
        if route.enter {
            let _ = TrackMouseEvent(&mut TRACKMOUSEEVENT {
                cbSize: size_of::<TRACKMOUSEEVENT>() as u32,
                dwFlags: TME_LEAVE,
                hwndTrack: hwnd,
                dwHoverTime: 0,
            });
        }
        if route.capture {
            SetCapture(hwnd);
        }
        let _ = state
            .composition
            .SendMouseInput(kind, keys, mouse_data, point);
        if route.release {
            let _ = ReleaseCapture();
        }
    }
}

fn send_leave(state: &HookState) {
    // A leave event carries no position, buttons or wheel data.
    unsafe {
        let _ = state.composition.SendMouseInput(
            COREWEBVIEW2_MOUSE_EVENT_KIND_LEAVE,
            COREWEBVIEW2_MOUSE_EVENT_VIRTUAL_KEYS(0),
            0,
            POINT::default(),
        );
    }
}

#[cfg(test)]
mod tests {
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
}
