//! A catchpole (dark kettle helm) and a linen-capped mate. Articulate the
//! shoulders, feet and elbows in cart space, caching a short strip of poses
//! per task; the paired hands hold one shared grip, not two swinging tools.
use super::Kit;
use bevy::prelude::*;
use std::f32::consts::TAU;

type Dye = [f32; 3];
const HIDE: Dye = [0.105, 0.042, 0.016];
const BOOT: Dye = [0.053, 0.031, 0.018];
const BRASS: Dye = [0.56, 0.304, 0.071];
const LINEN: Dye = [0.64, 0.51, 0.326];
const SKIN: Dye = [0.464, 0.228, 0.121];
const IRON: Dye = [0.061, 0.074, 0.095];
const INDIGO: Dye = [0.025, 0.057, 0.114];
const OCHRE: Dye = [0.232, 0.078, 0.024];

#[derive(Clone, Copy, Eq, PartialEq, Hash)]
pub(super) enum Job {
    Walk,
    Haul,
    Stand,
    Wind,
    Swab,
    Light,
    Heave,
    Flinch,
}

pub(super) const KEYS: u8 = 20;

fn joint(k: &mut Kit, p: Vec3, r: f32, h: f32, d: Dye) {
    let at = |y: f32| (p + Vec3::Y * y).to_array();
    k.drum(at(-h), r * 0.54, r, h, 7, d);
    k.drum(at(0.), r, r * 0.61, h, 7, d);
}

// Elliptical sections along a bone. Shading follows the cut of each
// garment; narrow end rings catch the light above a wrist or ankle.
fn profile<const N: usize>(
    k: &mut Kit,
    a: Vec3,
    b: Vec3,
    shape: &[(f32, f32, f32)],
    depth: f32,
    dye: Dye,
) {
    let Some(axis) = (b - a).try_normalize() else {
        return;
    };
    let reference = if axis.z.abs() < 0.94 {
        Vec3::Z
    } else {
        Vec3::Y
    };
    let u = axis.cross(reference).normalize();
    let v = u.cross(axis) * depth;
    let ring = |(t, r, _): (f32, f32, f32)| -> [[f32; 3]; N] {
        std::array::from_fn(|i| {
            let (s, c) = (TAU * i as f32 / N as f32).sin_cos();
            let scallop = if N >= 12 {
                1. + 0.051 * (5. * s + c).cos()
            } else {
                1.
            };
            (a.lerp(b, t) + (u * c + v * s) * r * scallop).to_array()
        })
    };
    let mut prev = ring(shape[0]);
    k.face(&prev, dye.map(|c| c * 0.62));
    for &section in &shape[1..] {
        let next = ring(section);
        for i in 0..N {
            let j = (i + 1) % N;
            let nap = if N >= 12 {
                1. + (i as f32 * 3.21).cos() * 0.088
            } else {
                1.
            };
            k.face(
                &[prev[i], next[i], next[j], prev[j]],
                dye.map(|c| c * section.2 * nap),
            );
        }
        prev = next;
    }
    prev.reverse();
    k.face(&prev, dye);
}

fn bar(k: &mut Kit, a: Vec3, b: Vec3, r: f32, pigment: Dye) {
    if r < 0.03 {
        k.beam(a.into(), b.into(), r, r, pigment);
        return;
    }
    profile::<8>(
        k,
        a,
        b,
        &[
            (0., r * 0.49, 1.),
            (0.26, r * 0.58, 1.08),
            (0.72, r * 0.506, 0.95),
            (1., r * 0.431, 0.81),
        ],
        0.965,
        pigment,
    );
}

// Two-bone bend in the plane of the hand and a back-swept elbow.
fn arm(k: &mut Kit, shoulder: Vec3, palm: Vec3, side: f32, dye: Dye) {
    let direction = (palm - shoulder).normalize_or_zero();
    let pole = Vec3::new(side * 0.74, -1., -0.46);
    let bend = (pole - direction * direction.dot(pole)).normalize_or_zero();
    let elbow = (palm + shoulder) * 0.5
        + bend
            * (0.123_f32.powi(2) - 0.25 * palm.distance_squared(shoulder))
                .max(0.)
                .sqrt();
    joint(k, shoulder, 0.044, 0.038, dye);
    bar(k, shoulder, elbow, 0.060, dye);
    let roll = elbow.lerp(shoulder, 0.17);
    bar(k, elbow, roll, 0.065, LINEN);
    joint(k, elbow, 0.032, 0.026, SKIN);
    bar(k, elbow, palm, 0.042, SKIN);
    bar(
        k,
        elbow.lerp(palm, 0.40),
        elbow.lerp(palm, 0.86),
        0.046,
        HIDE,
    );
    joint(k, palm, 0.024, 0.024, SKIN);
    joint(
        k,
        palm + Vec3::new(-side * 0.015, 0.012, 0.004),
        0.011,
        0.011,
        SKIN,
    );
}

