use super::{
    BRASS, Frame, HIDE, IVORY, Kit, Pose, Quat, Role, TAU, Vec3, WOOD, cap, join, quad, rod,
};

fn ease(t: f32) -> f32 {
    let u = t.clamp(0., 1.);
    u * u * (3. - 2. * u)
}

pub(super) fn pose(k: &mut Kit, role: Role, phase: f32, variant: u32) -> Pose {
    let wave = TAU * phase;
    let mut pose = Pose {
        body: Frame {
            root: Vec3::new(0., 0.358, 0.),
            q: Quat::IDENTITY,
        },
        head: Quat::IDENTITY,
        hands: [Vec3::ZERO; 2],
        feet: [
            Vec3::new(-0.077, 0.038, 0.034),
            Vec3::new(0.077, 0.038, -0.042),
        ],
    };
    if phase >= 4. {
        // The same apron and head-dress duck out of sight as the counter
        // closes. The soles stay down; don't shrink the person into the floor.
        let full = phase >= 5.;
        let duck = ease(phase.fract() / 0.84);
        pose.body.root += Vec3::new(-0.026 * duck, -0.174 * duck, -0.059 * duck);
        pose.body.q = Quat::from_rotation_x(0.11 + 0.9 * duck);
        pose.head = Quat::from_rotation_x(0.35 + 0.76 * duck);
        pose.hands = [-1., 1.].map(|sign| {
            pose.body.at(
                sign * (0.107 - 0.035 * duck),
                0.122 + 0.166 * duck,
                0.138 - 0.07 * duck,
            )
        });
        if role == Role::Carrier {
            let basket = Frame {
                root: Vec3::new(-0.024 * duck, 0.401 - 0.283 * duck, 0.189 + 0.054 * duck),
                q: Quat::IDENTITY,
            };
            pose.hands = [-1., 1.].map(|side| basket.at(0.115 * side, 0., 0.));
            wicker(k, basket, variant, if full { 1. } else { 0. });
        }
        return pose;
    }
    match role {
        Role::Smith => forge(k, &mut pose, phase),
        Role::Sweeper => sweep(k, &mut pose, wave),
        Role::Vendor => sell(k, &mut pose, phase),
        Role::Carrier => carry(k, &mut pose, phase, variant),
    }
    pose
}

// A long wind-up, then a fast fall and a secondary bounce. The lower
// face of the head reaches the same billet at the half-cycle every time.
fn forge(k: &mut Kit, pose: &mut Pose, t: f32) {
    let cycle = (t + 0.13).fract();
    let lift = ease(cycle / 0.44) - ease((cycle - 0.44) / 0.19);
    let bounce = 0.16 * (ease((t - 0.5) / 0.064) - ease((t - 0.564) / 0.114));
    let h = lift + bounce;
    pose.body.root += Vec3::new(-0.025 * h, -0.027 * (1. - h), 0.018);
    pose.body.q = Quat::from_rotation_y(0.15 - 0.22 * h) * Quat::from_rotation_x(0.4 - 0.24 * h);
    pose.head = Quat::from_rotation_x(0.31 + 0.08 * h);
    let grip = Vec3::new(-0.086 - 0.099 * h, 0.395 + 0.307 * h, 0.143 - 0.083 * h);
    let tongs = Vec3::new(0.146, 0.389 + 0.017 * h, 0.176);
    pose.hands = [grip, tongs];
    let (s, c) = (1.66 * h).sin_cos();
    let along = Vec3::new(0.047, 0.147 * s, 0.147 * c);
    let normal = Vec3::new(0., c, -s);
    let head = grip + along;
    rod(k, grip - along * 0.36, head + along * 0.2, 0.019, WOOD);
    rod(
        k,
        head - normal * 0.043,
        head + normal * 0.044,
        0.054,
        [0.094, 0.108, 0.12],
    );
    rod(
        k,
        head - normal * 0.051,
        head - normal * 0.042,
        0.056,
        [0.33, 0.34, 0.32],
    );
    let iron = [0.067, 0.065, 0.064];
    for side in [-1., 1.] {
        rod(
            k,
            tongs + Vec3::new(0., 0., 0.011 * side),
            Vec3::new(0.082, 0.337, 0.29 - side * 0.015),
            0.009,
            iron,
        );
    }
    k.boxed(
        [0.033, 0.337, 0.29],
        [0.102, 0.014, 0.029],
        [0.53, 0.064, 0.006],
    );
    k.boxed(
        [-0.044, 0.337, 0.29],
        [0.06, 0.014, 0.029],
        [1.9, 0.35, 0.015],
    );
}

