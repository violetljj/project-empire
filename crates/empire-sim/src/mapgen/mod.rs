//! Deterministic random-map generation. Candidate boards have no effects on other
//! attempts, and each phase consumes its own fork of the requested seed.
use crate::content::{ContentRegistry, MapTemplate};
use crate::math::{SeededRng, cos_deg_milli, sin_deg_milli};
use TerrainType::*;
use empire_contracts::map::*;
use std::fmt;

mod archipelago;
mod board;
mod bridges;
mod connectivity;
mod cultural;
mod ecology;
mod epic;
mod extreme;
mod habitat;
mod landscape;
mod relics;
mod resources;
mod roads;
pub mod skeleton;
mod starts;
mod strategic;
use board::{Board, Grid, noise_field};
use habitat::has_habitat;

#[derive(Debug)]
pub enum MapError {
    Invalid(String),
    Layout(String),
    Invariant(String),
}
impl fmt::Display for MapError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Invalid(s) | Self::Layout(s) | Self::Invariant(s) => f.write_str(s),
        }
    }
}
impl std::error::Error for MapError {}

/// Blackwood Pass uses the content pack's default size and the shared RMS rules.
pub fn generate_blackwood_pass(
    registry: &ContentRegistry,
    seed: i64,
    player_count: i32,
) -> Result<MapDocument, MapError> {
    let template = registry
        .map_templates()
        .iter()
        .find(|template| template.id == "blackwood_pass")
        .ok_or_else(|| {
            MapError::Invalid("content registry has no blackwood_pass template".into())
        })?;
    generate_fair_map(
        registry,
        &MapGeneratorConfig {
            template_id: template.id.clone(),
            seed,
            width: template.default_size_tiles,
            height: template.default_size_tiles,
            player_count,
        },
    )
}

pub fn generate_fair_map(
    registry: &ContentRegistry,
    config: &MapGeneratorConfig,
) -> Result<MapDocument, MapError> {
    if !(48..=256).contains(&config.width)
        || !(48..=256).contains(&config.height)
        || !(2..=8).contains(&config.player_count)
    {
        return Err(MapError::Invalid(
            "width and height must be 48..=256; playerCount must be 2..=8".into(),
        ));
    }
    let template = registry
        .map_templates()
        .iter()
        .find(|t| t.id == config.template_id)
        .or_else(|| {
            registry
                .map_templates()
                .iter()
                .find(|t| t.id == "open_plains")
        })
        .ok_or_else(|| {
            MapError::Invalid(
                "content registry has no requested template or open_plains fallback".into(),
            )
        })?;
    let mut retries = SeededRng::new(config.seed as u32);
    let mut rng = retries.clone();
    for attempt in 0..=7 {
        match build(registry, template, config, &mut rng) {
            Err(MapError::Layout(_)) if attempt < 7 => rng = retries.fork(100 + attempt),
            result => return result,
        }
    }
    unreachable!("last attempt always returns its result")
}

fn build(
    registry: &ContentRegistry,
    template: &MapTemplate,
    config: &MapGeneratorConfig,
    rng: &mut SeededRng,
) -> Result<MapDocument, MapError> {
    let mut seats = rng.fork(1);
    let mut terrain_rng = rng.fork(2);
    let mut economy = rng.fork(3);
    let mut relic_rng = rng.fork(4);
    let mut scenery = rng.fork(5);
    let facing = rng.fork(6);
    let mut eco_rng = rng.fork(7);
    let islands = template.biome == "archipelago";
    let starts = if islands {
        archipelago::archipelago_starts(config, &mut seats)
    } else {
        starts::starting_slots(config, &mut seats)
    };
    let mut b = Board::new(registry, template, config, starts, facing);
    let populated = (|| -> Result<(), MapError> {
        if islands {
            archipelago::build_archipelago(&mut b, &mut terrain_rng)?;
            ecology::place_map_ecology(&mut b, &mut eco_rng)?;
            connectivity::ensure_connectivity(&mut b)?;
        } else {
            if !cultural::paint_cultural_landscape(&mut b, &mut terrain_rng) {
                if b.template.id == "black_forest_maze" || b.template.biome == "mineral_crater" {
                    extreme::paint_extreme_land(&mut b, &mut terrain_rng);
                } else {
                    epic::paint_landscape(&mut b, &mut terrain_rng);
                }
            }
            b.flatten_home_ground();
            bridges::place_bridges(&mut b)?;
            let village_roads = roads::prepare_tiny_forest_roads(&mut b);
            if !extreme::is_compact_black_forest(&b) {
                relics::place_relics(&mut b, &mut relic_rng)?;
            }
            resources::place_starting_resources(&mut b, &mut economy)?;
            if !village_roads {
                roads::lay_imperial_roads(&mut b)?;
            }
            landscape::place_neutral_landscape(&mut b, &mut scenery)?;
            connectivity::ensure_connectivity(&mut b)?;
            ecology::place_map_ecology(&mut b, &mut eco_rng)?;
            if extreme::is_compact_black_forest(&b) {
                landscape::fill_compact_forest_edges(&mut b, &mut scenery);
            }
        }
        Ok(())
    })();
    if let Some(id) = b.missing_definition.take() {
        return Err(MapError::Invalid(format!(
            "missing RMS entity definition {id}"
        )));
    }
    populated?;
    Ok(b.finish(config))
}
