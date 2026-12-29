//! What remains after the moving roof panels have hit the ground.
use super::{ASHLAR, CHAR, Cut, Fabric, Footing, Grain, TILE, ground};
use bevy::prelude::*;
use empire_contracts::map::MapDocument;
use std::f32::consts::{FRAC_PI_2, TAU};

/// An irregular burn mark fitted to the rectangular footprint. Project
/// each vertex onto the terrain, including the outer feather on slopes.
fn scorch(lot: Footing, map: &MapDocument) -> Mesh {
    let mut ash = Cut::default();
    let mut grain = Grain(lot.id);
    let mut ray = |angle: f32| {
        let d = Vec2::from_angle(angle);
        let q = d * lot.half / (d * d).length().sqrt();
        let edge = grain.range(0.93, 1.14);
        [(0., 1.), (0.55, 1.), (0.83, 0.97), (1.1, 0.83), (1.31, 0.49), (1.56, 0.)].map(|(r, alpha)| {
            let offset = q * edge * r;
            let p = ground(map, lot.center + lot.rotation * offset.extend(0.).xzy());
            let soil = Vec3::new(0.012, 0.008, 0.006) * (1. + r * grain.range(-0.38, 0.81));
            let st = offset / lot.half * 0.274 + 0.5;
            (p + Vec3::Y * 0.019, soil.extend(alpha), st)
        })
    };
    let start = ray(0.);
    let mut previous = start;
    for i in 1..=32 {
        let next = if i == 32 { start } else { ray(i as f32 * TAU / 32.) };
        for j in 0..5 {
            ash.patch([previous[j], next[j], next[j + 1], previous[j + 1]]);
        }
        previous = next;
    }
    ash.finish()
}

