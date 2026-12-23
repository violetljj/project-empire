//! The quiet side of a working building. Relief on an existing plinth,
//! not a fresh obstacle on the approach. Reuse the fogged margin batch.
use super::super::ward::Fronts;
use super::{Lot, MeshBuilder, Neighbours, Paint};
use crate::battlefield::{deck_height, ground_height, is_water};
use bevy::prelude::*;
use empire_contracts::map::TerrainType;

const OAK: Vec3 = Vec3::new(0.42, 0.29, 0.195);
const HEMP: Vec3 = Vec3::new(0.59, 0.44, 0.26);
const STRAW: Vec3 = Vec3::new(0.74, 0.51, 0.226);

struct Rack {
    origin: Vec3,
    across: Vec3,
    out: Vec3,
    seed: u32,
}

fn grain(seed: u32, i: u32) -> f32 {
    let h = seed ^ i.wrapping_mul(0x713d_913b);
    let a = (h ^ h.rotate_left(11)).wrapping_mul(0x8172_6d4b);
    (a >> 8) as f32 / 16_777_216.
}

impl Rack {
    fn at(&self, x: f32, y: f32, z: f32) -> Vec3 {
        self.origin + self.across * x + Vec3::Y * y + self.out * z
    }

    // Tops catch the key light. The darker bottom course disappears
    // into the ground instead of hovering over the slope.
    fn plank(&self, mesh: &mut MeshBuilder, p: Vec3, size: Vec3, colour: Vec3) {
        let x = self.across * size.x;
        let z = self.out * size.z;
        let y = Vec3::Y * size.y;
        let [a, b, c, d] = [-x - z, -x + z, x + z, x - z].map(|v| p + v + y);
        mesh.quad(a, b, c, d, colour * 1.07);
        for (u, v, gain) in [(a, b, 0.85), (b, c, 1.), (c, d, 0.93)] {
            mesh.quad(u, u - y * 2., v - y * 2., v, colour * gain);
        }
    }

    // A course of short split logs, pale cut ends projecting various
    // distances past the bark. Uneven top row; uprights retain the load.
    fn wood(&self, mesh: &mut MeshBuilder, broad: bool) {
        let n = if broad { 9 } else { 6 };
        let span = n as f32 * 0.071;
        self.plank(
            mesh,
            self.at(0., 0.012, 0.),
            Vec3::new(span, 0.068, 0.155),
            OAK * 0.65,
        );
        for sign in [-1., 1.] {
            self.plank(
                mesh,
                self.at(sign * (span + 0.027), 0.22, 0.108),
                Vec3::new(0.042, 0.275, 0.042),
                OAK * 1.23,
            );
        }
        let rows = if broad { 4 } else { 3 };
        for j in 0..rows {
            let count = n - j;
            for i in 0..count {
                let id = i + 15 * j;
                let k = grain(self.seed, id);
                if j + 1 == rows && k < 0.30 {
                    continue;
                }
                let x = (i as f32 - (count - 1) as f32 * 0.5) * 0.142;
                let y = 0.132 + j as f32 * 0.119;
                let face = self.at(x, y, 0.134 + 0.081 * k);
                let depth = self.out * (0.324 + 0.081 * k);
                let radius = 0.073 + 0.008 * grain(self.seed, id + 80);
                let end = HEMP * (0.85 + 0.35 * grain(self.seed, id + 150));
                let ring = |v: f32| {
                    let t = v * std::f32::consts::FRAC_PI_3 + k;
                    (self.across * t.cos() + Vec3::Y * t.sin()) * radius
                };
                for edge in 0..6 {
                    let a = ring(edge as f32);
                    let b = ring((edge + 1) as f32);
                    mesh.tri(face, face + a * 0.84, face + b * 0.84, end);
                    mesh.quad(
                        face + a * 0.84,
                        face + a,
                        face + b,
                        face + b * 0.84,
                        OAK * 0.83,
                    );
                    if (a + b).y > 0. {
                        mesh.quad(
                            face + a,
                            face + a - depth,
                            face + b - depth,
                            face + b,
                            OAK * (0.78 + k * 0.34),
                        );
                    }
                }
            }
        }
    }

