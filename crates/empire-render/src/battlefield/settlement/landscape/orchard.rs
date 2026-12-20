//! Gardens replace an unused wash yard; they never add a second frontage.
//! A pear can lean over a quiet corner, but its bole stays in the closed plot.
use super::{Lot, MeshBuilder, Neighbours, Paint};
use crate::battlefield::{deck_height, ground_height, is_water};
use bevy::prelude::*;

#[derive(Clone, Copy, Debug, PartialEq)]
pub(super) enum Bed {
    Herbs,
    Pear(Vec2),
}

fn seed(lot: Lot) -> u32 {
    let at = (lot.centre * 1000.).round().as_uvec2();
    at.x.wrapping_mul(0x9e37_79b9) ^ at.y.wrapping_mul(0xb529_7a4d)
}

fn sample(seed: u32, i: u32) -> f32 {
    let n = seed.wrapping_add(i.wrapping_mul(0x85eb_ca6b));
    let h = (n ^ (n >> 13)).wrapping_mul(0x68e3_1da4);
    (h >> 8) as f32 / 16_777_216.
}

fn world(lot: Lot, local: Vec2) -> Vec2 {
    lot.centre - lot.front.perp() * local.x - lot.front * local.y
}

// Crown envelope including loose tufts. Reject clear-looking pockets over
// streets, water or a doorstep, even if the centre sample happened to pass.
fn room(lot: Lot, paint: &Paint, (lots, fixed): Neighbours<'_>, p: Vec2) -> bool {
    let map = paint.map;
    let level = ground_height(map, lot.centre.x, lot.centre.y);
    for i in 0..=8 {
        let q = if i == 8 {
            p
        } else {
            p + Vec2::from_angle(i as f32 * std::f32::consts::FRAC_PI_4) * 0.69
        };
        if q.min_element() < 0.1
            || q.x + 0.1 >= map.width as f32
            || q.y + 0.1 >= map.height as f32
            || is_water(map.terrain[q.y as usize * map.width as usize + q.x as usize])
            || (ground_height(map, q.x, q.y) - level).abs() > 0.16
            || deck_height(map, q.x, q.y).is_some()
        {
            return false;
        }
        let street = paint.texel(q);
        if street[0] > 167 || street[1] > 83 || street[3] > 12 {
            return false;
        }
    }
    !lots
        .iter()
        .any(|l| l.root != lot.root && (l.touches(p, 0.72) || l.door().distance_squared(p) < 1.05))
        && !fixed
            .iter()
            .any(|&(c, r)| c.distance_squared(p) < (r + 0.83).powi(2))
}

pub(super) fn plan(
    lot: Lot,
    paint: &Paint,
    neighbours: Neighbours<'_>,
    crowns: &mut Vec<Vec2>,
) -> Option<Bed> {
    if lot.plot.role != "house" || !lot.complete || !lot.plot.ward {
        return None;
    }
    // Neighbourhood variation plus individual taste. Leave the rest as
    // working yards. The choice survives a change in construction order.
    let s = seed(lot);
    let grove = lot.centre.dot(Vec2::new(0.39, 0.64)).sin();
    let score = sample(s, 1) + 0.14 * grove;
    if score < 0.24 {
        return None;
    }
    if score > 0.40 {
        let mut bends = [Vec2::new(1.32, 1.30), Vec2::new(1.59, 0.93)];
        if sample(s, 5) < 0.41 {
            bends.reverse();
        }
        for bend in bends {
            let p = world(lot, bend);
            if crowns.iter().any(|q| q.distance_squared(p) < 2.45)
                || !room(lot, paint, neighbours, p)
            {
                continue;
            }
            crowns.push(p);
            return Some(Bed::Pear(bend));
        }
    }
    Some(Bed::Herbs)
}

const BARK: Vec3 = Vec3::new(81. / 255., 62. / 255., 42. / 255.);
const LEAF: Vec3 = Vec3::new(0.245, 0.324, 0.174);
const PEAR: Vec3 = Vec3::new(0.342, 0.392, 0.176);

struct Garden<'a> {
    mesh: &'a mut MeshBuilder,
    foot: Vec3,
    side: Vec3,
    back: Vec3,
    seed: u32,
}

