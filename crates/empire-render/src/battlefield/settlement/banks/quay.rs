//! Inhabited stretches of bank. One fogged, non-shadow-casting mesh, independent
//! of the inland courts. Nothing on the far side of an unexplored river is queried.
use super::{
    Edge, Lot, MeshBuilder, Paint, Shore, Stream, Survey, TerrainType, ground_height, is_water,
    lift, marsh, moisture, rooted, water_surface,
};
use bevy::prelude::*;

const BUDGET: usize = 7600;
// Four shingle stones, three sedges, two sprays (including their clipped
// outer leaves), one hanging net.
const EDGE_BUDGET: usize = 4 * marsh::MAX_COBBLE_TRIS + 3 * 46 + 2 * 84 + 154;
const FLAX: Vec3 = Vec3::new(0.85, 0.71, 0.46);
const OAK: Vec3 = Vec3::new(0.48, 0.31, 0.175);

fn ribbons(out: &mut MeshBuilder, a: Vec3, b: Vec3, half: Vec3, colour: Vec3) {
    out.quad(a - half, a + half, b + half, b - half, colour);
}

// Pairs of old mooring piles. Above the high-water mark, a loose net
// hangs by its upper selvedge. The lower line carries little clay weights.
fn fishery(out: &mut MeshBuilder, foot: Vec3, tangent: Vec2, side: f32) {
    let u = lift(tangent, 0.);
    let v = lift(tangent.perp(), 0.);
    let y = Vec3::Y;
    let crown = |n: f32| foot + u * n + y * (0.96 + side * n * 0.21);
    for n in [-0.355, 0.355] {
        let top = crown(n);
        let base = foot + u * n - y * 0.27;
        for (k, (a, b)) in [(u, v), (v, -u), (-u, -v), (-v, u)].into_iter().enumerate() {
            ribbons(
                out,
                base + a * 0.046,
                top + a * 0.046,
                b * 0.046,
                OAK * (0.78 + 0.13 * k as f32),
            );
            for dy in [0.083, 0.131] {
                let tie = top + a * 0.053 - y * dy;
                ribbons(out, tie, tie + y * 0.033, b * 0.053, FLAX * 0.83);
            }
        }
        ribbons(out, top - u * 0.046, top + u * 0.046, v * 0.046, OAK * 1.44);
    }
    let q = |t: f32, d: f32| {
        let sag = 4. * t * (1. - t);
        crown((t - 0.5) * 0.71)
            - y * (0.09 + 0.15 * sag + d * (0.39 + 0.087 * sag))
            - v * (0.06 + d * 0.034)
    };
    for i in 0..6 {
        let a = i as f32 / 6.;
        let b = (i + 1) as f32 / 6.;
        for j in 0..3 {
            let x = j as f32 / 3.;
            let z = (j + 1) as f32 / 3.;
            for (l, r) in [(a, b), (b, a)] {
                ribbons(out, q(l, x), q(r, z), u * 0.009, FLAX * 0.78);
            }
        }
        ribbons(out, q(a, 0.), q(b, 0.), y * 0.019, FLAX);
        ribbons(out, q(a, 1.), q(b, 1.), y * 0.013, OAK);
        let knot = q(a, 1.);
        out.tri(
            knot - u * 0.038,
            knot + u * 0.038,
            knot - y * 0.09,
            Vec3::new(0.7, 0.35, 0.21),
        );
    }
}

// Follow the bilinear bank rather than the four tile axes. On a diagonal
// the two sampling points straddle the bend. Opposite banks share the same
// drift direction even though their outward normals point opposite ways.
pub(super) fn contour(map: &super::MapDocument, lip: Vec2, dir: Vec2) -> (Vec2, Vec2) {
    let height = |q: Vec2| ground_height(map, q.x, q.y);
    let tangent = dir.perp();
    let rise = height(lip + tangent * 0.4) - height(lip - tangent * 0.4);
    let fall = height(lip - dir * 0.4) - height(lip + dir * 0.4);
    let normal = (dir - tangent * (rise / fall.max(0.08)).clamp(-1., 1.)).normalize();
    let side = normal.perp();
    let flow = if side.dot(Vec2::new(1., -0.44)) < 0. {
        -side
    } else {
        side
    };
    (normal, flow)
}

