//! Keep the map painting over the real scene until the renderer hands it off.
use std::time::{Duration, Instant};

use bevy::prelude::*;
use empire_client_core::{HostRuntime, LobbyCatalog, LobbyInputReady, LobbyMailbox};
use empire_render::opening::OpeningFrame;

use crate::host::{Session, publish};

#[derive(Resource)]
struct Opening {
    started: Instant,
    resume: bool,
    navigating: Option<Instant>,
}

pub(super) fn install(app: &mut App) {
    empire_render::opening::watch(app);
    app.add_systems(
        PreUpdate,
        hand_off
            .after(LobbyInputReady)
            .run_if(resource_exists::<Opening>)
            .run_if(resource_exists::<HostRuntime>),
    );
}

/// A playable direct launch skips the map picker, not the terrain handoff.
/// Frame fixtures and spectators deliberately run without a player handoff.
pub(in crate::host) fn prepare_direct(app: &mut App) {
    let fixture = [
        "EMPIRE_FAKE_UNITS",
        "EMPIRE_FREEZE_AT",
        "EMPIRE_LAB_SECONDS",
        "EMPIRE_WEBVIEW2_STRESS",
        "EMPIRE_WEBVIEW2_REPORT",
    ]
    .iter()
    .any(|key| std::env::var_os(key).is_some());
    let snapshot = std::env::var_os("EMPIRE_MATCH_CONFIG").is_some_and(|path| {
        std::path::Path::new(&path)
            .extension()
            .is_some_and(|ext| ext == "empire-lab")
    });
    if fixture
        || snapshot
        || !app.is_plugin_added::<WindowPlugin>()
        || !empire_client_core::webview_hud_enabled()
        || app.world().contains_resource::<HostRuntime>()
        || std::env::var("EMPIRE_OBSERVE").as_deref() == Ok("1")
    {
        return;
    }
    install(app);
    if app.world().contains_resource::<OpeningFrame>() {
        let resume = !app
            .world()
            .resource::<empire_client_core::HostSettings>()
            .paused;
        app.init_resource::<LobbyMailbox>()
            .insert_resource(Opening {
                started: Instant::now(),
                resume,
                navigating: None,
            });
    }
}

pub(super) fn enter(commands: &mut Commands, session: Session, watch: bool, resume: bool) {
    publish(commands, session);
    if watch {
        commands.insert_resource(Opening {
            started: Instant::now(),
            resume,
            navigating: None,
        });
    } else {
        commands.remove_resource::<LobbyCatalog>();
    }
}

fn hand_off(
    mut commands: Commands,
    mut opening: ResMut<Opening>,
    frame: Option<Res<OpeningFrame>>,
    mut mailbox: ResMut<LobbyMailbox>,
    host: Res<HostRuntime>,
) {
    let Some(navigating) = opening.navigating else {
        if !frame.is_some_and(|frame| frame.presented()) {
            // Escape hatch for a broken driver/asset, not a loading timer.
            if opening.started.elapsed() < Duration::from_secs(45) {
                return;
            }
            warn!("Battlefield presentation timed out; releasing lobby cover");
        }
        info!("Battlefield handoff after {:?}", opening.started.elapsed());
        mailbox.terrain_ready = true;
        mailbox.battlefield_ready = false;
        commands.remove_resource::<OpeningFrame>();
        commands.remove_resource::<LobbyCatalog>();
        opening.navigating = Some(Instant::now());
        return;
    };
    if !mailbox.battlefield_ready {
        if navigating.elapsed() < Duration::from_secs(5) {
            return;
        }
        warn!("Battlefield HUD did not acknowledge navigation; releasing native controls");
    }
    if opening.resume
        && let Err(error) = host.set_paused(false)
    {
        error!("Unable to start the skirmish clock: {error}");
    }
    commands.remove_resource::<LobbyMailbox>();
    commands.remove_resource::<Opening>();
}