fn face(k: &mut Kit, c: Vec3, mate: bool) {
    let p = |x, y, z| (c + Vec3::new(x, y, z)).to_array();
    k.drum(p(0., -0.058, 0.), 0.033, 0.055, 0.049, 9, SKIN);
    k.drum(p(0., -0.009, 0.), 0.054, 0.051, 0.039, 9, SKIN);
    k.taper(
        p(0., -0.029, 0.053),
        [0.020, 0.022],
        [0.009, 0.012],
        0.033,
        SKIN,
    );
    profile::<10>(
        k,
        c + Vec3::new(0., -0.08, 0.031),
        c + Vec3::new(0., -0.026, 0.019),
        &[
            (0., 0.009, 1.),
            (0.28, 0.033, 0.75),
            (0.82, 0.045, 1.),
            (1., 0.041, 1.2),
        ],
        0.86,
        if mate { HIDE } else { BOOT },
    );
    for s in [-1., 1.] {
        k.boxed(p(s * 0.021, -0.005, 0.047), [0.020, 0.008, 0.008], BOOT);
        joint(k, c + Vec3::new(s * 0.049, -0.018, 0.), 0.009, 0.014, SKIN);
    }
    for i in -3..=3 {
        let a = i as f32 * 0.47;
        joint(
            k,
            c + Vec3::new(0.046 * a.sin(), -0.011, -0.045 * a.cos()),
            0.016,
            0.034 + a.cos() * 0.008,
            HIDE.map(|x| x * (1. + a.sin() * 0.25)),
        );
    }
    if mate {
        k.dome(p(0., 0.012, -0.012), 0.066, 0.061, 9, LINEN);
        k.drum(
            p(0., 0.006, 0.),
            0.059,
            0.065,
            0.022,
            10,
            [0.81, 0.683, 0.476],
        );
        k.drum(p(0., 0.024, 0.), 0.065, 0.061, 0.008, 10, OCHRE);
        k.beam(
            p(-0.05, 0.02, -0.03),
            p(-0.07, -0.053, -0.083),
            0.030,
            0.012,
            LINEN,
        );
    } else {
        k.dome(p(0., 0.017, 0.), 0.065, 0.061, 10, IRON);
        k.drum(
            p(0., 0.007, 0.),
            0.094,
            0.066,
            0.019,
            12,
            [0.186, 0.207, 0.232],
        );
        k.drum(p(0., 0.025, 0.), 0.067, 0.065, 0.009, 12, BRASS);
        k.drum(p(0., 0.074, 0.), 0.016, 0.010, 0.011, 7, BRASS);
        for i in 0..10 {
            let a = i as f32 * TAU / 10.;
            joint(
                k,
                c + Vec3::new(0.068 * a.sin(), 0.029, 0.068 * a.cos()),
                0.004,
                0.004,
                BRASS,
            );
        }
        for i in 0..8 {
            let crown = |t: f32| {
                let a = t * TAU / 16.;
                p(0., 0.018 + 0.062 * a.sin(), 0.065 * a.cos())
            };
            k.beam(
                crown(i as f32),
                crown((i + 1) as f32),
                0.011,
                0.008,
                [0.17, 0.21, 0.25],
            );
        }
    }
}

