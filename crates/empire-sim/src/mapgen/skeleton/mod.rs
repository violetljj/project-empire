//! Desktop maps. Authored geometry and lottery results are resolved before placing
//! anything on a board. Only a certified, complete MapDocument leaves the generator.
mod economy;
mod floor;
mod landscape;
#[cfg(test)]
mod launch_balance;
mod layout;
mod symmetry;
mod territory;
#[cfg(test)]
mod tests;

use super::{Board, ContentRegistry, MapDocument, MapError, MapGeneratorConfig, MapTemplate};
use crate::math::SeededRng;
use empire_contracts::generated::{MapSkeletonDef, MapSkeletonDefBiome};
use serde::Serialize;
use std::fmt;

pub use floor::FloorReport;
pub(crate) use landscape::stamp_cliffs;
pub use landscape::{Decoration, DecorationKind, decorations};
pub use layout::{CellDraw, ContentDraw, SitePick};

#[derive(Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct AttemptReport {
    pub sub_seed: u32,
    pub draws: Vec<CellDraw>,
    pub floor: Option<FloorReport>,
    pub error: Option<String>,
}

#[derive(Default, Debug, Serialize)]
pub struct GenerationReport {
    pub passed: bool,
    pub attempts: Vec<AttemptReport>,
}

#[derive(Debug)]
pub struct GeneratedSkeleton {
    pub map: MapDocument,
    pub report: GenerationReport,
}

#[derive(Debug)]
pub struct SkeletonError {
    pub message: String,
    pub report: GenerationReport,
}

impl fmt::Display for SkeletonError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.message)
    }
}
impl std::error::Error for SkeletonError {}

/// The geometry and mirrored resource draws use the authored cell partition.
pub fn cell_count(def: &MapSkeletonDef) -> i32 {
    use empire_contracts::generated::MapSkeletonDefSymmetryKind::*;
    match def.symmetry.kind {
        Free => 1,
        Rotate => def.symmetry.order,
        MirrorX | MirrorY | MirrorDiagonal => 2,
    }
}

/// A symmetric layout need not imply alliances. Keep the roster and the
/// nearest-rival / escape checks on the same starting team partition.
pub fn default_team_size(def: &MapSkeletonDef, seats: i32) -> i32 {
    let cells = cell_count(def);
    let independent = def
        .sizes
        .iter()
        .any(|size| size.seats == seats && size.free_for_all == Some(true));
    if cells == 1 || independent {
        1
    } else {
        seats / cells
    }
}

/// Generate one map and keep each rejected draw with its measured floor.
pub fn generate(
    registry: &ContentRegistry,
    def: &MapSkeletonDef,
    seed: i64,
    seats: i32,
    competitive: bool,
) -> Result<GeneratedSkeleton, SkeletonError> {
    generate_with(registry, def, seed, seats, competitive, None)
}

/// Desktop rules can add named regions to the same authored terrain skeleton.
pub fn generate_desktop(
    registry: &ContentRegistry,
    def: &MapSkeletonDef,
    seed: i64,
    seats: i32,
    competitive: bool,
) -> Result<GeneratedSkeleton, SkeletonError> {
    let authored = territory::Authored::load(registry, def).map_err(|message| SkeletonError {
        message,
        report: GenerationReport::default(),
    })?;
    let augmented = authored.as_ref().and_then(|config| config.with_sites(def));
    generate_with(
        registry,
        augmented.as_ref().unwrap_or(def),
        seed,
        seats,
        competitive,
        authored.as_ref(),
    )
}

fn generate_with(
    registry: &ContentRegistry,
    def: &MapSkeletonDef,
    seed: i64,
    seats: i32,
    competitive: bool,
    territory: Option<&territory::Authored>,
) -> Result<GeneratedSkeleton, SkeletonError> {
    let mut report = GenerationReport::default();
    let size = def
        .sizes
        .iter()
        .find(|s| s.seats == seats)
        .map(|s| s.size_tiles);
    let Some(size @ 48..=256) = size else {
        return Err(SkeletonError {
            message: format!("{} has no valid map size for {seats} seats", def.id),
            report,
        });
    };
    let config = MapGeneratorConfig {
        template_id: def.id.clone(),
        seed,
        width: size,
        height: size,
        player_count: seats,
    };
    // Board and its habitat helpers only need the biome. There is no lookup or
    // fallback into the legacy 16 templates, even when their IDs coincide.
    let board_style = MapTemplate {
        id: def.id.clone(),
        biome: match def.biome {
            MapSkeletonDefBiome::Forest => "forest",
            MapSkeletonDefBiome::Temperate => "temperate",
            MapSkeletonDefBiome::Riverlands => "riverlands",
            MapSkeletonDefBiome::GoldenHighland => "golden_highland",
            MapSkeletonDefBiome::Steppe => "steppe",
            MapSkeletonDefBiome::Coastal => "coastal",
        }
        .into(),
        default_size_tiles: size,
        water_coverage_percent: 0,
        forest_density_percent: def.forest_cover,
        elevation_bands: 6,
        center_resource_cluster: false,
        fields: Default::default(),
    };
    let root = seed as u32 ^ ((seed as u64 >> 32) as u32).rotate_left(13);
    let mut retries = SeededRng::new(root);
    for _ in 0..16 {
        let mut sub_seed = retries.next_uint32();
        while report.attempts.iter().any(|a| a.sub_seed == sub_seed) {
            sub_seed = retries.next_uint32();
        }
        let mut attempt = AttemptReport {
            sub_seed,
            draws: vec![],
            floor: None,
            error: None,
        };
        match build(
            registry,
            def,
            &config,
            &board_style,
            competitive,
            &mut attempt,
            territory,
        ) {
            Ok(map) => {
                report.passed = true;
                report.attempts.push(attempt);
                return Ok(GeneratedSkeleton { map, report });
            }
            Err(reason) => {
                attempt.error = Some(reason.to_string());
                report.attempts.push(attempt);
                if matches!(reason, MapError::Invalid(_)) {
                    return Err(SkeletonError {
                        message: reason.to_string(),
                        report,
                    });
                }
            }
        }
    }
    let last = report
        .attempts
        .last()
        .and_then(|a| a.error.as_deref())
        .unwrap_or("unknown");
    Err(SkeletonError {
        message: format!("{} seed {seed} failed all 16 attempts: {last}", def.id),
        report,
    })
}

