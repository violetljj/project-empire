//! A debugger-owned window. Winit creates it hidden and unfocused. Its owning UI thread
//! installs the no-activation policy before showing it for the first time.
use std::cell::Cell;

use bevy::{
    prelude::*,
    window::{PrimaryWindow, RawHandleWrapper, WindowLevel},
    winit::WinitSettings,
};
use raw_window_handle::{HasWindowHandle, RawWindowHandle};
use windows::{
    Win32::{
        Foundation::{HWND, LPARAM, LRESULT, WPARAM},
        UI::{
            Shell::{DefSubclassProc, RemoveWindowSubclass, SetWindowSubclass},
            WindowsAndMessaging::*,
        },
    },
    core::Result as WinResult,
};

const SUBCLASS: usize = 0x45504247;
thread_local! { static BACKGROUND_HWND: Cell<HWND> = const { Cell::new(HWND(std::ptr::null_mut())) }; }

pub(super) fn install(app: &mut App) {
    let world = app.world_mut();
    let mut windows = world.query_filtered::<&mut Window, With<PrimaryWindow>>();
    let Ok(mut window) = windows.single_mut(world) else {
        return;
    };
    window.visible = false;
    window.focused = false;
    window.skip_taskbar = true;
    window.window_level = WindowLevel::AlwaysOnBottom;
    let scale = std::env::var("EMPIRE_PROBE_SCALE")
        .ok()
        .and_then(|s| s.parse::<f32>().ok());
    if let Ok(size) = std::env::var("EMPIRE_PROBE_SIZE")
        && let Some((w, h)) = size.split_once('x')
        && let (Ok(w), Ok(h)) = (w.parse::<u32>(), h.parse::<u32>())
    {
        // An override makes Winit interpret these dimensions as physical pixels on all monitors.
        window
            .resolution
            .set_scale_factor_override(Some(scale.unwrap_or(1.0)));
        window.resolution.set_physical_resolution(w, h);
    } else if let Some(scale) = scale {
        window.resolution.set_scale_factor_override(Some(scale));
    }
    app.insert_resource(WinitSettings::continuous())
        .insert_non_send(None::<BackgroundWindow>)
        .add_systems(First, show_background)
        .add_systems(PreUpdate, allow_addressed_input)
        .add_systems(PostUpdate, restore_native_focus_state);
}

// Battlefield input reads Window::focused in Update. The probe posts messages directly to
// this HWND. Keep that logical input permission inside the frame, away from Winit's Last
// system which would otherwise interpret a changed focus flag as a request to activate.
fn allow_addressed_input(
    mut windows: Query<&mut Window, (With<PrimaryWindow>, With<RawHandleWrapper>)>,
) {
    if let Ok(mut window) = windows.single_mut() {
        window.bypass_change_detection().focused = true;
    }
}

fn restore_native_focus_state(mut windows: Query<&mut Window, With<PrimaryWindow>>) {
    if let Ok(mut window) = windows.single_mut() {
        window.bypass_change_detection().focused = false;
    }
}

fn show_background(
    mut guard: NonSendMut<Option<BackgroundWindow>>,
    mut windows: Query<(&mut Window, &RawHandleWrapper), With<PrimaryWindow>>,
) -> Result {
    if guard.is_some() {
        return Ok(());
    }
    let Ok((mut window, handle)) = windows.single_mut() else {
        return Ok(());
    };
    // NonSendMut restricts this system to Winit's UI thread.
    let raw = unsafe { handle.get_handle() };
    if let RawWindowHandle::Win32(handle) = raw.window_handle()?.as_raw() {
        let hwnd = HWND(handle.hwnd.get() as *mut _);
        *guard = Some(BackgroundWindow::install(hwnd)?);
        window.visible = true;
    }
    Ok(())
}

struct BackgroundWindow {
    hwnd: HWND,
    hook: HHOOK,
}

impl BackgroundWindow {
    fn install(hwnd: HWND) -> WinResult<Self> {
        // All callbacks use only Win32-owned message storage, on the HWND's own thread.
        unsafe {
            let thread = GetWindowThreadProcessId(hwnd, None);
            let hook = SetWindowsHookExW(WH_CBT, Some(veto_activation), None, thread)?;
            let guard = Self { hwnd, hook };
            BACKGROUND_HWND.set(hwnd);
            SetWindowSubclass(hwnd, Some(background_proc), SUBCLASS, 0).ok()?;
            let style = GetWindowLongPtrW(hwnd, GWL_EXSTYLE) | WS_EX_NOACTIVATE.0 as isize;
            SetWindowLongPtrW(hwnd, GWL_EXSTYLE, style);
            if GetWindowLongPtrW(hwnd, GWL_EXSTYLE) & WS_EX_NOACTIVATE.0 as isize == 0 {
                return Err(windows::core::Error::from_thread());
            }
            SetWindowPos(
                hwnd,
                Some(HWND_BOTTOM),
                0,
                0,
                0,
                0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_FRAMECHANGED | SWP_SHOWWINDOW,
            )?;
            Ok(guard)
        }
    }
}

impl Drop for BackgroundWindow {
    fn drop(&mut self) {
        unsafe {
            _ = RemoveWindowSubclass(self.hwnd, Some(background_proc), SUBCLASS);
            _ = UnhookWindowsHookEx(self.hook);
        }
        BACKGROUND_HWND.set(HWND::default());
    }
}

unsafe extern "system" fn veto_activation(code: i32, wp: WPARAM, lp: LPARAM) -> LRESULT {
    // A shell restore or WebView2's programmatic MoveFocus can explicitly activate a
    // WS_EX_NOACTIVATE window. Reject only focus transfers into our window/its children.
    if matches!(code as u32, HCBT_ACTIVATE | HCBT_SETFOCUS) {
        let target = HWND(wp.0 as *mut _);
        if !target.is_invalid() && unsafe { GetAncestor(target, GA_ROOT) } == BACKGROUND_HWND.get()
        {
            return LRESULT(1);
        }
    }
    unsafe { CallNextHookEx(None, code, wp, lp) }
}

unsafe extern "system" fn background_proc(
    hwnd: HWND,
    msg: u32,
    wp: WPARAM,
    lp: LPARAM,
    id: usize,
    _: usize,
) -> LRESULT {
    // WM_STYLECHANGING and WM_WINDOWPOSCHANGING supply writable structures valid during
    // this callback. Winit may rebuild extended styles on resize/minimize/restore.
    unsafe {
        match msg {
            WM_MOUSEACTIVATE => return LRESULT(MA_NOACTIVATE as isize),
            WM_STYLECHANGING if wp.0 as i32 == GWL_EXSTYLE.0 => {
                (*(lp.0 as *mut STYLESTRUCT)).styleNew |= WS_EX_NOACTIVATE.0;
            }
            WM_WINDOWPOSCHANGING => {
                let pos = &mut *(lp.0 as *mut WINDOWPOS);
                pos.flags |= SWP_NOACTIVATE;
                if !pos.flags.contains(SWP_NOZORDER) {
                    pos.hwndInsertAfter = HWND_BOTTOM;
                }
            }
            WM_NCDESTROY => {
                _ = RemoveWindowSubclass(hwnd, Some(background_proc), id);
            }
            _ => {}
        }
        DefSubclassProc(hwnd, msg, wp, lp)
    }
}
