//! Local Z points out into the river. The shoreline, not the bridge,
//! supplies the address, height, axle direction and gangway of each vignette.
use super::*;
use crate::battlefield::ground_height;

impl Span {
    /// The last row of setts keys into the earth. Use the height of
    /// the live camber at the inner edge, then the two ground samples on
    /// the landward side. No lip above the path or across open water.
    pub(in crate::wonders) fn threshold(&self, k: &mut Kit, map: &MapDocument) {
        let shoulder = self.half - 0.27;
        let count = (shoulder * 4.1).ceil() as usize;
        for side in [-1., 1.] {
            let hinge = self.y(map, side * (self.radius - 0.002));
            let inner = self.y(map, side * (self.radius - 0.124));
            let point = |u: f32, y: f32, v: f32| Vec3::new(side * (self.radius + u), y, side * v);
            let ground = |p: Vec3| {
                let w = self.world(p.x, p.z);
                let h = ground_height(map, w.x, w.y) - self.water;
                (water_surface(map, w.x, w.y).is_none() && (h - hinge).abs() < 0.12).then_some(h)
            };
            let width = shoulder * 2. / count as f32;
            for j in 0..count {
                let start = j as f32 * width - shoulder;
                let (u, v) = (start + 0.006, start + width - 0.006);
                let seed = 4.27 * j as f32 - side;
                let wear = (seed * 2.11).sin();
                let reach = 0.214 + 0.078 * wear;
                let ankle = point(reach, 0., u);
                let last = point(reach + 0.051 * seed.cos(), 0., v);
                let (Some(x), Some(z)) = (ground(ankle), ground(last)) else {
                    continue;
                };
                let rise = 0.017 + 0.003 * wear;
                let a = point(-0.124, inner + 0.011, u);
                let b = point(-0.124, inner + 0.011, v);
                let c = point(-0.005, hinge + rise, u);
                let d = point(-0.005, hinge + rise, v);
                let e = ankle.with_y(x + 0.009 + 0.009 * wear);
                let f = last.with_y(z + 0.006 - 0.011 * seed.cos());
                let stone = Vec3::new(0.293, 0.234, 0.159) * (0.939 + 0.108 * seed.sin());
                k.hewn(
                    &[a, b, d, c].map(|p| p.to_array()),
                    (stone * 1.09).to_array(),
                );
                k.hewn(&[c, d, f, e].map(|p| p.to_array()), stone.to_array());
                for (a, b) in [(a, b), (b, d), (d, f), (f, e), (e, c), (c, a)] {
                    let drop = Vec3::Y * 0.092;
                    k.hewn(
                        &[b, a, a - drop, b - drop].map(|p| p.to_array()),
                        (stone * 0.39).to_array(),
                    );
                }
            }
        }
    }
}

pub(super) struct Quay {
    lip: Vec2,
    outward: Vec2,
    water: f32,
    rise: f32,
    pub(super) path: [Vec2; 3],
}

impl Quay {
    pub(super) fn find(map: &MapDocument, b: &Span, bank: f32, depth: f32) -> Option<Self> {
        // Rows are sampled across the whole frontage, not just under the
        // pivot. A step in the bank, a shoal or a ford is not a landing.
        for offset in [4.5, 3.5, 5.5, 2.5, 6.5] {
            let z = b.half + offset;
            for back in [1., 0., 2., -1., 3.] {
                let edge = b.radius - back;
                if edge < depth + 1.1 {
                    continue;
                }
                let x = bank * edge;
                let dry = |u| b.world(x + 0.5 * bank, z + u);
                let landing = |u| {
                    let p = dry(u);
                    ground_height(map, p.x, p.y) - b.water
                };
                if ![-1., 0., 1.].into_iter().all(|u| {
                    matches!(
                        tile(map, dry(u)),
                        Some(
                            TerrainType::Grass
                                | TerrainType::Meadow
                                | TerrainType::Sand
                                | TerrainType::Dirt
                        )
                    ) && [0.15, 0.95, 1.75, depth]
                        .into_iter()
                        .all(|v| b.deep(map, x - v * bank, z + u))
                }) {
                    continue;
                }
                let rise = landing(0.);
                if !(0.14..=0.78).contains(&rise)
                    || [-0.44, 0.44]
                        .into_iter()
                        .any(|u| (landing(u) - rise).abs() > 0.09)
                {
                    continue;
                }
                let lip = b.world(x, z);
                let outward = b.front.perp() * bank;
                // Occupancy on this bank is resolved from the viewer's
                // known scenery, never from the hidden placements in a map.
                if [0., 1., depth].into_iter().any(|u| {
                    let p = lip + outward * u;
                    deck_height(map, p.x, p.y).is_some()
                }) {
                    continue;
                }
                return Some(Self {
                    lip,
                    outward,
                    water: b.water,
                    rise,
                    path: [
                        lip - outward * 0.48,
                        b.world((b.radius + 0.97) * bank, z - 0.69),
                        b.world((b.radius + 1.34) * bank, b.half - 0.49),
                    ],
                });
            }
        }
        None
    }

