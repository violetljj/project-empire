//! Pin the clasp and purse to the front band of the actual garment.
//! This is a flexible surface: use its own short patch of the Spine blend,
//! not a distant rigid point on the back or one of the moving thighs.
use super::*;

pub(super) const BAND: &str = "front belt";
const LOOPS: [u8; 3] = [86, 46, 28];
const BUCKLE: [u8; 3] = [158, 113, 61];

pub(super) fn gather(
    points: &[[f32; 3]],
    joints: &[[u16; 4]],
    weights: &[[f32; 4]],
    slots: &[Option<&str>],
) -> Bone {
    let mut band = Bone::default();
    let Some(spine) = slots.iter().position(|s| *s == Some("Spine")) else {
        return band;
    };
    for (i, ((p, js), ws)) in points.iter().zip(joints).zip(weights).enumerate() {
        if !(0.383..0.424).contains(&p[1]) || p[0].abs() > 0.085 || !(0.032..0.094).contains(&p[2])
        {
            continue;
        }
        if js
            .iter()
            .zip(ws)
            .any(|(&j, &w)| j as usize == spine && w > 0.54)
        {
            band.ids.push(i);
            band.points.push(Vec3::from(*p));
        }
    }
    band
}

pub(super) fn carve(c: &mut Carver, nose: Vec3) {
    let p = c.points(BAND);
    let front = |x: f32| {
        p.iter()
            .filter(|v| (v.x - x).abs() < 0.017)
            .map(|v| v.z)
            .reduce(f32::max)
    };
    let (Some(z), Some(far), Some(near)) = (front(0.), front(-0.072), front(-0.045)) else {
        return;
    };
    if p.len() < 10 || z < 0.062 || far > z || near > z + 0.003 {
        return;
    }
    let y = if nose.y > 0.66 { 0.409 } else { 0.404 };
    let at = |x: f32, d: f32| Vec3::new(x, y + d, z + 0.003 - x.abs() * 0.22);
    // Bowed brass frame, tongue and a leather keeper.
    for sign in [-1., 1.] {
        let x = 0.015 * sign;
        let dy = 0.010 * sign;
        c.taper(BAND, at(x, -0.011), at(x, 0.011), 0.0029, 0.0028, BUCKLE, 5);
        for side in [-1., 1.] {
            c.taper(
                BAND,
                at(0., dy),
                at(side * 0.016, dy),
                0.0026,
                0.0025,
                BUCKLE,
                5,
            );
        }
    }
    c.taper(
        BAND,
        at(-0.015, 0.),
        at(0.006, 0.),
        0.0027,
        0.0017,
        BUCKLE,
        5,
    );
    c.taper(
        BAND,
        at(0.026, -0.013),
        at(0.026, 0.013),
        0.0045,
        0.0045,
        LOOPS,
        6,
    );

    // Hang the flap at the hip, outside the hem but tucked under the
    // belt. The bag is a flattened gusset, not a round ball.
    let rot = Quat::from_rotation_y(-0.69) * Quat::from_rotation_z(0.075);
    let root = Vec3::new(-0.065, y - 0.004, (far + near) * 0.5 + 0.003);
    let loc = |x, y, z| root + rot * Vec3::new(x, y, z) * 0.001;
    for u in [-13., 13.] {
        c.taper(
            BAND,
            loc(u, 12., -5.),
            loc(u, -17., 7.),
            0.005,
            0.005,
            LOOPS,
            5,
        );
    }
    // A folded front flap with a low centre. The sides taper back
    // into the pocket rather than bulging out like round studs.
    let Some(frame) = c.frame(BAND) else { return };
    let start = c.vertices.len() as u32;
    for (level, width, depth, bow, colour) in [
        (-6., 23., 7., 0., [66, 37, 24]),
        (-13., 28., 14., 0., [111, 69, 42]),
        (-24., 28., 18., 7., [103, 59, 33]),
        (-25., 27., 15., 7., [53, 29, 21]),
        (-42., 26., 15., 3., [83, 46, 29]),
        (-51., 22., 7., 2., [63, 37, 24]),
    ] {
        let ring = c.vertices.len() as u32;
        for (x, z) in [
            (1., 0.),
            (0.95, 0.75),
            (0.78, 0.93),
            (0., 1.),
            (-0.78, 0.93),
            (-0.95, 0.75),
            (-1., 0.),
            (-0.8, -0.9),
            (0., -1.),
            (0.8, -0.9),
        ] {
            let point = loc(x * width, level - bow * z, 8. + z * depth);
            let n = rot * Vec3::new(x * x * x, (level + 27.) * 0.024, z).normalize();
            c.point(frame, point, n, colour);
        }
        if ring > start {
            for i in 0..10 {
                let a = ring + i;
                let b = ring + (i + 1) % 10;
                c.indices.extend([a - 10, b - 10, a, b - 10, b, a]);
            }
        }
    }
    for i in 1..9 {
        c.indices.extend([
            start,
            start + i + 1,
            start + i,
            start + 50,
            start + 50 + i,
            start + 51 + i,
        ]);
    }
    for (at, size, colour) in [
        (loc(1., -34., 23.), [6., 12., 3.], [92, 52, 31]),
        (loc(1., -35., 26.), [3.6, 3.6, 2.], BUCKLE),
    ] {
        c.ellipsoid(BAND, at, Vec3::from(size) * 0.001, rot, colour, 8, 4);
    }
}
