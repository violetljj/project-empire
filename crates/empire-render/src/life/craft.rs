//! Modelled in tiles, colours in linear light. Hard edges on the cut timber and clay,
//! continuous motion coordinates across the seams of each piece of fabric.
use bevy::asset::RenderAssetUsages;
use bevy::mesh::{Indices, PrimitiveTopology};
use bevy::prelude::*;

use super::{Fixture, Fly, Piece, Stock, TEAM_COLOURS};

mod display;
mod merchant;
mod signs;
mod wash;

const WISPS: usize = 18;
const TIMBER: Vec3 = Vec3::new(0.18, 0.075, 0.029);
const ASH: Vec3 = Vec3::new(0.37, 0.195, 0.077);
const BRASS: Vec3 = Vec3::new(0.65, 0.37, 0.092);
const FLAX: Vec3 = Vec3::new(0.76, 0.60, 0.36);
const CLAY: Vec3 = Vec3::new(0.38, 0.115, 0.046);
const STONE: Vec3 = Vec3::new(0.26, 0.221, 0.178);

fn dye(team: usize) -> Vec3 {
    let [r, g, b, _] = TEAM_COLOURS[team].to_linear().to_f32_array();
    Vec3::new(r, g, b) * 0.94 + FLAX * 0.045
}

#[derive(Default)]
pub(super) struct Batch {
    frame: Transform,
    positions: Vec<[f32; 3]>,
    normals: Vec<[f32; 3]>,
    colours: Vec<[f32; 4]>,
    uv: Vec<[f32; 2]>,
    motion: Vec<[f32; 2]>,
    indices: Vec<u32>,
}

impl Batch {
    pub(super) fn add(&mut self, fixture: Fixture) {
        self.frame = fixture.frame;
        match fixture.piece {
            Piece::Standard { height, team, fly } => self.standard(height, dye(team), fly),
            Piece::Brazier => self.brazier(),
            Piece::Wash { lot } => self.wash(lot),
            Piece::Sign(sign) => self.sign(sign),
            Piece::Stall { team, stock, covered } => self.stall(dye(team), stock, covered),
            Piece::Drapery { market, lot, abundant } => self.drapery(market, lot, abundant),
            Piece::Merchant(job) => self.merchant(job),
            Piece::DryingRack { lot, linen } => self.rack(lot, linen),
            Piece::Plume { size, forge } => self.plume(size, forge),
        }
    }

    fn connect(&mut self) {
        let i = self.positions.len() as u32;
        self.indices.extend([i, i + 1, i + 2, i, i + 2, i + 3]);
        self.uv.extend([[0., 0.], [1., 0.], [1., 1.], [0., 1.]]);
    }

    fn panel(&mut self, points: [Vec3; 4], tint: Vec3, weight: [f32; 4]) {
        let [a, b, _, d] = points;
        let n = self.frame.rotation * (((b - a) * self.frame.scale).cross((d - a) * self.frame.scale)).normalize();
        let phase = self.frame.translation.dot(Vec3::new(1.37, 0., 0.93));
        self.connect();
        self.positions.extend(points.map(|p| self.frame.transform_point(p).to_array()));
        self.normals.extend([n.to_array(); 4]);
        self.colours.extend([tint.extend(1.).to_array(); 4]);
        self.motion.extend(weight.map(|w| [w, phase]));
    }

    fn block(&mut self, centre: Vec3, size: Vec3, tint: Vec3) {
        let extent = size * 0.5;
        for (a, b, c) in [(Vec3::X, Vec3::Y, Vec3::Z), (Vec3::Y, Vec3::Z, Vec3::X), (Vec3::Z, Vec3::X, Vec3::Y)] {
            for sign in [1., -1.] {
                let mid = centre + extent * c * sign;
                let (u, v) = (extent * a * sign, extent * b);
                self.panel([mid - u - v, mid + u - v, mid + u + v, mid - u + v], tint, [0.; 4]);
            }
        }
    }

