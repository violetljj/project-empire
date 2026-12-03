use std::{env, io};

use empire_contracts::generated::{
    MapSkeletonDef, ReplayPlayer, ReplayPlayerAiDifficulty, RulesetId,
};
use empire_sim::{content::ContentRegistry, engine::MatchConfig, mapgen::skeleton};

use crate::{
    SimSpeed, battlefield::BattlefieldMap, match_files::spawn_engine, runtime::HostRuntime,
};

pub const PACKAGED_CATALOG: &[u8] = include_bytes!(concat!(env!("OUT_DIR"), "/map-skeletons.json"));

#[derive(Clone, Debug, PartialEq, Eq, serde::Deserialize)]
pub struct SkeletonMatch {
    pub skeleton: String,
    pub seed: i64,
    pub seats: i32,
    pub competitive: bool,
}

impl Default for SkeletonMatch {
    fn default() -> Self {
        Self {
            skeleton: "blackwood_pass".into(),
            seed: 1000,
            seats: 2,
            competitive: false,
        }
    }
}

impl SkeletonMatch {
    pub fn from_env() -> io::Result<Self> {
        let mut config = Self::default();
        fn value(key: &str) -> io::Result<Option<String>> {
            match env::var(key) {
                Ok(value) => Ok(Some(value)),
                Err(env::VarError::NotPresent) => Ok(None),
                Err(error) => Err(io::Error::new(
                    io::ErrorKind::InvalidInput,
                    format!("{key}: {error}"),
                )),
            }
        }
        if let Some(id) = value("EMPIRE_MAP_SKELETON")? {
            config.skeleton = id;
        }
        if let Some(seed) = value("EMPIRE_MAP_SEED")? {
            config.seed = seed.parse().map_err(|_| {
                io::Error::new(
                    io::ErrorKind::InvalidInput,
                    format!("invalid EMPIRE_MAP_SEED {seed:?}, expected an integer"),
                )
            })?;
        }
        if let Some(seats) = value("EMPIRE_MAP_SEATS")? {
            config.seats = seats.parse().map_err(|_| {
                io::Error::new(
                    io::ErrorKind::InvalidInput,
                    format!("invalid EMPIRE_MAP_SEATS {seats:?}, expected a seat count"),
                )
            })?;
        }
        Ok(config)
    }
}

/// The desktop map catalogue comes from the content pack in its authored order.
pub fn catalog(bytes: &[u8]) -> io::Result<Vec<MapSkeletonDef>> {
    serde_json::from_slice(bytes).map_err(|error| io::Error::new(io::ErrorKind::InvalidData, error))
}

pub(crate) fn opening(
    registry: &[u8],
    catalog_bytes: &[u8],
    settings: &SkeletonMatch,
) -> io::Result<(ContentRegistry, MatchConfig)> {
    opening_with_ruleset(registry, catalog_bytes, settings, None)
}

