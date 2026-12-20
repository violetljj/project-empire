//! Two poses in one vertex stream, dedicated to the small scale of a shop.
//! Feet stay planted. The shoulders dip with the torso; the parcel follows
//! the hands, not the head. All offsets are rotated by the building's yaw.
use super::Batch;
use crate::life::Trade;
use bevy::prelude::*;
use std::f32::consts::TAU;

// Unlike the stall props these figures stand in direct noon light. Leave
// enough headroom to distinguish cheek, sleeve, linen tie and leather cap.
const SKIN: Vec3 = Vec3::new(0.418, 0.181, 0.093);
const FLAX: Vec3 = Vec3::new(0.367, 0.269, 0.155);
const GREEN: Vec3 = Vec3::new(0.049, 0.128, 0.097);
const BLUE: Vec3 = Vec3::new(0.038, 0.079, 0.121);
const CLAY: Vec3 = Vec3::new(0.207, 0.061, 0.029);
const HONEY: Vec3 = Vec3::new(0.41, 0.199, 0.046);
const BOOT: Vec3 = Vec3::new(0.066, 0.031, 0.016);
const HAIR: Vec3 = Vec3::new(0.083, 0.033, 0.016);

// Cut courses specify a centre, width radius, depth radius, and the change
// of position when the merchant leans over the stall.
type Course = (Vec3, f32, f32, Vec3);

impl Batch {
    fn round_edge(&mut self, a: Vec3, b: Vec3) {
        // Smooth around a sleeve, never across a cuff, fold or hat brim.
        let start = self.normals.len() - 4;
        let face = Vec3::from(self.normals[start]);
        let mix = |v: Vec3| (face + self.frame.rotation * v * 1.7).normalize().to_array();
        let (l, r) = (mix(a), mix(b));
        self.normals[start..].copy_from_slice(&[l, l, r, r]);
    }

    fn tailor(&mut self, from: Course, to: Course, tint: Vec3) {
        let edge = |i: usize| {
            let (s, c) = (TAU * (i % 6) as f32 / 6.).sin_cos();
            Vec3::new(c, 0., s)
        };
        let ring = |(p, w, d, _): Course, i: usize| p + Vec3::new(w, 0., d) * edge(i);
        for i in 0..6 {
            self.panel(
                [ring(from, i), ring(to, i), ring(to, i + 1), ring(from, i + 1)],
                tint,
                [0.; 4],
            );
            self.fold([from.3, to.3, to.3, from.3]);
            self.round_edge(edge(i), edge(i + 1));
        }
    }

    fn fold(&mut self, offsets: [Vec3; 4]) {
        let start = self.motion.len() - 4;
        for (i, offset) in offsets.iter().enumerate() {
            let delta = self.frame.rotation * (self.frame.scale * *offset);
            self.motion[start + i][0] = 2. + delta.y;
            self.uv[start + i] = [delta.x, delta.z];
        }
    }

    // A short sleeve between two independently keyed joints. The same
    // section rotates with the limb's rest axis, not with the whole town.
    fn sleeve(&mut self, a: (Vec3, Vec3), b: (Vec3, Vec3), size: Vec2, tint: Vec3) {
        let axis = (b.0 - a.0).normalize();
        let side = axis.cross(Vec3::X).normalize();
        let around = axis.cross(side);
        let edge = |i: usize| {
            let (s, c) = (TAU * (i % 5) as f32 / 5.).sin_cos();
            side * c + around * s
        };
        for i in 0..5 {
            let (u, v) = (edge(i), edge(i + 1));
            self.panel([b.0 + u * size.y, a.0 + u * size.x,
                a.0 + v * size.x, b.0 + v * size.y], tint, [0.; 4]);
            self.fold([b.1, a.1, a.1, b.1]);
            self.round_edge(u, v);
        }
    }

