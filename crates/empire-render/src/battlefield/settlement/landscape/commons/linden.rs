//! Pollarded shade trees rooted in the back corner of a closed plinth.
//! Carve the mass in three tiers, then break the lit silhouette with small
//! sprays. Only the woody core and the deep leafy fans cast shadows.
use super::{Lot, MeshBuilder, Neighbours, Paint, Paving, footing};
use bevy::prelude::*;

fn grain(seed: u32, n: u32) -> f32 {
    let h = seed ^ n.wrapping_mul(0x9e37_79b9);
    let h = (h ^ (h >> 16)).wrapping_mul(0x7feb_352d);
    ((h ^ (h >> 15)) >> 8) as f32 / 16777216.
}

fn lift(v: Vec2) -> Vec3 {
    Vec3::new(v.x, 0., v.y)
}

fn limb(mesh: &mut MeshBuilder, a: Vec3, b: Vec3, width: f32, taper: f32) {
    let axis = (b - a).normalize_or(Vec3::Y);
    let right = axis.any_orthonormal_vector();
    let along = right.cross(axis);
    let rust = Vec3::new(0.361, 0.24, 0.152);
    mesh.surface::<6>(2, true, None, |i, j| {
        let v = Vec2::from_angle(i as f32 * std::f32::consts::TAU / 6.);
        let r = if j == 0 { width } else { width * taper };
        let at = [a, b][j] + (right * v.x + along * v.y) * r;
        let patina = [0.82, 0.94, 0.73, 1.14, 0.91, 1.02][i];
        (at, rust * (patina + 0.07 * j as f32))
    });
}

struct Crown {
    seed: u32,
    dye: Vec3,
    flowers: u8,
}

impl Crown {
    fn tuft(&self, mesh: &mut MeshBuilder, at: Vec3, r: f32, tone: f32, n: u32) {
        let phase = grain(self.seed, n) * std::f32::consts::TAU;
        let green = self.dye * tone;
        // A concave underside nestles around the end of each branch.
        // Never rely on the cutout cards to provide the entire volume.
        for k in 0..8 {
            let v = lift(Vec2::from_angle(phase + k as f32 * 2.39996));
            let side = v.cross(Vec3::Y);
            let hue = grain(self.seed, n * 137 + k);
            let end = at + (v * (0.57 + 0.28 * hue) + Vec3::Y * (0.45 - 0.13 * k as f32)) * r;
            let knee = at.lerp(end, 0.62) + Vec3::Y * r * 0.19;
            let a = knee - side * r * 0.29;
            let b = knee + side * r * 0.29;
            let tip = end - Vec3::Y * r * 0.22;
            let base = at - Vec3::Y * r * 0.46;
            mesh.tri(base, b, a, green * (0.48 + 0.22 * hue));
            mesh.tri(a, b, end, green * (0.93 + 0.19 * hue));
            mesh.tri(a, end, tip, green * (0.77 + 0.14 * hue));
            let size = r * (0.49 + 0.14 * hue);
            if k.is_multiple_of(2) {
                let flower = if hue > 0.73 && k < 4 { self.flowers } else { 0 };
                mesh.leaves(
                    end,
                    Vec3::new(size, 0.92 * size, size),
                    phase + 2.1 * k as f32,
                    flower,
                    0.49 + 0.4 * tone + 0.18 * hue,
                );
            }
        }
        mesh.leaves(
            at + Vec3::Y * r * 0.34,
            Vec3::new(r, r * 0.71, r),
            phase,
            0,
            0.87 * tone,
        );
    }

