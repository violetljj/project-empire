//! A carpenter's yard in lifts. The finished building is still its own model, cut at
//! the actual work height. Stock dwindles as the working platform moves upward.
//! One static mesh per footprint/lift combination; only assembled bents and
//! the suspended stone move independently (rig.rs), never individual planks.
use bevy::asset::RenderAssetUsages;
use bevy::mesh::{Indices, PrimitiveTopology};
use bevy::prelude::*;
use super::Plot;

pub(super) mod rig;

// Linear albedos: aged chestnut uprights, freshly split boards and warm limestone.
const OAK: Vec3 = Vec3::new(0.190, 0.084, 0.035);
const BOARD: Vec3 = Vec3::new(0.405, 0.226, 0.096);
const ROPE: Vec3 = Vec3::new(0.49, 0.347, 0.172);
const SLATE: Vec3 = Vec3::new(0.218, 0.209, 0.192);
const STONE: Vec3 = Vec3::new(0.409, 0.345, 0.255);
const RISE: f32 = 0.76;
const JIB: Vec3 = Vec3::new(0.52, 0., 0.47);

#[derive(Clone, Copy, Debug, Eq, PartialEq, Ord, PartialOrd)]
enum Layout {
    Solid,
    Field,
    Arcade,
    Camp,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Ord, PartialOrd)]
pub(crate) struct Lift {
    eighths: u16,
    levels: u8,
    finishing: bool,
    layout: Layout,
}

impl Lift {
    pub(super) fn at(half: f32, height: f32, progress: f32, plot: &Plot) -> Self {
        // Quantise the reusable frame, never the building. A roof or spire does not
        // require an entire extra storey of staging.
        let limit = (height * 0.78 / RISE).round().clamp(1.0, 7.0);
        let layout = if plot.field() { Layout::Field } else if plot.through() { Layout::Arcade } else { Layout::Solid };
        // Unlash the hoist, then clear the galleries top down. The last low trestles
        // stay until handover: no return to the initial stacks of stone or boards.
        let finishing = progress >= 0.87;
        let levels = if layout == Layout::Field {
            0
        } else if finishing {
            (limit - ((progress - 0.87) * (limit + 1.) / 0.13).floor()).max(0.) as u8
        } else {
            (limit * ((progress - 0.14) / 0.68).clamp(0.0, 1.0)).ceil() as u8
        };
        Self {
            eighths: (half * 8.0).round().max(4.0) as u16,
            levels,
            finishing,
            layout,
        }
    }

    pub(super) fn for_home(mut self, style: Option<&str>) -> Self {
        if self.layout == Layout::Solid && style == Some("steppe_nomad") {
            self.layout = Layout::Camp;
            self.levels = 0;
        }
        self
    }

    fn crane(self) -> bool {
        self.layout == Layout::Solid && !self.finishing && self.eighths >= 8 && self.levels >= 2
    }