    // Faceted wheel-thrown sections, described from the foot to the lip.
    fn pot(&mut self, foot: Vec3, profile: &[(f32, f32)], tint: Vec3, top: Vec3) {
        let at = |i: usize, (r, y): (f32, f32)| {
            let (s, c) = (std::f32::consts::FRAC_PI_4 * (i % 8) as f32).sin_cos();
            foot + Vec3::new(r * c, y, r * s)
        };
        for (j, pair) in profile.windows(2).enumerate() {
            for i in 0..8 {
                self.panel(
                    [at(i, pair[0]), at(i, pair[1]), at(i + 1, pair[1]), at(i + 1, pair[0])],
                    tint * (0.84 + 0.12 * (j % 3) as f32),
                    [0.; 4],
                );
            }
        }
        let lip = profile[profile.len() - 1];
        let centre = foot + Vec3::Y * lip.1;
        for i in [0, 2, 4, 6] {
            self.panel([centre, at(i + 2, lip), at(i + 1, lip), at(i, lip)], top, [0.; 4]);
        }
    }

    fn standard(&mut self, h: f32, colour: Vec3, fly: Fly) {
        self.block(Vec3::Y * 0.07, Vec3::new(0.205, 0.17, 0.205), STONE);
        self.block(Vec3::Y * 0.177, Vec3::new(0.158, 0.06, 0.158), STONE * 1.38);
        self.block(Vec3::Y * (h * 0.5), Vec3::new(0.051, h, 0.051), TIMBER);
        for y in [0.24, h - 0.62, h - 0.07, h] {
            self.block(Vec3::Y * y, Vec3::new(0.077, 0.04, 0.077), BRASS);
        }
        self.pot(Vec3::Y * h, &[(0.031, 0.), (0.062, 0.055), (0.013, 0.139)], BRASS, FLAX);

        // The sockets follow the actor. All the fly ends, however, catch the same valley wind.
        self.frame.rotation = Quat::IDENTITY;
        let cloth = |u: f32, v: f32| {
            let (length, drop) = match fly {
                Fly::Forked => (0.91 * u - (1. - (2. * v - 1.).abs()) * u.powi(4) * 0.195, 0.53 * v),
                Fly::Tapered => (1.04 * u, 0.53 * (v + (0.5 - v) * 0.83 * u)),
                Fly::Square => (0.73 * u, 0.565 * v),
            };
            let fold = u * (u * 7.8 + v * 0.68).sin() * 0.042;
            Vec3::new(length * 0.992 - fold * 0.13, h - 0.076 - drop - 0.066 * u, length * 0.13 + fold)
        };
        let rows = [0., 0.07, 0.26, 0.5, 0.74, 0.93, 1.];
        for i in 0..12 {
            let (u, v) = (i as f32 / 12., (i + 1) as f32 / 12.);
            for (j, pair) in rows.windows(2).enumerate() {
                let (a, b) = (pair[0], pair[1]);
                let tint = match (i, j) {
                    (_, 0 | 5) | (0, _) => BRASS,
                    (3 | 4, 2 | 3) => FLAX,
                    (2 | 5, 2 | 3) | (3 | 4, 1 | 4) => colour.lerp(FLAX, 0.38),
                    _ => colour,
                };
                self.panel([cloth(u, a), cloth(u, b), cloth(v, b), cloth(v, a)], tint, [u, u, v, v]);
            }
        }
    }

    fn brazier(&mut self) {
        self.pot(Vec3::ZERO, &[(0.151, -0.025), (0.162, 0.09), (0.146, 0.167)], STONE, TIMBER * 0.25);
        self.pot(Vec3::Y * 0.124, &[(0.092, 0.), (0.131, 0.114), (0.095, 0.208), (0.113, 0.237)], CLAY, TIMBER * 0.17);
        self.block(Vec3::new(0., 0.108, 0.152), Vec3::new(0.115, 0.092, 0.018), TIMBER * 0.11);
        self.block(Vec3::new(0., 0.087, 0.164), Vec3::new(0.087, 0.041, 0.011), Vec3::new(0.84, 0.17, 0.02));
        for i in 0..2 {
            self.block(Vec3::new(-0.22 - 0.039 * i as f32, 0.052, 0.), Vec3::new(0.044, 0.061, 0.241), ASH);
        }
    }