pub(super) fn build(site: Footing, map: &MapDocument) -> (Mesh, Mesh) {
    let mut shape = Cut::default();
    let mut grain = Grain(site.id);
    let point = |xz: Vec2| {
        let world = site.center + site.rotation * (xz * site.half).extend(0.).xzy();
        ground(map, world)
    };
    let stone = site.fabric == Fabric::Stone;
    let field = site.fabric == Fabric::Field;
    let size = site.radius().clamp(0.52, 1.52);
    let bulk = ((0.19 + 0.81 * site.progress) * size).min(0.13 + site.height * site.progress);
    let back = site.rotation.inverse() * Vec3::new(-1., 0., -1.);
    let corner = Vec2::new(back.x.signum(), back.z.signum()) * 0.77;
    let foot = point(corner);
    if matches!(site.fabric, Fabric::Stone | Fabric::Timber) {
        // One high, bonded corner, tapering to a few low courses. Leave
        // the near side open; a breach should still look passable.
        for (side, yaw) in [(Vec2::X, 0.), (Vec2::Y, FRAC_PI_2)] {
            let reach = site.half.dot(side) * grain.range(0.82, 1.29);
            let count = (reach / (size * 0.21)).ceil().clamp(2., 14.) as i32;
            let run = reach / count as f32;
            let courses = if stone { 3 + i32::from(yaw == 0.) } else { 2 };
            let lift = (bulk * 0.115).max(0.039);
            let mut remaining = count;
            for k in 0..courses {
                let stagger = if k % 2 == i32::from(yaw == 0.) { 0.42 } else { -0.1 };
                for i in 0..remaining {
                    let d = (i as f32 + stagger) * run / site.half.dot(side);
                    let at = point(corner - side * d * corner.signum() + side.perp() * grain.range(-0.03, 0.04));
                    let cant = Quat::from_rotation_z(grain.range(-0.18, 0.18));
                    shape.spall(
                        at + Vec3::Y * ((k as f32 + grain.range(0.28, 0.47)) * lift),
                        site.rotation * Quat::from_rotation_y(yaw + grain.range(-0.29, 0.29)) * cant,
                        Vec3::new(run * 1.23, lift * grain.range(1.32, 1.61), size * grain.range(0.145, 0.23)),
                        ASHLAR * grain.range(0.36, 0.97),
                    );
                }
                remaining = (remaining - 1 - i32::from(grain.next() < 0.44)).max(0);
            }
        }
    }

    // A snapped mast tents one fold; strips of the dyed border still hang
    // from it. Leave soil between the torn wings, not a flat square rug.
    if site.fabric == Fabric::Canvas && site.progress > 0.24 {
        let root = point(Vec2::new(-0.83, 0.41)) + Vec3::Y * 0.032;
        let pin = point(Vec2::new(0.31, -0.13)) + Vec3::Y * (0.16 * bulk);
        shape.beam(root, pin, 0.068 * size, CHAR * 1.46);
        let tip = point(Vec2::new(0.75, -0.48)) + Vec3::Y * 0.034;
        shape.beam(pin - Vec3::Y * (0.061 * bulk), tip, 0.062 * size, CHAR * 2.01);
        let mut row = [Vec3::ZERO; 6];
        for i in 0usize..=14 {
            let x = -0.8 + i as f32 * 0.105;
            let next: [Vec3; 6] = std::array::from_fn(|j| {
                let t = j as f32 * 0.4 - 1.;
                let hem = 0.67 - 0.46 * x * x + grain.range(-0.11, 0.09);
                let z = t * hem + 0.14 * x;
                let fold = (1. - (z + x * 0.47).abs() * 3.65).max(0.);
                let ridge = fold * (0.2 + 0.08 * x) * (1. - t * t);
                let pleat = if i.is_multiple_of(3) { 0.071 } else { 0. };
                let sag = (ridge + pleat).min(0.236) * grain.range(0.74, 1.);
                point(Vec2::new(x + 0.23 * t * x + grain.range(-0.043, 0.043), z)) + Vec3::Y * (0.036 + bulk * sag)
            });
            if i != 0 {
                for j in 0..5 {
                    if (i == 5 && j > 1) || (i == 6 && j > 2) || (i == 10 && j <= 1) {
                        continue;
                    }
                    let dye = if j == 4 { Vec3::new(0.19, 0.048, 0.019) } else { Vec3::new(0.29, 0.198, 0.119) };
                    let charred = if (5..=9).contains(&i) && (1..=3).contains(&j) { 0.33 } else { 1. };
                    let felt = dye * grain.range(0.58, 1.03) * charred;
                    shape.face([row[j], row[j + 1], next[j]], felt);
                    shape.face([next[j], row[j + 1], next[j + 1]], felt);
                }
            }
            row = next;
        }
    }

    // Cinders and plaster support the upper layers even between stones.
    // Loose pieces are seated in this cone, not balanced in mid-air.
    let tiers = if field || site.fabric == Fabric::Canvas {
        0
    } else if stone {
        3
    } else {
        2
    };
    let lift = |p: Vec2| (1. - p.length() / 0.95).max(0.) * (tiers as f32 * 0.1 * bulk);
    let seat = |p: Vec2| point(p) + Vec3::Y * lift(p);
    if tiers > 0 {
        let top = seat(Vec2::ZERO);
        let mut rim = point(Vec2::X * 0.95);
        for i in 1..=20 {
            let next = point(Vec2::from_angle(i as f32 * TAU / 20.) * 0.95);
            shape.face([top, next, rim], ASHLAR * grain.range(0.26, 0.45));
            rim = next;
        }
    }
    for tier in 0..tiers {
        let r = 0.88 - tier as f32 * 0.21;
        let pieces = ((site.half.x * site.half.y * 20. + 21.) * r).clamp(8., 69.) as usize;
        for _ in 0..pieces {
            let at = seat(Vec2::from_angle(grain.next() * TAU) * (r * grain.next().sqrt()));
            let tile = !stone && tier > 0 && site.progress > 0.56;
            let colour = if tile { TILE } else { ASHLAR };
            let w = size * grain.range(0.056, 0.264);
            let h = if tile { 0.035 * size } else { w * grain.range(0.31, 0.61) };
            let turn = Quat::from_rotation_y(grain.next() * TAU) * Quat::from_rotation_z(grain.range(-0.5, 0.5));
            shape.spall(at + Vec3::Y * (h * 0.32), turn, Vec3::new(w, h, w * 0.81), colour * grain.range(0.34, 1.18));
        }
    }

    let width = if field { 0.031 } else { 0.072 * size };
    if site.fabric == Fabric::Timber && site.progress > 0.17 {
        let post = point(corner + Vec2::X * 0.24) + Vec3::Y * bulk * 0.48;
        shape.beam(foot, post, width * 1.23, CHAR);
        let rest = seat(corner * Vec2::new(-0.83, 0.27)) + Vec3::Y * (width * 0.5);
        shape.beam(post - Vec3::Y * width, rest, width, CHAR * 1.67);
    }
    let n = if stone {
        2
    } else if field {
        5
    } else {
        8
    };
    for _ in 0..n {
        let a = Vec2::new(grain.range(-0.76, 0.76), grain.range(-0.76, 0.76));
        let offset = Vec2::from_angle(grain.next() * TAU) * grain.range(0.42, 1.42);
        let b = (a + offset).clamp(Vec2::splat(-0.88), Vec2::splat(0.88));
        let height = if field { 0.03 } else { width * grain.range(0.23, 1.17) };
        shape.beam(
            seat(a) + Vec3::Y * (width * 0.41),
            seat(b) + Vec3::Y * height,
            width * grain.range(0.56, 1.21),
            CHAR * grain.range(0.72, 2.29),
        );
    }
    // Small fans of grit bridge the scale gap between loose stones and
    // the dust embedded in the ground. Embers sit only in the inner ash.
    let fans = if field { 5 } else { (site.half.length() * 15.).clamp(19., 46.) as usize };
    for i in 0..fans {
        let radius = grain.range(0.22, 1.44);
        let centre = Vec2::from_angle(i as f32 * 2.39996) * radius;
        for particle in 0..7 {
            let p = centre + Vec2::from_angle(grain.next() * TAU) * grain.range(0., 0.17);
            let grit = if i.is_multiple_of(3) { ASHLAR } else { CHAR };
            let hot = !field && particle < 2 && radius < 0.75 && site.progress > 0.32;
            let pigment = if hot { Vec3::new(1.02, 0.031, 0.002) } else { grit * grain.range(0.34, 1.47) };
            let at = seat(p) + Vec3::Y * if hot { 0.069 } else { 0.017 };
            let width = size * grain.range(0.012, 0.046);
            let axis = Vec2::from_angle(grain.next() * TAU) * width;
            let u = axis.extend(0.).xzy();
            let v = axis.perp().extend(0.).xzy() * 0.59;
            let peak = at + u * 0.19 + Vec3::Y * (width * 0.73);
            shape.face([at - u, at + v, peak], pigment);
            shape.face([at + v, at + u, peak], pigment * 1.3);
            shape.face([at + u, at - v, peak], pigment * 0.63);
            shape.face([at - v, at - u, peak], pigment * 0.78);
        }
    }
    (shape.finish(), scorch(site, map))
}

