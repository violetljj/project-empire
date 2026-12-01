use super::cliffs::cliff_tiles;
use crate::math::SeededRng;
use empire_contracts::map::{MapDocument, TerrainType};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum DecorationKind {
    Pebbles,
    Shrub,
    FallenLog,
    Waystone,
}

/// Visual scenery occupies a tile centre and never enters the authoritative entity list.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Decoration {
    pub kind: DecorationKind,
    pub tile_x: i32,
    pub tile_y: i32,
    pub facing_milli_deg: i32,
}

fn reserve(map: &MapDocument, used: &mut [bool], bounds: [i32; 4]) {
    let [left, top, right, bottom] = bounds;
    for y in top.max(0)..=bottom.min(map.height - 1) {
        for x in left.max(0)..=right.min(map.width - 1) {
            used[(y * map.width + x) as usize] = true;
        }
    }
}

/// Reconstruct the dressing solely from the final wire document. Preview, hot
/// reload and replay can derive the same scenery without persisting a prop list.
pub fn decorations(map: &MapDocument) -> Vec<Decoration> {
    if !map.id.starts_with("skeleton_") {
        return Vec::new();
    }
    let len = map.terrain.len();
    let mut used = vec![false; len];
    let mut wood = vec![false; len];
    for p in &map.placements {
        let w = p.footprint_tiles_x.unwrap_or(1);
        let h = p.footprint_tiles_y.unwrap_or(1);
        let tree = p.def_id.ends_with("_tree") || p.def_id == "bamboo_grove";
        let clearance = i32::from(!tree);
        reserve(
            map,
            &mut used,
            [
                p.tile_x - clearance,
                p.tile_y - clearance,
                p.tile_x + w - 1 + clearance,
                p.tile_y + h - 1 + clearance,
            ],
        );
        if tree {
            wood[(p.tile_y * map.width + p.tile_x) as usize] = true;
        }
    }
    for s in &map.player_starts {
        reserve(
            map,
            &mut used,
            [s.tile_x - 6, s.tile_y - 6, s.tile_x + 6, s.tile_y + 6],
        );
    }
    for bridge in map.bridges.iter().flatten() {
        let horizontal = bridge.start_tile_y == bridge.end_tile_y;
        let left = (bridge.width_tiles - 1) / 2;
        let right = bridge.width_tiles - 1 - left;
        let (x0, x1, y0, y1) = if horizontal {
            (2, 2, left + 1, right + 1)
        } else {
            (left + 1, right + 1, 2, 2)
        };
        reserve(
            map,
            &mut used,
            [
                bridge.start_tile_x.min(bridge.end_tile_x) - x0,
                bridge.start_tile_y.min(bridge.end_tile_y) - y0,
                bridge.start_tile_x.max(bridge.end_tile_x) + x1,
                bridge.start_tile_y.max(bridge.end_tile_y) + y1,
            ],
        );
    }
    let cliffs = cliff_tiles(map.width, map.height, &map.terrain, &map.elevation);
    let mut rng =
        SeededRng::new(map.seed as u32 ^ ((map.seed as u64 >> 32) as u32).rotate_left(13))
            .fork(0xDEC0);
    let mut beds: [Vec<(u32, i32)>; 4] = std::array::from_fn(|_| Vec::new());
    for y in 1..map.height - 1 {
        for x in 1..map.width - 1 {
            let i = (y * map.width + x) as usize;
            if used[i]
                || cliffs[i as i32]
                || matches!(
                    map.terrain[i],
                    TerrainType::Dirt | TerrainType::DeepWater | TerrainType::ShallowWater
                )
            {
                continue;
            }
            let mut woods = 0;
            let mut rock = false;
            let mut roads = 0;
            let mut flat = true;
            for t in [i - 1, i + 1, i - map.width as usize, i + map.width as usize] {
                woods += u8::from(wood[t]);
                rock |= map.terrain[t] == TerrainType::Rock;
                roads += u8::from(map.terrain[t] == TerrainType::Dirt);
                flat &= (map.elevation[t] - map.elevation[i]).abs() <= 1;
            }
            if !flat {
                continue;
            }
            // Roadside stones sit off the carriageway; logs lie back in the
            // forest margin so even their long silhouette leaves the road open.
            let candidates = [
                roads > 0,
                woods > 0 && roads == 0,
                rock || roads > 0 || map.terrain[i] == TerrainType::Rock,
                woods > 0,
            ];
            for (bed, eligible) in beds.iter_mut().zip(candidates) {
                if eligible {
                    bed.push((rng.next_uint32(), i as i32));
                }
            }
        }
    }
    let density = [
        (DecorationKind::Waystone, 2200),
        (DecorationKind::FallenLog, 1050),
        (DecorationKind::Pebbles, 550),
        (DecorationKind::Shrub, 330),
    ];
    let mut props = Vec::new();
    for (mut bed, (kind, area)) in beds.into_iter().zip(density) {
        let quota = (len / area).max(1);
        bed.sort_unstable();
        let mut taken = 0;
        for (rank, i) in bed {
            if used[i as usize] {
                continue;
            }
            let (x, y) = (i % map.width, i / map.width);
            props.push(Decoration {
                kind,
                tile_x: x,
                tile_y: y,
                facing_milli_deg: (rank % 360_000) as i32,
            });
            reserve(map, &mut used, [x - 2, y - 2, x + 2, y + 2]);
            taken += 1;
            if taken == quota {
                break;
            }
        }
    }
    props
}