    fn grow(&self, mesh: &mut MeshBuilder, root: Vec3, away: Vec3, size: f32) {
        let across = away.cross(Vec3::Y);
        let up = Vec3::Y * size;
        let fork = root + up * 1.06 + away * 0.11;
        let crook = root + up * 0.46 - across * 0.034;
        let heart = fork + up * 0.69 + away * (0.58 * size);
        limb(mesh, root, crook, 0.115 * size, 0.72);
        limb(mesh, crook, fork, 0.087 * size, 1.08);
        limb(mesh, fork, heart, 0.076 * size, 0.64);
        let roll = grain(self.seed, 138) * 0.6 - 0.3;
        // Uneven scaffold limbs, not radial spokes or a spherical crown.
        for (i, (u, v, h, r)) in [
            (-0.57, 0.17, 0.23, 0.43),
            (0.61, 0.23, 0.11, 0.43),
            (0.18, 0.59, 0.08, 0.40),
            (-0.39, 0.49, 0.65, 0.42),
            (0.39, 0.34, 0.58, 0.49),
            (0.03, -0.08, 0.44, 0.41),
            (0.05, 0.13, 0.94, 0.48),
        ]
        .into_iter()
        .enumerate()
        {
            let k = i as u32;
            let s = Vec2::from_angle(roll).rotate(Vec2::new(u, v));
            let tip = heart
                + (across * s.x + away * s.y) * size
                + up * (h + 0.13 * grain(self.seed, k + 22));
            let stem = if i < 3 { fork.lerp(heart, 0.35) } else { heart };
            let bend = stem.lerp(tip, 0.57) - up * 0.127;
            limb(mesh, stem, bend, 0.042 * size, 0.71);
            limb(mesh, bend, tip, 0.031 * size, 0.29);
            self.tuft(mesh, tip, r * size, 0.79 + h * 0.42, k + 47);
        }
    }
}

pub(super) fn plant(
    mesh: &mut MeshBuilder,
    paint: &Paint,
    (lots, fixed): Neighbours<'_>,
    lot: Lot,
    crowns: &mut Vec<Vec2>,
    small: bool,
) {
    if lot.plot.half.min_element() < 1.24 || lot.plot.paving == Paving::Caravan {
        return;
    }
    let address = (lot.centre * 1000.).round().as_ivec2();
    let seed = crate::houses::address(address.x, address.y);
    let size = if small { 0.76 } else { 0.99 } + grain(seed, 137) * 0.064;
    let Some(floor) = footing(paint, lot.centre) else {
        return;
    };
    let side = lot.front.perp();
    let mut flanks = [side, -side];
    // Prioritise a silhouette beside the gable, not behind its ridge.
    flanks.sort_by(|&a, &b| {
        let span = |v: Vec2| (v - lot.front).dot(Vec2::new(1., -1.)).abs();
        span(b).total_cmp(&span(a))
    });
    for flank in flanks {
        let away = (flank - lot.front).normalize();
        let root =
            lot.centre + flank * (lot.plot.half.x - 0.112) - lot.front * (lot.plot.half.y - 0.119);
        let crown = root + away * (0.11 + size * 0.79);
        let span = 1.17 * size;
        if crowns
            .iter()
            .any(|p| p.distance_squared(crown) < (span + 1.29).powi(2))
            || lots.iter().any(|other| {
                other.root != lot.root
                    && (other.touches(crown, span + 0.19)
                        || other.door().distance_squared(crown) < (span + 0.51).powi(2))
            })
            || fixed
                .iter()
                .any(|(p, r)| p.distance_squared(crown) < (span + r + 0.1).powi(2))
        {
            continue;
        }
        let clear = |q: Vec2| {
            if footing(paint, q).is_none_or(|h| (h - floor).abs() >= 0.15) {
                return false;
            }
            if lot.distance(q) < 0.14 {
                return true;
            }
            let lane = paint.texel(q);
            lane[1] < 75 && lane[3] < 21 && lane[0] < 160
        };
        if !clear(crown)
            || !(0..8).all(|i| {
                clear(crown + Vec2::from_angle(i as f32 * std::f32::consts::FRAC_PI_4) * span)
            })
        {
            continue;
        }
        let (dye, flowers) = match lot.plot.paving {
            Paving::Shore => (Vec3::new(0.32, 0.437, 0.225), 1),
            Paving::Lane => (Vec3::new(0.486, 0.531, 0.163), 3),
            Paving::Forum | Paving::Sand => (Vec3::new(0.432, 0.47, 0.264), 1),
            _ => (Vec3::new(0.439, 0.505, 0.16), 3),
        };
        Crown { seed, dye, flowers }.grow(
            mesh,
            lift(root) + Vec3::Y * (floor - 0.036),
            lift(away),
            size,
        );
        crowns.push(crown);
        return;
    }
}
