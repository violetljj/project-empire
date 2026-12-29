//! Reed beds on the waterline, shingle tongues below them and low flowering
//! grasses where the cultivated earth gives way to turf. Static settlement mesh.
use super::super::{ground_height, is_water, water_surface};
use super::{Lot, MeshBuilder, Paint};
use bevy::prelude::*;
use empire_contracts::map::{MapDocument, TerrainType};
use std::f32::consts::TAU;

pub(super) mod fringe;
mod marsh;
pub(super) mod quay;

struct Stream(u32);

impl Stream {
    fn next(&mut self) -> u32 {
        self.0 = self.0.wrapping_add(0x9e37_79b9);
        let mut h = self.0;
        h = (h ^ (h >> 16)).wrapping_mul(0x7feb_352d);
        h = (h ^ (h >> 15)).wrapping_mul(0x846c_a68b);
        h ^ (h >> 16)
    }

    fn range(&mut self, a: f32, b: f32) -> f32 {
        a + (b - a) * ((self.next() >> 8) as f32 / 16_777_216.)
    }

    fn arc(&mut self) -> Vec2 {
        Vec2::from_angle(self.range(0., TAU))
    }
}

fn lift(p: Vec2, y: f32) -> Vec3 {
    Vec3::new(p.x, y, p.y)
}

fn rooted(map: &MapDocument, p: Vec2) -> Vec3 {
    lift(p, ground_height(map, p.x, p.y) - 0.018)
}

// Two differently paced swells cross each other: thickets last several
// tiles, but one bank never simply mirrors the opposite shore.
fn moisture(p: Vec2, phase: f32) -> f32 {
    0.5 + 0.32 * (0.79 * p.x + 0.62 * p.y + phase).sin() + 0.18 * (1.66 * p.x - 1.07 * p.y).cos()
}

// A mill is worked from the road. Curve the last few yards back to
// the abutment, never a cart track out into the middle of the river.
pub(super) fn towpaths(paint: &mut Paint) {
    for [steps, bend, head] in crate::wonders::towpaths(paint.map) {
        let mut prev = steps;
        for i in 1..=5 {
            let t = i as f32 * 0.2;
            let next = steps.lerp(bend, t).lerp(bend.lerp(head, t), t);
            let span = next - prev;
            let length = span.length_squared().max(0.0001);
            paint.brush(prev, next, 1.02, |p| {
                let run = (p - prev).dot(span) / length;
                let foot = prev + span * run.clamp(0., 1.);
                let d = (foot - steps).length();
                let fret = 0.041 * (p.x * 7.53 + p.y * 8.77).cos()
                    + 0.038 * (p.y * 5.37 - p.x * 1.21).sin();
                let mouth = (1. - d * 0.64).max(0.);
                let width = 0.369 + 0.24 * mouth + 0.043 * (d * 3.7).cos();
                let fall = ((width + fret - p.distance(foot)) * 2.61 + 0.31).clamp(0., 1.);
                Vec4::new(fall * (0.774 + 0.21 * mouth), 0., mouth * fall * 0.395, 0.)
            });
            prev = next;
        }
    }
}

fn clear(paint: &Paint, p: Vec2) -> bool {
    let map = paint.map;
    if p.min_element() < 0.18 || p.x + 0.18 >= map.width as f32 || p.y + 0.18 >= map.height as f32 {
        return false;
    }
    if map.terrain[p.y as usize * map.width as usize + p.x as usize] == TerrainType::Dirt {
        return false;
    }
    let mask = paint.texel(p);
    if mask[0] > 116 || mask[1] > 40 || mask[2] > 103 || mask[3] > 12 {
        return false;
    }
    // Include the landward reach of both abutments, even for reversed spans.
    !map.bridges.iter().flatten().any(|b| {
        let a = Vec2::new(b.start_tile_x as f32, b.start_tile_y as f32) + 0.5;
        let z = Vec2::new(b.end_tile_x as f32, b.end_tile_y as f32) + 0.5;
        let depth = b.width_tiles as f32 * 0.5 + 0.24;
        let margin = if a.x == z.x {
            Vec2::new(depth, 1.09)
        } else {
            Vec2::new(1.09, depth)
        };
        p.cmpge(a.min(z) - margin).all() && p.cmple(a.max(z) + margin).all()
    })
}

