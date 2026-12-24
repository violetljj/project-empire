//! A continuous, scalloped waterline. The simulation still owns the tile, depth and water level.
//! Only mixed land/water vertices move, and a centre sample keeps narrow channels and fords open.
pub(super) mod mirror;
use super::{ELEVATION_STEP, WATER_SURFACE, is_water};
use bevy::asset::RenderAssetUsages;
use bevy::mesh::{Indices, PrimitiveTopology};
use bevy::prelude::*;
use empire_contracts::map::{MapDocument, TerrainType};

/// The first wet tile holds an apron of silt, not the full channel depth. This lets
/// both banks catch the light instead of hiding the near one behind a vertical cut.
/// Never move a land vertex at its tile centre or soften a true two-level cliff.
pub(super) fn bed(map: &MapDocument, tile: usize, deep: bool) -> f32 {
    let (x, z) = (tile as i32 % map.width, tile as i32 / map.width);
    let floor = if deep { -0.42 } else { -0.12 };
    let mut weight: f32 = 0.0;
    for dz in -1..=1 {
        for dx in -1..=1 {
            let (i, j) = (x + dx, z + dz);
            if !(0..map.width).contains(&i) || !(0..map.height).contains(&j) {
                continue;
            }
            let n = (j * map.width + i) as usize;
            if !is_water(map.terrain[n]) && map.elevation[n] == map.elevation[tile] + 1 {
                weight += if dx == 0 || dz == 0 { 0.78 } else { 0.21 };
            }
        }
    }
    if weight == 0.0 {
        return floor;
    }
    let phase = (map.seed as u32 % 997) as f32;
    let bar = (x as f32 * 0.67 + z as f32 * 0.82 + phase).sin();
    let shoal = 0.1 + 0.134 * bar + 0.046 * (x as f32 * 2.14 - z as f32 * 1.51).cos();
    floor + (shoal - floor) * weight.min(1.0)
}

/// Four quadrants around a half-grid sample. At an edge midpoint two pairs coincide;
/// at a tile centre all four agree. Clamping extends open water to the map border.
fn sample(map: &MapDocument, x: i32, z: i32) -> (Vec2, [f32; 4]) {
    let mut depth = 0.0;
    let mut dry = 0;
    let mut inward = Vec2::ZERO;
    for dz in [-1, 1] {
        for dx in [-1, 1] {
            let tx = ((x + i32::min(dx, 0)) / 2).clamp(0, map.width - 1);
            let tz = ((z + i32::min(dz, 0)) / 2).clamp(0, map.height - 1);
            let tile = (tz * map.width + tx) as usize;
            match map.terrain[tile] {
                TerrainType::DeepWater => {
                    // A shelf of green, translucent water before the blue channel.
                    let shelf = (bed(map, tile, true) + 0.42) / 0.67;
                    depth += 1.0 - 0.55 * shelf;
                }
                TerrainType::ShallowWater => depth += 0.32,
                _ => {
                    dry += 1;
                    continue;
                }
            }
            inward += Vec2::new(dx as f32, dz as f32);
        }
    }
    let mut p = Vec2::new(x as f32, z as f32) * 0.5;
    if let Some(normal) = inward.try_normalize() {
        // Cut back single wet corners; fill the opposite pockets. Long stretches get a
        // slower meander and a smaller broken edge, without displacing the outer seam.
        let phase = (map.seed as u32 % 997) as f32;
        let bend = (p.x * 1.93 + p.y * 1.31 + phase).sin() * 0.086 + (p.x * 4.21 - p.y * 3.17 + phase).sin() * 0.047;
        let d = (dry as f32 - 2.0) * 0.19 + bend - 0.04;
        if x > 0 && x < 2 * map.width {
            p.x += normal.x * d;
        }
        if z > 0 && z < 2 * map.height {
            p.y += normal.y * d;
        }
    }
    (p, [depth * 0.25, dry as f32 * 0.25, f32::from(dry > 0), 1.0])
}

/// How much sky is reflected at this point? A broad footprint in the
/// direction opposite the camera favours the far bank. Integrate dry land,
/// not objects: no extra shadow draw or undiscovered settlements in the water.
/// Renormalise at the outer edge so a river can run off the board.
fn open_sky(map: &MapDocument, p: Vec2) -> f32 {
    let centre = p - Vec2::splat(0.76);
    let base = centre.floor().as_ivec2();
    let mut total = 0.;
    let mut wet = 0.;
    for z in (base.y - 4).max(0)..=(base.y + 4).min(map.height - 1) {
        for x in (base.x - 4).max(0)..=(base.x + 4).min(map.width - 1) {
            let offset = Vec2::new(x as f32 + 0.5, z as f32 + 0.5) - centre;
            let k = (1. - offset.length_squared() / 14.).max(0.);
            total += k * k;
            if is_water(map.terrain[(z * map.width + x) as usize]) {
                wet += k * k;
            }
        }
    }
    wet / total.max(0.001)
}