impl Garden<'_> {
    fn at(&self, q: Vec2, height: f32) -> Vec3 {
        self.foot + self.side * q.x + self.back * q.y + Vec3::Y * height
    }

    fn twig(&mut self, a: Vec3, b: Vec3, r: f32) {
        let edge = |n: usize| {
            let v = Vec2::from_angle((n % 3) as f32 * std::f32::consts::TAU / 3.);
            (self.side * v.x + self.back * v.y) * r
        };
        for i in 0..3 {
            let (u, v) = (edge(i), edge(i + 1));
            self.mesh.quad(
                a + u,
                a + v,
                b + v * 0.63,
                b + u * 0.63,
                BARK * (0.77 + 0.17 * i as f32),
            );
        }
    }

    // Scatter actual leaf sprays around an open, dark centre. Seedlings
    // keep their thin, broken outlines even when the bank is in full sun.
    fn tuft(&mut self, c: Vec3, size: Vec3, dye: Vec3, n: u32) {
        let angle = sample(self.seed, n) * 6.;
        let flower = sample(self.seed, n + 53);
        let variant = if n <= 5 && flower > 0.51 {
            if n == 5 { 3 } else { 2 }
        } else if n >= 17 && flower > 0.81 {
            1
        } else {
            0
        };
        // Planting strips run along the side wall irrespective of which
        // direction the house was turned to meet the lane.
        let extents = self.side.abs() * size.x + self.back.abs() * size.z + Vec3::Y * size.y;
        self.mesh
            .leaves(c, extents, angle, variant, 0.77 + 0.23 * flower);
        for i in 0..5 {
            let v = Vec2::from_angle(angle + i as f32 * 2.4);
            let twig = self.side * v.x * size.x + self.back * v.y * size.z;
            let tip =
                c + twig * 0.53 + Vec3::Y * size.y * (sample(self.seed, n * 17 + i) * 0.89 - 0.26);
            let mid = c.lerp(tip, 0.43) - Vec3::Y * size.y * 0.05;
            let wing = (self.side * v.y * size.x - self.back * v.x * size.z) * 0.21;
            self.mesh.tri(
                c - Vec3::Y * size.y * 0.68,
                mid + wing,
                mid - wing,
                dye * 0.79,
            );
            self.mesh.tri(mid - wing, mid + wing, tip, dye);
        }
    }

    // Discontinuous sprays on the outermost branches; never tint the
    // complete crown with the petal colour.
    fn blossom(&mut self, c: Vec3, n: u32) {
        let dye = Vec3::new(0.595, 0.54, 0.361);
        for i in 0..4 {
            let v = Vec2::from_angle(n as f32 + i as f32 * 2.4);
            let axis = self.side * v.x + self.back * v.y;
            let spread = axis.cross(Vec3::Y) * 0.031;
            let tip = c
                + axis * (0.045 + 0.045 * sample(self.seed, n + i))
                + Vec3::Y * (0.027 * i as f32);
            self.mesh.tri(
                c - Vec3::Y * 0.023,
                tip - spread,
                tip + spread,
                dye * (0.84 + 0.05 * i as f32),
            );
        }
    }

    fn pear(&mut self, bend: Vec2) {
        let root = self.at(Vec2::new(0.827, 0.791), -0.024);
        let crook = self.at(Vec2::new(0.789, 0.645), 0.63);
        let elbow = self.at(Vec2::new(0.904, 0.864), 1.25);
        self.twig(root, crook, 0.119);
        self.twig(crook, elbow, 0.089);
        // Side shoot fills the gap between the herb bed and the main fork.
        let spur = self.at(Vec2::new(0.794, 0.281), 0.876);
        self.twig(crook, spur, 0.049);
        self.tuft(spur, Vec3::new(0.163, 0.283, 0.31), LEAF, 60);
        self.tuft(crook, Vec3::new(0.165, 0.237, 0.24), PEAR, 61);
        let base = Vec2::new(0.904, 0.864);
        let fork = self.at(base.lerp(bend, 0.48), 1.51);
        self.twig(elbow, fork, 0.062);
        let hue = LEAF.lerp(PEAR, sample(self.seed, 44));
        let rise = 1.79 + sample(self.seed, 77) * 0.18;
        let turn = sample(self.seed, 46) * 6.;
        self.tuft(
            self.at(bend, rise - 0.024),
            Vec3::new(0.525, 0.39, 0.51),
            LEAF * 0.85,
            9,
        );
        // Offset low lateral limbs and a higher leader rather than a ring
        // of identical tufts. Their combined envelope is under 0.70 tiles.
        for i in 0..7 {
            let v = Vec2::from_angle(turn + i as f32 * 2.4);
            let level = [0.03, 0.14, -0.06, 0.24, 0.37, 0.35, 0.51][i as usize];
            let spread = if i < 4 {
                0.333
            } else if i < 6 {
                0.209
            } else {
                0.061
            };
            let c = self.at(bend + v * spread, rise + level);
            if i < 4 {
                self.twig(fork, c, 0.038);
            }
            let size = 0.294 + sample(self.seed, i + 78) * 0.052;
            self.tuft(
                c,
                Vec3::new(size, 0.31, size * 0.94),
                hue * (0.94 + 0.048 * i as f32),
                17 + i,
            );
            if matches!(i, 1 | 3 | 6) {
                self.blossom(
                    c + (self.side * v.x + self.back * v.y) * 0.177 + Vec3::Y * 0.126,
                    113 + i,
                );
            }
        }
    }
}

