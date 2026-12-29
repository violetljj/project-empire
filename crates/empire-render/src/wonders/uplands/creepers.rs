//! Rain gathers in a few horizontal beds. A creeping fern has finely
//! separated leaflets; three-lobed ivy hangs over the projecting stone.
use super::{Kit, TAU, quad};
use bevy::prelude::*;

const SHADE: Vec3 = Vec3::new(0.024, 0.049, 0.014);
const LEAF: Vec3 = Vec3::new(0.088, 0.146, 0.039);
const DRY: Vec3 = Vec3::new(0.256, 0.219, 0.048);

fn blade(k: &mut Kit, points: [Vec3; 3], tint: Vec3) {
    let [a, b, c] = points;
    let normal = (b - a).cross(c - a);
    let order = if normal.y + normal.z >= 0. {
        points
    } else {
        [a, c, b]
    };
    k.face(&order.map(|p| p.to_array()), tint.to_array());
}

// A bent central rachis, staggered lanceolate pinnae, one terminal blade.
pub(super) fn frond(k: &mut Kit, root: Vec3, reach: Vec3, seed: f32) {
    let length = reach.length();
    let bend = Vec3::new(0.33 * seed.cos(), 1., 0.18 * seed.sin()) * length;
    let along = |t: f32| root + reach * t + bend * (0.69 * t * (1. - t));
    let up = Vec3::new(0.32 * seed.sin(), 0.77, 0.52);
    let across = up.cross(reach).normalize_or(Vec3::X) * length;
    let mut last = root;
    for i in 1..=6 {
        let t = i as f32 / 6.;
        let point = along(t);
        let rib = across * 0.013;
        quad(
            k,
            [last - rib, point - rib, point + rib, last + rib],
            LEAF * 0.67,
        );
        let colour = LEAF.lerp(DRY, 0.29 + 0.27 * (seed + t).sin()) * (0.58 + 0.68 * t);
        let width = (t * 3.05).sin().max(0.);
        for sign in [-1., 1.] {
            let base = along(t - 0.052 + sign * 0.032);
            let tip = base + reach * 0.15 + across * (sign * width * 0.224)
                - Vec3::Y * (0.052 * width * length);
            let mid = base.lerp(tip, 0.46) + up * (0.026 * length);
            let span = reach * 0.073;
            blade(k, [base, tip, mid - span], colour * 0.78);
            blade(k, [base, mid + span, tip], colour * 1.11);
        }
        last = point;
    }
}

// A stem searches for cracks, binds around the lip, then drops out of
// the wall. Express the large gestures first: two clumps, a bare run and
// a tapering shoot. With evenly spaced pairs the same geometry read as a zip.
fn ivy(k: &mut Kit, start: Vec3, reach: Vec3, count: usize, seed: f32) {
    let trace = |t: f32| {
        let bow = (t * (TAU * 0.5)).sin();
        let crook = (t * 7.7 + seed).sin() * 0.055 * bow;
        let roll = (t * reach.y.abs() * 2.9).min(1.);
        start
            + reach * t
            + Vec3::new(
                crook,
                -0.021 * bow,
                0.063 * (roll * TAU * 0.5).sin() - 0.054 * roll + 0.023 * bow,
            )
    };
    let mut p = start - Vec3::Z * 0.047;
    let mut edge = Vec3::X * 0.008;
    for i in 0..count {
        let j = i as f32;
        let phase = seed + j * 2.417;
        let (a, b) = phase.sin_cos();
        let t = ((j + 1.) / count as f32 + 0.017 * b).min(1.);
        let next = trace(t);
        let width = Vec3::Z.cross(next - p).normalize_or(Vec3::X) * (0.008 - 0.004 * t);
        quad(
            k,
            [p - edge, next - width, next + width, p + edge],
            SHADE * (1.2 + t),
        );
        p = next;
        edge = width;
        let side = if i % 2 == 0 { 1. } else { -1. };
        if i + 1 < count && (6.74 * t + seed).cos() > 0.91 {
            continue;
        }
        let length = (0.132 - 0.078 * t * t) * (1. + 0.25 * b);
        let lean = Vec3::new(side * (0.59 + 0.37 * a), -0.73 - 0.19 * b, 0.18 + 0.19 * a);
        let fade = (0.045 + 0.16 * b + 0.38 * t * t).clamp(0., 0.62);
        let tint = LEAF.lerp(DRY, fade) * (0.95 + 0.18 * a);
        leaflet(k, p, lean.normalize() * length, phase, tint);
        // Crowded nodes throw shorter shoots into the sun, often at
        // right angles to the long leaf that points towards the ground.
        if a < -0.46 && t < 0.85 {
            let up = Vec3::new(-side * 0.86, 0.18 + b * 0.61, 0.26);
            leaflet(k, p, up * (0.682 * length), seed - phase, tint * 1.17);
        }
    }
}

