import package::vat::body::Pose;

// Rigid transforms from the parent hierarchy. A draw sees two samples
// in one allocation; no lookup by a stale instance number after culling.
struct Joint {
    rotation: vec4<f32>,
    offset: vec3<f32>,
    influence: f32,
}
@group(constants::MATERIAL_BIND_GROUP) @binding(105) var<storage, read> palette: array<Joint>;

fn turn(q: vec4<f32>, v: vec3<f32>) -> vec3<f32> {
    return v + 2.0 * cross(q.xyz, cross(q.xyz, v) + q.w * v);
}

fn skin(position: vec3<f32>, normal: vec3<f32>, base: Pose, weights: vec4<u32>, row: u32, old: bool) -> Pose {
    let start = (row - 1u) * 32u + select(0u, 16u, old);
    let a = palette[start + weights.x];
    let b = palette[start + weights.y];
    let legs = (weights.x >= 4u && weights.x <= 6u) || (weights.x >= 10u && weights.x <= 12u);
    let blend = a.influence * select(1.0, f32(weights.w) / 255.0, legs);
    if blend <= 0.0 { return base; }
    // Feet and knees use inverse bind transforms. The torso corrects
    // the authored layer so weapon contacts and cloth motion survive.
    let p = select(base.position, position, legs);
    let n = select(base.normal, normal, legs);
    let t = f32(weights.z) / 255.0;
    let at = mix(turn(a.rotation, p) + a.offset, turn(b.rotation, p) + b.offset, t);
    let up = mix(turn(a.rotation, n), turn(b.rotation, n), t);
    return Pose(mix(base.position, at, blend), normalize(mix(base.normal, up, blend)));
}