// Thin ribbons darken at their shared roots and fold over in a common
// breeze. A few carry last season's russet seed heads, not a whole fence.
fn tussock(out: &mut MeshBuilder, rng: &mut Stream, at: Vec3, h: f32, reed: bool) {
    let hue = Vec3::new(0.31, 0.405, 0.165).lerp(Vec3::new(0.64, 0.55, 0.238), rng.range(0., 0.73));
    let wind = Vec3::new(0.15, 0., -0.06);
    let count = if reed { 10 } else { 6 };
    let phase = rng.range(0., TAU);
    for j in 0..count {
        let d = Vec2::from_angle(phase + 2.4 * j as f32);
        let v = lift(d, 0.);
        let w = lift(d.perp(), 0.) * rng.range(0.012, 0.023);
        let root = at + v * rng.range(0., 0.052);
        let height = h * rng.range(0.61, 1.08);
        let tip = root + (wind + Vec3::Y + v * rng.range(0.34, 0.95)) * height;
        let bend = root + (tip - root) * 0.36 + Vec3::Y * (height * 0.31);
        let color = hue * rng.range(0.76, 1.12);
        out.quad(root - w, root + w, bend + w, bend - w, color * 0.64);
        out.tri(bend - w, bend + w, tip, color);
    }
    if reed {
        for _ in 0..2 {
            let base = at + lift(rng.arc(), 0.) * 0.072;
            let edge = Vec3::new(0.009, 0., -0.009);
            let step = (Vec3::Y + wind + lift(rng.arc(), 0.) * 0.14) * h;
            let neck = base + step * rng.range(0.96, 1.32);
            out.quad(
                base - edge,
                base + edge,
                neck + edge,
                neck - edge,
                hue * 0.88,
            );
            let top = neck + step * 0.22;
            let w = edge * 1.8;
            out.quad(
                neck - w,
                neck + w,
                top + edge,
                top - edge,
                Vec3::new(0.58, 0.388, 0.19),
            );
            out.tri(
                top - edge,
                top + edge,
                top + step * 0.11,
                Vec3::new(0.85, 0.74, 0.47),
            );
        }
    }
}

// A skewed, water-worn slab. The buried skirt extends underneath the
// sloping terrain; the cap is slightly tilted rather than a spike.
fn stone(out: &mut MeshBuilder, rng: &mut Stream, at: Vec3, along: Vec2, r: f32) {
    let tone = Vec3::new(0.37, 0.388, 0.356).lerp(Vec3::new(0.67, 0.57, 0.43), rng.range(0., 1.));
    let crown = at + Vec3::Y * (r * rng.range(0.29, 0.49));
    let rim: [Vec3; 6] = std::array::from_fn(|i| {
        let theta = TAU * (i as f32 + rng.range(-0.14, 0.14)) / 6.;
        let p = along * theta.cos() + along.perp() * (theta.sin() * 0.7);
        at + lift(p, rng.range(0.19, 0.32)) * r * rng.range(0.76, 1.07)
    });
    for i in 0..6 {
        let a = rim[i];
        let b = rim[(i + 1) % 6];
        let foot = |p: Vec3| at + (p - at) * 1.23 - Vec3::Y * (r * 1.28);
        out.tri(crown, b, a, tone * rng.range(0.93, 1.09));
        out.quad(a, b, foot(b), foot(a), tone * 0.69);
    }
}

fn thicket(out: &mut MeshBuilder, rng: &mut Stream, shoreline: &mut Survey, p: Vec2) {
    let shade = Vec3::new(0.223, 0.31, 0.135);
    for i in 0..5 {
        let q = p + rng.arc() * 0.17;
        if !shoreline.open(q) || water_surface(shoreline.paint.map, q.x, q.y).is_some() {
            continue;
        }
        let base = rooted(shoreline.paint.map, q);
        let size = rng.range(0.14, 0.265);
        let crown = base + Vec3::Y * (size * 1.2);
        let arc = i as f32 * 0.82;
        for j in 0..8 {
            let dir = Vec2::from_angle(arc + 2.4 * j as f32);
            let tip = crown + lift(dir * size, rng.range(-0.08, 0.045));
            let wing = lift(dir.perp() * size * 0.36, 0.);
            let mid = base.lerp(tip, 0.54) + Vec3::Y * (0.30 * size);
            let color = shade.lerp(Vec3::new(0.54, 0.59, 0.22), rng.range(0.02, 0.84));
            out.tri(base, mid + wing, mid - wing, color * 0.69);
            out.tri(mid - wing, mid + wing, tip, color);
        }
    }
}

