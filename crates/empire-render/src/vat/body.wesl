struct Pose {
    position: vec3<f32>,
    normal: vec3<f32>,
}

// Fourth-order rotation around a local pivot. Moving the normal with
// the surface keeps the cloth highlights attached to the animated pose.
fn pivot_pose(pose: Pose, pivot: vec3<f32>, turn: vec3<f32>) -> Pose {
    let arc = cross(turn, pose.position - pivot);
    let angle2 = dot(turn, turn);
    let s = 1.0 - angle2 / 6.0;
    let c = 0.5 - angle2 / 24.0;
    let p = pose.position + s * arc + c * cross(turn, arc);
    let dn = cross(turn, pose.normal);
    let n = normalize(pose.normal + s * dn + c * cross(turn, dn));
    return Pose(p, n);
}

// Motion codes come from vat/clock.rs. A guard, fall or recoil is not a
// strike, even if it occupies the old attack slot on another rig.
fn striking(action: u32) -> bool {
    return action == 1u || action >= 10u;
}

fn travelling(action: u32) -> bool {
    return action >= 3u && action <= 5u;
}

fn pulse(t: f32, start: f32, peak: f32, end: f32) -> f32 {
    return smoothstep(start, peak, t) - smoothstep(peak, end, t);
}

// Signed load, not a retiming of the baked hands or the damage event.
// A bow stores force in the draw. A stock kicks *after* the shot. The
// lighter first tap of a building cycle precedes the seated second blow.
fn effort(t: f32, action: u32) -> f32 {
    if action == 10u {
        return -0.78 * pulse(t, 0.04, 0.46, 0.62) + 0.26 * pulse(t, 0.56, 0.65, 0.94);
    }
    if action == 11u || action == 12u {
        let recoil = select(0.45, 1.0, action == 12u);
        return 0.32 * pulse(t, 0.02, 0.38, 0.85) - recoil * pulse(t, 0.55, 0.60, 0.79)
            + 0.12 * pulse(t, 0.67, 0.79, 0.97);
    }
    if action == 6u {
        return -0.31 * pulse(t, 0.0, 0.23, 0.39) + 0.76 * pulse(t, 0.26, 0.43, 0.60)
            - 0.22 * pulse(t, 0.48, 0.62, 0.73) + pulse(t, 0.64, 0.77, 0.99);
    }
    if action == 2u {
        return -0.47 * pulse(t, 0.03, 0.36, 0.53) + pulse(t, 0.39, 0.57, 0.97);
    }
    if action == 13u {
        return -0.64 * pulse(t, 0.02, 0.33, 0.52) + pulse(t, 0.36, 0.61, 1.0);
    }
    if action == 14u {
        return -0.52 * pulse(t, 0.02, 0.38, 0.54) + pulse(t, 0.40, 0.58, 0.95);
    }
    if action == 15u {
        return -0.56 * pulse(t, 0.03, 0.32, 0.54) + pulse(t, 0.35, 0.55, 0.87);
    }
    return -0.51 * pulse(t, 0.03, 0.26, 0.5) + pulse(t, 0.28, 0.56, 0.83)
        - 0.15 * pulse(t, 0.69, 0.81, 1.0);
}

// Pitch, yaw, bank and compression for full effort. Apply one transform
// to shoulders, hands and equipment: no separate kick on a gun barrel.
fn leverage(action: u32) -> vec4<f32> {
    if action == 10u { return vec4<f32>(0.041, -0.097, -0.022, 0.006); }
    if action == 11u || action == 12u { return vec4<f32>(0.126, -0.029, -0.026, 0.009); }
    if action == 13u { return vec4<f32>(0.154, -0.158, -0.098, 0.022); }
    if action == 14u || action == 2u { return vec4<f32>(0.165, -0.063, -0.061, 0.031); }
    if action == 6u { return vec4<f32>(0.117, -0.048, -0.031, 0.021); }
    if action == 15u { return vec4<f32>(0.108, -0.014, -0.015, 0.018); }
    return vec4<f32>(0.087, -0.148, -0.065, 0.021);
}

// Keep the first and last frame exact. Let knees give way before the fast
// descent, then leave time for the authored ground contact and quiet rest.
fn collapse(t: f32, mounted: bool) -> f32 {
    let release = select(0.35, 0.27, mounted);
    let land = select(0.69, 0.60, mounted);
    return t - 0.052 * pulse(t, 0.0, release, land)
        + 0.030 * pulse(t, release, land, 1.0);
}

// Treat the bottom of a tunic as an attached panel, not a translating
// shell. Across the panel the bias changes sign; below the belt it grows.
// No dependence on the camera or per-triangle normals at atlas seams.
fn hem(pose: Pose, p: vec3<f32>, drive: f32, flutter: f32, strength: f32) -> Pose {
    let drop = smoothstep(0.19, 0.26, p.y) * (1.0 - smoothstep(0.255, 0.388, p.y));
    let edge = drop * smoothstep(0.051, 0.088, length(p.xz)) * strength;
    if edge <= 0.0 { return pose; }
    let bias = clamp(9.0 * p.x, -1.0, 1.0);
    let wave = drive + flutter * bias;
    let flare = edge * (0.45 * abs(drive) + 0.55 * abs(wave));
    let d = vec3<f32>(0.010 * flare * bias, 0.005 * flare, -0.017 * edge * wave);
    let tilt = vec3<f32>(0.16 * edge * wave, 0.073 * edge * flutter, 0.09 * flare * bias);
    return Pose(pose.position + d, normalize(pose.normal + cross(tilt, pose.normal)));
}

