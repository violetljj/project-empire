use std::{env, io};

use empire_contracts::generated::{
    AIDifficulty, MapSkeletonDef, ReplayPlayer, ReplayPlayerAiDifficulty, RevealMode, RulesetId,
};
use empire_sim::{
    content::ContentRegistry, desktop_ai::Persona, engine::MatchConfig, mapgen::skeleton,
    math::SeededRng,
};

use crate::{
    SimSpeed, battlefield::BattlefieldMap, match_files::spawn_engine, runtime::HostRuntime,
};

pub const PACKAGED_CATALOG: &[u8] = include_bytes!(concat!(env!("OUT_DIR"), "/map-skeletons.json"));

mod rematch;
pub use rematch::{Rematch, spawn_reversed};
mod variations;
pub(crate) use variations::Variations;

#[derive(Clone, Debug, PartialEq, Eq, serde::Deserialize, serde::Serialize)]
pub struct SkeletonMatch {
    pub skeleton: String,
    pub seed: i64,
    pub seats: i32,
    pub competitive: bool,
    /// All seats including the human. Empty keeps the legacy ordered roster; None rolls a seat.
    #[serde(default)]
    pub civs: Vec<Option<String>>,
    /// AI seats only, starting with seat 1. Empty keeps Standard for every AI.
    #[serde(default)]
    pub difficulties: Vec<AIDifficulty>,
    /// Local AI priorities only. No change to the map, troops or budget.
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub personas: Vec<Persona>,
}

impl Default for SkeletonMatch {
    fn default() -> Self {
        Self {
            skeleton: "blackwood_pass".into(),
            seed: 1000,
            seats: 2,
            competitive: false,
            civs: Vec::new(),
            difficulties: Vec::new(),
            personas: Vec::new(),
        }
    }
}

impl SkeletonMatch {
    pub fn from_env() -> io::Result<Self> {
        Self::from_values(|key| match env::var(key) {
            Ok(value) => Ok(Some(value)),
            Err(env::VarError::NotPresent) => Ok(None),
            Err(error) => Err(io::Error::new(
                io::ErrorKind::InvalidInput,
                format!("{key}: {error}"),
            )),
        })
    }

    fn from_values(value: impl Fn(&str) -> io::Result<Option<String>>) -> io::Result<Self> {
        let mut config = Self::default();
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
        if let Some(civs) = value("EMPIRE_MAP_CIVS")? {
            config.civs = civs
                .split(',')
                .map(str::trim)
                .map(|id| {
                    if id.is_empty() {
                        return Err(invalid(
                            "empty EMPIRE_MAP_CIVS entry; use random or a civilization ID",
                        ));
                    }
                    Ok((id != "random").then(|| id.to_owned()))
                })
                .collect::<io::Result<_>>()?;
        }
        if let Some(levels) = value("EMPIRE_AI_DIFFICULTY")? {
            config.difficulties = levels
                .split(',')
                .map(str::trim)
                .map(|level| {
                    serde_json::from_value(serde_json::Value::String(level.into()))
                        .map_err(|e| invalid(format!("invalid EMPIRE_AI_DIFFICULTY: {e}")))
                })
                .collect::<io::Result<_>>()?;
        }
        config.validate_roster_lengths()?;
        Ok(config)
    }

    fn validate_roster_lengths(&self) -> io::Result<()> {
        let seats = usize::try_from(self.seats);
        if !self.personas.is_empty() && seats != Ok(self.personas.len() + 1) {
            return Err(invalid("每名电脑需要且仅需一个打法选项"));
        }
        if !self.civs.is_empty() && seats != Ok(self.civs.len()) {
            return Err(invalid(format!(
                "expected {} civilization choices (one per seat), got {}",
                self.seats,
                self.civs.len()
            )));
        }
        if !self.difficulties.is_empty() && seats != Ok(self.difficulties.len() + 1) {
            return Err(invalid(format!(
                "expected one difficulty per AI seat, got {} for {} total seats",
                self.difficulties.len(),
                self.seats
            )));
        }
        Ok(())
    }
}

fn invalid(message: impl Into<String>) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidInput, message.into())
}

/// The same starting alliances used to check enemy distances in the generator.
pub fn team_size(skeleton: &MapSkeletonDef, seats: i32) -> i32 {
    skeleton::default_team_size(skeleton, seats)
}

/// The desktop map catalogue comes from the content pack in its authored order.
pub fn catalog(bytes: &[u8]) -> io::Result<Vec<MapSkeletonDef>> {
    serde_json::from_slice(bytes).map_err(|error| io::Error::new(io::ErrorKind::InvalidData, error))
}