// A pair of lobes, a folded vein and a single drooping tip. Adjacent
// leaves take different banks in the light. Each blade is an indexed
// patch: no split border faces or air between the halves of a leaf.
fn leaflet(k: &mut Kit, base: Vec3, d: Vec3, phase: f32, tint: Vec3) {
    let axis = d.normalize();
    let turn = Vec3::new(0.46 * phase.sin(), 0.53 + 0.21 * phase.cos(), 1.);
    let flank = turn.cross(axis).normalize_or(Vec3::X);
    let normal = axis.cross(flank);
    let size = d.length();
    k.relief(2, 5, |i, j| {
        let side = i as f32 - 1.;
        let (along, width, fold) = [
            (0., 0.018, 0.),
            (0.17, 0.244, 0.075),
            (0.28, 0.453, 0.10),
            (0.41, 0.241, 0.146),
            (0.57, 0.269, 0.136),
            (1., 0.012, -0.068),
        ][j];
        let hinge = 1. - side.abs();
        let lobe = width * (1. + side * 0.17 * phase.cos());
        let lift = fold + lobe * (0.2 * hinge + 0.17 * side * phase.sin());
        let p = base
            + d * (along + 0.105 * side * width)
            + (normal * lift + flank * (side * lobe)) * size;
        (p, tint * (0.59 + 0.58 * along + 0.14 * side + 0.36 * hinge))
    });
}

// Mats have an irregular, low edge sunk into the stone. Leave stretches
// of bare edge between the small clumps, especially around the crest.
fn moss(k: &mut Kit, root: Vec3, length: f32, seed: f32) {
    let tuft = |i: usize| {
        let u = i as f32 / 14.;
        let wave = (u * 21. + seed).sin();
        let toe = (u * 7.4 + seed).sin();
        let fine = (u * 63.1 + seed).sin();
        let f = (TAU * 0.5 * u).sin().max(0.);
        let breadth = (0.099 + 0.013 * fine + 0.019 * wave) * (0.21 + 0.79 * f);
        let crown = f * (0.062 + 0.017 * toe + 0.021 * wave + 0.013 * fine);
        let p = root
            + Vec3::new(
                (u - 0.5) * length * 1.37,
                -0.027,
                0.028 * wave + 0.016 * toe,
            );
        (p, breadth, crown, fine)
    };
    k.relief(14, 4, |i, j| {
        let (p, breadth, crown, fine) = tuft(i);
        let (v, hump, light) = [
            (-1., -0.11, 0.39),
            (-0.73, 0.73, 0.75),
            (0., 1.23, 1.1),
            (0.65, 0.94, 0.78),
            (1., 0.09, 0.33),
        ][j];
        let flare = (seed + 4.4 * i as f32 + j as f32).cos();
        let lichen = LEAF.lerp(DRY, 0.24 + 0.14 * fine + 0.156 * flare);
        (
            p + Vec3::new(0.006 * flare, hump * crown, v * breadth),
            lichen * light,
        )
    });
    for i in [3, 5, 6, 10, 11] {
        let (p, _, crown, fine) = tuft(i);
        let stem = p + Vec3::Y * (crown * 0.84);
        let tip = p + Vec3::new(fine * 0.042, crown * 1.36 + 0.028, 0.034);
        blade(
            k,
            [stem - Vec3::X * 0.009, stem + Vec3::X * 0.009, tip],
            DRY * 0.78,
        );
    }
}