    fn merchant_head(&mut self, job: Trade, lean: Vec3) {
        let nod = lean * 1.18;
        let chin = (Vec3::new(0., 0.615, 0.041), 0.033, 0.044, nod);
        let cheek = (Vec3::new(0., 0.651, 0.036), 0.058, 0.065, nod);
        let brow = (Vec3::new(0., 0.688, 0.032), 0.061, 0.071, nod);
        self.tailor(chin, cheek, SKIN * 0.79);
        self.tailor(cheek, brow, SKIN);
        // The nose and eye shadow are legible in profile without painted eyes.
        for s in [-1., 1.] {
            self.panel([
                Vec3::new(0.012 * s, 0.646, 0.089),
                Vec3::new(0., 0.647, 0.11),
                Vec3::new(0., 0.677, 0.094),
                Vec3::new(0.009 * s, 0.67, 0.092),
            ], SKIN * 0.89, [0.; 4]);
            self.fold([nod; 4]);
            self.panel([
                Vec3::new(0.01 * s, 0.664, 0.094),
                Vec3::new(0.04 * s, 0.667, 0.083),
                Vec3::new(0.039 * s, 0.673, 0.084),
                Vec3::new(0.01 * s, 0.671, 0.095),
            ], HAIR, [0.; 4]);
            self.fold([nod; 4]);
        }
        // Ragged locks tucked behind the ears, leaving a gap above the collar.
        for i in 0_usize..7 {
            let lock = |j: usize, t: f32| {
                let (s, c) = (0.81 - j as f32 * 0.69).sin_cos();
                Vec3::new(0.069 * c, 0.692 - t * (0.062 + 0.017 * (j % 2) as f32),
                    0.016 + 0.074 * s - 0.013 * t)
            };
            self.panel([lock(i, 0.), lock(i, 1.), lock(i + 1, 1.), lock(i + 1, 0.)],
                if i.is_multiple_of(2) { HAIR } else { HAIR * 0.65 }, [0.; 4]);
            self.fold([nod; 4]);
        }
        let band = (Vec3::new(0., 0.681, 0.022), 0.072, 0.091, nod);
        let edge = (Vec3::new(0., 0.705, 0.014), 0.079, 0.093, nod);
        let leather = matches!(job, Trade::Porter | Trade::Fruit);
        let cap = if leather { CLAY * 0.74 } else { FLAX * 0.89 };
        self.tailor(brow, band, HAIR * 0.45);
        self.tailor(band, edge, if leather { BOOT } else { cap * 0.61 });
        let crest = (Vec3::new(-0.008, 0.742, -0.005), 0.067, 0.073, nod);
        self.tailor(edge, crest, cap);
        self.tailor(crest, (Vec3::new(-0.017, 0.761, -0.022), 0.003, 0.003, nod), cap * 0.82);
        if !leather {
            let knot = Vec3::new(0.045, 0.669, -0.052);
            self.sleeve((knot, nod), (knot + Vec3::new(0.024, -0.085, -0.018), lean),
                Vec2::new(0.016, 0.031), cap * 0.72);
        }
    }

    fn mantle(&mut self, lean: Vec3, dye: Vec3) {
        // The shorter front edge leaves the apron visible; the back panels
        // fan out over the belt and gather as the shoulders swing forward.
        for i in 0..8 {
            let hem = |j: usize, t: f32| {
                let (s, c) = (0.59 - j as f32 * 0.54).sin_cos();
                let edge = ((j as f32 - 4.) * 0.25).abs();
                let r = 0.097 + 0.011 * (j % 2) as f32;
                let a = Vec3::new(c * 0.143, 0.545, s * 0.094);
                let b = Vec3::new(c * 0.154, 0.321 + edge * edge * 0.176 + 0.014 * (j % 3) as f32, s * r);
                a.lerp(b, t)
            };
            self.panel([hem(i, 0.), hem(i, 1.), hem(i + 1, 1.), hem(i + 1, 0.)],
                dye * (0.7 + 0.17 * (i % 2) as f32), [0.; 4]);
            self.fold([lean, lean * 0.18, lean * 0.18, lean]);
        }
    }

