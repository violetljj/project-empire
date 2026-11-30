use empire_contracts::map::TerrainType;

pub const LAND: i32 = 1;
pub const SHALLOW: i32 = 2;
pub const WATER: i32 = 4;
pub const AIR: i32 = 8;
pub const GROUND: i32 = LAND | SHALLOW | WATER;

pub fn terrain_passability(terrain: TerrainType) -> i32 {
    match terrain {
        TerrainType::DeepWater => WATER,
        TerrainType::ShallowWater => SHALLOW,
        _ => LAND,
    }
}

pub fn is_bridge_prop(def_id: &str) -> bool {
    matches!(def_id, "prop_bridge_wood" | "prop_bridge_stone")
}

/// Shallows freeze everywhere. A deep-water run freezes between banks if it
/// is at most three tiles long in either direction.
pub fn winter_crossings(terrain: &[TerrainType], width: usize, height: usize) -> Vec<bool> {
    let native: Vec<i32> = terrain.iter().copied().map(terrain_passability).collect();
    ice_mask(&native, width, height)
}

pub(super) fn ice_mask(native: &[i32], width: usize, height: usize) -> Vec<bool> {
    let mut ice: Vec<bool> = native.iter().map(|&t| t == SHALLOW).collect();
    let mut scan = |origin: usize, length: usize, stride: usize| {
        let mut i = 0;
        let is_water = |offset| native[origin + offset * stride] != LAND;
        while i < length {
            if !is_water(i) {
                i += 1;
                continue;
            }
            let start = i;
            while i < length && is_water(i) {
                i += 1;
            }
            if start > 0 && i < length && i - start <= 3 {
                for j in start..i {
                    ice[origin + j * stride] = true;
                }
            }
        }
    };
    for y in 0..height {
        scan(y * width, width, 1);
    }
    for x in 0..width {
        scan(x, height, width);
    }
    ice
}