    pub(super) fn mesh(self) -> Mesh {
        let mut yard = Yard::default();
        // Plant the uprights on the foundation, not in the builder's standing
        // strip. A first-lift platform faces in; only high staging can project.
        let r = self.eighths as f32 / 8.0 - 0.055;
        if self.layout == Layout::Camp {
            yard.camp(r, self.finishing);
            return yard.finish();
        }
        if self.layout == Layout::Arcade {
            yard.arcade(self.levels, self.finishing);
            return yard.finish();
        }
        if self.layout == Layout::Field {
            yard.plot(r, self.finishing);
            return yard.finish();
        }
        let bays = (1.58 * r).round().clamp(1.0, 5.0) as usize;
        let deck = RISE * self.levels as f32;
        let cantilever = if self.levels >= 3 { 1.0 } else { -1.0 };
        // Rotate the same joinery round the footprint. Two adjacent work fronts
        // carry decks; the others are open so the house still reads from above.
        for (face, outward) in [Vec3::Z, Vec3::X, Vec3::NEG_Z, Vec3::NEG_X].into_iter().enumerate() {
            let across = Vec3::Y.cross(outward);
            let at = |x: f32, y: f32, out: f32| outward * (r + out) + across * x + Vec3::Y * y;
            let width = 2.0 * r / bays as f32;
            let gallery = face < 2 && self.levels != 0 && !self.finishing;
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
                    yard.beam(at(a, deck - 0.32, 0.0), at(a, deck - 0.05, 0.25 * cantilever), 0.048, OAK);
                    yard.beam(at(a, deck - 0.045, -0.07 * cantilever), at(a, deck - 0.045, 0.30 * cantilever), 0.071, OAK);
                    // A pair of rope lashings with exposed timber between them.
                    for y in [deck - 0.13, deck - 0.092] {
                        yard.block(at(a, y, 0.0), 0.112, 0.026, 0.112, ROPE);
                    }
                }
            }
            if gallery {
                for j in 0..3 {
                    let d = (0.011 + 0.108 * j as f32) * cantilever;
                    let trim = 0.028 * j as f32;
                    let join = 1 + (bays - 1) * (j % 2);
                    let seam = -r + join as f32 * width;
                    let end = r + 0.058 - trim;
                    let colour = BOARD * (0.74 + 0.113 * ((j + face) % 3) as f32);
                    if join < bays {
                        yard.board(at(-r - 0.05 + trim, deck, d), at(seam - 0.009, deck, d), 0.097, 0.044, colour);
                        yard.board(at(seam + 0.009, deck, d), at(end, deck, d), 0.097, 0.044, colour * 1.13);
                    } else {
                        yard.board(at(-r - 0.05 + trim, deck, d), at(end, deck, d), 0.097, 0.044, colour);
                    }
                }
                yard.beam(at(-r, deck + 0.24, 0.0), at(r, deck + 0.24, 0.0), 0.038, BOARD);
                yard.beam(at(r, deck - 0.045, -0.07 * cantilever), at(r, deck - 0.045, 0.30 * cantilever), 0.071, OAK);
            } else if self.levels == 0 && !self.finishing {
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
        if self.levels == 0 && !self.finishing {
            yard.stores(r);
        } else if self.crane() {
            yard.hoist(r, deck);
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
    // Two independent staging runs in one cached mesh. Like other courts
    // the parent scales local Z to 3/4 depth and supplies the quarter turn.
    fn arcade(&mut self, levels: u8, finishing: bool) {
        let deck = RISE * f32::from(levels);
        for side in [-1.0_f32, 1.] {
            let p = |x, y, z| Vec3::new(side * x, y, z);
            for z in [-1.88, 1.88] {
                for x in [1.07, 1.93] {
                    self.block(p(x, 0.054, z), 0.124, 0.108, 0.15, SLATE);
                    self.beam(p(x, 0., z), p(x, deck + 0.31, z), 0.078, OAK);
                    self.block(p(x, deck + 0.22, z), 0.111, 0.055, 0.111, ROPE);
                }
                if levels == 0 {
                    self.block(p(1.5, 0.09, z * 0.962), 0.76, 0.18, 0.239, STONE);
                }
                for i in 0..levels {
                    let top = RISE * f32::from(i + 1) - 0.051;
                    let lean = if i.is_multiple_of(2) { 0.43 } else { -0.43 };
                    self.beam(p(1.07, top, z), p(1.93, top, z), 0.066, BOARD);
                    self.beam(p(1.5 - lean, top - 0.632, z), p(1.5 + lean, top, z), 0.041, OAK);
                }
            }
            for x in [1.07, 1.93] {
                self.beam(p(x, deck + 0.22, -1.88), p(x, deck + 0.22, 1.88), 0.038, BOARD);
            }
            if !finishing && levels == 0 {
                for i in 0..3 {
                    self.block(p(1.63, 0.044 + 0.088 * i as f32, -0.27), 0.32, 0.085, 2.29 - 0.13 * i as f32, BOARD);
                }
            } else if !finishing {
                for x in [1.255, 1.413] {
                    self.board(p(x, deck, -1.93), p(x, deck, 1.93), 0.15, 0.053, BOARD);
                }
            }
        }
        // Lay the lintels only once their lower edges clear the 2.23 m carriageway.
        if levels >= 3 && !finishing {
            for z in [-1.88, 1.88] {
                self.block(Vec3::new(0., deck, z), 2.51, 0.078, 0.136, OAK);
                self.block(Vec3::new(0., deck + 0.22, z), 2.17, 0.031, 0.038, ROPE);
            }
        }
    }

    // A farmer strings out the plot, not a mason's gallery. Keep the entrance
    // open and the furrows under the growing crop readable from either side.
    fn plot(&mut self, r: f32, finishing: bool) {
        for side in [-1.0, 1.0] {
            let stake = |t: f32| Vec3::new(side * r, 0., t * r);
            for (i, t) in [-1., 0., 1.].into_iter().enumerate() {
                let p = stake(t);
                self.beam(p, p + Vec3::Y * (0.36 + 0.033 * i as f32), 0.061, OAK);
                self.block(p + Vec3::Y * 0.29, 0.081, 0.047, 0.081, BOARD);
            }
            for t in [-1., 1.] {
                let low = stake(t * 0.5) + Vec3::Y * 0.20;
                for end in [stake(0.), stake(t)] {
                    self.beam(end + Vec3::Y * 0.29, low, 0.018, ROPE);
                }
            }
        }
        if finishing {
            return;
        }
        // Seed boxes and a rake on the headland. Its teeth rest on the soil.
        let edge = Vec3::new(-0.45 * r, 0., r - 0.25);
        for i in 0..2 {
            let c = edge + Vec3::X * (0.39 * i as f32);
            for sign in [-1., 1.] {
                self.block(c + Vec3::new(sign * 0.148, 0.105, 0.), 0.032, 0.21, 0.25, OAK);
                self.block(c + Vec3::new(0., 0.099, sign * 0.11), 0.27, 0.198, 0.03, BOARD);
            }
            self.block(c + Vec3::Y * (0.135 - 0.031 * i as f32), 0.28, 0.061, 0.20, ROPE);
        }
        let head = edge + Vec3::new(-0.20, 0.081, 0.197);
        self.block(head, 0.37, 0.041, 0.052, BOARD);
        for i in -2..=2 {
            self.block(head + Vec3::new(i as f32 * 0.08, -0.04, 0.), 0.021, 0.082, 0.021, OAK);
        }
        self.beam(head, head + Vec3::new(0.89, 0.37, -0.24), 0.035, OAK * 1.38);
    }

    fn stores(&mut self, r: f32) {
        // Two bearers keep the split planks off the soil; shorter offcuts sit on top.
        let centre = Vec3::new(r * 0.43, 0.0, r - 0.19);
        let length = (0.87 * r).min(1.28);
        for side in [-1.0, 1.0] {
            self.block(centre + Vec3::new(side * length * 0.30, 0.032, 0.0), 0.08, 0.064, 0.35, OAK);
        }
        for layer in 0..4 {
            let d = layer as f32;
            let at = centre + Vec3::new(0.016 * d, 0.104 + 0.078 * d, 0.0);
            self.block(at, length * (1.0 - 0.061 * d), 0.072, 0.226, BOARD * (0.73 + 0.113 * d));
        }
        // A loose stack of dressed blocks, separate from the building's cut face.
        for layer in 0..3 {
            for item in 0..(3 - layer) {
                let z = (item as f32 + 0.5 * layer as f32 - 1.0) * 0.237;
                let at = Vec3::new(r - 0.15, 0.065 + 0.13 * layer as f32, z - 0.25 * r);
                self.block(at, 0.278, 0.13, 0.22, STONE * (0.72 + 0.11 * (layer + item) as f32));
            }
        }
    }

    fn ladder(&mut self, r: f32, deck: f32) {
        // Lash the ladder to the front posts instead of leaning it across the lane.
        let foot = Vec3::new(-0.42 * r, 0.018, r + 0.063);
        let top = Vec3::new(foot.x, deck + 0.165, r + 0.035);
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
        let reach = JIB;
        let hook = head + reach;
        self.beam(base, head + Vec3::Y * 0.10, 0.101, OAK);
        self.beam(head - reach * 0.34, hook + reach * 0.10, 0.078, BOARD);
        self.beam(head - Vec3::Y * 0.49, head + reach * 0.60, 0.067, OAK);
        for drop in [-0.078, 0.069] {
            self.block(head + Vec3::Y * drop, 0.128, 0.04, 0.128, ROPE);
        }
        // Split cheeks, a wheel and an exposed return line to the windlass.
        let along = reach.normalize();
        let axle = along.cross(Vec3::Y);
        let hub = hook + Vec3::Y * 0.084;
        let crank = head - Vec3::Y * 0.55;
        for sign in [-1., 1.] {
            let offset = axle * sign;
            self.beam(hook - along * 0.071, hub + offset * 0.05, 0.042, OAK);
            self.beam(crank + offset * 0.069, crank + offset * 0.095, 0.17, OAK);
        }
        self.beam(crank - axle * 0.069, crank + axle * 0.069, 0.115, ROPE);
        self.beam(hub - axle * 0.036, hub + axle * 0.036, 0.152, OAK * 1.44);
        self.beam(hub - axle * 0.069, hub + axle * 0.069, 0.051, SLATE);
        let lead = head + Vec3::Y * 0.158;
        self.beam(crank - along * 0.055, lead, 0.021, ROPE);
        self.beam(lead, hub + Vec3::Y * 0.075, 0.021, ROPE);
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
    fn staging_leaves_the_builders_standing_strip_open() {
        use bevy::mesh::VertexAttributeValues;
        for half in [0.5, 1., 1.5, 2.] {
            for progress in [0., 0.2, 0.4, 0.59, 0.85, 0.94] {
                let mesh = Lift::at(half, 4.0, progress, &Plot::new("house", 0, 1, half)).mesh();
                let Some(VertexAttributeValues::Float32x3(points)) = mesh.attribute(Mesh::ATTRIBUTE_POSITION) else {
                    panic!("missing scaffold positions");
                };
                for &[x, y, z] in points {
                    if y <= 1.4 {
                        assert!(x.abs().max(z.abs()) <= half + 0.03, "{half} {progress}: {x} {y} {z}");
                    }
                }
            }
        }
    }

    #[test]
    fn staging_rises_in_lifts_then_loses_the_derrick() {
        let plot = Plot::new("house", 0, 1, 1.5);
        let at = |progress| Lift::at(1.5, 3.2, progress, &plot);
        let top = |progress| {
            let bounds = at(progress).mesh().get_aabb().unwrap();
            assert!((bounds.center.y - bounds.half_extents.y).abs() < 0.01);
            bounds.center.y + bounds.half_extents.y
        };
        assert_eq!(at(0.30), at(0.31));
        assert!(top(0.0) < top(0.3));
        assert!(top(0.3) < top(0.85));
        assert!(top(0.85) > top(0.95));
        let plot = Plot::new("farm", 0, 1, 1.5);
        let farm = Lift::at(1.5, 3.2, 0.85, &plot);
        assert_eq!(farm, Lift::at(1.5, 1.8, 0.25, &plot));
        let bounds = farm.mesh().get_aabb().unwrap();
        assert!(bounds.center.y + bounds.half_extents.y < 0.5);
    }
}