    fn stall(&mut self, colour: Vec3, stock: Stock, covered: bool) {
        for sign in [-1., 1.] {
            let x = sign * 0.435;
            self.block(Vec3::new(x, 0.49, -0.163), Vec3::new(0.047, 1.04, 0.047), TIMBER);
            self.block(Vec3::new(x, 0.409, 0.133), Vec3::new(0.039, 0.87, 0.039), TIMBER);
            self.block(Vec3::new(x, 0.816, 0.135), Vec3::splat(0.064), BRASS);
        }
        self.block(Vec3::new(0., 0.971, -0.163), Vec3::new(1., 0.052, 0.048), ASH);
        self.block(Vec3::new(0., 0.799, 0.135), Vec3::new(0.982, 0.044, 0.043), TIMBER);
        self.block(Vec3::new(0., 0.296, 0.021), Vec3::new(0.92, 0.066, 0.302), ASH);
        for row in 0..3 {
            self.block(
                Vec3::new(0., 0.082 + row as f32 * 0.073, 0.123),
                Vec3::new(0.846, 0.065, 0.038),
                TIMBER * (1. + row as f32 * 0.15),
            );
        }
        if stock == Stock::Closed {
            self.block(Vec3::new(0., 1.005, -0.155), Vec3::new(0.977, 0.092, 0.102), colour);
            for sign in [-1., 1.] {
                self.block(Vec3::new(0.282 * sign, 1.005, -0.155), Vec3::new(0.034, 0.107, 0.116), FLAX);
            }
            return;
        }
        if !covered {
            self.canopy(colour);
        }
        self.weigh_pan();
        // Open trays of russet and yellow fruit. Prosperous markets fill the empty tray
        // and set out a second tier, plus a pair of glazed oil flasks.
        for (i, tint) in [Vec3::new(0.59, 0.082, 0.029), Vec3::new(0.76, 0.4, 0.048), Vec3::new(0.29, 0.385, 0.08)]
            .into_iter()
            .enumerate()
        {
            let x = (i as f32 - 1.) * 0.265;
            self.block(Vec3::new(x, 0.364, 0.058), Vec3::new(0.246, 0.072, 0.222), ASH * 1.24);
            self.block(Vec3::new(x, 0.402, 0.058), Vec3::new(0.216, 0.012, 0.187), TIMBER);
            if i == 2 && stock == Stock::Trading {
                continue;
            }
            for k in 0..if stock == Stock::Abundant { 5 } else { 4 } {
                let p = if k == 4 {
                    Vec3::new(x, 0.467, 0.058)
                } else {
                    Vec3::new(x - 0.049 + (k % 2) as f32 * 0.098, 0.40, 0.009 + (k / 2) as f32 * 0.094)
                };
                self.pot(p, &[(0.031, 0.), (0.051, 0.046), (0.028, 0.086)], tint, tint * 1.18);
            }
        }
        if stock == Stock::Abundant {
            for sign in [-1., 1.] {
                self.pot(
                    Vec3::new(0.371 * sign, 0.327, -0.081),
                    &[(0.04, 0.), (0.068, 0.096), (0.026, 0.162), (0.031, 0.204)],
                    CLAY,
                    TIMBER,
                );
            }
        }
    }

    /// The pan and all three cord ends share one displacement, so that they
    /// swing together. The hook remains attached to the front rail.
    fn weigh_pan(&mut self) {
        let hook = Vec3::new(0.212, 0.797, 0.143);
        let pan = hook - Vec3::Y * 0.235;
        let weight = 0.32;
        for i in 0..3 {
            let (s, c) = (std::f32::consts::TAU * i as f32 / 3.).sin_cos();
            let end = pan + Vec3::new(0.089 * c, 0.042, 0.089 * s);
            let edge = Vec3::new(s, 0., -c) * 0.008;
            self.panel([hook - edge, end - edge, end + edge, hook + edge], FLAX, [0., weight, weight, 0.]);
        }
        let first = self.motion.len();
        self.pot(pan, &[(0.039, 0.), (0.092, 0.037), (0.094, 0.052)], BRASS, ASH);
        for motion in &mut self.motion[first..] {
            motion[0] = weight;
        }
    }