impl Bed {
    pub(super) fn plant(self, lot: Lot, paint: &Paint, mesh: &mut MeshBuilder) {
        let p = lot.centre;
        let v = |d: Vec2| Vec3::new(d.x, 0., d.y);
        let mut garden = Garden {
            mesh,
            foot: Vec3::new(p.x, ground_height(paint.map, p.x, p.y) + 0.046, p.y),
            side: v(-lot.front.perp()),
            back: v(-lot.front),
            seed: seed(lot),
        };
        // ford_lots.shop_plinth leaves x=.583..992. Keep the entire bed
        // inside that recess. Rise toward the rear, never across the door.
        let soil = |x, z| garden.at(Vec2::new(x, z), 0.027);
        let (a, b, c, d) = (
            soil(0.623, -0.73),
            soil(0.955, -0.73),
            soil(0.955, 0.925),
            soil(0.623, 0.925),
        );
        garden.mesh.quad(a, b, c, d, BARK * 0.67);
        let count = if self == Self::Herbs { 6 } else { 4 };
        for i in 0..count {
            let z = -0.59 + i as f32 * 0.25;
            let h = 0.16 + 0.126 * sample(garden.seed, 18 + i) + i as f32 * 0.042;
            let c = garden.at(Vec2::new(0.79, z), h * 0.69);
            garden.tuft(
                c,
                Vec3::new(0.16, h, 0.24),
                LEAF.lerp(PEAR, sample(garden.seed, 9 + i)),
                i,
            );
            if i == 1 || i == 2 || i == 5 {
                garden.blossom(c + Vec3::Y * (0.64 * h), 33 + i);
            }
        }
        if let Self::Pear(bend) = self {
            garden.pear(bend);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::super::super::{Plot, blank, tests::valley};
    use super::*;
    use bevy::prelude::{Entity, Transform};
    use empire_contracts::map::TerrainType;

    #[test]
    fn a_crown_needs_clear_space_and_leaves_the_lane_walkable() {
        let map = valley();
        let mut plot = Plot::new("house", 0, 1, 1.);
        plot.ward = true;
        let at = Transform::from_xyz(6., 0., 6.);
        let home = Lot::new(Entity::PLACEHOLDER, &plot, &at, true);
        let mut mask = blank(&map);
        let paint = Paint {
            cache: None,
            map: &map,
            pixels: mask.data.as_mut().unwrap(),
        };
        let bend = Vec2::new(1.32, 1.30);
        let p = world(home, bend);
        assert!(room(home, &paint, (&[home], &[]), p));
        assert!(!room(home, &paint, (&[home], &[(p, 0.4)]), p));
        let site = Lot::new(
            Entity::from_raw_u32(7).unwrap(),
            &plot,
            &Transform::from_xyz(8.25, 0., 3.75),
            false,
        );
        assert!(!room(home, &paint, (&[home, site], &[]), p));
        let replan = |lot, lots: &[Lot<'_>]| plan(lot, &paint, (lots, &[]), &mut Vec::new());
        let initial = replan(home, &[home]);
        assert!(matches!(initial, Some(Bed::Pear(_))));
        assert_eq!(replan(home, &[home, site]), Some(Bed::Herbs));
        let turned = Lot {
            front: -home.front,
            ..home
        };
        assert_eq!(replan(turned, &[turned, site]), initial);
        assert_eq!(replan(home, &[home]), initial);
        let mut mesh = MeshBuilder::default();
        Bed::Pear(bend).plant(home, &paint, &mut mesh);
        assert!(mesh.len() <= 330);
        for &[x, h, z] in &mesh.points {
            if h < 1.28 {
                assert!((0.59..0.99).contains(&(x - 6.)));
                assert!((z - 6.).abs() < 0.98);
            }
        }
        let mut paint = paint;
        paint.lane(p - Vec2::Y, p + Vec2::Y, true);
        assert!(!room(home, &paint, (&[home], &[]), p));
        let mut coast = valley();
        coast.terrain[p.y as usize * 16 + p.x as usize] = TerrainType::ShallowWater;
        paint.pixels.fill(0);
        let wet = Paint {
            map: &coast,
            ..paint
        };
        assert!(!room(home, &wet, (&[home], &[]), p));
    }
}