// Pitch around the loaded hip. Both hands and everything in them have
// the full chest rotation, including strings, arrows and two-handed tools.
fn follow(pose: Pose, p: vec3<f32>, arm: f32, head: bool, phase: f32, action: u32) -> Pose {
    let sent = effort(phase, action);
    let axis = leverage(action);
    let support = max(abs(arm), smoothstep(0.095, 0.345, p.y));
    let load = axis.w * abs(sent) * support;
    let hip = vec3<f32>(0.0, 0.335, -0.015);
    let turn = axis.xyz * sent;
    var body = pivot_pose(pose, hip, turn * max(abs(arm), smoothstep(0.265, 0.49, p.y)));
    body.position.y -= load;
    if head {
        body = pivot_pose(body, vec3<f32>(0.0, 0.595 - load, 0.015), -0.76 * turn);
    }
    return body;
}

// The seat and stirrups remain in the bake. The delta is the actual fitted
// saddle's travel over two keys, not a fabricated universal gallop clock.
fn ride(pose: Pose, p: vec3<f32>, mask: vec4<f32>, seat: vec3<f32>, delta: vec3<f32>,
        phase: f32, action: u32, camel: bool) -> Pose {
    let moving = travelling(action);
    let cycle = phase * 6.2831853;
    var strike = 0.0;
    var twist = vec3<f32>(0.0);
    if striking(action) {
        strike = effort(phase, action);
        twist = leverage(action).xyz * strike;
    } else if action == 8u {
        // A stopped mount rears beneath the rider. Give at the waist,
        // catch on the return, and end exactly in the authored saddle.
        twist.x = 0.17 * pulse(phase, 0.0, 0.20, 0.54) - 0.10 * pulse(phase, 0.48, 0.69, 0.98);
    }
    let breath = select(0.0, sin(cycle), action == 0u);
    let travel = select(0.0, 1.0, moving);
    let rise = clamp(delta.y * select(23.0, 9.0, camel), -1.0, 1.0);
    let side = clamp(delta.x * 24.0, -1.0, 1.0);
    let fold = select(0.0, select(0.047, 0.125, action == 5u), moving)
        + select(0.0, 0.136, action == 4u);
    var body = pose;
    if mask.x > 0.0 {
        // Absorb a rising back through the waist; neck counter-rotates.
        let pitch = fold + select(0.125, 0.075, camel) * rise + twist.x + 0.026 * breath;
        let bank = side * select(0.078, 0.135, camel) + twist.z
            + sin(cycle - 0.6) * (0.012 + travel * 0.025);
        let turn = vec3<f32>(pitch, twist.y + 0.037 * breath, bank);
        body = pivot_pose(body, seat, turn * mask.x);
        let give = mask.x * (select(0.013, 0.029, camel) * rise + 0.009 * strike - 0.004 * breath);
        body.position.y -= give;
        if mask.y > 0.0 {
            let neck = seat + vec3<f32>(0.0, 0.24 - give, 0.037);
            body = pivot_pose(body, neck, mask.y * (vec3<f32>(0.0, 0.105 * sin(cycle - 0.9) * breath, 0.0) - 0.77 * turn));
        }
    }
    if mask.z > 0.0 {
        let trail = select(0.24, 1.0, moving);
        let wave = sin(cycle - 1.1 + 6.0 * p.z + 3.0 * p.x) * trail - 0.56 * strike;
        let flank = sign(p.x);
        let lift = (0.6 * trail + 0.37 * wave) * mask.z;
        let tilt = vec3<f32>(0.0, wave * 0.08, flank * 0.14) * lift;
        body.position += vec3<f32>(0.019 * flank, 0.012, -0.022) * lift;
        body.normal = normalize(body.normal + cross(tilt, body.normal));
    }
    if mask.w > 0.0 {
        let fan = (0.042 + 0.028 * travel) * sin(cycle - 1.3 * mask.w);
        body.position.x += mask.w * fan;
        body.position.z -= mask.w * (0.035 * travel + 0.021 * strike);
    }
    return body;
}

fn rotate_yz(p: vec2<f32>, r: vec2<f32>) -> vec2<f32> {
    return p * r.x + vec2<f32>(-p.y, p.x) * r.y;
}

// See stride::gait_mask. Read identically for stepping, cut and fade.
fn legs(mask: vec3<u32>) -> vec3<f32> {
    return select(vec3<f32>(mask) / 255.0, vec3<f32>(0.0), all(mask.xy == vec2<u32>(255u)));
}

// Rotate fingers about their own proximal pad. Thumb and fingers meet
// from opposite sides without shrinking the finger cross sections.
fn pinch(pose: Pose, origin: vec3<f32>, tip: vec3<f32>, pad: vec3<f32>,
         pressure: f32, thumb: bool) -> Pose {
    let shaft = tip - origin;
    let gap = pad - tip;
    let sep = length(gap);
    let axis = cross(shaft, gap);
    let span = length(axis);
    if span < 0.000002 || sep < 0.012 { return pose; }
    let n = axis / span;
    // Leave the diameter of a haft between the pads. A closed gauntlet
    // or a hand already against its grip must not curl through the hilt.
    let room = min(1.0, (sep - 0.012) / max(length(shaft), 0.008));
    let turn = select(0.52, 0.29, thumb) * room * pressure;
    let sine = sin(turn);
    let rim = 1.0 - cos(turn);
    let p = pose.position - origin;
    let v = pose.normal;
    return Pose(pose.position + sine * cross(n, p) + rim * cross(n, cross(n, p)),
                v + sine * cross(n, v) + rim * cross(n, cross(n, v)));
}
