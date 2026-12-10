//! A carpenter's yard in lifts. The finished building is still its own model, cut at
//! the actual work height. Stock dwindles as the working platform moves upward.
//! One static mesh per footprint/lift combination; no per-plank entities or updates.
use bevy::asset::RenderAssetUsages;
use bevy::mesh::{Indices, PrimitiveTopology};
use bevy::prelude::*;

// Linear albedos: aged chestnut uprights, freshly split boards and warm limestone.
const OAK: Vec3 = Vec3::new(0.190, 0.084, 0.035);
const BOARD: Vec3 = Vec3::new(0.405, 0.226, 0.096);
const ROPE: Vec3 = Vec3::new(0.49, 0.347, 0.172);
const SLATE: Vec3 = Vec3::new(0.218, 0.209, 0.192);
const STONE: Vec3 = Vec3::new(0.409, 0.345, 0.255);
const RISE: f32 = 0.76;

#[derive(Clone, Copy, Debug, Eq, PartialEq, Ord, PartialOrd)]
pub(crate) struct Lift {
    eighths: u16,
    levels: u8,
    finishing: bool,
}

impl Lift {
    pub(super) fn at(half: f32, height: f32, progress: f32) -> Self {
        // Quantise the reusable frame, never the building. A roof or spire does not
        // require an entire extra storey of staging.
        let limit = (height * 0.78 / RISE).round().clamp(1.0, 7.0);
        Self {
            eighths: (half * 8.0).round().max(4.0) as u16,
            levels: (limit * ((progress - 0.14) / 0.68).clamp(0.0, 1.0)).ceil() as u8,
            finishing: progress > 0.9,
        }
    }

    pub(super) fn mesh(self) -> Mesh {
        let mut yard = Yard::default();
        let r = self.eighths as f32 / 8.0 + 0.045;
        let bays = (1.58 * r).round().clamp(1.0, 5.0) as usize;
        let deck = RISE * self.levels as f32;
        // Rotate the same joinery round the footprint. Two adjacent work fronts
        // carry decks; the others are open so the house still reads from above.
        for (face, outward) in [Vec3::Z, Vec3::X, Vec3::NEG_Z, Vec3::NEG_X].into_iter().enumerate() {
            let across = Vec3::Y.cross(outward);
            let at = |x: f32, y: f32, out: f32| outward * (r + out) + across * x + Vec3::Y * y;
            let width = 2.0 * r / bays as f32;
            let gallery = face < 2 && self.levels != 0;
            for bay in 0..bays {
                let a = -r + width * bay as f32;
                let b = a + width;
                let post = at(a, 0.0, 0.0);
                let corner = face == 2 && bay == 0 && self.levels != 0;
                let top = if gallery || corner { deck + 0.32 } else { deck + 0.15 };
                let height = top + 0.03 * ((bay + face) % 3) as f32;
                yard.beam(post, post + Vec3::Y * height, 0.079, OAK);
                yard.block(post + Vec3::Y * 0.052, 0.16, 0.104, 0.16, SLATE);
                for level in 0..self.levels {
                    let low = level as f32 * RISE + 0.07;
                    let high = (level + 1) as f32 * RISE - 0.046;
                    let (left, right) =
                        if (level as usize + bay + face).is_multiple_of(2) { (low, high) } else { (high, low) };
                    yard.beam(at(a, left, 0.038), at(b, right, 0.038), 0.045, OAK * 1.26);
                    yard.beam(at(a - 0.036, high, -0.015), at(b + 0.036, high, -0.015), 0.065, BOARD * 0.76);
                }
                if gallery {
                    yard.beam(at(a, deck - 0.32, 0.0), at(a, deck - 0.05, 0.25), 0.048, OAK);
                    yard.beam(at(a, deck - 0.045, -0.1), at(a, deck - 0.045, 0.30), 0.071, OAK);
                    // A pair of rope lashings with exposed timber between them.
                    for y in [deck - 0.13, deck - 0.092] {
                        yard.block(at(a, y, 0.0), 0.112, 0.026, 0.112, ROPE);
                    }
                }
            }
            if gallery {
                for j in 0..3 {
                    let d = 0.011 + 0.108 * j as f32;
                    let trim = 0.028 * j as f32;
                    yard.board(
                        at(-r - 0.05 + trim, deck, d),
                        at(r + 0.058 - trim, deck, d),
                        0.10,
                        0.044,
                        BOARD * (0.87 + 0.11 * j as f32),
                    );
                }
                yard.beam(at(-r, deck + 0.24, 0.0), at(r, deck + 0.24, 0.0), 0.038, BOARD);
                yard.beam(at(r, deck - 0.045, -0.1), at(r, deck - 0.045, 0.30), 0.071, OAK);
            } else if self.levels == 0 {
                // Low marking rails and the first staggered courses, broken at the entrance.
                yard.beam(at(-r, 0.135, 0.0), at(r, 0.135, 0.0), 0.046, BOARD);
                let blocks = (r * 6.0).ceil() as i32;
                let step = 2.0 * (r - 0.05) / blocks as f32;
                for i in 0..blocks {
                    let x = -r + 0.05 + step * (i as f32 + 0.5);
                    if face == 0 && x.abs() < 0.31 {
                        continue;
                    }
                    let shade = 0.66 + 0.1 * ((i + face as i32) % 4) as f32;
                    yard.board(
                        at(x - step * 0.48, 0.09, -0.14),
                        at(x + step * 0.48, 0.09, -0.14),
                        0.205,
                        0.18,
                        STONE * shade,
                    );
                    if i < blocks / 2 - 1 {
                        yard.board(
                            at(x + 0.005, 0.245, -0.14),
                            at(x + step - 0.005, 0.245, -0.14),
                            0.18,
                            0.134,
                            STONE * (1.52 - shade),
                        );
                    }
                }
            }
        }
        if self.levels > 0 {
            yard.ladder(r, deck);
        }
        if !self.finishing {
            yard.stores(r, self.levels);
            if r >= 1.0 && self.levels > 0 {
                yard.hoist(r, deck);
            }
        }
        yard.finish()
    }
}

