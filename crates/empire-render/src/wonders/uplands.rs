//! The old road is the negative space between two fractured springers.
//! The windlass occupies the inner rim of the bowl, not a random mineral
//! placement (the latter would indirectly advertise hidden resources).
use super::{Ensemble, Kit, MapDocument, TerrainType, at, carving::*, tile};
use crate::architecture::Stock;
use crate::battlefield::ground_height;
use bevy::prelude::*;
use std::f32::consts::{FRAC_1_SQRT_2, TAU};

mod archivolt;
mod creepers;
mod overgrowth;
mod relief;
mod talus;
mod windlass;

const FRONT: Vec2 = Vec2::splat(FRAC_1_SQRT_2);
const RIGHT: Vec2 = Vec2::new(FRAC_1_SQRT_2, -FRAC_1_SQRT_2);

// A complete grid footprint must fit rock. Prefer the near edge of the
// ridge where the masonry won't be buried inside the terrain's sharp horns.
pub(super) fn seat(map: &MapDocument, rock: &[usize], target: Vec2, from: Vec2, clearance: f32) -> Option<Vec2> {
    let w = map.width as usize;
    let rock_at = |p| tile(map, p) == Some(TerrainType::Rock);
    let mut best = None;
    let mut lowest = f32::INFINITY;
    for &i in rock {
        let mid = Vec2::new((i % w) as f32, (i / w) as f32) + 0.5;
        if target.distance_squared(mid) > 9. * 9. || map.elevation[i] < 2 {
            continue;
        }
        for x in [0., -0.5] {
            for z in [0., -0.5] {
                let p = mid + Vec2::new(x, z);
                let d = p - target;
                let score = d.length_squared() - 1.16 * d.dot(from);
                if score >= lowest {
                    continue;
                }
                if [-clearance, 0., clearance]
                    .into_iter()
                    .all(|u| [-clearance, 0., clearance].into_iter().all(|v| rock_at(p + Vec2::new(u, v))))
                {
                    best = Some(p);
                    lowest = score;
                }
            }
        }
    }
    best
}

// Keep a gate on the rock survey only if *both* abutments stand.
// The silhouette, the road cut and the small firs share these sockets.
pub(crate) fn gate_sites<'a>(
    map: &'a MapDocument,
    rock: &'a [usize],
) -> impl Iterator<Item = (bool, [Transform; 2])> + 'a {
    let shape = Vec2::new(map.width as f32, map.height as f32);
    [(true, 0.39), (false, 0.61)].into_iter().filter_map(move |(rear, u)| {
        let centre = shape * u;
        let abutment = |side: f32| {
            let target = centre + RIGHT * side * 1.83;
            let p = seat(map, rock, target, FRONT - RIGHT * side, 0.94)?;
            if side * (p - centre).dot(RIGHT) <= 1.5 {
                return None;
            }
            let height = ground_height(map, p.x, p.y);
            Some(at(p, height - 0.23, FRONT).with_scale(Vec3::splat(if rear { 1. } else { 0.86 })))
        };
        Some((rear, [abutment(-1.)?, abutment(1.)?]))
    })
}

pub(super) fn gates(map: &MapDocument, rock: &[usize], scene: &mut Ensemble) {
    for (rear, pair) in gate_sites(map, rock) {
        scene.mark("roots", (pair[0].translation.xz() + pair[1].translation.xz()) * 0.5);
        for (side, origin) in [-1., 1.].into_iter().zip(pair) {
            let mut k = Kit::default();
            let tall = rear == (side < 0.);
            gate(&mut k, -side, tall);
            talus::foot(&mut k, -side, tall, |point| {
                let position = origin.transform_point(point);
                tile(map, position.xz()) == Some(TerrainType::Rock)
                    && ground_height(map, position.x, position.z) + 1.36 > position.y
            });
            scene.put(k, origin, None);
        }
    }
}

const STONE: Vec3 = Vec3::new(0.164, 0.167, 0.145);
const BED: Vec3 = Vec3::new(0.056, 0.071, 0.067);
const COPPER: Vec3 = Vec3::new(0.34, 0.173, 0.064);

