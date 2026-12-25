use super::*;

// One rim still on the axle, listing into a broken spoke; another has
// rolled clear and lies almost flat. Hoops are iron, hub faces are brass.
fn wheel(k: &mut Kit, center: Vec3, pitch: f32, r: f32, gap: usize) {
    let (s, c) = pitch.sin_cos();
    let up = Vec3::new(0., c, s);
    let axis = Vec3::new(0., -s, c);
    let at = |i: usize, span: f32, h: f32| {
        let (a, b) = (TAU * i as f32 / 18.).sin_cos();
        (center + span * r * (b * Vec3::X + a * up) + h * axis).to_array()
    };
    for i in gap..18 {
        let band = |k: &mut Kit, r1, h1, r2, h2, ink| {
            k.face(
                &[at(i, r1, h1), at(i + 1, r1, h1), at(i + 1, r2, h2), at(i, r2, h2)],
                ink,
            )
        };
        band(k, 1., -0.033, 1., 0.033, IRON);
        band(k, 0.83, -0.033, 0.83, 0.033, DARK);
        for h in [-0.033, 0.033] {
            band(k, 0.83, h, 0.96, h, if i % 5 == 0 { SPLIT } else { WOOD });
            band(k, 0.96, h, 1., h, STEEL);
        }
        if i % 2 == 0 {
            k.beam(at(i, 0.09, 0.), at(i, 0.88, 0.), 0.026, 0.028, WOOD);
        }
    }
    for (h1, h2, w, ink) in [
        (-0.065, 0.065, 0.077, WOOD),
        (-0.079, 0.079, 0.057, GOLD),
        (-0.088, 0.088, 0.036, IRON),
    ] {
        k.beam(at(0, 0., h1), at(0, 0., h2), w, w, ink);
    }
}

fn bronze(k: &mut Kit) {
    // Barrel settles diagonally across the carriage. Flared muzzle and a
    // deep, inset bore keep this legible against the blackened timber.
    let mouth = Vec3::new(0.591, 0.126, -0.04);
    let axis = Vec3::new(-1., 0.17, -0.25).normalize();
    let up = axis.cross(Vec3::Z).normalize();
    let side = axis.cross(up);
    let ring = |i: usize, d: f32, r: f32| {
        let (a, b) = (TAU * i as f32 / 12.).sin_cos();
        (mouth + d * axis + r * (a * up + b * side)).to_array()
    };
    let bronze = [0.281, 0.146, 0.057];
    let profile = [
        (0.063, 0., CHAR),
        (0.063, 0.061, CHAR),
        (0., 0.061, IRON),
        (0., 0.111, GOLD),
        (0.037, 0.114, bronze),
        (0.069, 0.087, GOLD),
        (0.421, 0.114, bronze),
        (0.422, 0.126, GOLD),
        (0.462, 0.126, GOLD),
        (0.463, 0.115, bronze),
        (0.758, 0.143, bronze),
        (0.783, 0.16, GOLD),
        (0.832, 0.16, bronze),
        (0.859, 0.133, bronze),
        (0.918, 0.039, bronze),
        (0.951, 0., GOLD),
    ];
    for pair in profile.windows(2) {
        let (a, u, _) = pair[0];
        let (b, v, ink) = pair[1];
        for i in 0..12 {
            k.face(
                &[ring(i, a, u), ring(i + 1, a, u), ring(i + 1, b, v), ring(i, b, v)],
                ink,
            );
        }
    }
}