fn bank(
    shoreline: &mut Survey,
    out: &mut MeshBuilder,
    centre: Vec2,
    dir: Vec2,
    seed: u32,
    phase: f32,
) {
    let map = shoreline.paint.map;
    let wet = centre + dir;
    let Some(level) = water_surface(map, wet.x, wet.y) else {
        return;
    };
    let high = ground_height(map, centre.x, centre.y);
    if !(0.04..0.84).contains(&(high - level)) {
        return;
    }
    let mut rng = Stream(seed);
    let tangent = dir.perp();
    // Bilinear interpolation is linear on this centre-to-centre section.
    // Use the real bed depth, so shoals move the plants out into the shallows.
    let t = (high - level) / (high - ground_height(map, wet.x, wet.y));
    let lip = centre + dir * t.clamp(0.32, 0.88);
    let wetness = moisture(lip, phase);
    let shore = lip + tangent * rng.range(-0.33, 0.33);
    // A shingle shelf still shows through the reed line; avoid a hard
    // switch from turf to water wherever a stand of reeds starts.
    if shoreline.open(shore) && wetness > 0.43 {
        let mut chips = Stream(seed ^ 0xac3e);
        let size = chips.range(0.18, 0.41);
        for j in 0..4 {
            let q = shore + tangent * (j as f32 - 1.5) * 0.18 - dir * chips.range(0.04, 0.26);
            if shoreline.open(q) {
                let r = size * chips.range(0.45, 1.12);
                stone(out, &mut chips, rooted(map, q), tangent, r);
            }
        }
    }
    if wetness > 0.45 {
        let count = (wetness * 10.) as i32 - 2;
        for _ in 0..count {
            let p = shore + tangent * rng.range(-0.58, 0.58) + dir * rng.range(-0.48, 0.105);
            if !shoreline.open(p) {
                continue;
            }
            let at = rooted(map, p);
            if at.y < level - 0.1 {
                continue;
            }
            let h = rng.range(0.265, 0.475) * (0.63 + wetness * 0.53);
            tussock(out, &mut rng, at, h, true);
        }
        let p = shore - dir * rng.range(0.64, 1.08);
        if wetness > 0.7 && shoreline.open(p) && !rng.next().is_multiple_of(3) {
            thicket(out, &mut rng, shoreline, p);
        }
    } else if wetness > 0.21 || rng.next() & 1 == 0 {
        let size = rng.range(0.13, 0.35);
        for i in 0..5 {
            let p = shore + dir * rng.range(-0.41, 0.085) + tangent * rng.range(-0.49, 0.49);
            if !shoreline.open(p) {
                continue;
            }
            let at = rooted(map, p);
            let r = size / (1. + i as f32 * 0.57);
            if at.y > level - 0.38 * r {
                stone(out, &mut rng, at, tangent, r);
            }
        }
    }
}

fn wildflowers(out: &mut MeshBuilder, rng: &mut Stream, base: Vec3) {
    let color = if rng.next() & 1 == 0 {
        Vec3::new(0.81, 0.53, 0.64)
    } else {
        Vec3::new(0.94, 0.85, 0.61)
    };
    for _ in 0..4 {
        let tip = base + lift(rng.arc() * rng.range(0.04, 0.17), rng.range(0.19, 0.34));
        let w = Vec3::new(0.005, 0., -0.005);
        out.quad(
            base - w,
            base + w,
            tip + w,
            tip - w,
            Vec3::new(0.4, 0.47, 0.2),
        );
        let c = w * 7.5;
        let d = Vec3::new(0.035, 0.019, 0.035);
        out.quad(tip - c, tip + d, tip + c, tip - d, color);
    }
}

type Edge = (u32, Vec2, Vec2);

// With an unchanged map, only the visited edge seeds and the street clearance
// decisions affect the reeds and shingle. Inland flowers have a separate budget.
#[derive(Default)]
pub(super) struct Shore {
    edges: Vec<Edge>,
    checks: Vec<(Vec2, bool)>,
    capped: bool,
    berths: Vec<(Vec2, Vec2)>,
}

struct Survey<'a, 'm> {
    paint: &'a Paint<'m>,
    checks: &'a mut Vec<(Vec2, bool)>,
}

impl Survey<'_, '_> {
    fn open(&mut self, point: Vec2) -> bool {
        let open = clear(self.paint, point);
        self.checks.push((point, open));
        open
    }
}

impl Shore {
    fn matches(&self, paint: &Paint, edges: &[Edge]) -> bool {
        (self.capped || self.edges.len() == edges.len())
            && edges.starts_with(&self.edges)
            && self.checks.iter().all(|&(p, was)| clear(paint, p) == was)
    }
}