    // A stack of compressed linen bolts. The folded ends and two straps
    // read at a distance without competing with the coloured shop awnings.
    fn bundles(&self, mesh: &mut MeshBuilder) {
        for (i, x, y, w) in [
            (0, -0.265, 0.119, 0.29),
            (1, 0.306, 0.119, 0.254),
            (2, -0.091, 0.397, 0.26),
        ] {
            let u = grain(self.seed, i);
            let z = -0.057 + 0.094 * u;
            let colour = Vec3::new(0.74, 0.65, 0.49) * (0.82 + u * 0.23);
            self.plank(mesh, self.at(x, y, z), Vec3::new(w, 0.142, 0.172), colour);
            for side in [-1., 1.] {
                self.plank(
                    mesh,
                    self.at(x + side * w * 0.59, y, z),
                    Vec3::new(0.019, 0.149, 0.182),
                    OAK * 1.06,
                );
            }
            let edge = self.at(x, y, z + 0.176);
            mesh.tri(
                edge - self.across * w,
                edge + self.across * w,
                edge - Vec3::Y * 0.089,
                colour * 0.87,
            );
        }
    }

    // Cut ears gathered into three leaning fans with a dark binding.
    // The field itself remains open: no fence across a walkable crop.
    fn sheaves(&self, mesh: &mut MeshBuilder) {
        for (i, x) in [-0.31, 0., 0.30].into_iter().enumerate() {
            let k = grain(self.seed, i as u32);
            let base = self.at(x, -0.042, k * 0.16 - 0.04);
            let h = 0.34 + 0.17 * k;
            let offset = Vec3::Y * h - self.across * (x * 0.37) + self.out * (0.13 * k - 0.08);
            let section = |n: u32, y: f32, r: f32| {
                let a = n as f32 * std::f32::consts::FRAC_PI_4;
                base + offset * y + (self.across * a.cos() + self.out * a.sin()) * r
            };
            for j in 0..8 {
                let c = STRAW * (0.76 + 0.26 * grain(self.seed, j + i as u32 * 10));
                let low = section(j, 0., 0.18);
                let high = section(j, 0.54, 0.079);
                let tie = section(j, 0.63, 0.079);
                let end = |n| {
                    let u = grain(self.seed, (n % 8) + i as u32 * 11 + 40);
                    section(n, 0.82 + 0.20 * u, 0.105 + 0.032 * u)
                };
                let ear = end(j);
                let tip = base + offset * (0.96 + 0.12 * grain(self.seed, i as u32 + 29));
                mesh.quad(
                    low,
                    high,
                    section(j + 1, 0.54, 0.079),
                    section(j + 1, 0., 0.18),
                    c * 0.84,
                );
                mesh.quad(
                    high,
                    tie,
                    section(j + 1, 0.63, 0.079),
                    section(j + 1, 0.54, 0.079),
                    OAK,
                );
                mesh.quad(tie, ear, end(j + 1), section(j + 1, 0.63, 0.079), c);
                mesh.tri(ear, tip, end(j + 1), c * 1.08);
                // Fan out the ragged heads above the cord. Hide the
                // regular silhouette of the core with a few loose stalks.
                let u = grain(self.seed, j + i as u32 * 17 + 92);
                let awn = section(j, 1.04 + 0.21 * u, 0.127 + 0.075 * u);
                mesh.tri(tie, awn, ear.lerp(end(j + 1), 0.36), c * 1.18);
                let split = section(j, 0.79 + 0.27 * u, 0.185);
                mesh.tri(tie, split, section(j + 1, 0.68, 0.092), c * 0.94);
                mesh.tri(high, low, section(j, 0.03, 0.224 + 0.05 * u), c * 0.73);
            }
        }
    }
}

// Survey both ends of the narrow apron, with a full lane of clearance
// to the next building. The mask already includes parked carts and rails.
fn fits(lot: Lot, paint: &Paint, (lots, fixed): Neighbours<'_>, rack: &Rack, width: f32) -> bool {
    let map = paint.map;
    for x in [-width, -width * 0.5, 0., width * 0.5, width] {
        let p = rack.at(x, 0., 0.23).xz();
        if p.min_element() < 0.1 || p.x + 0.1 >= map.width as f32 || p.y + 0.1 >= map.height as f32
        {
            return false;
        }
        let terrain = map.terrain[p.y as usize * map.width as usize + p.x as usize];
        if is_water(terrain)
            || terrain == TerrainType::Dirt
            || deck_height(map, p.x, p.y).is_some()
            || (ground_height(map, p.x, p.y) - rack.origin.y).abs() > 0.042
        {
            return false;
        }
        let mask = paint.texel(p);
        if mask[0] > 183 || mask[1] > 90 || mask[3] > 18 || mask[2] > 151 {
            return false;
        }
        if lots
            .iter()
            .any(|other| other.root != lot.root && other.touches(p, 1.04))
            || fixed
                .iter()
                .any(|&(centre, r)| p.distance_squared(centre) < (r + 0.2).powi(2))
        {
            return false;
        }
    }
    true
}