fn dress(
    survey: &mut Survey,
    out: &mut MeshBuilder,
    edge: Edge,
    berths: &[(Vec2, Vec2)],
    hung: &mut [bool],
) {
    let (seed, centre, dir) = edge;
    let map = survey.paint.map;
    let wet = centre + dir;
    let Some(level) = water_surface(map, wet.x, wet.y) else {
        return;
    };
    let high = ground_height(map, centre.x, centre.y);
    if !(0.065..0.84).contains(&(high - level)) {
        return;
    }
    let lip = centre
        + dir * ((high - level) / (high - ground_height(map, wet.x, wet.y))).clamp(0.32, 0.86);
    let tangent = dir.perp();
    let mut rng = Stream(seed);
    let berth = berths
        .iter()
        .enumerate()
        .find(|(_, (at, _))| lip.distance_squared(*at) < 16.);
    if let Some((i, &(at, normal))) = berth {
        let delta = lip - at;
        // Reserve the full mooring and ramp, including the projecting canopy.
        if delta.dot(normal.perp()).abs() < 2.12 && (-0.83..2.54).contains(&delta.dot(normal)) {
            return;
        }
        if !hung[i]
            && dir == normal
            && delta.dot(tangent).abs() > 2.25
            && [-0.4, 0., 0.4].into_iter().all(|s| {
                let p = lip + tangent * s;
                survey.open(p) && (ground_height(map, p.x, p.y) - level).abs() < 0.22
            })
        {
            fishery(out, lift(lip, level), tangent, delta.dot(tangent).signum());
            hung[i] = true;
        }
    }
    let (normal, flow) = contour(map, lip, dir);
    let side = normal.perp();
    let phase = (map.seed as u32 % 997) as f32;
    let wetness = moisture(lip, phase);
    let meadow = 0.5
        + 0.25 * (lip.x * 0.77 + lip.y * 0.11 + phase).sin()
        + 0.24 * (lip.y * 1.28 - lip.x * 0.42).sin();
    // A single tilted outcrop with smaller fragments trailing off either
    // side. Leave occasional bare silt instead of evenly lining the river.
    let centre = lip + side * rng.range(-0.22, 0.22);
    let clear = |survey: &mut Survey, p: Vec2, margin: f32| {
        if let Some((_, &(at, n))) = berth {
            let d = p - at;
            if d.dot(n.perp()).abs() < 1.82 + margin && d.dot(n) > -0.6 - margin {
                return false;
            }
        }
        survey.open(p)
            && survey.open(p - normal * margin)
            && survey.open(p + side * margin)
            && survey.open(p - side * margin)
    };
    if wetness > 0.18 || meadow > 0.61 {
        let size = rng.range(0.26, 0.43);
        for (i, along) in [0., 0.89, -1., 1.36].into_iter().enumerate() {
            let radius = size / (1. + i as f32 * 0.46);
            let p = centre + side * (size * along) - normal * rng.range(0.02, 0.21);
            if clear(survey, p, radius) {
                let at = rooted(map, p);
                if at.y > level - radius * 0.24 {
                    marsh::cobble(out, &mut rng, at, side, radius);
                }
            }
        }
    }
    // Blades run across the seam, growing taller and more golden in the
    // centre of each bed; pockets of still water stay open between them.
    if wetness > 0.24 {
        let count = 1 + (wetness * 2.7) as usize;
        for i in 0..count {
            let u = (i as f32 + rng.range(0.18, 0.82)) / count as f32 - 0.5;
            let p = centre + side * (u * 1.33) - normal * rng.range(0.09, 0.53);
            let h = rng.range(0.37, 0.6) * (0.57 + wetness * 0.67 - u.abs() * 0.49);
            if clear(survey, p, h * 0.77) {
                let at = rooted(map, p);
                if at.y > level - 0.07 {
                    marsh::sedge(out, &mut rng, at, flow, h);
                }
            }
        }
    }
    // An independent slow wave brings some of the drifts inland. It is
    // deliberately out of phase with the sedges to break up parallel rows.
    if meadow > 0.20 || wetness > 0.56 {
        let h = rng.range(0.54, 0.83) * (0.76 + meadow * 0.49);
        for (along, inset, size) in [(-0.31, 0.68, h), (0.24, 1.07, h * 0.73)] {
            let p = centre + side * along - normal * (inset + rng.range(-0.19, 0.23));
            if clear(survey, p, size) && water_surface(map, p.x, p.y).is_none() {
                marsh::spray(out, &mut rng, rooted(map, p), flow, size, meadow > 0.53);
                if meadow < 0.60 {
                    break;
                }
            }
        }
    }
}

