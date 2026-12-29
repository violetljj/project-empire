//! The water side of the bank. Narrow fords, bridge approaches and
//! shipping lanes stay empty. Use only the public terrain, not hidden lots.
use super::{
    MapDocument, MeshBuilder, Stream, TerrainType, ground_height, is_water, lift, marsh, moisture,
    quay, water_surface,
};
use bevy::prelude::*;

fn pad(mesh: &mut MeshBuilder, rng: &mut Stream, at: Vec3, size: f32, bloom: bool) {
    let phase = rng.range(0., std::f32::consts::TAU);
    let olive = Vec3::new(0.235, 0.40, 0.145).lerp(Vec3::new(0.52, 0.58, 0.19), rng.range(0., 1.));
    let edge = |i: usize| {
        let dir = Vec2::from_angle(phase + i as f32 * 0.68);
        at + lift(dir, 0.07 + 0.05 * dir.y) * size
    };
    // A radial cleft, not a flat green disc. Leave a darker side at
    // the waterline and turn only occasional pale flowers to the sky.
    for i in 0..8 {
        mesh.tri(at, edge(i + 1), edge(i), olive * rng.range(0.87, 1.05));
    }
    if bloom {
        let bud = at + Vec3::Y * 0.026;
        for i in 0..7 {
            let dir = Vec2::from_angle(phase + 2.4 * i as f32);
            let mid = bud + lift(dir * 0.055, 0.046);
            let w = lift(dir.perp() * 0.027, 0.);
            let tip = bud + lift(dir * 0.078, 0.085);
            let petal = Vec3::new(1., 0.89, 0.79) * rng.range(0.84, 1.);
            mesh.tri(bud, mid + w, mid - w, petal * 0.89);
            mesh.tri(mid - w, mid + w, tip, petal);
        }
        mesh.tri(
            bud - Vec3::X * 0.028,
            bud + Vec3::Y * 0.061,
            bud + Vec3::X * 0.028,
            Vec3::new(1., 0.68, 0.05),
        );
    }
}

// Tall, narrow leaves along the contour. Blades curve along the water,
// never across it: even the exposed seed heads stay behind the boat lane.
fn reeds(out: &mut MeshBuilder, rng: &mut Stream, at: Vec3, axis: Vec2, h: f32) {
    let gold = Vec3::new(0.87, 0.66, 0.34);
    let leaf = Vec3::new(0.33, 0.42, 0.18).lerp(gold, rng.range(0.07, 0.62));
    for i in 0..10 {
        let root = at
            + lift(
                axis * rng.range(-0.136, 0.136) + axis.perp() * rng.range(-0.068, 0.068),
                0.,
            );
        let tall = i < 2;
        let height = if tall {
            rng.range(0.85, 1.18)
        } else {
            rng.range(0.29, 0.96)
        } * h;
        let spread = if tall {
            rng.range(-0.04, 0.19)
        } else {
            rng.range(-0.29, 0.39)
        };
        let lean = axis * spread + axis.perp() * rng.range(-0.11, 0.11);
        let edge = lift(rng.arc(), 0.) * rng.range(0.011, 0.026);
        let turn = root + lift(lean * 0.30, height * 0.67);
        let tip = root + lift(lean, height);
        let colour = leaf * rng.range(0.72, 1.16);
        out.quad(
            root - edge,
            root + edge,
            turn + edge,
            turn - edge,
            colour * 0.61,
        );
        if tall {
            let stem = edge * 0.43;
            out.quad(turn - stem, turn + stem, tip + stem, tip - stem, colour);
            let point = tip + lift(lean * 0.45, h * 0.16);
            out.tri(tip - edge, tip + edge, point, gold * rng.range(0.84, 1.08));
        } else {
            out.tri(turn - edge, turn + edge, tip, colour);
        }
    }
}

// The old row was set at a fixed offset from the grid, often underwater.
// Use a section perpendicular to the bank to find the wet/dry break, then
// sample the actual face. Keep the existing mesh and site budget.
fn shelter(
    map: &MapDocument,
    out: &mut MeshBuilder,
    rng: &mut Stream,
    centre: Vec2,
    dir: Vec2,
    level: f32,
    rich: f32,
) {
    let side = dir.perp();
    let flow = if side.dot(Vec2::new(1., -0.44)) < 0. {
        -side
    } else {
        side
    };
    let base = rng.range(-0.15, 0.15);
    let hand = rng.range(-1., 1.).signum();
    for (i, u) in [0., 0.26, -0.24].into_iter().enumerate() {
        let start = centre + side * (base + hand * u);
        let top = start - dir;
        let bed = ground_height(map, start.x, start.y);
        let rise = ground_height(map, top.x, top.y) - bed;
        if !(0.14..1.25).contains(&rise) {
            continue;
        }
        let t = ((level - bed) / rise).clamp(0.31, 0.61);
        let p = start - dir * t;
        let ground = ground_height(map, p.x, p.y);
        if !(level - 0.14..level + 0.16).contains(&ground) {
            continue;
        }
        let at = lift(p, ground - 0.035);
        if i == 0 || (i == 1 && rich < 0.68) {
            let r = if i == 0 {
                rng.range(0.29, 0.50)
            } else {
                rng.range(0.11, 0.26)
            };
            marsh::cobble(out, rng, at, side, r.min(0.88 * t));
        } else {
            let h = rng.range(0.44, 0.95) * (0.48 + 0.67 * rich) + (level - ground).max(0.);
            reeds(out, rng, at, flow, h);
        }
    }
}