fn sell(k: &mut Kit, pose: &mut Pose, t: f32) {
    // Hand off across the front rail. A passing wagon can attract a wave,
    // but only a shopper actually standing at this counter gets this gesture.
    let serving = t >= 1.;
    let t = t.fract();
    let reach = ease((t - 0.07) / 0.28) - ease((t - 0.54) / 0.25);
    let wave = ease((t - 0.44) / 0.21) - ease((t - 0.8) / 0.18);
    let give = if serving { reach } else { 0. };
    let turn = (TAU * t).sin() * (1. - 0.83 * give);
    pose.body.root += Vec3::new(-0.032 * reach, -0.019 * reach, 0.018 * reach + 0.054 * give);
    pose.body.q = Quat::from_rotation_y(turn * 0.22)
        * Quat::from_rotation_x(0.1 + 0.28 * reach + 0.14 * give);
    pose.head = Quat::from_rotation_y(-0.37 * turn) * Quat::from_rotation_x(0.13 * turn);
    let fruit = Vec3::new(
        -0.086 + 0.031 * reach,
        0.406 + 0.066 * reach + 0.033 * turn,
        0.152 + 0.166 * reach + 0.081 * give,
    );
    let greeting = Vec3::new(
        0.153 + wave * (0.046 + 0.059 * (3. * TAU * t).sin()),
        0.443 + 0.263 * wave,
        0.139,
    );
    pose.hands = [fruit, greeting];
    if serving && t >= 0.54 {
        return;
    }
    let pass = if serving { ease((t - 0.32) / 0.22) } else { 0. };
    let apple = fruit
        + Vec3::new(
            0.,
            0.04 + 0.082 * (pass * TAU * 0.5).sin(),
            0.007 + 0.157 * pass,
        );
    k.drum(
        (apple - 0.021 * Vec3::Y).to_array(),
        0.016,
        0.03,
        0.026,
        6,
        [0.52, 0.039, 0.009],
    );
    k.dome(apple.to_array(), 0.03, 0.026, 6, [0.85, 0.084, 0.013]);
    rod(
        k,
        apple,
        apple + Vec3::new(0.011, 0.039, 0.),
        0.009,
        [0.098, 0.19, 0.031],
    );
}

fn sweep(k: &mut Kit, pose: &mut Pose, a: f32) {
    let arc = a.sin();
    let raise = (1. + a.cos()) * 0.5;
    pose.body.root += Vec3::new(0.037 * arc, -0.026 + 0.013 * raise, -0.01);
    pose.body.q = Quat::from_rotation_y(arc * 0.49) * Quat::from_rotation_x(0.31 - 0.13 * raise);
    pose.head = Quat::from_rotation_y(0.28 * (a + 0.23).sin()) * Quat::from_rotation_x(0.42);
    let low = Vec3::new(
        -0.07 + 0.189 * arc,
        0.106 + 0.064 * raise,
        0.3 - 0.086 * arc * arc,
    );
    let high = Vec3::new(0.157 - 0.013 * arc, 0.665, 0.129 + 0.061 * arc);
    pose.hands = [low.lerp(high, 0.46), low.lerp(high, 0.79)];
    rod(k, low, high, 0.018, WOOD);
    let tip = Vec3::new(
        low.x - 0.048 + 0.044 * arc,
        0.005 + 0.046 * raise,
        low.z + 0.033,
    );
    // The handle leans, but the flared tips stay parallel to the ground.
    let ends = |p, w, d| {
        Frame {
            root: p,
            q: Quat::IDENTITY,
        }
        .section::<8>(0., w, d)
    };
    let bristles = ends(tip, 0.073, 0.036);
    let knot = ends(tip.lerp(low, 0.74), 0.046, 0.029);
    let binding = ends(low, 0.034, 0.025);
    for i in 0..8 {
        let j = (i + 1) % 8;
        quad(
            k,
            [bristles[i], knot[i], knot[j], bristles[j]],
            if i % 2 == 0 { BRASS } else { WOOD },
        );
    }
    join(k, knot, binding, HIDE);
    cap(k, binding, HIDE);
}