pub(super) fn wreck(k: &mut Kit, gun: bool) {
    scuff(k, [-0.08, -0.035], 0.658, 0.71, CHAR);
    for (a, b, w) in [
        ([-0.61, 0.041, 0.172], [0.34, 0.087, 0.11], 0.086),
        ([-0.32, 0.057, -0.14], [0.517, 0.034, -0.19], 0.092),
        ([-0.19, 0.136, -0.328], [-0.136, 0.077, 0.31], 0.087),
        ([-0.57, 0.064, -0.406], [0.433, 0.117, 0.193], 0.067),
    ] {
        k.beam(a, b, w, w, WOOD);
        let p = Vec3::from(a);
        k.beam(
            a,
            (p + 0.173 * (Vec3::from(b) - p)).to_array(),
            w * 1.035,
            w * 1.03,
            CHAR,
        );
    }
    wheel(k, Vec3::new(-0.242, 0.205, -0.314), 0.51, 0.222, 4);
    wheel(k, Vec3::new(0.247, 0.083, 0.351), -1.489, 0.247, 0);
    if gun {
        bronze(k);
        k.dome([-0.56, 0., 0.25], 0.067, 0.113, 9, IRON);
    } else {
        k.beam([-0.595, 0.163, -0.013], [0.608, 0.052, -0.041], 0.135, 0.128, DARK);
        k.beam([-0.527, 0.157, -0.028], [-0.447, 0.145, -0.027], 0.142, 0.139, GOLD);
        k.beam([-0.462, 0.231, -0.018], [-0.064, 0.407, -0.053], 0.104, 0.089, WOOD);
        k.beam([0.231, 0.161, -0.081], [-0.127, 0.343, -0.058], 0.094, 0.093, WOOD);
        k.beam([-0.163, 0.328, -0.029], [-0.147, 0.33, 0.061], 0.056, 0.056, STEEL);
        for x in [0.241, 0.295, 0.349] {
            k.beam([x, 0.078, -0.062], [x + 0.019, 0.083, -0.061], 0.167, 0.174, SPLIT);
        }
    }
    for i in 0..8 {
        let a = 0.37 + i as f32 * 0.83;
        let (s, c) = a.sin_cos();
        let p = Vec3::new(c * 0.62, 0.018, s * 0.526);
        let q = p + Vec3::new(c * 0.149, 0.009, -s * 0.168);
        k.beam(
            p.to_array(),
            q.to_array(),
            0.041,
            0.033,
            if i % 3 == 0 { SPLIT } else { CHAR },
        );
    }
}

// A cart is not a burnt siege engine. The tilted wicker side, collapsed
// awning and broken hoop identify the trade route without inferring its
// cargo, value or direction of delivery.
pub(super) fn cart(k: &mut Kit, dye: Rgb) {
    scuff(k, [-0.025, 0.], 0.56, 0.65, DARK);
    wheel(k, Vec3::new(-0.267, 0.205, -0.263), 0.72, 0.228, 3);
    wheel(k, Vec3::new(-0.324, 0.089, 0.264), -1.39, 0.212, 0);
    for z in [-0.137, 0.146] {
        k.beam([-0.516, 0.127, z], [0.223, 0.079, z], 0.078, 0.071, WOOD);
        let length = if z < 0. { 0.518 } else { 0.819 };
        k.beam([0.179, 0.084, z], [length, 0.024, z * 1.35], 0.049, 0.041, SPLIT);
    }
    for j in 0..4 {
        let y = j as f32 * 0.044;
        k.beam(
            [-0.447, 0.164 + y, -0.139 + y * 0.75],
            [0.209 - y, 0.129 + y, -0.155 + y * 0.65],
            0.039,
            0.039,
            if j % 2 == 0 { SPLIT } else { WOOD },
        );
    }
    let stakes = [-0.41, -0.182, 0.074];
    for x in stakes {
        k.beam([x, 0.111, -0.181], [x - 0.031, 0.379, 0.021], 0.034, 0.035, DARK);
    }
    // Alternating dyed selvedges, folded over the lower shafts.
    let at = |i: usize, j: usize| {
        let t = i as f32 / 12.;
        let sag = 0.039 * (11. * t).sin();
        let (h, z) = [(0.337, -0.026), (0.29, 0.037), (0.115, 0.22), (0.024, 0.298)][j];
        [
            -0.444 + 0.58 * t + 0.064 * j as f32,
            h + sag * (1. - j as f32 / 4.),
            z + sag,
        ]
    };
    for i in 0..12 {
        for j in 0..3 {
            k.face(
                &[at(i, j), at(i, j + 1), at(i + 1, j + 1), at(i + 1, j)],
                if matches!(i, 1 | 3 | 10) { dye } else { EDGE },
            );
        }
    }
    for i in 0..7 {
        let angle = TAU * i as f32 / 8.;
        let (s, c) = angle.sin_cos();
        k.beam(
            [0.348 + 0.102 * c, 0.007, 0.319 + 0.101 * s],
            [
                0.334 + 0.11 * (angle + 0.73).cos(),
                0.023,
                0.339 + 0.089 * (angle + 0.73).sin(),
            ],
            0.019,
            0.016,
            IRON,
        );
    }
}
