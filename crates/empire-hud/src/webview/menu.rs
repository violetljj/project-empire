//! The map chooser is a DirectComposition page. Its animations do not
//! depend on presenting the empty 3D world below it. Wake immediately for
//! WebView messages as well as native window events; keep a heartbeat for
//! platform housekeeping (including replies from the room picker).
use bevy::{
    ecs::system::SystemParam,
    prelude::*,
    winit::{EventLoopProxyWrapper, UpdateMode, WinitSettings, WinitUserEvent},
};
use std::{
    sync::{
        Arc,
        atomic::{AtomicBool, Ordering},
    },
    time::Duration,
};

// Called by the non-Send pump on the owning thread. A minimized game has
// no swapchain to throttle it. Keep polling the host at the simulation
// cadence until restore. Losing focus (including to the HUD) isn't hiding.
pub(super) fn minimized(entity: Entity) -> bool {
    bevy::winit::WINIT_WINDOWS.with_borrow(|windows| {
        windows.get_window(entity).and_then(|w| w.is_minimized()) == Some(true)
    })
}

#[derive(Default)]
struct Rest {
    previous: Option<WinitSettings>,
    waiting: Arc<AtomicBool>,
}

impl Rest {
    fn switch(&mut self, mode: &mut WinitSettings, idle: bool) {
        if idle == self.previous.is_some() {
            return;
        }
        if let Some(previous) = self.previous.take() {
            *mode = previous;
        } else {
            self.previous = Some(mode.clone());
            let events = UpdateMode::reactive_low_power(Duration::from_millis(50));
            *mode = WinitSettings {
                focused_mode: events,
                unfocused_mode: events,
            };
        }
        self.waiting.store(idle, Ordering::Release);
    }
}

#[derive(SystemParam)]
pub(super) struct Menu<'w, 's> {
    proxy: Option<Res<'w, EventLoopProxyWrapper>>,
    mode: Option<ResMut<'w, WinitSettings>>,
    state: Local<'s, Rest>,
}

impl Menu<'_, '_> {
    pub(super) fn watch(&self) -> impl Fn() + 'static + use<> {
        let waiting = self.state.waiting.clone();
        let proxy = self.proxy.as_deref().map(|proxy| (**proxy).clone());
        move || {
            if waiting.load(Ordering::Acquire)
                && let Some(proxy) = &proxy
            {
                let _ = proxy.send_event(WinitUserEvent::WakeUp);
            }
        }
    }

    pub(super) fn set(&mut self, idle: bool) {
        if self.proxy.is_some()
            && idle != self.state.previous.is_some()
            && let Some(mode) = self.mode.as_deref_mut()
        {
            self.state.switch(mode, idle);
        }
    }
}

#[test]
fn leaving_the_chooser_restores_both_modes_even_if_focus_changed() {
    for mut modes in [WinitSettings::game(), WinitSettings::continuous()] {
        let initial = modes.clone();
        let mut rest = Rest::default();
        for _ in 0..2 {
            rest.switch(&mut modes, true);
            rest.switch(&mut modes, true);
            assert!(rest.waiting.load(Ordering::Acquire));
            assert_eq!(modes.unfocused_mode, modes.focused_mode);
            assert!(matches!(
                modes.focused_mode,
                UpdateMode::Reactive {
                    react_to_window_events: true,
                    react_to_user_events: true,
                    ..
                }
            ));
            rest.switch(&mut modes, false);
            assert!(!rest.waiting.load(Ordering::Acquire));
            assert_eq!(initial.focused_mode, modes.focused_mode);
            assert_eq!(initial.unfocused_mode, modes.unfocused_mode);
        }
    }
}