#[derive(Default)]
struct Yard {
    positions: Vec<[f32; 3]>,
    normals: Vec<[f32; 3]>,
    colours: Vec<[f32; 4]>,
    indices: Vec<u32>,
}

impl Yard {
    fn stores(&mut self, r: f32, levels: u8) {
        // Two bearers keep the split planks off the soil; shorter offcuts sit on top.
        let centre = Vec3::new(r * 0.43, 0.0, r + 0.176);
        let length = (0.87 * r).min(1.28);
        for side in [-1.0, 1.0] {
            self.block(centre + Vec3::new(side * length * 0.30, 0.032, 0.0), 0.08, 0.064, 0.35, OAK);
        }
        for layer in 0..(4 - levels.min(2)) {
            let d = layer as f32;
            let at = centre + Vec3::new(0.016 * d, 0.104 + 0.078 * d, 0.0);
            self.block(at, length * (1.0 - 0.061 * d), 0.072, 0.226, BOARD * (0.73 + 0.113 * d));
        }
        // A loose stack of dressed blocks, separate from the building's cut face.
        for layer in 0..3 {
            for item in 0..(3 - layer) {
                let z = (item as f32 + 0.5 * layer as f32 - 1.0) * 0.237;
                let at = Vec3::new(r + 0.18, 0.065 + 0.13 * layer as f32, z + 0.25 * r);
                self.block(at, 0.278, 0.13, 0.22, STONE * (0.72 + 0.11 * (layer + item) as f32));
            }
        }
    }

    fn ladder(&mut self, r: f32, deck: f32) {
        let foot = Vec3::new(-0.42 * r, 0.018, r + 0.43 + 0.052 * deck);
        let top = Vec3::new(foot.x, deck + 0.165, r + 0.211);
        let side = Vec3::X * 0.132;
        for dx in [-side, side] {
            self.beam(foot + dx, top + dx, 0.041, BOARD);
        }
        let rungs = (deck / 0.156).round() as usize;
        for rung in 1..=rungs {
            let at = foot.lerp(top, rung as f32 / (rungs + 1) as f32);
            self.beam(at - side, at + side, 0.032, BOARD * 0.78);
        }
    }

