import package::vat::body::Pose;

// Retarget the two long five-stride cart bakes in the animal's sagittal
// plane (height, forward). The short bakes use their own measured stride.
struct Leg {
    hip: vec2<f32>,
    knee: vec2<f32>,
    ankle: vec2<f32>,
    sole: f32,
    centre: f32,
    lead: f32,
}

// Inverse bind pivots, height of the lowest hoof vertex, mid-stance in
// the 26 frame beat and fore/aft stagger. Left and right are asymmetric.
fn pivots(index: u32) -> Leg {
    if index == 0u {
        return Leg(vec2<f32>(0.330849, 0.694007), vec2<f32>(0.165115, 0.692152),
            vec2<f32>(0.047617, 0.683494), 0.004829, 0.54, -0.006);
    }
    if index == 1u {
        return Leg(vec2<f32>(0.333322, 0.645153), vec2<f32>(0.164497, 0.637113),
            vec2<f32>(0.045144, 0.622890), 0.002412, 0.04, -0.015);
    }
    if index == 2u {
        return Leg(vec2<f32>(0.397637, 0.103427), vec2<f32>(0.192325, 0.118269),
            vec2<f32>(0.047618, 0.168978), 0.009652, 0.325, 0.041);
    }
    return Leg(vec2<f32>(0.400110, 0.024270), vec2<f32>(0.187378, -0.014071),
        vec2<f32>(0.045144, -0.004176), 0.0, 0.825, -0.014);
}

fn perpendicular(v: vec2<f32>) -> vec2<f32> {
    return vec2<f32>(v.y, -v.x);
}

// Keep the cross-section rigid. Only stretch along the bone, and apply
// the inverse stretch to the normal. Result packs position and normal.
fn align_link(p: vec2<f32>, n: vec2<f32>, origin: vec2<f32>, axis: vec2<f32>,
              start: vec2<f32>, delta: vec2<f32>) -> vec4<f32> {
    let inv_a = inverseSqrt(dot(axis, axis));
    let inv_b = inverseSqrt(dot(delta, delta));
    let a = axis * inv_a;
    let b = delta * inv_b;
    let local = p - origin;
    let point = start + delta * (dot(local, a) * inv_a)
        + perpendicular(b) * dot(local, perpendicular(a));
    let direction = b * (dot(n, a) * inv_b / inv_a)
        + perpendicular(b) * dot(n, perpendicular(a));
    return vec4<f32>(point, direction);
}

fn drive(base: Pose, rest: vec3<f32>, cut: vec4<u32>, phase: f32, strength: f32) -> Pose {
    if cut.x < 230u || cut.x > 237u || strength <= 0.0 {
        return base;
    }
    let index = (cut.x - 230u) & 3u;
    let fore = index < 2u;
    let shift = select(0.0, 0.058544, cut.x >= 234u);
    let p = rest.yz - vec2<f32>(0.0, shift);
    let leg = pivots(index);
    let oct = vec2<f32>(cut.zw) * (2.0 / 255.0) - 1.0;
    let height = 1.0 - abs(oct.x) - abs(oct.y);
    let normal = normalize(vec3<f32>(oct - sign(oct) * max(-height, 0.0), height));

    // Negative root travel throughout support, then a C1 cubic recovery.
    // A 17/26 planted foot as in the bake would overextend the leg by 30%.
    // Shorten support, keeping at least one hoof planted at every phase.
    let t = fract(phase * 5.0 + 0.5 - leg.centre) - 0.5;
    let u = saturate((abs(t) - 0.236) / 0.264);
    let bell = u * (2.0 - u);
    let flight = bell * bell;
    let reach = 0.25 * u * u * (3.0 - u) - abs(t);
    let drift = sign(t) * (3.72 / 5.0) * reach + leg.lead;
    let lift = select(0.054, 0.059, fore) * flight;
    let foot = vec2<f32>(leg.ankle.x - leg.sole + lift, leg.hip.y + drift);

    // Give at the shoulder before reaching full extension. Opposite
    // bending directions for front knees and rear hocks. A soft positive
    // part keeps the joint from popping as the chain straightens.
    let hip = leg.hip + vec2<f32>(-select(0.020, 0.018, fore) - 0.45 * drift * drift, 0.19 * drift);
    let span = foot - hip;
    let span2 = dot(span, span);
    let thigh = leg.knee - leg.hip;
    let shin = leg.ankle - leg.knee;
    let thigh2 = dot(thigh, thigh);
    let ratio = 0.5 + 0.5 * (thigh2 - dot(shin, shin)) / span2;
    let slack = thigh2 - span2 * ratio * ratio;
    let arc2 = 0.5 * (slack + sqrt(slack * slack + 0.00000081)) + 0.00008;
    let bend = select(-1.0, 1.0, fore) * sqrt(arc2 / span2);
    let knee = hip + span * ratio + perpendicular(span) * bend;

    let upper = align_link(p, normal.yz, leg.hip, thigh, hip, knee - hip);
    let lower = align_link(p, normal.yz, leg.knee, shin, knee, foot - knee);
    // Rock the hoof in flight; the entire sole is flat under load.
    let pitch = -sign(t) * 0.52 * flight * (1.0 - u);
    let s = pitch * (1.0 - pitch * pitch / 6.0);
    let c = 1.0 - pitch * pitch * 0.5;
    let q = p - leg.ankle;
    let hoof = vec4<f32>(foot + c * q - s * perpendicular(q),
        c * normal.yz - s * perpendicular(normal.yz));
    let part = f32(cut.y) / 127.0;
    let rig = mix(mix(upper, lower, min(part, 1.0)), hoof, max(part - 1.0, 0.0));
    let fade = smoothstep(select(0.114, 0.104, fore), select(0.30, 0.265, fore), rest.y);
    let amount = strength * (1.0 - fade);
    let point = vec3<f32>(base.position.x, rig.x, rig.y + shift);
    let direction = normalize(vec3<f32>(normal.x, rig.zw));
    return Pose(mix(base.position, point, amount), normalize(mix(base.normal, direction, amount)));
}