pub(in crate::battlefield) fn fringe(map: &MapDocument) -> Option<Mesh> {
    let mut out = MeshBuilder::default();
    let mut sites = Vec::new();
    let landings = crate::wonders::towpaths(map);
    for (i, &t) in map.terrain.iter().enumerate() {
        if !is_water(t) {
            continue;
        }
        let p = IVec2::new(i as i32 % map.width, i as i32 / map.width);
        if p.min_element() == 0 || p.x + 1 == map.width || p.y + 1 == map.height {
            continue;
        }
        let mut shore = IVec2::ZERO;
        let mut wet = 0;
        for dir in [IVec2::X, IVec2::Y, IVec2::NEG_X, IVec2::NEG_Y] {
            let q = p + dir;
            match map.terrain[(q.y * map.width + q.x) as usize] {
                TerrainType::Grass | TerrainType::Meadow | TerrainType::Sand => shore += dir,
                TerrainType::ShallowWater | TerrainType::DeepWater => wet += 1,
                _ => (),
            }
        }
        if wet < 2 || shore == IVec2::ZERO {
            continue;
        }
        let mut rng = Stream((map.seed as u32) ^ (i as u32).wrapping_mul(0xc5db3419));
        sites.push((
            rng.next(),
            p.as_vec2() + 0.5,
            -shore.as_vec2().normalize(),
            t,
        ));
    }
    sites.sort_unstable_by_key(|s| s.0);
    for (seed, centre, dir, t) in sites {
        if out.len() > 39_000 {
            break;
        }
        let Some(level) = water_surface(map, centre.x, centre.y) else {
            continue;
        };
        if map.bridges.iter().flatten().any(|b| {
            let a = Vec2::new(b.start_tile_x as f32, b.start_tile_y as f32) + 0.5;
            let z = Vec2::new(b.end_tile_x as f32, b.end_tile_y as f32) + 0.5;
            let nearest = centre.clamp(a.min(z), a.max(z));
            centre.distance(nearest) < b.width_tiles as f32 * 0.5 + 1.13
        }) {
            continue;
        }
        let mut rng = Stream(seed);
        let rich = moisture(centre, (map.seed % 517) as f32);
        let lip = centre - dir * 0.46;
        // A tall blade on the wet side can cross the decking even if
        // the adjacent dry tile already respects the footpath mask.
        if landings
            .iter()
            .any(|[top, _, _]| lip.distance_squared(*top) < 1.54 * 1.54)
        {
            continue;
        }
        let shallow = t == TerrainType::ShallowWater;
        let pocket = rich > 0.54 && shallow;
        let count = if pocket { 5 } else { 3 };
        if rich < 0.22 || rng.range(0., 1.) > 0.85 {
            continue;
        }
        if !shallow && (dir.x == 0. || dir.y == 0.) {
            shelter(map, &mut out, &mut rng, centre, dir, level, rich);
            continue;
        }
        let (normal, along) = quay::contour(map, lip, dir);
        for i in 0..count {
            let p = lip + along * rng.range(-0.43, 0.43) + normal * rng.range(0.045, 0.31);
            let bed = ground_height(map, p.x, p.y);
            if bed > level + 0.13 || bed < level - 0.44 {
                continue;
            }
            if i == 0 || !pocket && i == 1 {
                let r = rng.range(0.16, 0.44);
                let base = lift(p, (level - 0.075).max(bed - 0.024));
                marsh::cobble(&mut out, &mut rng, base, along, r);
            } else {
                let h = rng.range(0.20, 0.51) * (0.73 + rich * 0.52);
                marsh::sedge(
                    &mut out,
                    &mut rng,
                    lift(p, bed.min(level) - 0.012),
                    along,
                    h + (level - bed).max(0.),
                );
            }
        }
        if !pocket || rng.range(0., 1.) > 0.55 {
            continue;
        }
        let at = lip + normal * rng.range(0.51, 0.92);
        for j in 0..6 {
            let p = at + rng.arc() * rng.range(0.0, 0.54);
            if water_surface(map, p.x, p.y) != Some(level)
                || ground_height(map, p.x, p.y) > level - 0.06
            {
                continue;
            }
            let size = rng.range(0.075, 0.186);
            pad(
                &mut out,
                &mut rng,
                lift(p, level + 0.012 + j as f32 * 0.002),
                size,
                j == 1 && rich > 0.70,
            );
        }
    }
    (out.len() > 0).then(|| out.finish())
}

#[test]
fn riparian_beds_do_not_fill_single_tile_crossings() {
    let mut map = super::super::tests::valley();
    map.elevation.fill(1);
    for x in 0..16 {
        map.terrain[6 * 16 + x] = TerrainType::ShallowWater;
        map.elevation[6 * 16 + x] = 0;
    }
    assert!(fringe(&map).is_none());
    for x in 0..16 {
        map.terrain[7 * 16 + x] = TerrainType::ShallowWater;
        map.elevation[7 * 16 + x] = 0;
    }
    let a = fringe(&map).unwrap();
    let b = fringe(&map).unwrap();
    assert_eq!(a.count_vertices(), b.count_vertices());
    assert!(a.count_vertices() > 20);
}

#[test]
fn reeds_follow_the_wet_lip_without_reaching_deep_tile_centres() {
    let mut map = super::super::tests::valley();
    map.elevation.fill(1);
    for z in 6..=9 {
        for x in 0..16 {
            map.terrain[z * 16 + x] = TerrainType::DeepWater;
            map.elevation[z * 16 + x] = 0;
        }
    }
    let mesh = fringe(&map).expect("the wide river has a fringe");
    let points = mesh
        .attribute(Mesh::ATTRIBUTE_POSITION)
        .and_then(|a| a.as_float3())
        .expect("bank positions");
    assert!(points.iter().any(|p| p[1] > 0.8));
    assert!(points.iter().all(|p| p[2] < 6.5 || p[2] > 9.5));
}