// Scripted scenarios and headless tools retain their registry-selected ruleset.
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
    settings.validate_roster_lengths()?;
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
    let team_size = team_size(skeleton, settings.seats);
    let players = match_players(&registry, settings, team_size)?;
    // Independent crowns use the room default: a survey party needs an
    // unexplored frontier to discover other districts and their banners.
    let scout_opening = ruleset == Some(RulesetId::DesktopV1)
        && skeleton
            .sizes
            .iter()
            .any(|s| s.seats == settings.seats && s.free_for_all == Some(true));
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
        reveal_mode: scout_opening.then_some(RevealMode::Normal),
        treaty_minutes: None,
        seasons_enabled: None,
        retain_history: None,
    };
    Ok((registry, config))
}

fn match_players(
    registry: &ContentRegistry,
    settings: &SkeletonMatch,
    team_size: i32,
) -> io::Result<Vec<ReplayPlayer>> {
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
    // A separate stream leaves map/engine RNG untouched. Draw once per seat, so pinning
    // another player's civilization never changes this seat's random result.
    let seed = settings.seed as u64;
    let mut draws =
        SeededRng::new(seed as u32 ^ (seed >> 32) as u32 ^ u32::from_be_bytes(*b"CIVS"));
    let mut players = Vec::new();
    for seat in 0..settings.seats {
        let roll = draws.next_int(0, roster.len() as i32 - 1) as usize;
        let (id, name) = match settings.civs.get(seat as usize) {
            None => roster[seat as usize % roster.len()],
            Some(None) => roster[roll],
            Some(Some(id)) => roster
                .iter()
                .copied()
                .find(|&(candidate, _)| candidate == id)
                .ok_or_else(|| invalid(format!("unknown civilization {id:?} for seat {seat}")))?,
        };
        let ai_difficulty = (seat != 0).then(|| {
            match settings
                .difficulties
                .get(seat as usize - 1)
                .unwrap_or(&AIDifficulty::Standard)
            {
                AIDifficulty::Casual => ReplayPlayerAiDifficulty::Casual,
                AIDifficulty::Standard => ReplayPlayerAiDifficulty::Standard,
                AIDifficulty::Hard => ReplayPlayerAiDifficulty::Hard,
                AIDifficulty::Grandmaster => ReplayPlayerAiDifficulty::Grandmaster,
            }
        });
        players.push(ReplayPlayer {
            player_id: seat,
            name: name.into(),
            civ_id: id.into(),
            team: seat / team_size + 1,
            color_index: seat,
            is_ai: seat != 0,
            ai_difficulty,
        });
    }
    Ok(players)
}

pub(super) fn skirmish_ruleset(selection: Result<&str, &env::VarError>) -> io::Result<RulesetId> {
    match selection {
        // Engine::new installs the bundled desktop overlay even for a base registry.
        Err(env::VarError::NotPresent) | Ok("desktop_v1") => Ok(RulesetId::DesktopV1),
        Ok("legacy") => Ok(RulesetId::Legacy),
        _ => Err(invalid("EMPIRE_RULESET must be legacy or desktop_v1")),
    }
}

/// Boots a fresh session; the old session stays usable if loading or generation fails.
pub fn spawn(
    registry: &[u8],
    catalog: &[u8],
    settings: &SkeletonMatch,
    speed: SimSpeed,
    paused: bool,
) -> io::Result<(HostRuntime, BattlefieldMap)> {
    let selected = skirmish_ruleset(env::var("EMPIRE_RULESET").as_deref())?;
    let (registry, config) = opening_with_ruleset(registry, catalog, settings, Some(selected))?;
    let ruleset = if selected == RulesetId::DesktopV1 {
        "desktop_v1"
    } else {
        "legacy"
    };
    spawn_local(registry, config, settings, speed, paused).inspect(|_| {
        tracing::info!(ruleset, "Opening skirmish ruleset");
    })
}

/// Apply at the new-game boundary, not in map generation: network rooms,
/// authored matches, saves and old command tapes carry their own reveal mode.
pub(super) fn chart_opening(config: &mut MatchConfig) {
    if config.ruleset != Some(RulesetId::Legacy) {
        config.reveal_mode.get_or_insert(RevealMode::Explored);
    }
}

fn spawn_local(
    registry: ContentRegistry,
    mut config: MatchConfig,
    settings: &SkeletonMatch,
    speed: SimSpeed,
    paused: bool,
) -> io::Result<(HostRuntime, BattlefieldMap)> {
    use crate::{
        engine_runner::EngineRunner,
        match_files::{create_engine, spawn_runner},
    };
    chart_opening(&mut config);
    let custom: Vec<_> = settings
        .personas
        .iter()
        .enumerate()
        .filter(|(_, role)| **role != Persona::Native)
        .map(|(i, role)| ((i + 1) as i32, *role))
        .collect();
    if custom.is_empty() {
        return spawn_engine(registry, config, speed, paused);
    }
    let (mut engine, viewer) = create_engine(registry, config)?;
    engine
        .set_desktop_ai_personas(&custom)
        .map_err(io::Error::other)?;
    spawn_runner(EngineRunner::new(engine, viewer), speed, paused)
}

#[cfg(test)]
#[path = "skeleton_match_tests.rs"]
mod tests;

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
