//! Read-only terrain and initial scene placement. Live actors still come from WorldView.

use std::sync::Arc;

use bevy::prelude::Resource;
use empire_contracts::{
    generated::{EntityKind, ResourceType},
    map::{MapDocument, TerrainType},
};
use empire_sim::engine::World;

#[derive(Resource)]
#[allow(
    dead_code,
    reason = "TASK-218 terrain and foliage consume the opening resource"
)]
pub struct BattlefieldMap {
    /// Authoritative row-major height and surface grids, starts and bridge decks.
    pub document: Arc<MapDocument>,
    pub water_areas: Vec<WaterArea>,
    pub cliffs: Vec<CliffEdge>,
    pub rock_cells: Vec<usize>,
    pub seats: Vec<OpeningSeat>,
    pub initial_entities: Vec<OpeningEntity>,
    /// Indices into `initial_entities` for entities with the content's `tree` tag.
    pub forest_entities: Vec<usize>,
    pub resource_points: Vec<ResourcePoint>,
}

#[derive(Debug, Eq, PartialEq)]
pub struct WaterArea {
    /// Sorted four-connected shallow and deep water cells, in the same row-major layout.
    pub cells: Vec<usize>,
    /// Contact with the north, east, south and west boundary, respectively.
    pub open_edges: [bool; 4],
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CliffEdge {
    pub lower: usize,
    pub upper: usize,
}

#[allow(
    dead_code,
    reason = "TASK-218 scene setup resolves architecture style and team color"
)]
pub struct OpeningSeat {
    pub player_id: i32,
    pub civilization: String,
    pub architecture_style: Option<String>,
    pub color_index: i32,
}

#[allow(
    dead_code,
    reason = "TASK-218 scene setup places intact tick-zero entities"
)]
pub struct OpeningEntity {
    pub id: u32,
    pub owner_id: i32,
    pub def_id: String,
    pub visual_asset_key: String,
    pub kind: EntityKind,
    /// Simulation (x, y, z), in milli-tiles. The third coordinate is elevation.
    pub position: [i32; 3],
    pub facing_milli_deg: i32,
    pub footprint_tiles: Option<[i32; 2]>,
}

#[derive(Debug, Eq, PartialEq)]
pub struct ResourcePoint {
    pub entity_index: usize,
    pub resource: ResourceType,
    pub starting_amount: i32,
}

impl BattlefieldMap {
    pub(super) fn from_opening(world: &World) -> Self {
        let document = Arc::clone(&world.map);
        let mut initial_entities = Vec::new();
        let mut forest_entities = Vec::new();
        let mut resource_points = Vec::new();
        for entity in world.entities.iter() {
            let def = world.get_def_for_entity(entity);
            let entity_index = initial_entities.len();
            if def.tags.iter().any(|tag| tag == "tree") {
                forest_entities.push(entity_index);
            }
            if let (Some(node), Some(starting_amount)) =
                (&def.resource_node, entity.resource_remaining)
            {
                resource_points.push(ResourcePoint {
                    entity_index,
                    resource: node.resource_type,
                    starting_amount,
                });
            }
            initial_entities.push(OpeningEntity {
                id: entity.id,
                owner_id: entity.owner_id,
                def_id: entity.def_id.clone(),
                visual_asset_key: def.visual_asset_key.clone(),
                kind: def.kind,
                position: [entity.x, entity.y, entity.z],
                facing_milli_deg: entity.facing_milli_deg,
                footprint_tiles: entity
                    .footprint_tiles_x
                    .zip(entity.footprint_tiles_y)
                    .map(|(x, y)| [x, y]),
            });
        }
        let seats = world
            .config
            .players
            .iter()
            .map(|seat| OpeningSeat {
                player_id: seat.player_id,
                civilization: seat.civ_id.clone(),
                architecture_style: world
                    .table_row("civilizations", &seat.civ_id)
                    .and_then(|row| row["archStyle"].as_str())
                    .map(str::to_owned),
                color_index: seat.color_index,
            })
            .collect();
        let width = document.width as usize;
        let height = document.height as usize;
        Self {
            water_areas: water_areas(&document.terrain, width, height),
            cliffs: cliffs(&document.elevation, width, height),
            rock_cells: document
                .terrain
                .iter()
                .enumerate()
                .filter_map(|(i, &surface)| (surface == TerrainType::Rock).then_some(i))
                .collect(),
            document,
            seats,
            initial_entities,
            forest_entities,
            resource_points,
        }
    }
}

fn water_areas(terrain: &[TerrainType], width: usize, height: usize) -> Vec<WaterArea> {
    let mut unvisited = terrain
        .iter()
        .map(|surface| matches!(surface, TerrainType::ShallowWater | TerrainType::DeepWater))
        .collect::<Vec<_>>();
    let mut areas = Vec::new();
    for cell in 0..terrain.len() {
        if !std::mem::take(&mut unvisited[cell]) {
            continue;
        }
        let mut cells = vec![cell];
        let mut open_edges = [false; 4];
        let mut cursor = 0;
        while let Some(&index) = cells.get(cursor) {
            cursor += 1;
            let (x, y) = (index % width, index / width);
            let edges = [y == 0, x + 1 == width, y + 1 == height, x == 0];
            let adjacent = [
                index.checked_sub(width),
                Some(index + 1),
                Some(index + width),
                index.checked_sub(1),
            ];
            for (edge, (&on_boundary, neighbor)) in edges.iter().zip(adjacent).enumerate() {
                open_edges[edge] |= on_boundary;
                if !on_boundary
                    && let Some(neighbor) = neighbor
                    && std::mem::take(&mut unvisited[neighbor])
                {
                    cells.push(neighbor);
                }
            }
        }
        cells.sort_unstable();
        areas.push(WaterArea { cells, open_edges });
    }
    areas
}

fn cliffs(elevation: &[i32], width: usize, height: usize) -> Vec<CliffEdge> {
    let mut edges = Vec::new();
    for (cell, &z) in elevation.iter().enumerate() {
        let east = (cell % width + 1 < width).then_some(cell + 1);
        let south = (cell / width + 1 < height).then_some(cell + width);
        for neighbor in [east, south].into_iter().flatten() {
            let other = elevation[neighbor];
            if z.abs_diff(other) > 1 {
                let (lower, upper) = if z < other {
                    (cell, neighbor)
                } else {
                    (neighbor, cell)
                };
                edges.push(CliffEdge { lower, upper });
            }
        }
    }
    edges
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn water_connects_orthogonally_and_never_wraps_rows() {
        use TerrainType::{DeepWater as D, Grass as G, ShallowWater as S};
        let areas = water_areas(&[G, S, G, S, G, D, G, G, G, S, G, S], 4, 3);
        assert_eq!(
            areas,
            [
                WaterArea {
                    cells: vec![1, 5, 9],
                    open_edges: [true, false, true, false]
                },
                WaterArea {
                    cells: vec![3],
                    open_edges: [true, true, false, false]
                },
                WaterArea {
                    cells: vec![11],
                    open_edges: [false, true, true, false]
                },
            ]
        );
    }

    #[test]
    fn cliff_edges_connect_the_lower_cell_to_the_upper_cell() {
        assert_eq!(
            cliffs(&[1, 1, 3, 0, 1, 2], 3, 2),
            [CliffEdge { lower: 1, upper: 2 }]
        );
    }
}