// The planted foot travels backwards exactly 0.28 tiles for half a
// cycle. Only the recovery foot lifts, with its knee leading the swing.
pub(super) fn step(t: f32, side: f32) -> Vec3 {
    let (z, h) = if t < 0.5 {
        (0.14 - 0.56 * t, 0.)
    } else {
        let p = (t - 0.5) * 2.;
        (
            -0.14 + 0.28 * ease(p),
            0.068 * (std::f32::consts::PI * p).sin(),
        )
    };
    Vec3::new(side * 0.052, 0.038 + h, z)
}

fn carry(k: &mut Kit, pose: &mut Pose, t: f32, variant: u32) {
    let receiving = t >= 3.;
    let t = if receiving { t - 2. } else { t };
    let walk = !(1.0..2.0).contains(&t);
    let crouch = ease((t - 1.) / 0.4) - ease((t - 1.62) / 0.38);
    let tip = ease((t - 1.28) / 0.22) - ease((t - 1.56) / 0.16);
    let filled = if receiving {
        ease((t - 1.41) / 0.235)
    } else {
        1. - ease((t - 1.35) / 0.19)
    };
    let gait = if walk { TAU * t.fract() } else { 0. };
    let sway = gait.sin();
    let steps = if walk { t.fract() } else { 0. };
    pose.feet = [step(steps, -1.), step((steps + 0.5).fract(), 1.)];
    pose.body.root += Vec3::new(
        -0.026 * sway,
        -0.035 + 0.021 * sway * sway - 0.133 * crouch,
        -0.066 * crouch,
    );
    pose.body.q =
        Quat::from_rotation_y(-0.1 * gait.sin()) * Quat::from_rotation_x(0.074 + 0.65 * crouch);
    pose.head =
        Quat::from_rotation_y(0.12 * sway) * Quat::from_rotation_x(0.095 * filled + 0.21 * crouch);
    let mut basket = Frame {
        root: pose.body.root
            + Vec3::new(0.009 * sway, 0.078 - 0.035 * crouch, 0.189 + 0.101 * crouch),
        q: Quat::from_rotation_z(0.044 * sway) * Quat::from_rotation_x(tip * 1.73),
    };
    if receiving {
        // The basket stays upright against the counter. The knees remain
        // under the hips while the shoulders and hands go forward.
        pose.body.root += Vec3::new(0., 0.108 * crouch, 0.138 * crouch);
        pose.body.q = Quat::from_rotation_x(0.074 + 0.285 * crouch);
        basket.root =
            pose.body.root + Vec3::new(0., 0.078 + 0.055 * crouch, 0.189 + 0.083 * crouch);
        basket.q = Quat::from_rotation_x(0.046 * crouch);
    }
    pose.hands = [-1., 1.].map(|side| basket.at(0.115 * side, 0., 0.));
    wicker(k, basket, variant, filled);
}

fn wicker(k: &mut Kit, basket: Frame, variant: u32, filled: f32) {
    let base = basket.section::<8>(-0.109, 0.078, 0.058);
    let edge = basket.section::<8>(0., 0.122, 0.086);
    let lip = basket.section::<8>(0.018, 0.123, 0.087);
    cap(k, base, HIDE);
    join(k, base, edge, WOOD);
    join(k, edge, lip, BRASS);
    let inner = basket.section::<8>(0.018, 0.108, 0.076);
    for i in 0..8 {
        let j = (i + 1) % 8;
        quad(k, [lip[i], inner[i], inner[j], lip[j]], IVORY);
        quad(k, [base[j], inner[j], inner[i], base[i]], HIDE);
    }
    if filled > 0. {
        let goods = basket.section::<8>(-0.081 + 0.092 * filled, 0.108, 0.076);
        let top = basket.section::<8>(-0.076 + 0.132 * filled, 0.061, 0.041);
        let dye = if variant & 1 == 0 {
            [0.83, 0.475, 0.087]
        } else {
            [0.231, 0.351, 0.043]
        };
        join(k, goods, top, dye);
        cap(k, top, dye);
        for i in 0..7 {
            let a = TAU * (i as f32 / 6.);
            let r = if i == 6 { 0. } else { 1. };
            let fruit = basket.at(
                0.066 * r * a.cos(),
                -0.076 + (0.127 - 0.021 * r) * filled,
                0.043 * r * a.sin(),
            );
            k.dome(
                fruit.to_array(),
                0.028 * filled,
                0.032 * filled,
                8,
                dye.map(|v| v * (0.87 + 0.19 * a.sin())),
            );
        }
    }
}
