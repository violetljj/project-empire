use empire_contracts::map::{MapDocument, TerrainType};
use empire_sim::content::ContentRegistry;
use std::{
    fs::File,
    io::{self, Write},
    path::Path,
};

fn land(kind: TerrainType, height: i32) -> [u8; 3] {
    let base: [i32; 3] = match kind {
        TerrainType::Grass => [136, 157, 103],
        TerrainType::Meadow => [179, 188, 127],
        TerrainType::Dirt => [186, 146, 99],
        TerrainType::Rock => [118, 126, 132],
        TerrainType::Sand => [220, 192, 135],
        TerrainType::ShallowWater => [98, 166, 180],
        TerrainType::DeepWater => [50, 101, 139],
        TerrainType::Snow => [214, 221, 220],
    };
    base.map(|c| (c + (height - 1) * 9).clamp(0, 255) as u8)
}

pub(super) fn write(
    dir: &Path,
    seed: i64,
    map: &MapDocument,
    registry: &ContentRegistry,
) -> io::Result<()> {
    let mut pixels: Vec<_> = map
        .terrain
        .iter()
        .zip(&map.elevation)
        .map(|(&kind, &h)| land(kind, h))
        .collect();
    for item in &map.placements {
        let Some(def) = registry.find_entity(&item.def_id) else {
            continue;
        };
        let color = match def.resource_node.as_ref().map(|r| r.resource_type.as_str()) {
            Some("wood") => [43, 81, 60],
            Some("gold") => [252, 196, 48],
            Some("stone") => [223, 225, 228],
            Some("food") => [209, 99, 67],
            _ if matches!(item.def_id.as_str(), "sacred_site" | "relic") => [131, 82, 155],
            _ => continue,
        };
        let width = item.footprint_tiles_x.unwrap_or(def.footprint.tiles_x);
        let height = item.footprint_tiles_y.unwrap_or(def.footprint.tiles_y);
        for y in item.tile_y.max(0)..(item.tile_y + height).min(map.height) {
            for x in item.tile_x.max(0)..(item.tile_x + width).min(map.width) {
                pixels[(y * map.width + x) as usize] = color;
            }
        }
    }
    for bridge in map.bridges.as_deref().unwrap_or(&[]) {
        let dx = bridge.end_tile_x - bridge.start_tile_x;
        let dy = bridge.end_tile_y - bridge.start_tile_y;
        let steps = dx.abs().max(dy.abs()).max(1);
        for step in 0..=steps {
            let x = bridge.start_tile_x + dx * step / steps;
            let y = bridge.start_tile_y + dy * step / steps;
            if (0..map.width).contains(&x) && (0..map.height).contains(&y) {
                pixels[(y * map.width + x) as usize] = [227, 174, 124];
            }
        }
    }
    let mut file = io::BufWriter::new(File::create(dir.join(format!("{seed}.ppm")))?);
    write!(file, "P6\n{} {}\n255\n", map.width, map.height)?;
    file.write_all(pixels.as_flattened())?;
    file.flush()
}
