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
) -> io::Result<Vec<[i32; 2]>> {
    let mut pixels: Vec<_> = map
        .terrain
        .iter()
        .zip(&map.elevation)
        .map(|(&kind, &h)| land(kind, h))
        .collect();
    let mut objectives = Vec::new();
    for item in &map.placements {
        let Some(def) = registry.find_entity(&item.def_id) else {
            continue;
        };
        let width = item.footprint_tiles_x.unwrap_or(def.footprint.tiles_x);
        let height = item.footprint_tiles_y.unwrap_or(def.footprint.tiles_y);
        let color = match def.resource_node.as_ref().map(|r| r.resource_type.as_str()) {
            Some("wood") => [43, 81, 60],
            Some("gold") => [252, 196, 48],
            Some("stone") => [223, 225, 228],
            Some("food") => [209, 99, 67],
            _ if matches!(
                item.def_id.as_str(),
                "sacred_site" | "relic" | "neutral_market"
            ) =>
            {
                objectives.push([item.tile_x + width / 2, item.tile_y + height / 2]);
                [131, 82, 155]
            }
            _ => continue,
        };
        for y in item.tile_y.max(0)..(item.tile_y + height).min(map.height) {
            for x in item.tile_x.max(0)..(item.tile_x + width).min(map.width) {
                pixels[(y * map.width + x) as usize] = color;
            }
        }
    }
    for bridge in map.bridges.as_deref().unwrap_or(&[]) {
        // MapBridge uses inclusive abutments and puts the extra lane of an even deck on +x/+y.
        let horizontal = bridge.start_tile_y == bridge.end_tile_y;
        let before = (bridge.width_tiles - 1) / 2;
        let after = bridge.width_tiles - before - 1;
        let span = |a: i32, z: i32, across: bool, extent: i32| {
            let low = a.min(z) - if across { before } else { 0 };
            let high = a.max(z) + if across { after } else { 0 };
            low.max(0)..=high.min(extent - 1)
        };
        for y in span(
            bridge.start_tile_y,
            bridge.end_tile_y,
            horizontal,
            map.height,
        ) {
            for x in span(
                bridge.start_tile_x,
                bridge.end_tile_x,
                !horizontal,
                map.width,
            ) {
                pixels[(y * map.width + x) as usize] = [227, 174, 124];
            }
        }
    }
    let mut file = io::BufWriter::new(File::create(dir.join(format!("{seed}.ppm")))?);
    write!(file, "P6\n{} {}\n255\n", map.width, map.height)?;
    file.write_all(pixels.as_flattened())?;
    file.flush()?;
    Ok(objectives)
}
