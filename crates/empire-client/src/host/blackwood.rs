use std::io;

use empire_contracts::generated::{ReplayPlayer, ReplayPlayerAiDifficulty};
use empire_sim::{content::ContentRegistry, engine::MatchConfig, mapgen::generate_blackwood_pass};

use super::{BattlefieldMap, HostRuntime, HostSettings, match_files::spawn_engine};

const REGISTRY: &[u8] = include_bytes!("registry.generated.json");
const SEED: i64 = 1000;

fn opening() -> io::Result<(ContentRegistry, MatchConfig)> {
    let registry = ContentRegistry::from_json(REGISTRY).map_err(io::Error::other)?;
    let players = [
        ("aegis_kingdom", "圣盾王国"),
        ("steppe_khanate", "苍穹汗国"),
    ]
    .into_iter()
    .enumerate()
    .map(|(seat, (civ_id, name))| ReplayPlayer {
        player_id: seat as i32,
        name: name.into(),
        civ_id: civ_id.into(),
        team: seat as i32 + 1,
        color_index: seat as i32,
        is_ai: seat != 0,
        ai_difficulty: (seat != 0).then_some(ReplayPlayerAiDifficulty::Standard),
    })
    .collect::<Vec<_>>();
    let map =
        generate_blackwood_pass(&registry, SEED, players.len() as i32).map_err(io::Error::other)?;
    let config = MatchConfig {
        seed: SEED,
        map,
        players,
        max_population_cap: None,
        victory_mode: None,
        diplomacy_locked: None,
        starting_age: None,
        starting_resources_mode: None,
        reveal_mode: None,
        treaty_minutes: None,
        seasons_enabled: None,
        retain_history: None,
    };
    Ok((registry, config))
}

pub(super) fn spawn(settings: &HostSettings) -> io::Result<(HostRuntime, BattlefieldMap)> {
    let (registry, config) = opening()?;
    spawn_engine(settings, registry, config)
}

#[cfg(test)]
mod tests {
    use std::sync::Arc;

    use super::*;
    use bevy::prelude::{App, MinimalPlugins, Update};

    #[test]
    fn generated_opening_is_deterministic_and_ready_when_host_starts() {
        let (_, first) = opening().expect("generate the built-in Blackwood Pass map");
        assert_eq!(first.map, opening().expect("regenerate the map").1.map);
        assert_eq!(first.map.template_id, "blackwood_pass");
        assert_eq!((first.map.width, first.map.height), (96, 96));
        assert_eq!(first.map.player_starts.len(), 2);

        let settings = HostSettings {
            paused: true,
            ..HostSettings::default()
        };
        let (runtime, map) = spawn(&settings).expect("start the real Blackwood Pass session");
        assert!(Arc::ptr_eq(
            &map.document,
            runtime
                .sample_view()
                .current
                .native_map
                .as_ref()
                .expect("native terrain")
        ));
        assert_eq!(runtime.sample_view().current.tick, 0);
        assert!(map.forest_entities.len() > 100);
        assert!(map.resource_points.len() >= map.forest_entities.len());
        for player in &first.players {
            assert!(map.initial_entities.iter().any(|entity| {
                entity.def_id == "town_center" && entity.owner_id == player.player_id
            }));
        }

        let mut app = App::new();
        app.add_plugins(MinimalPlugins)
            .insert_resource(settings)
            .add_plugins(super::super::HostPlugin)
            .add_systems(Update, |map: bevy::prelude::Res<BattlefieldMap>| {
                assert_eq!(map.document.template_id, "blackwood_pass");
            });
        app.update();
        assert!(app.world().contains_resource::<BattlefieldMap>());
    }
}