// None retains the previous shoreline. An empty replacement removes it.
pub(super) fn grow(
    paint: &Paint,
    lots: &[Lot],
    out: &mut MeshBuilder,
    shore: &mut Shore,
) -> Option<MeshBuilder> {
    let map = paint.map;
    let phase = (map.seed as u32 % 997) as f32;
    let mut seen = vec![false; map.terrain.len()];
    let mut edges = Vec::new();
    let mut margins = Vec::new();
    // Local mask only. Neither enemy placements nor resource entities are read.
    for lot in lots.iter().filter(|lot| lot.complete && lot.connects()) {
        let reach = if lot.plot.civic() { 11 } else { 6 };
        let c = lot.centre.as_ivec2();
        for z in (c.y - reach).max(0)..=(c.y + reach).min(map.height - 1) {
            for x in (c.x - reach).max(0)..=(c.x + reach).min(map.width - 1) {
                let i = (z * map.width + x) as usize;
                if seen[i] {
                    continue;
                }
                seen[i] = true;
                let terrain = map.terrain[i];
                if !matches!(
                    terrain,
                    TerrainType::Meadow | TerrainType::Grass | TerrainType::Sand
                ) {
                    continue;
                }
                let centre = Vec2::new(x as f32 + 0.5, z as f32 + 0.5);
                let mut rng = Stream((map.seed as u32) ^ i as u32);
                for d in [IVec2::X, IVec2::Y, IVec2::NEG_X, IVec2::NEG_Y] {
                    let nx = x + d.x;
                    let nz = z + d.y;
                    if (0..map.width).contains(&nx)
                        && (0..map.height).contains(&nz)
                        && is_water(map.terrain[(nz * map.width + nx) as usize])
                    {
                        edges.push((rng.next(), centre, d.as_vec2()));
                    }
                }
                if terrain != TerrainType::Sand {
                    margins.push((rng.next(), centre));
                }
            }
        }
    }
    // Scatter any budget truncation across the whole map instead of visibly
    // ending the reed belt at a row boundary on long, many-island coastlines.
    edges.sort_unstable_by_key(|v| v.0);
    let replacement = if shore.matches(paint, &edges) {
        None
    } else {
        let mut mesh = MeshBuilder::default();
        shore.checks.clear();
        shore.edges.clear();
        let mut survey = Survey {
            paint,
            checks: &mut shore.checks,
        };
        for edge @ (seed, p, dir) in edges {
            if mesh.len() >= 11700 {
                break;
            }
            shore.edges.push(edge);
            bank(&mut survey, &mut mesh, p, dir, seed, phase);
        }
        shore.capped = mesh.len() >= 11700;
        Some(mesh)
    };
    margins.sort_unstable_by_key(|v| v.0);
    let field_start = out.len();
    for (seed, centre) in margins {
        if out.len() - field_start >= 5400 {
            break;
        }
        let mut rng = Stream(seed);
        let p = centre + rng.arc() * rng.range(0.15, 0.48);
        if !clear(paint, p) {
            continue;
        }
        let mask = paint.texel(p);
        let patch = moisture(p, phase + 3.1);
        // Swathes along wet low ground rather than an even scatter on the map.
        let riverside = patch > 0.36
            && [Vec2::X, Vec2::Y, Vec2::NEG_X, Vec2::NEG_Y]
                .into_iter()
                .any(|d| {
                    let q = p + d * 1.85;
                    water_surface(map, q.x, q.y).is_some()
                });
        if riverside {
            for _ in 0..6 {
                let q = p + rng.arc() * rng.range(0.06, 0.58);
                if clear(paint, q) && water_surface(map, q.x, q.y).is_none() {
                    wildflowers(out, &mut rng, rooted(map, q));
                }
            }
        }
        if !riverside && mask[0] < 12 && mask[2] < 5 && patch < 0.84 {
            continue;
        }
        if patch < 0.27 {
            continue;
        }
        let spring = rooted(map, p);
        for _ in 0..3 {
            let q = p + rng.arc() * rng.range(0., 0.31);
            if !clear(paint, q) || water_surface(map, q.x, q.y).is_some() {
                continue;
            }
            let h = if riverside {
                rng.range(0.17, 0.305)
            } else {
                rng.range(0.093, 0.175)
            };
            tussock(out, &mut rng, rooted(map, q), h, false);
        }
        if patch > 0.67 && rng.next() & 3 == 0 {
            wildflowers(out, &mut rng, spring);
        }
    }
    replacement
}

#[test]
fn shore_reuses_only_the_same_clearance_decisions_and_edges() {
    let map = super::tests::valley();
    let mut image = super::blank(&map);
    let paint = Paint {
        map: &map,
        pixels: image.data.as_mut().unwrap(),
        cache: None,
    };
    let p = Vec2::splat(1.5);
    let edge = (7, p, Vec2::X);
    let mut shore = Shore {
        edges: vec![edge],
        ..Default::default()
    };
    let mut survey = Survey {
        paint: &paint,
        checks: &mut shore.checks,
    };
    assert!(survey.open(p));
    assert!(shore.matches(&paint, &[edge]));
    assert!(!shore.matches(&paint, &[]));
    assert!(!shore.matches(&paint, &[edge, edge]));
    shore.capped = true;
    assert!(shore.matches(&paint, &[edge, edge]));
    paint.pixels.fill(255);
    assert!(!shore.matches(&paint, &[edge]));
}
