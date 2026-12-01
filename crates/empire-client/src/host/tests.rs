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
