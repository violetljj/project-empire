//! Publishes the headless match and opening terrain as Bevy resources.

#[cfg(windows)]
mod lobby;
#[cfg(debug_assertions)]
mod reload;
#[cfg(test)]
mod tests;
mod match_probe;
mod texture_mapping;

use bevy::prelude::*;
use empire_client_core::{BattlefieldMap, HostRuntime, HostSettings};
use empire_host::SimSpeed;
use empire_host::{
    fake, match_files,
    skeleton_match::{self, SkeletonMatch},
};

const REGISTRY: &[u8] = include_bytes!("registry.generated.json");
type Session = (
    empire_host::runtime::HostRuntime,
    empire_host::battlefield::BattlefieldMap,
);

#[allow(
    unused_imports,
    reason = "The desktop platform work uses this path for its file saves"
)]
pub use empire_host::replay;

pub struct HostPlugin;

impl Plugin for HostPlugin {
    fn build(&self, app: &mut App) {
        match_probe::install(app);
        if app.is_plugin_added::<bevy::gltf::GltfPlugin>() {
            app.add_plugins(texture_mapping::TextureMappingPlugin);
        }
        #[cfg(windows)]
        if lobby::interactive(app) {
            match lobby::choose() {
                Ok(Some(lobby::Opening::Skirmish(settings))) => {
                    app.insert_resource(OpeningChoice(settings));
                }
                Ok(Some(lobby::Opening::Lan(session))) => {
                    let (runtime, map) = *session;
                    info!(
                        "Opening LAN match on {} (seed {})",
                        map.document.name, map.document.seed
                    );
                    app.insert_resource(HostRuntime::from(runtime));
                    app.insert_resource(BattlefieldMap::from(map));
                }
                Ok(None) => {
                    app.set_runner(|_| AppExit::Success);
                    return;
                }
                Err(error) => {
                    error!("无法打开地图大厅：{error}");
                    app.set_runner(|_| AppExit::error());
                    return;
                }
            }
        }
        app.init_resource::<HostSettings>();
        if let Ok(value) = std::env::var("EMPIRE_SPEED") {
            let Some(speed) = SimSpeed::parse_multiplier(&value) else {
                error!("Invalid EMPIRE_SPEED {value:?}, expected 0.5, 1, 2, 4 or 8");
                app.set_runner(|_| AppExit::error());
                return;
            };
            app.world_mut().resource_mut::<HostSettings>().speed = speed;
        }
        app.add_systems(Startup, start_session);
        #[cfg(windows)]
        app.add_systems(Update, lobby::return_to_lobby);
        #[cfg(debug_assertions)]
        app.add_systems(PreUpdate, reload::update);
    }
}

#[derive(Resource)]
struct OpeningChoice(SkeletonMatch);

fn publish(commands: &mut Commands, (runtime, map): Session) {
    info!(
        "Opening {} on seed {} ({} seats)",
        map.document.name,
        map.document.seed,
        map.seats.len()
    );
    commands.insert_resource(HostRuntime::from(runtime));
    commands.insert_resource(BattlefieldMap::from(map));
}

fn start_session(
    mut commands: Commands,
    settings: Res<HostSettings>,
    runtime: Option<Res<HostRuntime>>,
    choice: Option<Res<OpeningChoice>>,
) {
    if runtime.is_some() {
        return;
    }
    let scenario = std::env::var("EMPIRE_SCENARIO").ok();
    let session =
        if let Some(name) = scenario.as_deref() {
            empire_host::scenarios::spawn(name, REGISTRY, settings.speed, settings.paused).inspect(|(runtime, _)| {
                info!("EMPIRE_SCENARIO name={name} tick={}", runtime.sample_view().current.tick);
            })
        } else if let Some(session) = match_files::spawn_from_env(settings.speed, settings.paused) {
            session
        } else if std::env::var_os("EMPIRE_FAKE_UNITS").is_some() {
            match spawn_fake(&settings) {
                Ok(runtime) => commands.insert_resource(HostRuntime::from(runtime)),
                Err(error) => error!("Unable to start the test simulation: {error}"),
            }
            return;
        } else {
            let parameters = choice.map_or_else(SkeletonMatch::from_env, |c| Ok(c.0.clone()));
            parameters.and_then(|parameters| {
                #[cfg(debug_assertions)]
                if let Some(source) = reload::SkeletonWatch::locate(parameters.clone()) {
                    let result = source.generate(&settings);
                    commands.insert_resource(source);
                    return result;
                }
                skeleton_match::spawn(
                    REGISTRY,
                    skeleton_match::PACKAGED_CATALOG,
                    &parameters,
                    settings.speed,
                    settings.paused,
                )
            })
        };
    match session {
        Ok(session) => publish(&mut commands, session),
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
