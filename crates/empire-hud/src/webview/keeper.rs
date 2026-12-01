//! Keeps the game loop awake while the WebView2 overlay is attached.
//!
//! With the window focused and visible, Bevy waits for the WM_PAINT that winit's redraw request
//! produces. After the page has had keyboard focus and the game took it back, a later window resize can
//! lose that paint request; the loop then sleeps in winit's message wait until some unrelated message
//! arrives (found by the hit-routing self-test, `stress.rs`: all threads idle, main thread waiting for
//! messages, one `RedrawWindow` from another thread resumes it). This thread notices a focused, visible
//! window whose frames have stopped and asks for the paint again. It does nothing while frames flow.

use std::{
    sync::{
        Arc,
        atomic::{AtomicBool, AtomicU64, Ordering},
    },
    time::Duration,
};

use windows::Win32::{
    Foundation::HWND,
    Graphics::Gdi::{RDW_INTERNALPAINT, RedrawWindow},
    UI::WindowsAndMessaging::{GetForegroundWindow, IsIconic, IsWindowVisible},
};

const CHECK: Duration = Duration::from_millis(50);
/// Longer than any real frame, short enough that a stall is a hitch rather than a freeze.
const STALL: u32 = 3;

pub(super) struct PaintKeeper {
    frames: Arc<AtomicU64>,
    stop: Arc<AtomicBool>,
}

impl PaintKeeper {
    pub(super) fn start(hwnd: HWND) -> Self {
        let frames = Arc::new(AtomicU64::new(0));
        let stop = Arc::new(AtomicBool::new(false));
        let (seen, done) = (frames.clone(), stop.clone());
        // A window handle is a plain value; it is only passed to thread-safe user32 calls.
        let window = hwnd.0 as isize;
        std::thread::spawn(move || {
            let hwnd = HWND(window as *mut core::ffi::c_void);
            let (mut last, mut still, mut woken) = (0, 0, 0u32);
            while !done.load(Ordering::Relaxed) {
                std::thread::sleep(CHECK);
                let now = seen.load(Ordering::Relaxed);
                if now != last || now == 0 {
                    (last, still) = (now, 0);
                    continue;
                }
                still += 1;
                // SAFETY: user32 calls on our own window handle, valid until the overlay is dropped.
                let stalled = unsafe {
                    still >= STALL && GetForegroundWindow() == hwnd && IsWindowVisible(hwnd).as_bool() && !IsIconic(hwnd).as_bool()
                };
                if stalled {
                    unsafe {
                        let _ = RedrawWindow(Some(hwnd), None, None, RDW_INTERNALPAINT);
                    }
                    still = 0;
                    woken += 1;
                    if woken.is_power_of_two() {
                        bevy::log::info!(target: "empire_client::hud::webview::keeper", "WebView2 HUD woke a stalled frame loop ({woken} so far)");
                    }
                }
            }
        });
        Self { frames, stop }
    }

    /// Called once per frame by the overlay pump.
    pub(super) fn beat(&self) {
        self.frames.fetch_add(1, Ordering::Relaxed);
    }
}

impl Drop for PaintKeeper {
    fn drop(&mut self) {
        self.stop.store(true, Ordering::Relaxed);
    }
}