    fn canopy(&mut self, colour: Vec3) {
        let at = |u: f32, v: f32| {
            let dip = (u * std::f32::consts::PI).sin() * 0.036 + v * (1. - v) * 0.139;
            Vec3::new(u - 0.50, 1.018 - v * 0.202 - dip, -0.199 + 0.38 * v)
        };
        for i in 0..7 {
            let (u, v) = (i as f32 / 7., (i + 1) as f32 / 7.);
            let paint = if i % 2 == 0 { colour } else { FLAX };
            for (a, b) in [(0., 0.5), (0.5, 1.)] {
                self.panel([at(u, a), at(u, b), at(v, b), at(v, a)], paint, [0.; 4]);
            }
            let mid = (u + v) * 0.5;
            for (left, right, dl, dr) in [(u, mid, 0.078, 0.132), (mid, v, 0.132, 0.078)] {
                let (a, b) = (at(left, 1.), at(right, 1.));
                self.panel([a, a - Vec3::Y * dl, b - Vec3::Y * dr, b], paint * 0.93, [0., 0.28, 0.28, 0.]);
            }
        }
    }

    fn drapery(&mut self, market: bool, lot: u32, abundant: bool) {
        // Madder, woad, sage and unbleached flax. Merchants retain their
        // first bolts when more arrive; the address never depends on build order.
        let dyes = [CLAY, Vec3::new(0.084, 0.172, 0.235), Vec3::new(0.16, 0.32, 0.245), FLAX];
        let colour = |i: u32| dyes[((lot + i) % 4) as usize];
        if market {
            // Midpoints of the twelve straight cornice faces in ford_square.py.
            // Keep the rear bolts shorter, above the solid square podium.
            let mirror = if lot.is_multiple_of(2) { 1. } else { -1. };
            let bays = [0., -2., 2., -4., 4.];
            for (i, bay) in bays.iter().take(if abundant { 5 } else { 3 }).enumerate() {
                let angle = (bay + 0.5) * mirror * std::f32::consts::TAU / 12.;
                let (s, c) = angle.sin_cos();
                let normal = Vec3::new(s, 0., c);
                let top = Vec3::new(0., 2.10, -0.016) + normal * 1.387;
                let length = if c < 0. { 0.41 } else { 0.56 + 0.055 * ((lot + i as u32) % 3) as f32 };
                self.bolt(top, normal, length, colour(i as u32), true);
            }
        } else {
            let sheaf = crate::houses::store_kind(lot) == "sheaf";
            if sheaf {
                // Keep the carved sheaf sign visible; shade the loading wicket instead.
                self.bolt(Vec3::new(-0.29, 2.211, -0.966), -Vec3::Z, 0.41, colour(0), false);
            } else {
                self.swag(lot, abundant);
            }
            if abundant {
                self.bolt(Vec3::new(0.24, 2.211, -0.966), -Vec3::Z, 0.34, colour(1), false);
            }
        }
    }

    // Pin the selvedge to the beam. The middle hangs lower between pins;
    // the lighter woven border follows the same folds and wind as the body.
    fn bolt(&mut self, top: Vec3, normal: Vec3, length: f32, colour: Vec3, market: bool) {
        let (width, wind, flare) = if market { (0.51, 0.19, 0.039) } else { (0.41, 0.095, 0.005) };
        let across = Vec3::Y.cross(normal) * width;
        let point = |u: f32, v: f32| {
            let fold = (u * std::f32::consts::TAU * 1.5).sin();
            let sag = 0.038 * (1. - (2. * u - 1.).powi(2));
            top + across * (u - 0.5) + normal * (v * (flare + 0.009 * fold))
                - Vec3::Y * (v * (length + sag + 0.016 * u))
        };
        let trim = if colour == FLAX { CLAY } else { FLAX };
        for (a, b, tint) in [(0., 0.77, colour), (0.77, 0.88, trim), (0.88, 1., colour)] {
            for i in 0..4 {
                let u = i as f32 * 0.25;
                let v = u + 0.25;
                self.panel(
                    [point(u, a), point(u, b), point(v, b), point(v, a)],
                    tint,
                    [a * wind, b * wind, b * wind, a * wind],
                );
            }
        }
    }

    fn plume(&mut self, size: f32, forge: bool) {
        let p = self.frame.translation;
        let start = (p.x * 0.784 + p.z * 0.336).rem_euclid(1.);
        let tint = if forge { [0.37, 0.343, 0.31, 0.37] } else { [0.66, 0.63, 0.58, 0.272] };
        for i in 0..WISPS {
            let phase = (start + i as f32 / WISPS as f32).fract() + 0.01;
            self.connect();
            self.positions.extend([p.to_array(); 4]);
            self.normals.extend([Vec3::Y.to_array(); 4]);
            self.colours.extend([tint; 4]);
            self.motion.extend([[-phase, size]; 4]);
        }
    }

