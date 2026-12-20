//! Lift a few contour lines out of the ground into moving seed heads.
//! Select whole stretches of a line before thinning it: from afar it reads
//! as one gust, not equally spaced dots. Keep the original instance budget.
use super::{Form, Ground, LIMIT, Land, Patch, Plant, Stream};
use crate::battlefield::landforms::composition::{furrow, gust_front, oxbow, phase};
use bevy::prelude::*;

fn crest(p: Vec2, phase: f32) -> f32 {
    // The waterline pass already has a separate belt around the springs.
    let (lane, _, _) = gust_front(p, phase, 20.);
    lane.rem_euclid(12.6) - 0.74 * 12.6
}

fn bend(p: Vec2, phase: f32) -> f32 {
    oxbow(p, phase).0 + 0.24
}

fn verge(p: Vec2, phase: f32) -> f32 {
    let (u, v, _) = furrow(p, phase);
    if (u.rem_euclid(19.7) - 9.85).abs() > 8.4 {
        return 3.;
    }
    (v + 2.6).rem_euclid(6.57) - 3.3
}

pub(super) fn plant(soil: &mut Ground, rows: &mut Vec<Plant>) {
    type Contour = fn(Vec2, f32) -> f32;
    let (line, form, amplitude, count): (Contour, _, _, _) = match soil.land {
        Land::Sea => (crest, Form::Feather, 1.94, 310),
        Land::Valley => (verge, Form::Plume, 1.39, 205),
        Land::Ford => (bend, Form::Rush, 1.76, 210),
        _ => return,
    };
    let target = (rows.len() + count).min(LIMIT);
    let map = soil.map;
    let offset = Vec2::new(map.width as f32, map.height as f32) * 0.5;
    let season = phase(map);
    let mut rng = Stream(map.seed as u32 ^ 0x3723_8a21);
    let mut ink = Vec::new();
    for (i, &occupied) in soil.occupied.iter().enumerate() {
        if occupied {
            continue;
        }
        let tile = IVec2::new(i as i32 % map.width, i as i32 / map.width);
        let p = tile.as_vec2() + 0.5 - offset;
        let d = line(p, season);
        if d.abs() > 0.93 {
            continue;
        }
        let long = (0.24 * p.x + 0.31 * p.y + season).sin();
        let stroke = 0.53 + 0.31 * long + 0.16 * (p.y * 0.57 - p.x * 0.26).cos();
        if stroke < 0.24 || (soil.land != Land::Ford && soil.tangent(tile, false).is_some()) {
            continue;
        }
        let score = stroke * (1.0 - (0.49 * d).powi(2)) + rng.unit() * 0.07;
        ink.push((score, p, d, rng.next()));
    }
    ink.sort_unstable_by(|a, b| b.0.total_cmp(&a.0));
    for (score, p, d, seed) in ink {
        if rows.len() == target {
            break;
        }
        let mut local = Stream(seed);
        // Project on the local tangent, keep gaps and the ragged tips of a plume.
        let grad = Vec2::new(line(p + Vec2::X * 0.23, season), line(p + Vec2::Y * 0.23, season)) - d;
        let Some(normal) = grad.try_normalize() else {
            continue;
        };
        let along = normal.perp();
        let middle =
            p + offset + normal * (local.range(-0.16, 0.16) - 0.44 * d) + along * local.range(-0.18, 0.18);
        let length = local.range(1.1, 1.53);
        let patch = Patch {
            middle,
            half: along * (length * 0.6),
        };
        let Some(height) = soil.height(&patch) else {
            continue;
        };
        let size = Vec3::new(
            length,
            amplitude * (0.54 + score * 0.46) * local.range(0.73, 1.15),
            1.24,
        );
        soil.reserve(middle.floor().as_ivec2(), IVec2::ZERO);
        rows.push(Plant {
            patch,
            form,
            variant: (local.unit() * 5.) as u8,
            height,
            size,
        });
    }
}
