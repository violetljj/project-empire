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
            .run_if(resource_exists::<Opening>),
    );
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
    mailbox: Res<LobbyMailbox>,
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
