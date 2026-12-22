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

// One support envelope for the ribs, a later one for the trailing cloth.
// Both start and finish at zero. The authored release is still at 0.56.
fn effort(phase: f32) -> f32 {
    let draw = smoothstep(0.03, 0.25, phase);
    let send = smoothstep(0.28, 0.55, phase);
    let catch_load = smoothstep(0.60, 0.81, phase);
    let settle = smoothstep(0.81, 1.0, phase);
    return -0.46 * draw + 1.46 * send - 1.19 * catch_load + 0.19 * settle;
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
fn follow(pose: Pose, p: vec3<f32>, arm: f32, head: bool, phase: f32, strength: f32) -> Pose {
    let sent = effort(phase) * strength;
    let support = max(abs(arm), smoothstep(0.095, 0.345, p.y));
    let load = 0.018 * abs(sent) * support;
    let hip = vec3<f32>(0.0, 0.335, -0.015);
    let turn = vec3<f32>(0.102, -0.056, -0.035) * sent;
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
    let moving = action >= 3u;
    let cycle = phase * 6.2831853;
    let strike = select(0.0, effort(phase), action == 1u);
    let breath = select(0.0, sin(cycle), action == 0u);
    let travel = select(0.0, 1.0, moving);
    let rise = clamp(delta.y * select(23.0, 9.0, camel), -1.0, 1.0);
    let side = clamp(delta.x * 24.0, -1.0, 1.0);
    let fold = select(0.0, select(0.092, 0.154, action == 4u), moving);
    var body = pose;
    if mask.x > 0.0 {
        // Absorb a rising back through the waist; neck counter-rotates.
        let pitch = fold + 0.122 * rise + 0.126 * strike + 0.028 * breath;
        let bank = side * 0.091 + sin(cycle - 0.6) * (0.019 + travel * 0.028);
        let turn = vec3<f32>(pitch, -0.061 * strike + 0.037 * breath, bank);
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