    pub(super) fn merchant(&mut self, job: Trade) {
        // The dyer folds a bolt across the counter, the fruit seller lifts a
        // piece from the heap. On the open roof reach up, not into the crate.
        let (coat, apron, goods, hold, reach) = match job {
            Trade::Cloth => (BLUE, CLAY, HONEY, Vec3::new(0.056, 0.587, 0.197), Vec3::new(-0.122, 0.016, 0.101)),
            Trade::Fruit => (CLAY, FLAX, GREEN, Vec3::new(-0.061, 0.579, 0.192), Vec3::new(0.087, 0.024, 0.097)),
            Trade::Porter => (BLUE, FLAX * 0.73, HONEY, Vec3::new(0.034, 0.438, 0.194), Vec3::new(-0.06, 0.084, 0.076)),
            Trade::Herbalist => (GREEN, FLAX, CLAY, Vec3::new(-0.046, 0.532, 0.202), Vec3::new(0.102, -0.093, 0.041)),
        };
        let zero = Vec3::ZERO;
        let lean = Vec3::new(reach.x * 0.32, -0.02, 0.041);
        for s in [-1., 1.] {
            let foot = Vec3::new(0.062 * s, 0., 0.027 * s);
            let ankle = (foot + Vec3::Y * 0.066, 0.034, 0.041, zero);
            let calf = (foot + Vec3::Y * 0.143, 0.041, 0.043, zero);
            self.tailor((foot + Vec3::Z * 0.019, 0.04, 0.071, zero), ankle, BOOT);
            self.tailor(ankle, calf, BOOT * 1.38);
            self.tailor(calf, (Vec3::new(0.047 * s, 0.302, 0.008), 0.051, 0.056, zero), FLAX * 0.31);
        }
        let waist = (Vec3::Y * 0.392, 0.091, 0.072, zero);
        let belt = (Vec3::Y * 0.42, 0.086, 0.071, zero);
        let collar = (Vec3::Y * 0.542, 0.126, 0.081, lean);
        let cuff = (Vec3::Y * 0.256, 0.125, 0.096, zero);
        self.tailor((Vec3::Y * 0.238, 0.129, 0.099, zero), cuff, coat * 0.58);
        self.tailor(cuff, waist, coat);
        self.tailor(waist, belt, BOOT);
        self.tailor(belt, collar, coat);
        let neck = (Vec3::new(0., 0.583, 0.011), 0.043, 0.043, lean);
        self.tailor(collar, neck, coat * 0.79);
        self.tailor(neck, (Vec3::new(0., 0.641, 0.026), 0.039, 0.04, lean * 1.18), SKIN * 0.51);
        self.mantle(lean, if job == Trade::Porter { CLAY } else { coat });
        // Three folds widening towards the loose hem, not a box on the torso.
        for i in 0..3 {
            let hem = |j: usize| Vec3::new((j as f32 - 1.5) * 0.067, 0.211 + 0.012 * (j % 2) as f32,
                [0.056, 0.108, 0.097, 0.065][j]);
            let tie = |j: usize| Vec3::new((j as f32 - 1.5) * 0.048, 0.405, [0.049, 0.078, 0.075, 0.048][j]);
            self.panel([hem(i), hem(i + 1), tie(i + 1), tie(i)], apron, [0.; 4]);
        }

        self.merchant_head(job, lean);
        for s in [-1., 1.] {
            let shoulder = (Vec3::new(0.093 * s, 0.547, 0.005), lean);
            let upper = (Vec3::new(0.116 * s, 0.503, 0.021), lean);
            let elbow = (Vec3::new(0.129 * s, 0.429, 0.045), Vec3::new(reach.x * 0.23, reach.y * 0.53, 0.026));
            let wrist = (hold + Vec3::new(0.066 * s, -0.017, -0.024), reach);
            let roll = (elbow.0.lerp(wrist.0, 0.22), elbow.1.lerp(wrist.1, 0.22));
            self.sleeve(shoulder, upper, Vec2::new(0.039, 0.054), coat * 0.88);
            self.sleeve(upper, elbow, Vec2::new(0.054, 0.041), coat);
            self.sleeve(elbow, roll, Vec2::new(0.043, 0.039), FLAX * 0.66);
            self.sleeve(roll, wrist, Vec2::new(0.032, 0.023), SKIN * 0.74);
            self.sleeve(wrist, (hold + Vec3::new(0.041 * s, 0.008, 0.018), reach),
                Vec2::new(0.031, 0.021), SKIN);
        }
        let w = if job == Trade::Cloth { 0.086 } else { 0.051 };
        let middle = (hold, w, 0.044, reach);
        self.tailor((hold - Vec3::Y * 0.033, w * 0.57, 0.032, reach), middle, goods);
        self.tailor(middle, (hold + Vec3::Y * 0.042, w * 0.29, 0.017, reach), goods * 1.21);
    }
}

#[test]
fn both_poses_clear_footpaths_and_the_low_canvas() {
    for job in [Trade::Fruit, Trade::Cloth, Trade::Porter, Trade::Herbalist] {
        let mut b = Batch { frame: job.socket(), ..Default::default() };
        b.merchant(job);
        assert!(b.indices.len() / 3 <= 550);
        assert!(b.normals.iter().all(|&v| Vec3::from(v).is_normalized()));
        let foot = b.frame.translation.y;
        for (i, &xyz) in b.positions.iter().enumerate() {
            let [x, z] = b.uv[i];
            let dy = b.motion[i][0];
            let offset = if dy == 0. { Vec3::ZERO } else { Vec3::new(x, dy - 2., z) };
            for p in [Vec3::from(xyz), Vec3::from(xyz) + offset] {
                assert!(p.y >= foot - 0.001);
                match job {
                    Trade::Cloth | Trade::Fruit => {
                        assert!(p.z > 0.718 && p.z < 1.22 && p.y < 0.87);
                        if p.y < 0.616 {
                            assert!(p.z < 1.01);
                        }
                    }
                    Trade::Porter => assert!(p.x > -0.435 && p.z > 0.388 && p.z < 0.798),
                    Trade::Herbalist => assert!(p.z > 0.102 && p.z < 0.513),
                }
            }
        }
    }
}