pub(super) fn opening_with_ruleset(
    registry: &[u8],
    catalog_bytes: &[u8],
    settings: &SkeletonMatch,
    selected_ruleset: Option<RulesetId>,
) -> io::Result<(ContentRegistry, MatchConfig)> {
    let registry = ContentRegistry::from_json(registry).map_err(io::Error::other)?;
    let ruleset = selected_ruleset.or_else(|| {
        registry
            .pack_ids()
            .iter()
            .any(|id| id == "desktop")
            .then_some(RulesetId::DesktopV1)
    });
    let catalog = catalog(catalog_bytes)?;
    let skeleton = catalog
        .iter()
        .find(|map| map.id == settings.skeleton)
        .ok_or_else(|| {
            let available = catalog
                .iter()
                .map(|map| map.id.as_str())
                .collect::<Vec<_>>()
                .join(", ");
            io::Error::new(
                io::ErrorKind::InvalidInput,
                format!(
                    "unknown desktop map skeleton {:?} (available: {available})",
                    settings.skeleton
                ),
            )
        })?;
    let generate = if ruleset == Some(RulesetId::DesktopV1) {
        skeleton::generate_desktop
    } else {
        skeleton::generate
    };
    let map = generate(
        &registry,
        skeleton,
        settings.seed,
        settings.seats,
        settings.competitive,
    )
    .map_err(|error| io::Error::other(error.message))?
    .map;
    let cells = skeleton::cell_count(skeleton);
    // Symmetric cells are competing teams. In a free layout each seat competes independently.
    let team_size = if cells == 1 {
        1
    } else {
        settings.seats / cells
    };
    let civs = registry.table("civilizations").ok_or_else(|| {
        io::Error::new(
            io::ErrorKind::InvalidData,
            "no civilizations in the desktop content registry",
        )
    })?;
    // Keep the existing first-seat and opponent identities for a duel. Fill team games with distinct
    // civilizations when the content pack supplies enough.
    let mut roster: Vec<_> = civs
        .iter()
        .filter_map(|civ| Some((civ.get("id")?.as_str()?, civ.get("displayName")?.as_str()?)))
        .collect();
    roster.sort_by_key(|&(id, _)| match id {
        "aegis_kingdom" => 0,
        "steppe_khanate" => 1,
        _ => 2,
    });
    if roster.is_empty() {
        return Err(io::Error::new(
            io::ErrorKind::InvalidData,
            "no playable civilizations in the desktop content registry",
        ));
    }
    let players = (0..settings.seats)
        .map(|seat| {
            let (id, name) = roster[seat as usize % roster.len()];
            ReplayPlayer {
                player_id: seat,
                name: name.into(),
                civ_id: id.into(),
                team: seat / team_size + 1,
                color_index: seat,
                is_ai: seat != 0,
                ai_difficulty: (seat != 0).then_some(ReplayPlayerAiDifficulty::Standard),
            }
        })
        .collect();
    let config = MatchConfig {
        ruleset,
        seed: settings.seed,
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

/// Boots a fresh session; the old session stays usable if loading or generation fails.
pub fn spawn(
    registry: &[u8],
    catalog: &[u8],
    settings: &SkeletonMatch,
    speed: SimSpeed,
    paused: bool,
) -> io::Result<(HostRuntime, BattlefieldMap)> {
    let ruleset = match env::var("EMPIRE_RULESET").as_deref() {
        Err(env::VarError::NotPresent) => None,
        Ok("legacy") => Some(RulesetId::Legacy),
        Ok("desktop_v1") => Some(RulesetId::DesktopV1),
        _ => {
            return Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                "EMPIRE_RULESET must be legacy or desktop_v1",
            ));
        }
    };
    let (registry, config) = opening_with_ruleset(registry, catalog, settings, ruleset)?;
    spawn_engine(registry, config, speed, paused)
}

#[cfg(test)]
#[test]
fn blackwood_desktop_territory_covers_five_seeds_with_named_valued_regions() {
    use std::collections::BTreeSet;

    for seed in 1000..=1004 {
        let (_, config) = opening_with_ruleset(
            crate::blackwood::TEST_REGISTRY,
            PACKAGED_CATALOG,
            &SkeletonMatch {
                seed,
                ..SkeletonMatch::default()
            },
            Some(RulesetId::DesktopV1),
        )
        .unwrap();
        let map = &config.map;
        let territory = map
            .territory
            .as_ref()
            .expect("the desktop Blackwood map has regions");
        assert!((4..=5).contains(&territory.regions.len()), "seed {seed}");
        assert_eq!(
            territory.tile_region_indices.len(),
            (map.width * map.height) as usize
        );
        let at = |x, y| territory.tile_region_indices[(y * map.width + x) as usize];
        assert!(
            territory
                .tile_region_indices
                .iter()
                .all(|&index| (0..territory.regions.len() as i32).contains(&index))
        );
        let distinct_homes: BTreeSet<_> = map
            .player_starts
            .iter()
            .map(|slot| at(slot.tile_x, slot.tile_y))
            .collect();
        assert_eq!(distinct_homes.len(), map.player_starts.len(), "seed {seed}");
        for (index, region) in territory.regions.iter().enumerate() {
            assert!(
                region
                    .name
                    .chars()
                    .any(|ch| ('\u{4e00}'..='\u{9fff}').contains(&ch))
            );
            assert!(!region.values.is_empty(), "{}", region.name);
            assert_eq!(
                at(region.capture_tile.x, region.capture_tile.y),
                index as i32
            );
            assert!(
                region
                    .values
                    .iter()
                    .all(|value| at(value.tile.x, value.tile.y) == index as i32)
            );
        }
        assert!(
            territory
                .regions
                .iter()
                .any(|region| region.name == "黑林隘口")
        );
        eprintln!(
            "Blackwood seed {seed}: {} regions, {} distinct homes",
            territory.regions.len(),
            distinct_homes.len()
        );
    }
}