pub(super) fn build(k: &mut Kit, job: Job, frame: u8, mate: bool) {
    let t = frame as f32 / f32::from(KEYS);
    let (sin, cos) = (TAU * t).sin_cos();
    let effort = if job == Job::Flinch { t } else { 0. };
    let pace = if matches!(job, Job::Walk | Job::Haul) {
        1.
    } else {
        0.
    };
    let push = match job {
        Job::Heave => t,
        Job::Haul => 0.55 + 0.18 * sin,
        _ => 0.,
    };
    let roll = if job == Job::Wind { cos } else { 0. };
    let sway = if job == Job::Swab { sin } else { 0. };
    // The back heel rolls up, hips pass the planted knee and elbows
    // extend into the stroke. The marching grip stays close to the cart.
    let brace = if job == Job::Heave { push } else { 0. };
    let dye = if mate { OCHRE } else { INDIGO };
    let lower = 0.013 * pace * sin.abs() - 0.043 * effort - 0.024 * push + 0.007 * roll;
    let hip = Vec3::new(
        0.009 * pace * sin,
        0.303 + lower,
        -0.015 - 0.019 * effort + 0.025 * brace,
    );
    let chest = hip
        + Vec3::new(
            0.022 * sway,
            0.186 + 0.004 * cos - 0.027 * push - 0.009 * brace,
            0.016 + 0.055 * push - 0.054 * effort
                + 0.021 * pace
                + 0.023 * sway.abs()
                + 0.021 * brace,
        );
    for s in [-1., 1.] {
        let lift = 0.045 * (cos * s).max(0.) * pace;
        let foot = Vec3::new(
            s * 0.058,
            0.037 + lift,
            0.136 * s * sin * pace + (1. - pace) * s * 0.073,
        );
        let thigh = hip + Vec3::X * s * 0.044;
        let knee = foot.lerp(thigh, 0.5)
            + Vec3::new(
                s * 0.005,
                0.014,
                0.036 + lift + 0.052 * effort - 0.024 * pace * sin.abs(),
            );
        bar(k, thigh, knee, 0.071, [0.18, 0.149, 0.112]);
        joint(k, knee, 0.036, 0.041, [0.211, 0.159, 0.089]);
        bar(k, knee, foot, 0.054, BOOT);
        bar(k, knee.lerp(foot, 0.17), knee.lerp(foot, 0.31), 0.064, HIDE);
        let heel = if s < 0. { 0.024 * brace } else { 0. };
        profile::<8>(
            k,
            foot + Vec3::new(0., -0.014 + heel, -0.034),
            foot + Vec3::new(0.01 * s, -0.017, 0.077),
            &[
                (0., 0.024, 1.),
                (0.34, 0.033, 1.),
                (0.79, 0.03, 1.15),
                (1., 0.018, 1.16),
            ],
            0.68,
            BOOT,
        );
    }
    let hem = hip - 0.071 * Vec3::Y;
    profile::<16>(
        k,
        hem,
        chest,
        &[
            (0., 0.109, 1.),
            (0.09, 0.102, 0.86),
            (0.28, 0.096, 1.),
            (0.48, 0.072, 0.78),
            (0.58, 0.083, 0.64),
            (0.63, 0.09, 1.04),
            (0.68, 0.087, 0.78),
            (0.82, 0.101, 0.94),
            (0.94, 0.099, 1.09),
            (1.02, 0.065, 0.97),
        ],
        0.776,
        dye,
    );
    profile::<16>(
        k,
        hem,
        hem.lerp(chest, 0.03),
        &[(0., 0.111, 1.), (1., 0.108, 1.)],
        0.785,
        if mate { HIDE } else { [0.198, 0.121, 0.041] },
    );
    let belt = hip.lerp(chest, 0.31);
    profile::<16>(
        k,
        belt,
        hip.lerp(chest, 0.44),
        &[(0., 0.086, 1.), (0.8, 0.087, 1.), (1., 0.091, 1.56)],
        0.836,
        BOOT,
    );
    k.boxed(
        (belt + Vec3::new(0., 0.013, 0.072)).into(),
        [0.031, 0.020, 0.011],
        BRASS,
    );
    k.taper(
        (belt + Vec3::new(-0.083, -0.047, 0.)).into(),
        [0.044, 0.062],
        [0.037, 0.069],
        0.061,
        HIDE,
    );
    bar(
        k,
        belt + Vec3::new(0.051, 0.02, 0.064),
        chest + Vec3::new(-0.050, 0.012, 0.062),
        0.025,
        HIDE,
    );
    k.drum(chest.into(), 0.063, 0.047, 0.035, 9, LINEN);
    face(
        k,
        chest + Vec3::new(0., 0.083 - 0.033 * effort, 0.028 + 0.013 * push),
        mate,
    );

    let handle = Vec3::new(0.069 * cos, 0.406 + 0.069 * sin, 0.191);
    // Front-facing pass: the loader stands one hand-width off the bore,
    // the two palms travel along the shared rod instead of across it.
    let shaft = Vec3::new(0.079, 0.479, 0.152 + 0.052 * sin);
    let axis = Vec3::new(0., -0.09, 0.996);
    for s in [-1., 1.] {
        let shoulder = chest + Vec3::new(0.083 * s, -0.011, 0.015);
        let palm = match job {
            Job::Wind => handle + Vec3::new(s * 0.014, 0., -s * 0.019),
            Job::Swab => shaft + axis * (s * 0.056),
            Job::Light => Vec3::new(0.068 * s, 0.402 + 0.058 * t, 0.18 + 0.033 * t),
            Job::Heave => Vec3::new(0.073 * s, 0.352 - 0.014 * push, 0.152 + 0.138 * push),
            Job::Haul => Vec3::new(0.073 * s, 0.324 + 0.026 * push, 0.193 + 0.042 * push),
            Job::Walk => shoulder + Vec3::new(s * 0.018, -0.202, 0.047 - 0.102 * s * sin),
            Job::Stand => Vec3::new(s * 0.077, 0.350 + 0.008 * cos, 0.127),
            Job::Flinch => Vec3::new(s * 0.098, 0.348 + 0.175 * effort, 0.119 - 0.053 * effort),
        };
        arm(k, shoulder, palm, s, dye);
    }
    match job {
        Job::Swab => {
            let base = shaft - axis * 0.24;
            let ferrule = shaft + axis * 0.27;
            bar(k, base, ferrule, 0.018, HIDE);
            bar(k, ferrule, ferrule - axis * 0.067, 0.044, LINEN);
            bar(
                k,
                ferrule - axis * 0.067,
                ferrule - axis * 0.080,
                0.028,
                BRASS,
            );
        }
        Job::Light => {
            let ember = Vec3::new(-0.044, 0.518 - 0.109 * t, 0.316 + 0.038 * t);
            bar(
                k,
                Vec3::new(0.093, 0.356 + 0.095 * t, 0.12),
                ember,
                0.018,
                HIDE,
            );
            joint(k, ember, 0.016, 0.017, [2.8, 0.46, 0.045]);
        }
        _ => {}
    }
}