fn place(lot: Lot, paint: &Paint, neighbours: Neighbours<'_>, shop: bool) -> Option<Rack> {
    if !lot.complete || lot.plot.through() {
        return None;
    }
    let role = lot.plot.role();
    let at = (lot.centre * 1000.).round().as_ivec2();
    let seed = crate::houses::address(at.x, at.y);
    let width = match role {
        "town_center" => 0.73,
        "house" if grain(seed, 6) < 0.58 => 0.53,
        "market" | "guild_hall" => 0.58,
        "farm" if grain(seed, 8) < 0.63 => 0.54,
        _ => return None,
    };
    // A ward's right bay is already an orchard or work counter. Occupied
    // sides and older freestanding cargo get only a rear wall candidate.
    let side = lot.front.perp();
    let mut edges = [side, -side, -lot.front];
    if grain(seed, 5) < 0.38 {
        edges.swap(0, 1);
    }
    for normal in edges {
        let back = normal == -lot.front;
        if (!back && (shop || (!lot.plot.street() && !lot.plot.field())))
            || (lot.plot.ward && role != "town_center" && normal == -side)
            || (role == "town_center" && normal == side)
            || (lot.plot.field() && back)
        {
            continue;
        }
        let tangent = -normal.perp();
        let size = if back {
            lot.plot.half
        } else {
            lot.plot.half.yx()
        };
        let along = (grain(seed, 31) - 0.5) * (size.x - width) * 0.93;
        let towards = if back {
            0.
        } else {
            -lot.front.dot(tangent) * 0.28
        };
        let depth = if lot.plot.field() { 0.109 } else { 0.041 };
        let p =
            lot.centre + normal * (size.y + depth) + tangent * (along + towards * (size.x - width));
        let lift = |v: Vec2| Vec3::new(v.x, 0., v.y);
        let rack = Rack {
            origin: lift(p) + Vec3::Y * ground_height(paint.map, p.x, p.y),
            out: lift(normal),
            across: lift(tangent),
            seed,
        };
        if fits(lot, paint, neighbours, &rack, width) {
            return Some(rack);
        }
    }
    None
}

pub(super) fn dress(
    mesh: &mut MeshBuilder,
    paint: &Paint,
    neighbours: Neighbours<'_>,
    shops: &Fronts,
) {
    for &lot in neighbours.0 {
        if let Some(rack) = place(lot, paint, neighbours, shops.occupied(lot.root)) {
            match lot.plot.role() {
                "farm" => rack.sheaves(mesh),
                "guild_hall" | "market" => rack.bundles(mesh),
                _ => rack.wood(mesh, lot.plot.civic()),
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::super::super::{Plot, blank, tests::valley};
    use super::*;

    #[test]
    fn stores_leave_when_the_wall_or_the_access_strip_is_lost() {
        let map = valley();
        let mut hall = Plot::new("town_center", 0, 1, 2.);
        hall.ward = true;
        let pose = Transform::from_xyz(8., 0., 6.).with_rotation(Quat::from_rotation_y(0.47));
        let lot = Lot::new(Entity::PLACEHOLDER, &hall, &pose, true);
        let mut image = blank(&map);
        let paint = Paint {
            pixels: image.data.as_mut().unwrap(),
            map: &map,
            cache: None,
        };
        let rack = place(lot, &paint, (&[lot], &[]), false).unwrap();
        let mut mesh = MeshBuilder::default();
        rack.wood(&mut mesh, true);
        assert!(!mesh.points.is_empty());
        assert!(
            mesh.points
                .iter()
                .all(|p| lot.local(Vec3::from_array(*p).xz()).y < 1.9)
        );
        assert!(
            place(
                Lot {
                    complete: false,
                    ..lot
                },
                &paint,
                (&[lot], &[]),
                false
            )
            .is_none()
        );
        for alpha in paint.pixels.iter_mut().skip(3).step_by(4) {
            *alpha = 91;
        }
        assert!(place(lot, &paint, (&[lot], &[]), false).is_none());
    }
}