    pub(super) fn finish(self) -> Mesh {
        Mesh::new(PrimitiveTopology::TriangleList, RenderAssetUsages::RENDER_WORLD)
            .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, self.positions)
            .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, self.normals)
            .with_inserted_attribute(Mesh::ATTRIBUTE_UV_0, self.uv)
            .with_inserted_attribute(Mesh::ATTRIBUTE_UV_1, self.motion)
            .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, self.colours)
            .with_inserted_indices(Indices::U32(self.indices))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn hoist_is_pinned_and_the_fly_moves_in_the_same_wind_after_a_turn() {
        let build = |angle| {
            let mut batch = Batch::default();
            batch.add(Fixture {
                frame: Transform::from_rotation(Quat::from_rotation_y(angle)),
                piece: Piece::Standard { height: 1.85, team: 0, fly: Fly::Forked },
            });
            assert!(batch.normals.iter().all(|n| Vec3::from(*n).is_normalized()));
            assert!(batch.motion.iter().any(|m| m[0] == 0.));
            batch.positions.into_iter().zip(batch.motion).filter(|(_, m)| m[0] == 1.).collect::<Vec<_>>()
        };
        let tips = build(0.);
        assert!(!tips.is_empty());
        assert_eq!(tips, build(std::f32::consts::FRAC_PI_2));
    }

    #[test]
    fn trade_changes_the_display_not_just_the_colour() {
        let vertices = |stock| {
            let mut batch = Batch::default();
            batch.stall(dye(2), stock, false);
            assert!(batch.normals.iter().all(|n| Vec3::from(*n).is_normalized()));
            assert_eq!(batch.motion.len(), batch.positions.len());
            batch.positions.len()
        };
        assert!(vertices(Stock::Closed) < vertices(Stock::Trading));
        assert!(vertices(Stock::Trading) < vertices(Stock::Abundant));
    }

    #[test]
    fn market_and_store_samples_stay_high_and_inside_the_lot_even_in_a_gust() {
        for market in [false, true] {
            let half = if market { 1.5 } else { 1. };
            for lot in 0..60 {
                let mut batch = Batch::default();
                batch.drapery(market, lot, true);
                assert!(batch.indices.len() <= 3 * 120);
                assert!(batch.normals.iter().all(|n| Vec3::from(*n).is_normalized()));
                assert!(batch.motion.iter().any(|m| m[0] == 0.));
                assert!(batch.motion.iter().any(|m| m[0] > 0.));
                for ([x, y, z], [wind, _]) in batch.positions.iter().zip(&batch.motion) {
                    assert!(x.abs().max(z.abs()) + wind * 0.18 < half);
                    assert!(y - wind * 0.09 > 1.35);
                }
            }
        }
    }

    #[test]
    fn plume_has_staggered_births_at_the_transformed_flue() {
        let mut smoke = super::super::Street::default();
        let facing = Transform::from_xyz(10., 0.52, 3.).with_rotation(Quat::from_rotation_y(std::f32::consts::FRAC_PI_2));
        let chimney = Vec3::new(0.74, 1.455, -0.23);
        smoke.put(&facing, chimney, Piece::Plume { size: 1.28, forge: true });
        let mut batch = Batch::default();
        batch.add(smoke.next[0]);
        assert!(batch.positions.iter().all(|v| Vec3::from(*v).distance(Vec3::new(9.77, 1.975, 2.26)) < 0.0001));
        let mut phases = batch
            .motion
            .as_chunks::<4>().0.iter()
            .map(|q| {
                assert!(q.iter().all(|m| *m == q[0] && m[0] < 0.));
                q[0][0]
            })
            .collect::<Vec<_>>();
        phases.sort_by(f32::total_cmp);
        assert_eq!(phases.len(), WISPS);
        assert!(phases.windows(2).all(|pair| (pair[1] - pair[0] - 1. / WISPS as f32).abs() < 0.0001));
    }
}
