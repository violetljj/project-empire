//! Fit the shared human sculpt by its visible nose and jaw, not the height
//! of a hat. Enclosed helms and the taller mounted skeletons are separate.
use super::*;

const HEAD: &str = "Head";
const BRASS: [u8; 3] = [185, 139, 81];
const HIDE: [u8; 3] = [89, 52, 31];

fn mm(x: f32, y: f32, z: f32) -> Vec3 {
    Vec3::new(x, y, z) * 0.001
}

pub(super) fn carve(
    c: &mut Carver,
    points: &[[f32; 3]],
    joints: &[[u16; 4]],
    weights: &[[f32; 4]],
    slots: &[Option<&str>],
) {
    if c.frame(HEAD).is_none() {
        return;
    }
    let head = c.points(HEAD);
    let high = head.iter().map(|p| p.y).fold(0., f32::max);
    if slots.contains(&Some("HorseHead")) || slots.contains(&Some("CamelHead")) {
        helm(c);
        return;
    }
    let Some(id) = slots.iter().position(|slot| *slot == Some(HEAD)) else {
        return;
    };
    // The tip of the common face is blended slightly towards Neck.
    // Ignore rigid helmets, brims and nose guards. Check for the lip below.
    let skin = points
        .iter()
        .zip(joints)
        .zip(weights)
        .filter_map(|((p, js), w)| {
            let k = js.iter().position(|j| *j as usize == id)?;
            (w[k] > 0.7 && w[k] < 0.98 && p[0].abs() < 0.012).then(|| Vec3::from(*p))
        });
    let Some(nose) = skin
        .clone()
        .filter(|p| p.x.abs() < 0.002 && (0.61..0.69).contains(&p.y))
        .max_by(|a, b| a.z.total_cmp(&b.z))
    else {
        return;
    };
    if !(0.038..0.056).contains(&nose.z)
        || !skin.clone().any(|p| {
            let d = nose - p;
            (0.009..0.021).contains(&d.y) && (0.003..0.011).contains(&d.z)
        })
    {
        return;
    }
    let wide = head.iter().any(|p| p.x.abs() > 0.08);
    let brim = head.iter().any(|p| p.x.abs() > 0.056);
    let scale = (nose.z / 0.0516).clamp(0.84, 1.04);
    // The extra brow and mouth must not show on a solid mask or visor.
    let covered = head.iter().any(|p| {
        let d = (*p - nose) / scale;
        d.x.abs() < 0.022 && (-0.018..0.011).contains(&d.y) && d.z > 0.001
    });
    if !covered {
        super::portrait::features(c, nose, scale, brim, wide);
    }
    super::hands::dress(c, points, joints, weights, slots, nose.y > 0.66);
    if !brim && (0.058..0.100).contains(&(high - nose.y)) {
        hood(c, nose, high);
    }
    if !wide {
        super::satchel::carve(c, nose);
    }
    quiver(c);
}

fn hood(c: &mut Carver, nose: Vec3, high: f32) {
    // Rolled edge and rivets on either side of the cowl.
    let dy = high - nose.y;
    for side in [-1.0_f32, 1.] {
        let line = [
            (0., 0.72, -10.),
            (16., 0.60, -12.),
            (30., 0.35, -18.),
            (33., 0.03, -23.),
            (31., -0.37, -29.),
        ];
        let at = |(x, y, z)| nose + mm(x * side, 0., z) + Vec3::Y * (dy * y);
        for pair in line.windows(2) {
            c.taper(
                HEAD,
                at(pair[0]),
                at(pair[1]),
                0.0030,
                0.0032,
                [105, 68, 42],
                5,
            );
        }
        c.ellipsoid(
            HEAD,
            at((33., 0.04, -23.)),
            mm(4.5, 4.5, 4.5),
            Quat::IDENTITY,
            BRASS,
            5,
            3,
        );
    }
}

fn quiver(c: &mut Carver) {
    let back = c.points("Chest");
    if !back
        .iter()
        .any(|p| p.distance(mm(-138., 580., -83.)) < 0.008)
        || !back
            .iter()
            .any(|p| p.distance(mm(-129., 570., -94.)) < 0.009)
    {
        return;
    }
    // Outer shafts splay from the measured rim. Split vanes catch
    // alternating light; they move with the back, not the bow hand.
    for (j, (dx, dz, h)) in [
        (-10., -10., 107.),
        (3., 9., 90.),
        (12., -6., 118.),
        (-9., 7., 126.),
    ]
    .into_iter()
    .enumerate()
    {
        let root = mm(-125. + dx, 484., -83. + dz);
        let tip = root + mm(-18. + dx * 0.58, h, dz * 0.78);
        let axis = (tip - root).normalize();
        c.taper("Chest", root, tip, 0.0024, 0.002, [142, 99, 56], 5);
        c.taper(
            "Chest",
            tip - axis * 0.012,
            tip - axis * 0.006,
            0.003,
            0.003,
            HIDE,
            5,
        );
        for blade in 0..3 {
            let angle = std::f32::consts::TAU / 3. * blade as f32 + 0.73 * j as f32;
            let side = Vec3::new(angle.sin(), 0., angle.cos());
            let a = tip - axis * 0.045;
            let b = tip - axis * 0.011;
            let feather = [a, b + side * 0.0085 - axis * 0.005, b];
            let tint = if blade == 1 {
                [132, 83, 50]
            } else {
                [201, 177, 136]
            };
            c.triangle("Chest", feather, tint);
            c.triangle("Chest", [feather[2], feather[1], feather[0]], tint);
        }
    }
}

fn helm(c: &mut Carver) {
    let head = c.points(HEAD);
    // Only the enclosed bascinet with a separate horizontal visor.
    if ![mm(52., 945., -20.), mm(0., 927., 50.), mm(0., 1000., -36.)]
        .iter()
        .all(|p| head.iter().any(|v| v.distance(*p) < 0.016))
    {
        return;
    }
    for side in [-1.0_f32, 1.] {
        let at = |x, y, z| mm(side * x, y, z);
        c.ellipsoid(
            HEAD,
            at(49., 930., -10.),
            mm(6., 11., 11.),
            Quat::IDENTITY,
            [76, 72, 64],
            8,
            4,
        );
        c.ellipsoid(
            HEAD,
            at(54., 930., -10.),
            mm(4., 6., 6.),
            Quat::IDENTITY,
            BRASS,
            7,
            3,
        );
        for (x, z) in [(15., 43.), (31., 32.), (42., 15.)] {
            c.ellipsoid(
                HEAD,
                at(x, 948., z),
                Vec3::splat(0.0037),
                Quat::IDENTITY,
                BRASS,
                5,
                3,
            );
        }
    }
}
