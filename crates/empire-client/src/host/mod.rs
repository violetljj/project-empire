//! Publishes the headless match and opening terrain as Bevy resources.

#[cfg(test)]
mod tests;

use bevy::prelude::*;
use empire_client_core::{BattlefieldMap, HostRuntime, HostSettings};
use empire_host::{blackwood, fake, match_files};
#[cfg(test)]
use empire_host::SimSpeed;

const REGISTRY: &[u8] = include_bytes!("registry.generated.json");

#[allow(
    unused_imports,
    reason = "The desktop platform work uses this path for its file saves"
)]
pub use empire_host::replay;

pub struct HostPlugin;

impl Plugin for HostPlugin {
    fn build(&self, app: &mut App) {
        app.init_resource::<HostSettings>()
            .add_systems(Startup, start_session);
    }
}

fn start_session(
    mut commands: Commands,
    settings: Res<HostSettings>,
    runtime: Option<Res<HostRuntime>>,
) {
    if runtime.is_some() {
        return;
    }
    let session = match_files::spawn_from_env(settings.speed, settings.paused)
        .map(|session| session.map(|(runtime, map)| (runtime, Some(map))))
        .unwrap_or_else(|| {
            if std::env::var_os("EMPIRE_FAKE_UNITS").is_some() {
                spawn_fake(&settings).map(|runtime| (runtime, None))
            } else {
                blackwood::spawn(REGISTRY, settings.speed, settings.paused)
                    .map(|(runtime, map)| (runtime, Some(map)))
            }
        });
    match session {
        Ok((runtime, map)) => {
            commands.insert_resource(HostRuntime::from(runtime));
            if let Some(map) = map {
                commands.insert_resource(BattlefieldMap::from(map));
            }
        }
        Err(error) => error!("Unable to start the simulation thread: {error}"),
    }
}

fn spawn_fake(settings: &HostSettings) -> std::io::Result<empire_host::runtime::HostRuntime> {
    let fake_units = match std::env::var("EMPIRE_FAKE_UNITS") {
        Ok(value) => match value.parse::<usize>() {
            Ok(count) => count,
            Err(_) => {
                warn!("Invalid EMPIRE_FAKE_UNITS value, using the configured unit count");
                settings.fake_units
            }
        },
        Err(_) => settings.fake_units,
    };
    fake::spawn(fake_units, settings.speed, settings.paused)
}
