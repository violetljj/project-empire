use super::super::super::Grid;
use crate::nav::NavGrid;
use empire_contracts::map::{MapDocument, TerrainType};

fn neighbors(tile: i32, width: i32, height: i32) -> impl Iterator<Item = i32> {
    [
        (tile % width > 0).then_some(tile - 1),
        (tile % width < width - 1).then_some(tile + 1),
        (tile >= width).then_some(tile - width),
        (tile + width < height * width).then_some(tile + width),
    ]
    .into_iter()
    .flatten()
}

/// A connected bed of level stone above a drop of at least two elevation bands
/// forms a cliff. Flat ore beds and gently terraced high ground remain walkable.
pub(super) fn cliff_tiles(
    width: i32,
    height: i32,
    terrain: &[TerrainType],
    elevation: &[i32],
) -> Grid<bool> {
    let mut cliffs = Grid::new(width * height, false);
    let mut stack = Vec::new();
    for i in 0..width * height {
        if terrain[i as usize] != TerrainType::Rock || elevation[i as usize] < 2 {
            continue;
        }
        if neighbors(i, width, height).any(|n| elevation[i as usize] - elevation[n as usize] >= 2) {
            cliffs[i] = true;
            stack.push(i);
        }
    }
    while let Some(i) = stack.pop() {
        for n in neighbors(i, width, height) {
            if !cliffs[n]
                && terrain[n as usize] == TerrainType::Rock
                && elevation[n as usize] == elevation[i as usize]
            {
                cliffs[n] = true;
                stack.push(n);
            }
        }
    }
    cliffs
}

pub(crate) fn stamp_cliffs(map: &MapDocument, grid: &mut NavGrid) {
    if !map.id.starts_with("skeleton_") {
        return;
    }
    let cliffs = cliff_tiles(map.width, map.height, &map.terrain, &map.elevation);
    // Stamp contiguous runs through normal obstacle accounting: construction,
    // HPA*, direct sweeps and obstacle removal then all see the same solid rock.
    for y in 0..map.height {
        let mut x = 0;
        while x < map.width {
            let start = x;
            while x < map.width && cliffs[y * map.width + x] {
                x += 1;
            }
            if start < x {
                grid.stamp_obstacle(start, y, x - start, 1, 1, None);
            }
            x += 1;
        }
    }
}