pub(in crate::battlefield::settlement) fn grow(
    paint: &Paint,
    lots: &[Lot],
    berths: Vec<(Vec2, Vec2)>,
    shore: &mut Shore,
) -> Option<MeshBuilder> {
    let map = paint.map;
    let mut seen = vec![false; map.terrain.len()];
    let mut edges = vec![];
    for l in lots
        .iter()
        .filter(|l| l.plot.street() && l.complete && l.connects() && !l.plot.field())
    {
        let reach = if l.plot.civic() || l.plot.role == "granary" {
            9
        } else {
            5
        };
        let at = l.centre.as_ivec2();
        for z in (at.y - reach).max(1)..=(at.y + reach).min(map.height - 2) {
            for x in (at.x - reach).max(1)..=(at.x + reach).min(map.width - 2) {
                let index = (z * map.width + x) as usize;
                if std::mem::replace(&mut seen[index], true)
                    || !matches!(
                        map.terrain[index],
                        TerrainType::Meadow | TerrainType::Sand | TerrainType::Grass
                    )
                {
                    continue;
                }
                let p = Vec2::new(x as f32 + 0.5, z as f32 + 0.5);
                // A corner tile gets a single garden, never overlapping beds.
                let mut rng = Stream(map.seed as u32 ^ index as u32);
                let seed = rng.next();
                for d in [IVec2::Y, IVec2::X, IVec2::NEG_Y, IVec2::NEG_X] {
                    if is_water(map.terrain[((z + d.y) * map.width + x + d.x) as usize]) {
                        edges.push((seed, p, d.as_vec2()));
                        break;
                    }
                }
            }
        }
    }
    edges.sort_unstable_by_key(|&(seed, p, _)| {
        (
            !berths.iter().any(|(b, _)| p.distance_squared(*b) < 17.),
            seed,
        )
    });
    if shore.berths == berths && shore.matches(paint, &edges) {
        return None;
    }
    shore.berths = berths;
    shore.checks.clear();
    shore.edges.clear();
    let mut survey = Survey {
        paint,
        checks: &mut shore.checks,
    };
    let mut mesh = MeshBuilder::default();
    let mut hung = vec![false; shore.berths.len()];
    for edge in edges {
        if mesh.len() + EDGE_BUDGET > BUDGET {
            break;
        }
        shore.edges.push(edge);
        dress(&mut survey, &mut mesh, edge, &shore.berths, &mut hung);
    }
    shore.capped = mesh.len() + EDGE_BUDGET > BUDGET;
    Some(mesh)
}

#[test]
fn shingle_and_sprays_share_the_same_flow_and_fit_the_mesh_reserve() {
    let map = crate::battlefield::settlement::tests::valley();
    let p = Vec2::splat(4.);
    let (_, flow) = contour(&map, p, Vec2::Y);
    assert_eq!(flow, contour(&map, p, Vec2::NEG_Y).1);
    let at = lift(p, 0.);
    let mut out = MeshBuilder::default();
    let mut rng = Stream(43);
    fishery(&mut out, at, Vec2::X, 1.);
    for _ in 0..4 {
        marsh::cobble(&mut out, &mut rng, at, flow, 0.38);
    }
    for _ in 0..3 {
        marsh::sedge(&mut out, &mut rng, at, flow, 0.53);
    }
    marsh::spray(&mut out, &mut rng, at, flow, 0.58, true);
    marsh::spray(&mut out, &mut rng, at, flow, 0.42, false);
    assert_eq!(out.len(), EDGE_BUDGET);
}

#[test]
fn only_completed_ward_frontages_seed_the_bank_and_a_new_lane_clears_it() {
    use crate::battlefield::settlement::{Plot, blank, tests::valley};
    let mut map = valley();
    map.elevation.fill(1);
    for i in 8 * 16..12 * 16 {
        map.terrain[i] = TerrainType::ShallowWater;
        map.elevation[i] = 0;
    }
    let mut image = blank(&map);
    let paint = Paint {
        map: &map,
        pixels: image.data.as_mut().unwrap(),
        cache: None,
    };
    let mut shore = Shore::default();
    let mut plot = Plot::new("granary", 0, 1, 1.);
    let at = Transform::from_xyz(7., 0., 4.);
    let other = Lot::new(Entity::PLACEHOLDER, &plot, &at, true);
    assert!(grow(&paint, &[other], vec![], &mut shore).is_none());
    plot.ward = true;
    let mut lot = Lot::new(Entity::PLACEHOLDER, &plot, &at, false);
    assert!(grow(&paint, &[lot], vec![], &mut shore).is_none());
    lot.complete = true;
    let mesh = grow(&paint, &[lot], vec![], &mut shore).expect("new quay");
    assert!(mesh.len() > 0 && mesh.len() <= BUDGET);
    assert!(grow(&paint, &[lot], vec![], &mut shore).is_none());
    let berths = vec![(Vec2::new(8.5, 8.07), Vec2::Y)];
    assert!(grow(&paint, &[lot], berths.clone(), &mut shore).is_some());
    paint.pixels.fill(255);
    assert_eq!(grow(&paint, &[lot], berths, &mut shore).unwrap().len(), 0);
}
