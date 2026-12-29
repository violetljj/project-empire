//! Yarrow and seed-grass along the last dry yard between trees and traffic.
//! Draw irregular scallops parallel to each bank, not a dotted road outline.
use super::{Form, Ground, LIMIT, Land, Patch, Plant, Stream, TerrainType};
use bevy::prelude::*;

fn shoulder(soil: &Ground, tile: IVec2) -> (Vec2, bool) {
    let mut lane = Vec2::ZERO;
    let mut bank = Vec2::ZERO;
    for y in -2..=2 {
        for x in -2..=2 {
            let offset = IVec2::new(x, y);
            let d = offset.length_squared();
            if !(1..=5).contains(&d) {
                continue;
            }
            let Some(i) = soil.slot(tile + offset) else {
                continue;
            };
            let pull = offset.as_vec2() / (d * d) as f32;
            if soil.map.terrain[i] == TerrainType::Dirt {
                lane += pull;
            } else if soil.woods[i] {
                bank += pull;
            }
        }
    }
    if lane.length_squared() > 0.03 {
        (lane.normalize(), true)
    } else {
        (bank.normalize_or_zero(), false)
    }
}

pub(super) fn plant(soil: &mut Ground, rows: &mut Vec<Plant>) {
    let map = soil.map;
    let budget = match soil.land {
        Land::Forest => 340,
        // Six glades and no cross-map oxbow. Spend more of the same
        // survey limit on the road shoulders around the river villages.
        Land::Delta => 262,
        _ => 142,
    };
    let target = (rows.len() + budget).min(LIMIT);
    let mut sites = Vec::new();
    let phase = (map.seed % 73) as f32;
    for (i, &occupied) in soil.occupied.iter().enumerate() {
        if occupied {
            continue;
        }
        let tile = IVec2::new(i as i32 % map.width, i as i32 / map.width);
        let p = tile.as_vec2() + 0.5;
        let (normal, lane) = shoulder(soil, tile);
        // Broken ribbons of growth. Narrower at the crest, then a few
        // short plants cross the fence line into open grass.
        let swell = (p.x * 0.75 - p.y * 0.38 + phase).cos();
        let ripple = (p.y * 1.43 + p.x * 0.65 + swell * 1.7).sin();
        let mut stream = Stream((i as u32).wrapping_mul(0x7386_8bc5) ^ map.seed as u32);
        let cover = 0.41 * swell + 0.23 * ripple + stream.range(-0.22, 0.22);
        // Keep detail near the original glades, never near live actors.
        let glade = map
            .player_starts
            .iter()
            .any(|start| (tile - IVec2::new(start.tile_x, start.tile_y)).length_squared() <= 110);
        let threshold = if lane {
            -0.23
        } else if glade || normal != Vec2::ZERO {
            0.06
        } else {
            0.32
        };
        if cover < threshold {
            continue;
        }
        let fringe = normal != Vec2::ZERO;
        let rank = cover + if glade { 1.8 } else { 0.0 } + if fringe { 0.19 } else { 0.0 };
        // A second, slower contour connects neighbouring rosettes. Dry
        // flat-topped blooms face the lane, blue spires prefer the wood.
        let stand = (p.x * 0.36 + p.y * 0.67 + phase + swell).cos();
        let form = if !lane && fringe && stand > -0.19 {
            Form::Sage
        } else if stand > (if lane { 0.08 } else { 0.61 }) && cover > 0.21 {
            Form::Umbel
        } else {
            Form::Yarrow
        };
        sites.push((rank, p, normal, lane, form, stream));
    }
    sites.sort_unstable_by(|a, b| b.0.total_cmp(&a.0));
    let first = rows.len();
    for (_, p, normal, lane, form, mut stream) in sites {
        if rows.len() >= target {
            break;
        }
        let toward = normal.normalize_or(Vec2::new(0.8, 0.6));
        let axis = toward.perp();
        let tangent = (axis + toward * stream.range(-0.36, 0.36)).normalize();
        let centre = p + toward * stream.range(-0.12, 0.08) + axis * stream.range(-0.19, 0.19);
        let size = stream.range(1.09, 1.68);
        let tall = stream.range(0.72, 1.17);
        // Where the full fan would cross a corner of a road or tree,
        // try a smaller, lower root instead of cutting an empty halo.
        let gravel = lane && stream.unit() < 0.17;
        let gravel_size = stream.range(0.73, 1.03);
        let mut place = |middle, width, lift, form| {
            let patch = Patch {
                middle,
                half: tangent * (0.59 * width),
            };
            let Some(height) = soil.height(&patch) else {
                return false;
            };
            if rows.len() >= target {
                return false;
            }
            rows.push(Plant {
                patch,
                form,
                height,
                size: Vec3::new(width, lift, width),
                variant: (stream.unit() * 5.) as u8,
            });
            true
        };
        if !place(centre, size, tall, form) {
            place(p, 0.72, 0.83, form);
        }

        if gravel && !place(p + toward * 0.11, gravel_size, 1., Form::Gravel) {
            place(p, 0.72, 0.9, Form::Gravel);
        }
    }
    // Reserve after drawing the full ribbon: neighbouring fans can meet
    // without suppressing one another, but reed/fern passes keep clear.
    for plant in &rows[first..] {
        soil.reserve(plant.patch.middle.as_ivec2(), IVec2::ZERO);
    }
}
