// Cut codes mirror craft/canvas.rs. Both the roof and the length of canvas
// on the roller are indexed surfaces, not a screen-space waving texture.
struct ClothPose {
    at: vec3<f32>,
    n: vec3<f32>,
    light: f32,
}

// One advecting gust over the plaza and the companies riding through
// it. Use integer harmonics of the 256-second simulation clock.
fn valley_wind(p: vec3<f32>, beat: f32) -> f32 {
    let along = dot(p.xz, vec2<f32>(0.8, 0.6));
    let eddy = dot(p.xz, vec2<f32>(-0.6, 0.8));
    return 0.58 + 0.28 * sin(beat * 45.0 - along * 0.32)
        + 0.14 * sin(beat * 81.0 + eddy * 0.55 - along * 0.91);
}

fn town_linen(
    p: vec3<f32>, n: vec3<f32>, uv: vec2<f32>, cut: vec2<f32>, tag: u32,
    right: vec3<f32>, up: vec3<f32>, front: vec3<f32>,
) -> ClothPose {
    // The envelope and all its harmonics meet at the clock wrap. Use the
    // interpolated public tick, even in towns without a staffed exchange.
    let tau = 6.2831853;
    let beat = f32(tag & 65535u) * (tau / 65536.0);
    let soft = (tag & 0x80000000u) != 0u;
    let wind = vec3<f32>(0.8, 0.0, 0.6);
    let u = uv.x + 5.0;
    let v = uv.y;
    let kind = cut.y;
    if kind > 7.5 {
        // The dish and three lower cords share ONE pendulum. No bending
        // metal and no phase difference between opposite edges of the rim.
        let swing = sin(beat * 109.0 + u * tau) * select(0.029, 0.005, soft);
        let shift = wind * swing + vec3<f32>(0.0, 2.12 * swing * swing, 0.0);
        return ClothPose(p + shift * v, n, 1.0);
    }
    let along = dot(p, wind);
    let eddy = dot(p.xz, vec2<f32>(-0.6, 0.8));
    let gust = valley_wind(p, beat);
    let strength = select(1.0, 0.18, soft) * gust;
    let ripple = beat * 146.0 - along * 1.73 + eddy * 1.29 + u * 2.38 - v * 3.87;
    let wave = 0.76 * sin(ripple) + 0.24 * sin(beat * 233.0 + u * 7.64 - v * 4.45 - along * 2.91);
    let tilt = cos(ripple);
    if kind < 1.5 {
        // Folded over a drying line or hooked to the cornice. A pressure
        // wave lags towards the hem; the top row stays on the cord.
        let load = cut.x * strength;
        let side = vec3<f32>(n.z, 0.0, -n.x);
        let push = load * (0.042 + 0.077 * wave);
        let travel = wind * push + side * (load * 0.039 * tilt);
        let lift = load * (0.016 + 0.042 * wave * wave);
        let normal = normalize(n + load * (side * (0.55 * tilt) + up * (0.94 * wave)));
        return ClothPose(p + travel + up * lift, normal, 1.28 + 0.08 * wave * load);
    }
    if kind < 2.5 {
        // Sails fill between the two rails, not at the timber. The fixed
        // lining underneath stays in shade as the outer layer rises.
        let belly = 0.52 + 0.48 * (4.0 * u * (1.0 - u));
        let fill = strength * belly * (0.56 + 0.44 * wave);
        let lift = 0.148 * cut.x * fill;
        let bend = 0.365 * (1.0 - 2.0 * v) * fill - 0.19 * cut.x * strength * tilt;
        let normal = normalize(n - front * bend - wind * (cut.x * strength * 0.12 * tilt));
        return ClothPose(p + up * lift, normal, 1.38 + 0.08 * fill);
    }
    if kind < 3.5 {
        let load = cut.x * strength;
        let flick = 0.53 + 0.47 * wave;
        let drift = load * (n * (0.127 * flick) + wind * 0.038 + up * (0.071 * flick * flick));
        return ClothPose(p + drift, normalize(n + up * (load * flick * 1.64)), 1.22);
    }

    // Only freestanding booths use these cuts. The batten runs on a pair
    // of cords; the bottom row and its timber follow the same trajectory.
    let back = kind == 5.0 || kind == 7.0;
    let amount = f32((tag >> 16u) & 255u) / 255.0;
    let travel = select(smoothstep(0.0, 0.92, amount), smoothstep(0.105, 1.0, amount), back);
    let span = select(0.728, 0.683, back);
    let reach = select(0.192, -0.018, back);
    let face = select(1.0, -1.0, back);
    let drop = mix(0.064, span, travel);
    let s = drop - span * (1.0 - v);
    let hanging = max(0.0, s);
    let outward = smoothstep(0.0, 0.43, hanging);
    let offset = up * (span * v - hanging) + front * ((outward - v) * reach);
    if kind > 5.5 {
        return ClothPose(p + offset, n, 1.0);
    }

    // Negative arclength winds on to the spindle, including the border
    // stripes. A tapered spiral keeps successive layers from coinciding.
    let wound = max(0.0, -s);
    let angle = wound / (0.0335 - 0.0055 * wound);
    let radius = 0.0335 - 0.011 * wound;
    let curl = sin(angle);
    let turn = cos(angle);
    let bundle = up * (radius * curl) + front * (face * (radius * turn - 0.0335));

    // A little slack between the two straight edges. Tension ripples from
    // the pulling end while it travels, then only the centre breathes.
    let free = 4.0 * hanging * (drop - hanging) / (span * span);
    let towing = 4.0 * travel * (1.0 - travel);
    let gather = 4.0 * tau * u + 0.93 * v + towing * (1.0 - v) * 1.73;
    let pleat = free * (0.021 * sin(gather) + 0.016 * strength * wave + 0.017 * towing);
    let slope = free * 0.49 * cos(gather);
    let r = min(1.0, hanging / 0.43);
    let bend = face * curl + reach * (6.0 / 0.43) * r * (1.0 - r);
    let normal = normalize(front * turn + up * bend - right * (face * slope));
    let shade = 1.15 + free * (0.075 * cos(gather) + 0.06 * wave * strength);
    return ClothPose(p + offset + bundle + front * (face * pleat), normal, shade);
}
