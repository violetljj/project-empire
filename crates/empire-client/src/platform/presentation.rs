//! Client-only visual comfort. Pacing never touches the host clock, network, or command queues.
use std::time::{Duration, Instant};

use bevy::{prelude::*, window::PrimaryWindow};
use empire_client_core::{HostRuntime, PlayerSettings};
use empire_input::BattlefieldFocus;
use empire_render::ReducedEffects;

pub(super) fn install(app: &mut App) {
    app.add_systems(Update, comfort).add_systems(Last, pace);
}

fn comfort(settings: Option<Res<PlayerSettings>>, effects: Option<ResMut<ReducedEffects>>) {
    if let (Some(settings), Some(mut effects)) = (settings, effects)
        && settings.reduced_effects != effects.0
    {
        effects.0 = settings.reduced_effects;
    }
}

fn limit(settings: &PlayerSettings, lobby: bool, focused: bool) -> u16 {
    let ceiling = if settings.power_saver && !focused {
        15
    } else if settings.power_saver && lobby {
        30
    } else {
        0
    };
    match (settings.frame_limit, ceiling) {
        (a, 0) | (0, a) => a,
        (a, b) => a.min(b),
    }
}

// Measure actual wall time (not Bevy virtual time). Oversleep is not banked as
// "credit" for catch-up renders. No busy-wait, spin loop or global timer changes.
fn pace(
    settings: Option<Res<PlayerSettings>>,
    host: Option<Res<HostRuntime>>,
    focus: Option<Res<BattlefieldFocus>>,
    windows: Query<&Window, With<PrimaryWindow>>,
    mut last: Local<Option<Instant>>,
) {
    let (Some(settings), Ok(window)) = (settings, windows.single()) else {
        return;
    };
    // A focused WebView child can leave the parent window unfocused. Use
    // the same top-level activation signal as the input barrier when present.
    let active = focus
        .and_then(|f| f.application_active)
        .unwrap_or(window.focused);
    let frames = limit(&settings, host.is_none(), active);
    if frames == 0 {
        *last = None;
        return;
    }
    if let Some(previous) = *last {
        let interval = Duration::from_secs(1) / u32::from(frames);
        if let Some(delay) = interval.checked_sub(previous.elapsed()) {
            std::thread::sleep(delay);
        }
    }
    *last = Some(Instant::now());
}

#[test]
fn saver_is_optional_and_never_increases_the_cap() {
    let mut p = PlayerSettings::default();
    assert_eq!(limit(&p, true, false), 0);
    p.power_saver = true;
    assert_eq!(limit(&p, true, true), 30);
    assert_eq!(limit(&p, false, true), 0);
    p.frame_limit = 90;
    assert_eq!(limit(&p, false, true), 90);
    assert_eq!(limit(&p, false, false), 15);
}