    pub(super) fn point(&self, depth: f32) -> Vec2 {
        self.lip + self.outward * depth
    }

    pub(super) fn frame(&self) -> Transform {
        at(self.lip, self.water, self.outward)
    }

    /// Tongues laid on two inclined stringers. Only the top step rests
    /// on dry ground, flush to it. No railing or pier on walkable land.
    pub(super) fn stair(&self, k: &mut Kit, deck: f32) {
        let p = |x: f32, t: f32| {
            Vec3::new(
                x,
                self.rise.lerp(deck, t) + 0.033 + 0.046 * (1. - t),
                -0.537 + 0.77 * t,
            )
        };
        for s in [-0.29, 0.29] {
            let drop = Vec3::Y * 0.092;
            bar(k, p(s, 0.) - drop, p(s, 1.) - drop, 0.091, OAK);
        }
        // Leave a crack for the water to drain. Ends split back to
        // the stringer; boot polish is confined to the crown of the tread.
        for i in 0..5 {
            let pos = p(0., i as f32 / 4.);
            let seed = i as f32 * 5.23;
            let wet = i as f32 * 0.041;
            let cut = CUT * (0.91 + 0.14 * (i as f32 * 4.1).cos() - wet);
            let top = |j: usize, b: usize| {
                let u = [-1., -0.89, -0.67, -0.22, 0.16, 0.67, 0.93, 1.][j];
                let v = b as f32 - 1.;
                let split = (seed + 1.73 * v).sin();
                let width =
                    0.434 + 0.019 * seed.sin() + if j == 0 || j == 7 { 0.014 * split } else { 0. };
                pos + Vec3::new(
                    u * width,
                    0.009 - v.abs() * 0.008 - 0.004 * (5.38 * u).cos(),
                    v * (0.087 + 0.003 * (seed + 3.3 * u).sin()),
                )
            };
            k.strake(7, i, |j, b| {
                let wear = [0.48, 0.84, 0.95, 1.16, 1.13, 0.91, 0.72, 0.51][j];
                (top(j, b), cut * wear * [0.72, 1.07, 0.88][b])
            });
            let mut side = |a: Vec3, b: Vec3| {
                let drop = Vec3::Y * if i == 0 { 0.122 } else { 0.077 };
                quad(k, [b, a, a - drop, b - drop], cut * 0.57);
            };
            for j in 0..7 {
                side(top(j, 2), top(j + 1, 2));
                side(top(j + 1, 0), top(j, 0));
            }
            for j in 0..2 {
                side(top(0, j), top(0, j + 1));
                side(top(7, j + 1), top(7, j));
            }
            k.inlay(Stock::Steel, |k| {
                for j in [2, 5] {
                    let peg = top(j, 1);
                    spindle(
                        k,
                        peg - Vec3::Y * 0.021,
                        peg + Vec3::Y * 0.004,
                        0.017,
                        0.014,
                        INK,
                    );
                }
            });
        }
    }
}
