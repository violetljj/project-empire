//! Owns the session thread and the native view exchange.

pub mod battlefield;
mod blackwood;
mod clock;
mod engine_runner;
mod fake;
mod match_files;
pub mod replay;
pub mod runner;
pub mod runtime;
pub mod view;

#[cfg(test)]
mod tests;

use bevy::prelude::*;

pub use battlefield::BattlefieldMap;
pub use clock::SimSpeed;
pub use runtime::HostRuntime;

#[derive(Resource)]
pub struct HostSettings {
    pub fake_units: usize,
    pub speed: SimSpeed,
    pub paused: bool,
}

impl Default for HostSettings {
    fn default() -> Self {
        Self {
            fake_units: 2_000,
            speed: SimSpeed::Normal,
            paused: false,
        }
    }
}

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
    let session = match_files::spawn(&settings)
        .map(|session| session.map(|(runtime, map)| (runtime, Some(map))))
        .unwrap_or_else(|| {
            if std::env::var_os("EMPIRE_FAKE_UNITS").is_some() {
                spawn_fake(&settings).map(|runtime| (runtime, None))
            } else {
                blackwood::spawn(&settings).map(|(runtime, map)| (runtime, Some(map)))
            }
        });
    match session {
        Ok((runtime, map)) => {
            commands.insert_resource(runtime);
            if let Some(map) = map {
                commands.insert_resource(map);
            }
        }
        Err(error) => error!("Unable to start the simulation thread: {error}"),
    }
}

fn spawn_fake(settings: &HostSettings) -> std::io::Result<HostRuntime> {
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
    let fake = fake::FakeSim::new(fake_units);
    let replay = fake.replay_header();
    HostRuntime::spawn(fake, replay, settings.speed, settings.paused)
}
