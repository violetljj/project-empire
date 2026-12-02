use empire_contracts::map::MapDocument;
use empire_sim::content::ContentRegistry;
use empire_sim::nav::is_bridge_prop;

/// serde enforces wire types; ranges and bridge geometry reside in packages/contracts/src/map.ts.
pub(super) fn validate(map: &MapDocument, registry: &ContentRegistry) -> Result<(), String> {
    if map.format_version != 1
        || !(32..=256).contains(&map.width)
        || !(32..=256).contains(&map.height)
    {
        return Err("expected map formatVersion 1 and dimensions in 32..256".into());
    }
    let cells = (map.width * map.height) as usize;
    if map.terrain.len() != cells || map.elevation.len() != cells {
        return Err(format!(
            "terrain and elevation must each contain {cells} tiles"
        ));
    }
    if let Some(index) = map.elevation.iter().position(|h| !(0..=5).contains(h)) {
        return Err(format!("elevation[{index}] is outside 0..5"));
    }
    let inside = |x, y| (0..map.width).contains(&x) && (0..map.height).contains(&y);
    if map.player_starts.len() < 2 {
        return Err("two player starts are required".into());
    }
    for (index, slot) in map.player_starts.iter().enumerate() {
        if slot.player_index < 0 || !inside(slot.tile_x, slot.tile_y) {
            return Err(format!("playerStarts[{index}] has an invalid seat or tile"));
        }
    }
    for (index, placement) in map.placements.iter().enumerate() {
        if placement.owner_id > 1 || !inside(placement.tile_x, placement.tile_y) {
            return Err(format!(
                "placements[{index}] has an unknown owner or out-of-bounds tile"
            ));
        }
        if [placement.footprint_tiles_x, placement.footprint_tiles_y]
            .into_iter()
            .flatten()
            .any(|n| !(1..=8).contains(&n))
        {
            return Err(format!("placements[{index}] footprint is outside 1..8"));
        }
        // Engine setup also accepts legacy bridge props without an entity definition.
        if let Some(def) = registry.find_entity(&placement.def_id) {
            let width = placement.footprint_tiles_x.unwrap_or(def.footprint.tiles_x);
            let height = placement.footprint_tiles_y.unwrap_or(def.footprint.tiles_y);
            if width > map.width - placement.tile_x || height > map.height - placement.tile_y {
                return Err(format!(
                    "placements[{index}] footprint lies outside the map"
                ));
            }
        } else if !is_bridge_prop(&placement.def_id) {
            return Err(format!(
                "placements[{index}] has unknown entity {}",
                placement.def_id
            ));
        }
    }
    for (index, bridge) in map.bridges.iter().flatten().enumerate() {
        let horizontal = bridge.start_tile_y == bridge.end_tile_y;
        if bridge.id.is_empty()
            || horizontal == (bridge.start_tile_x == bridge.end_tile_x)
            || !inside(bridge.start_tile_x, bridge.start_tile_y)
            || !inside(bridge.end_tile_x, bridge.end_tile_y)
            || bridge.deck_height_offset < 0.0
            || !(1..=map.width.max(map.height)).contains(&bridge.width_tiles)
        {
            return Err(format!(
                "bridges[{index}] has invalid endpoints, width, or deck height"
            ));
        }
        let (center, limit) = if horizontal {
            (bridge.start_tile_y, map.height)
        } else {
            (bridge.start_tile_x, map.width)
        };
        let lower = (bridge.width_tiles - 1) / 2;
        if center - lower < 0 || center + bridge.width_tiles - 1 - lower >= limit {
            return Err(format!("bridges[{index}] footprint lies outside the map"));
        }
    }
    Ok(())
}