pub(super) fn mesh(map: &MapDocument) -> Option<Mesh> {
    let cols = (2 * map.width + 1) as usize;
    let mut grid = vec![u32::MAX; cols * (2 * map.height + 1) as usize];
    let mut positions: Vec<[f32; 3]> = Vec::new();
    let mut colours = Vec::new();
    let mut indices = Vec::new();
    for (tile, &surface) in map.terrain.iter().enumerate() {
        if !is_water(surface) {
            continue;
        }
        let x = 2 * (tile as i32 % map.width);
        let z = 2 * (tile as i32 / map.width);
        let level = map.elevation[tile] as f32 * ELEVATION_STEP + WATER_SURFACE;
        // Shared ring and a centre fan. No T joints; each bank is feathered
        // independently, even on the two sides of a single-tile stream.
        let mut vertex = |dx: i32, dz: i32| {
            let (i, j) = (x + dx, z + dz);
            let id = &mut grid[j as usize * cols + i as usize];
            if *id == u32::MAX || positions[*id as usize][1] != level {
                let (p, mut colour) = sample(map, i, j);
                // The water shader writes its own coverage. Use the free alpha
                // lane for a broad, continuous reflection across tile seams.
                colour[3] = open_sky(map, p);
                *id = positions.len() as u32;
                positions.push([p.x, level, p.y]);
                colours.push(colour);
            }
            *id
        };
        let centre = vertex(1, 1);
        let ring = [(0, 0), (0, 1), (0, 2), (1, 2), (2, 2), (2, 1), (2, 0), (1, 0)].map(|(dx, dz)| vertex(dx, dz));
        for i in 0..ring.len() {
            indices.extend_from_slice(&[centre, ring[i], ring[(i + 1) % ring.len()]]);
        }
    }
    if positions.is_empty() {
        return None;
    }
    let normals = vec![[0.0, 1.0, 0.0]; positions.len()];
    Some(
        Mesh::new(PrimitiveTopology::TriangleList, RenderAssetUsages::RENDER_WORLD)
            .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, positions)
            .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, normals)
            .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, colours)
            .with_inserted_indices(Indices::U32(indices)),
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    fn inlet(width: i32, height: i32) -> MapDocument {
        MapDocument {
            format_version: 1,
            id: "inlet".into(),
            name: String::new(),
            template_id: String::new(),
            seed: 1,
            width,
            height,
            elevation: vec![0; (width * height) as usize],
            terrain: vec![TerrainType::DeepWater; (width * height) as usize],
            player_starts: vec![],
            placements: vec![],
            bridges: None,
            territory: None,
            triggers: vec![],
        }
    }

    #[test]
    fn a_narrow_ford_keeps_a_wet_spine_and_two_feathered_banks() {
        use TerrainType::{Grass as G, ShallowWater as W};
        let mut map = inlet(3, 2);
        map.terrain = vec![G, W, G, G, W, G];
        assert_eq!(mesh(&map).unwrap().count_vertices(), 15);
        assert_eq!(sample(&map, 0, 0).1, [0.0, 1.0, 1.0, 1.0]);
        for z in 0..=4 {
            let (centre, colour) = sample(&map, 3, z);
            assert_eq!(centre.x, 1.5);
            assert_eq!(colour[2], 0.0);
            for x in [2, 4] {
                let (p, bank) = sample(&map, x, z);
                assert_eq!(bank[2], 1.0);
                assert!((p.x - x as f32 * 0.5).abs() < 0.2);
                assert_eq!(p.y, z as f32 * 0.5);
            }
        }
        for row in map.terrain.chunks_mut(3) {
            row[1] = TerrainType::DeepWater;
        }
        assert_eq!(sample(&map, 2, 2).1, [0.5, 0.5, 1.0, 1.0]);
        map.elevation = vec![1, 0, 1, 1, 0, 1];
        let shelf = bed(&map, 1, true);
        assert!((0.0..WATER_SURFACE).contains(&shelf));
        assert!(sample(&map, 3, 1).1[0] < 0.75);
        map.elevation = vec![2, 0, 2, 2, 0, 2];
        assert_eq!(bed(&map, 1, true), -0.42);
    }

    #[test]
    fn sky_opens_towards_midstream_without_a_false_shore_at_the_map_edge() {
        let mut map = inlet(12, 9);
        assert_eq!(open_sky(&map, Vec2::ZERO), 1.);
        for row in map.terrain.chunks_mut(12) {
            row[..2].fill(TerrainType::Grass);
            row[10..].fill(TerrainType::Grass);
        }
        let at = |x| open_sky(&map, Vec2::new(x, 5.));
        assert!(at(2.) < at(3.) && at(3.) < at(4.));
        assert!(at(2.) < at(10.) && at(10.) < at(6.));
        assert!(at(6.) > 0.98);
    }
}