#[test]
fn marks_follow_the_slope_and_crops_leave_no_standing_corner() {
    use bevy::mesh::VertexAttributeValues;
    use empire_contracts::map::TerrainType;

    let mut field = MapDocument {
        format_version: 1,
        id: "bank".into(),
        name: String::new(),
        template_id: String::new(),
        seed: 1,
        width: 12,
        height: 12,
        elevation: vec![0; 144],
        terrain: vec![TerrainType::Grass; 144],
        player_starts: vec![],
        placements: vec![],
        bridges: None,
        territory: None,
        triggers: vec![],
    };
    field.elevation[72..].fill(1);
    for fabric in [Fabric::Field, Fabric::Canvas, Fabric::Timber, Fabric::Stone] {
        let lot = Footing {
            center: Vec3::new(6., 0., 6.),
            fabric,
            half: Vec2::new(1.5, 1.),
            rotation: Quat::from_rotation_y(FRAC_PI_2),
            ..crate::ruin::tests::cottage()
        };
        let (heap, stain) = build(lot, &field);
        for (mesh, soil) in [(heap, false), (stain, true)] {
            let Some(VertexAttributeValues::Float32x3(points)) = mesh.attribute(Mesh::ATTRIBUTE_POSITION) else {
                panic!("missing debris positions")
            };
            assert!(!points.is_empty());
            let mut top = 0f32;
            for &xyz in points {
                let p = Vec3::from(xyz);
                assert!(p.is_finite());
                let height = p.y - ground(&field, p).y;
                if soil {
                    assert!((height - 0.019).abs() < 1e-4)
                }
                top = top.max(height);
            }
            if !soil {
                match fabric {
                    Fabric::Field => assert!(top < 0.1),
                    Fabric::Canvas => assert!(top < 0.32),
                    _ => assert!(top > 0.32),
                }
            }
        }
    }
}
