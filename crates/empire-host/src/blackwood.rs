use std::io;

use crate::{
    SimSpeed,
    battlefield::BattlefieldMap,
    runtime::HostRuntime,
    skeleton_match::{self, PACKAGED_CATALOG, SkeletonMatch},
};

#[cfg(test)]
pub(super) const TEST_REGISTRY: &[u8] =
    include_bytes!("../../empire-client/src/host/registry.generated.json");

pub(super) fn opening(
    registry: &[u8],
) -> io::Result<(
    empire_sim::content::ContentRegistry,
    empire_sim::engine::MatchConfig,
)> {
    skeleton_match::opening(registry, PACKAGED_CATALOG, &SkeletonMatch::default())
}

/// Starts the default Blackwood duel with the base pack bundled into the desktop host.
pub fn spawn(
    registry: &[u8],
    speed: SimSpeed,
    paused: bool,
) -> io::Result<(HostRuntime, BattlefieldMap)> {
    let (registry, mut config) = opening(registry)?;
    skeleton_match::chart_opening(&mut config);
    crate::match_files::spawn_engine(registry, config, speed, paused)
}

#[cfg(test)]
mod tests {
    use std::sync::Arc;

    use super::*;

    mod fixed_replay;

    #[test]
    fn generated_opening_is_deterministic_and_ready_when_host_starts() {
        let (_, first) = opening(TEST_REGISTRY).expect("generate the built-in Blackwood Pass map");
        assert_eq!(
            first.map,
            opening(TEST_REGISTRY).expect("regenerate the map").1.map
        );
        assert_eq!(first.map.template_id, "blackwood_pass");
        assert_eq!((first.map.width, first.map.height), (88, 88));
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
