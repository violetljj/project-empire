use std::{
    thread,
    time::{Duration, Instant},
};

use bevy::prelude::{App, MinimalPlugins, Res, Update};

use super::{BattlefieldMap, HostPlugin, HostRuntime, HostSettings, SimSpeed};

#[test]
fn host_plugin_starts_the_configured_session() {
    let mut app = App::new();
    app.insert_resource(HostSettings {
        fake_units: 80,
        speed: SimSpeed::Normal,
        paused: false,
    })
    .add_plugins(HostPlugin);
    app.update();
    let host = app.world().resource::<HostRuntime>();
    let deadline = Instant::now() + Duration::from_secs(2);
    while host.sample_view().current.tick == 0 {
        assert!(
            Instant::now() < deadline,
            "the simulation clock did not advance"
        );
        thread::sleep(Duration::from_millis(5));
    }
}

#[test]
fn host_plugin_publishes_blackwood_as_a_bevy_resource() {
    let mut app = App::new();
    app.add_plugins(MinimalPlugins)
        .insert_resource(HostSettings {
            paused: true,
            ..HostSettings::default()
        })
        .add_plugins(HostPlugin)
        .add_systems(Update, |map: Res<BattlefieldMap>| {
            assert_eq!(map.document.template_id, "blackwood_pass");
        });
    app.update();
    assert!(app.world().contains_resource::<BattlefieldMap>());
}

#[cfg(windows)]
#[test]
fn lobby_start_exposes_the_map_to_terrain_before_the_first_settlement_pass() {
    use bevy::prelude::{
        Commands, IntoScheduleConfigs, PostUpdate, Resource, resource_exists_and_changed,
    };
    use empire_client_core::{LobbyCatalog, LobbyChoice};
    use serde_json::json;

    #[derive(Resource)]
    struct TerrainReady(i64);

    let mut app = App::new();
    app.add_plugins(MinimalPlugins)
        .insert_resource(HostSettings {
            paused: true,
            ..Default::default()
        });
    super::lobby::install(&mut app).unwrap();
    // No save slots: exercising the actual skirmish path must not write player settings.
    app.insert_resource(LobbyCatalog(json!({"maps": []})))
        .add_systems(
            Update,
            (|map: Res<BattlefieldMap>, mut commands: Commands| {
                commands.insert_resource(TerrainReady(map.document.seed));
            })
            .run_if(resource_exists_and_changed::<BattlefieldMap>),
        )
        .add_systems(
            PostUpdate,
            |map: Option<Res<BattlefieldMap>>, ready: Option<Res<TerrainReady>>| {
                if let Some(map) = map {
                    assert_eq!(ready.as_deref().map(|r| r.0), Some(map.document.seed));
                }
            },
        );
    app.update();
    app.insert_resource(LobbyChoice(json!({
        "action": "skirmish",
        "settings": {"skeleton": "blackwood_pass", "seed": 742342, "seats": 2, "competitive": false}
    })));
    app.update();
    assert_eq!(app.world().resource::<TerrainReady>().0, 742342);
    assert!(!app.world().contains_resource::<LobbyCatalog>());
    assert!(app.world().contains_resource::<HostRuntime>());
}
