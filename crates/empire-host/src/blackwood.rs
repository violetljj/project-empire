use std::io;

use empire_contracts::generated::{ReplayPlayer, ReplayPlayerAiDifficulty};
use empire_sim::{content::ContentRegistry, engine::MatchConfig, mapgen::generate_blackwood_pass};

use super::{
    battlefield::BattlefieldMap, clock::SimSpeed, match_files::spawn_engine, runtime::HostRuntime,
};

const SEED: i64 = 1000;

#[cfg(test)]
pub(super) const TEST_REGISTRY: &[u8] =
    include_bytes!("../../empire-client/src/host/registry.generated.json");

pub(super) fn opening(registry: &[u8]) -> io::Result<(ContentRegistry, MatchConfig)> {
    let registry = ContentRegistry::from_json(registry).map_err(io::Error::other)?;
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

/// Starts the built-in Blackwood Pass match using the compiled content registry.
pub fn spawn(
    registry: &[u8],
    speed: SimSpeed,
    paused: bool,
) -> io::Result<(HostRuntime, BattlefieldMap)> {
    let (registry, config) = opening(registry)?;
    spawn_engine(registry, config, speed, paused)
}

#[cfg(test)]
mod tests {
    use std::sync::Arc;

    use super::*;

    #[test]
    fn generated_opening_is_deterministic_and_ready_when_host_starts() {
        let (_, first) = opening(TEST_REGISTRY).expect("generate the built-in Blackwood Pass map");
        assert_eq!(
            first.map,
            opening(TEST_REGISTRY).expect("regenerate the map").1.map
        );
        assert_eq!(first.map.template_id, "blackwood_pass");
        assert_eq!((first.map.width, first.map.height), (96, 96));
        assert_eq!(first.map.player_starts.len(), 2);

        let (runtime, map) = spawn(TEST_REGISTRY, SimSpeed::Normal, true)
            .expect("start the real Blackwood Pass session");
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
    }
}