// Cut the jamb and the broken arch in local space. +Z faces the
// player. +dir points towards the road, -dir back into the rock.
fn gate(k: &mut Kit, dir: f32, tall: bool) {
    // A battered plinth, a foil of darker stone behind the seal and
    // lighter calcareous shelves. Leave a recess for the two jambs.
    // Set the rubble core behind the bevels so the open bed joints at
    // the edge of the pass do not turn into slivers of bright roadway.
    k.taper([0., -0.599, -0.051], [1.237, 0.921], [1.052, 0.73], 1.58, (BED * 0.7).to_array());
    k.boxed([0., 1.76, -0.048], [1.042, 1.411, 0.737], (BED * 0.61).to_array());
    for row in 0..9 {
        let base = row < 5;
        let t = row as f32;
        let y = if base { -0.46 + t * 0.31 } else { 1.282 + (t - 5.) * 0.307 };
        let width = if base { 1.43 - t * 0.047 } else { 1.137 };
        let seam = if row % 2 == 0 { 0.41 } else { 0.67 };
        for (x, w) in [(0.5 * (seam - 1.), seam), (0.5 * seam, 1. - seam)] {
            let age = (t * 11.4 + x * 7.1 + dir * 1.2).cos();
            let depth = if base { width * 0.836 } else { 0.882 };
            let colour = STONE.lerp(BED, 0.26 - age * 0.23);
            ashlar(
                k,
                Vec3::new(dir * width * x, y, -0.054 + age * 0.022),
                Vec3::new(w * width - 0.011, 0.303, depth),
                colour * if base { 0.72 + 0.052 * t } else { 1.03 },
            );
        }
    }
    for (y, w, h, depth, c) in [
        (0.94, 1.36, 0.093, 1.156, 0.80),
        (1.054, 1.47, 0.146, 1.276, 1.18),
        (2.41, 1.212, 0.113, 1.082, 0.79),
        (2.515, 1.317, 0.105, 1.151, 0.96),
    ] {
        ashlar(k, Vec3::Y * y, Vec3::new(w, h, depth), STONE * c);
    }
    // The cedar has displaced the outer end of the impost. Its roots
    // reach through the opened joint rather than through a solid slab.
    let moved = if tall { 0.047 } else { 0.083 };
    ashlar(
        k,
        Vec3::new(-dir * (0.509 + moved), 2.627 - moved * 0.46, moved),
        Vec3::new(0.41, 0.147, 1.24),
        STONE * 0.89,
    );
    ashlar(k, Vec3::new(0.2 * dir, 2.635, 0.), Vec3::new(1., 0.139, 1.24), STONE * 1.13);
    shrine(k, dir, tall);
    archivolt::build(k, dir, tall);
    overgrowth::cedar(k, dir, tall);
    creepers::joints(k, dir, tall);
}

// Recess the sky behind the two engaged columns; do not paint a
// duplicate crest over the dark stone lintel.
fn shrine(k: &mut Kit, dir: f32, tall: bool) {
    let v = |x, y, z| Vec3::new(dir * x, y, z);
    ashlar(k, v(0., 1.775, 0.407), Vec3::new(0.777, 1.206, 0.082), BED * 1.16);
    for s in [-1., 1.] {
        let p = v(0.445 * s, 1.133, 0.48);
        let shoe = Vec3::new(0.24, 0.112, 0.243);
        let shaft = |y| p + Vec3::Y * y;
        ashlar(k, shaft(0.052), shoe, STONE * 0.84);
        // Cut the top and base into the shaft. A stone column must not
        // pick up the horizontal courses of a stacked wooden drum.
        let base = (STONE * 0.83).to_array();
        let lip = (STONE * 1.23).to_array();
        let joint = (BED * 0.89).to_array();
        k.inlay(Stock::Limestone, |k| {
            k.turned(
                p,
                12,
                &[
                    (0.1, 0.106, base),
                    (0.139, 0.106, lip),
                    (0.17, 0.084, joint),
                    (0.188, 0.078, base),
                    (0.987, 0.068, joint),
                    (1.007, 0.075, lip),
                    (1.029, 0.077, base),
                    (1.104, 0.115, lip),
                    (1.136, 0.115, base),
                ],
            )
        });
        ashlar(k, shaft(1.182), shoe, STONE * 1.09);
    }
    relief::cast(k, tall);
}

// The drawn tower and the bench cut into the ridge share a single
// survey. No resource locations, once-only height probes or render reads.
pub(crate) fn benches(map: &MapDocument, rock: &[usize]) -> Vec<Transform> {
    let mut limits = Vec::with_capacity(2);
    let shape = Vec2::new(map.width as f32, map.height as f32);
    // Opposed shoulders flanking the western and eastern descents.
    for (u, v, front) in [(0.36, 0.339, Vec2::Y), (0.64, 0.661, Vec2::NEG_Y)] {
        let target = shape * Vec2::new(u, v);
        if let Some(p) = seat(map, rock, target, front, 1.42).or_else(|| seat(map, rock, target, front, 0.96)) {
            let h = ground_height(map, p.x, p.y);
            limits.push(at(p, h - 0.14, front));
        }
    }
    limits
}

pub(super) fn headframes(map: &MapDocument, rock: &[usize], scene: &mut Ensemble) {
    for site in benches(map, rock) {
        scene.mark("windlass", site.translation.xz());
        scene.put(windlass::scaffold(), site, None);
    }
}