    fn hoist(&mut self, r: f32, deck: f32) {
        // A corner derrick, its rope slung under a raised stone. Offset the hook
        // outward so the line clears both the gallery and the mason's stack.
        let base = Vec3::new(r, 0.0, r);
        let head = base + Vec3::Y * (deck + 0.87);
        let reach = Vec3::new(0.52, 0.0, 0.47);
        let hook = head + reach;
        self.beam(base, head + Vec3::Y * 0.10, 0.101, OAK);
        self.beam(head - reach * 0.34, hook + reach * 0.10, 0.078, BOARD);
        self.beam(head - Vec3::Y * 0.49, head + reach * 0.60, 0.067, OAK);
        for drop in [-0.078, 0.069] {
            self.block(head + Vec3::Y * drop, 0.128, 0.04, 0.128, ROPE);
        }
        let knot = hook - Vec3::Y * 0.58;
        self.beam(hook, knot, 0.022, ROPE);
        for dx in [-0.14, 0.14] {
            self.beam(knot, knot + Vec3::new(dx, -0.22, 0.0), 0.019, ROPE);
        }
        self.block(knot - Vec3::Y * 0.258, 0.32, 0.13, 0.19, STONE);
    }

    fn block(&mut self, at: Vec3, width: f32, height: f32, depth: f32, colour: Vec3) {
        let side = Vec3::X * (width * 0.5);
        self.board(at - side, at + side, depth, height, colour);
    }

    fn beam(&mut self, a: Vec3, b: Vec3, size: f32, colour: Vec3) {
        self.board(a, b, size, size, colour);
    }

    // Hand-hewn octagonal section on structural timbers; small rails stay rectangular.
    // End grain and edges catch different values, with baked occlusion at the foot.
    fn board(&mut self, a: Vec3, b: Vec3, width: f32, height: f32, colour: Vec3) {
        let axis = (b - a).normalize();
        let cross = if axis.y.abs() > 0.999 { Vec3::X } else { Vec3::Y.cross(axis).normalize() };
        let up = axis.cross(cross);
        let broad =
            [(-0.74, -1.0), (0.74, -1.0), (1.0, -0.74), (1.0, 0.74), (0.74, 1.0), (-0.74, 1.0), (-1.0, 0.74), (-1.0, -0.74)];
        let narrow = [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)];
        let profile: &[(f32, f32)] = if height.min(width) > 0.06 { &broad } else { &narrow };
        let section = |i: usize| {
            let (u, v) = profile[i];
            (cross * (u * width) + up * (v * height)) * 0.5
        };
        let n = profile.len();
        for i in 0..n {
            let from = section(i);
            let to = section((i + 1) % n);
            let normal = (to - from).cross(axis).normalize();
            let bevel = if n == 8 && i % 2 == 1 { 1.18 } else { 1.0 };
            let start = self.positions.len() as u32;
            for point in [a + from, a + to, b + to, b + from] {
                self.vertex(point, normal, colour * bevel);
            }
            self.indices.extend([0, 1, 2, 0, 2, 3].map(|j| start + j));
        }
        for (centre, normal, reverse) in [(a, -axis, true), (b, axis, false)] {
            let start = self.positions.len() as u32;
            for i in 0..n {
                let j = if reverse { n - 1 - i } else { i };
                self.vertex(centre + section(j), normal, colour * 0.77);
            }
            for i in 1..n as u32 - 1 {
                self.indices.extend([start, start + i, start + i + 1]);
            }
        }
    }

    fn vertex(&mut self, p: Vec3, normal: Vec3, colour: Vec3) {
        let occlusion = 0.63 + 0.37 * (p.y / 0.36).clamp(0.0, 1.0);
        self.positions.push(p.to_array());
        self.normals.push(normal.to_array());
        self.colours.push((colour * occlusion).extend(1.0).to_array());
    }

    fn finish(self) -> Mesh {
        Mesh::new(PrimitiveTopology::TriangleList, RenderAssetUsages::RENDER_WORLD)
            .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, self.positions)
            .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, self.normals)
            .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, self.colours)
            .with_inserted_indices(Indices::U32(self.indices))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use bevy::camera::primitives::MeshAabb;

    #[test]
    fn staging_rises_in_lifts_then_loses_the_derrick() {
        let at = |progress| Lift::at(1.5, 3.2, progress);
        let top = |progress| {
            let bounds = at(progress).mesh().get_aabb().unwrap();
            assert!((bounds.center.y - bounds.half_extents.y).abs() < 0.01);
            bounds.center.y + bounds.half_extents.y
        };
        assert_eq!(at(0.30), at(0.31));
        assert!(top(0.0) < top(0.3));
        assert!(top(0.3) < top(0.85));
        assert!(top(0.85) > top(0.95));
    }
}