fn build(
    registry: &ContentRegistry,
    def: &MapSkeletonDef,
    config: &MapGeneratorConfig,
    style: &MapTemplate,
    competitive: bool,
    attempt: &mut AttemptReport,
    territory: Option<&territory::Authored>,
) -> Result<MapDocument, MapError> {
    let mut streams = SeededRng::new(attempt.sub_seed);
    let mut layout = layout::resolve(
        def,
        config.player_count,
        config.width,
        competitive,
        &mut streams.fork(1),
    )?;
    attempt.draws = std::mem::take(&mut layout.draws);
    for (i, start) in layout.starts.iter().enumerate() {
        if let Some(other) = layout.starts[..i]
            .iter()
            .find(|s| (s.tile_x, s.tile_y) == (start.tile_x, start.tile_y))
        {
            return Err(MapError::Layout(format!(
                "seats {} and {} drew the same start at ({},{})",
                other.player_index, start.player_index, start.tile_x, start.tile_y
            )));
        }
    }
    let mut board = Board::new(
        registry,
        style,
        config,
        layout.starts.clone(),
        streams.fork(2),
    );
    let land = landscape::prepare(
        &mut board,
        def,
        &mut layout,
        competitive,
        &mut streams.fork(3),
    )?;
    let resources = economy::populate(&mut board, def, &layout, competitive, &mut streams.fork(4))?;
    land.finish_routes(&mut board)?;
    land.decorate(&mut board, &mut streams.fork(5));
    if let Some(id) = board.missing_definition.take() {
        return Err(MapError::Invalid(format!("missing entity definition {id}")));
    }
    // Make multi-cell footprints explicit for scenery placement from the document alone.
    let make_footprint_explicit =
        |placement: &mut empire_contracts::generated::MapEntityPlacement| {
            let f = &registry.placed_entity(&placement.def_id).footprint;
            if f.tiles_x != 1 || f.tiles_y != 1 {
                placement.footprint_tiles_x.get_or_insert(f.tiles_x);
                placement.footprint_tiles_y.get_or_insert(f.tiles_y);
            }
        };
    // The floor compares retained sites against the log, including their footprints.
    board
        .placements
        .iter_mut()
        .for_each(make_footprint_explicit);
    let allocation = floor::PlacedResources::from_log(&board.placements, &resources);
    let placement_indices = territory.map(|_| board.retained_placement_indices());
    let mut map = board.finish(config);
    map.id = format!(
        "skeleton_{}_{}_{}_{}",
        def.id,
        config.player_count,
        config.seed,
        if competitive { "competitive" } else { "open" }
    );
    map.name = format!("{} #{}", def.display_name, config.seed);
    let floor = floor::certify(registry, def, &map, &layout, &allocation, competitive);
    let passed = floor.connected
        && floor.starting_resources
        && floor.home_exits
        && floor.spawn_distance
        && floor.symmetry_error.is_none();
    if !passed {
        let message = format!(
            "floor: connected={}, resources={}, exits={:?}/{:?}, nearest enemy={:?}, unreachable={:?}, symmetry={:?}",
            floor.connected,
            floor.starting_resources,
            floor.exit_counts,
            floor.required_exits,
            floor.nearest_enemy_path_tiles,
            floor.unreachable,
            floor.symmetry_error
        );
        attempt.floor = Some(floor);
        return Err(MapError::Layout(message));
    }
    attempt.floor = Some(floor);
    if let Some((authored, indices)) = territory.zip(placement_indices) {
        map.territory = Some(authored.layer(registry, def, &map, &layout, &resources, &indices)?);
    }
    Ok(map)
}