// Rot has opened the joint at the crown. The sheltered, shortened
// fragment has a bed of ferns; the exposed one only a trailing runner.
pub(super) fn summit(k: &mut Kit, root: Vec3, dir: f32, tall: bool) {
    let v = |x, y, z| Vec3::new(dir * x, y, z);
    moss(k, root, if tall { 0.19 } else { 0.31 }, 3.7 * dir);
    if tall {
        ivy(
            k,
            root + v(-0.036, 0.03, 0.089),
            v(-0.24, -0.78, 0.094),
            11,
            2.12,
        );
        ivy(
            k,
            root + v(-0.061, 0., 0.107),
            v(0.121, -0.356, 0.067),
            6,
            4.1,
        );
    } else {
        for i in 0..6 {
            let a = i as f32 * 2.4;
            frond(
                k,
                root,
                v(0.392 * a.cos(), 0.274 + 0.117 * a.sin(), 0.21 * a.sin()),
                dir + a,
            );
        }
        ivy(
            k,
            root + v(0.069, 0., 0.094),
            v(0.137, -0.51, 0.068),
            7,
            -1.7,
        );
    }
}

pub(super) fn joints(k: &mut Kit, dir: f32, tall: bool) {
    let v = |x, y, z| Vec3::new(dir * x, y, z);
    if tall {
        // The shelter of the surviving arch is wet on its outer side.
        moss(k, v(-0.497, 2.68, 0.55), 0.348, dir);
        moss(k, v(0.491, 2.705, 0.579), 0.186, dir + 3.);
        moss(k, v(-0.066, 1.129, 0.526), 0.349, dir + 0.4);
        ivy(
            k,
            v(-0.359, 2.669, 0.686),
            v(-0.11, -0.913, 0.056),
            12,
            2.73,
        );
        ivy(k, v(-0.483, 2.665, 0.68), v(-0.112, -0.415, 0.044), 6, 0.18);
        ivy(k, v(0.523, 2.695, 0.62), v(0.041, -0.18, 0.028), 3, dir);
        // A surviving root traps the runner between the wet courses.
        ivy(
            k,
            v(-0.596, 1.183, 0.729),
            v(-0.297, -1.017, 0.119),
            17,
            -0.828,
        );
        ivy(
            k,
            v(-0.597, 1.168, 0.732),
            v(-0.368, -0.291, -0.071),
            7,
            1.414,
        );
    } else {
        // One long runner follows the jamb, turns along the lower course
        // and escapes onto the ledge. Leave the face of the seal open.
        moss(k, v(0.317, 2.705, 0.555), 0.471, dir - 5.1);
        moss(k, v(0.493, 1.129, 0.595), 0.277, dir + 1.38);
        let top = v(0.351, 2.71, 0.628);
        let reach = v(0.161, -1.51, 0.064);
        ivy(k, top, reach, 18, -1.36);
        ivy(
            k,
            top + v(-0.129, -0.04, 0.),
            v(0.154, -0.519, 0.043),
            7,
            1.57,
        );
        ivy(k, top + reach, v(-0.261, -0.303, 0.118), 6, -2.25);
    }
    let cradle = if tall { -0.136 } else { 0.548 };
    for i in 0..(if tall { 3 } else { 5 }) {
        let t = i as f32 + if tall { 0.641 } else { 0.17 };
        frond(
            k,
            v(cradle + 0.036 * t.cos(), 1.086, 0.552),
            v(
                0.298 * (2.31 * t).cos(),
                0.159 + 0.13 * t.sin(),
                0.138 + t * 0.041,
            ),
            t + dir,
        );
    }
}
