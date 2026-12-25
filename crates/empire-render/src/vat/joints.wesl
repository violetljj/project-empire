import package::vat::body::Pose;

// Rigid transforms and four sole offsets. Two adjacent samples per actor;
// no lookup through a stale instance index after repacking or culling.
struct Joint {
    rotation: vec4<f32>,
    offset: vec3<f32>,
    influence: f32,
}
@group(constants::MATERIAL_BIND_GROUP) @binding(105) var<storage, read> palette: array<Joint>;

fn turn(q: vec4<f32>, v: vec3<f32>) -> vec3<f32> {
    return v + 2.0 * cross(q.xyz, cross(q.xyz, v) + q.w * v);
}

fn sole_shift(start: u32, index: u32) -> vec3<f32> {
    let pair = palette[start + 16u + (index >> 1u)];
    return select(pair.rotation.xyz, pair.offset, (index & 1u) != 0u);
}

fn skin(position: vec3<f32>, normal: vec3<f32>, base: Pose, weights: vec4<u32>, row: u32, old: bool) -> Pose {
    let start = (row - 1u) * 36u + select(0u, 18u, old);
    // Most horse, saddle and tunic vertices are rigid VAT islands.
    // No second joint fetch, quaternion rotation or normal on those.
    if weights.x == 1u && weights.y == 1u {
        if weights.w == 0u { return base; }
        let foot = sole_shift(start, weights.w >> 6u);
        let amount = f32(weights.w & 63u) * (1.0 / 63.0) * palette[start + 1u].influence;
        return Pose(base.position + foot * amount, base.normal);
    }
    let a = palette[start + weights.x];
    let legs = (weights.x >= 4u && weights.x <= 6u) || (weights.x >= 10u && weights.x <= 12u);
    let blend = a.influence * select(1.0, f32(weights.w) / 255.0, legs);
    var shift = vec3<f32>(0.0);
    if legs && weights.w != 0u {
        let side = select(0u, 1u, weights.x >= 10u);
        shift = sole_shift(start, side) * (f32(weights.w) / 255.0) * palette[start + 1u].influence;
    }
    if blend <= 0.0 { return Pose(base.position + shift, base.normal); }
    // Feet and knees use inverse bind transforms. The torso corrects
    // the authored layer so weapon contacts and cloth motion survive.
    let p = select(base.position, position, legs);
    let n = select(base.normal, normal, legs);
    var at = turn(a.rotation, p) + a.offset;
    var up = turn(a.rotation, n);
    if weights.z != 0u && weights.x != weights.y {
        let b = palette[start + weights.y];
        let t = f32(weights.z) / 255.0;
        at = mix(at, turn(b.rotation, p) + b.offset, t);
        up = mix(up, turn(b.rotation, n), t);
    }
    return Pose(mix(base.position, at, blend) + shift, normalize(mix(base.normal, up, blend)));
}
