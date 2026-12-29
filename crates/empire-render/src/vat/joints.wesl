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

// Six cross-sections. xyz in signed thousandths, stored as an exact
// 24-bit integer (not a bitcast float that a GPU could flush to zero).
fn rim_delta(index: u32, left: f32, right: vec3<f32>, side: f32) -> vec3<f32> {
    if index == 2u { return vec3<f32>(0.0); }
    let lane = index - select(4u, 10u, index >= 10u);
    let value = select(left, right[lane], side > 0.0);
    return unpack4x8snorm(u32(value)).xyz * 0.127;
}

fn pleat(bind_at: vec3<f32>, start: u32, mask: vec4<u32>, base: Pose, a: Joint) -> Pose {
    let parent = palette[start + 2u];
    let i = mask.x & 15u;
    let j = mask.y & 15u;
    let b = palette[start + j];
    let ends = palette[start + 14u];
    let side = f32(mask.w) / 127.0 - 1.0;
    let t = f32(mask.z) / 255.0;
    let front = ends.rotation.xyz;
    let rear = ends.offset;
    let da = rim_delta(i, a.influence, select(front,rear,i >= 10u), side);
    let db = rim_delta(j, b.influence, select(front,rear,j >= 10u), side);
    let curve = mix(da, db, t);
    // Bind-space falloff keeps the brooch and its far-side piping sewn.
    var collar = vec3<f32>(0.0);
    if (mask.x & 64u) != 0u {
        collar = vec3<f32>(0.016, 0.036, -0.022) * smoothstep(0.018,0.078,-bind_at.z)
            * (1.0 - smoothstep(0.12,0.235,-bind_at.z)) * (1.0 - smoothstep(0.083,0.166,bind_at.x));
    }
    let p = collar + mix(turn(a.rotation, base.position) + a.offset,
                turn(b.rotation, base.position) + b.offset,t) + side * side * curve;
    var up = mix(turn(a.rotation, base.normal), turn(b.rotation, base.normal), t);
    // Inverse transpose of the lateral bend; satin edging and insignia
    // turn into the light with the fold instead of retaining flat normals.
    let slope = curve * (2.0 * side / (0.016 * f32(mask.y >> 4u)));
    up.x -= dot(slope, up) / max(0.42, 1.0 + slope.x);
    return Pose(mix(base.position,p,parent.influence), normalize(mix(base.normal,up,parent.influence)));
}

fn skin(position: vec3<f32>, normal: vec3<f32>, base: Pose, weights: vec4<u32>, row: u32, old: bool) -> Pose {
    let start = (row - 1u) * 36u + select(0u, 18u, old);
    // Most horse, saddle and tunic vertices are rigid VAT islands.
    // No second joint fetch, quaternion rotation or normal on those.
    if weights.x == 1u && weights.y == 1u {
        if weights.w == 0u && weights.z == 0u { return base; }
        let trunk = palette[start + 1u];
        if weights.w == 0u {
            return Pose(base.position + trunk.offset * trunk.influence, base.normal);
        }
        let foot = sole_shift(start, weights.w >> 6u);
        let amount = f32(weights.w & 63u) * (1.0 / 63.0);
        var adjustment = mix(trunk.offset, foot, amount);
        // Knee folds forward, hock back. At the shoe the mask is one,
        // so no part of this curve can shift a supporting hoof.
        if weights.z == 255u {
            let fold = amount * (1.0 - amount) * max(0.0, foot.y - trunk.offset.y);
            adjustment.z += select(1.75, -1.25, weights.w >= 128u) * fold;
        }
        return Pose(base.position + adjustment * trunk.influence, base.normal);
    }
    // A mounted mantle reuses the six leg rows. Bit 4 keeps those
    // vertices on the animated VAT surface, never on a bind-pose leg.
    let a = palette[start + (weights.x & 15u)];
    if weights.x >= 32u { return pleat(position, start, weights, base, a); }
    // On saddle rigs rows 4–6 and 10–12 are only used by pleat above.
    @if(!EMPIRE_MOUNT)
    let legs = (weights.x >= 4u && weights.x <= 6u) || (weights.x >= 10u && weights.x <= 12u);
    @if(EMPIRE_MOUNT)
    let blend = a.influence;
    @else
    let blend = a.influence * select(1.0, f32(weights.w) / 255.0, legs);
    var shift = vec3<f32>(0.0);
    @if(!EMPIRE_MOUNT)
    if legs && weights.w != 0u {
        let side = select(0u, 1u, weights.x >= 10u);
        shift = sole_shift(start, side) * (f32(weights.w) / 255.0) * palette[start + 1u].influence;
    }
    if blend <= 0.0 { return Pose(base.position + shift, base.normal); }
    // Feet and knees use inverse bind transforms. The torso corrects
    // the authored layer so weapon contacts and cloth motion survive.
    @if(EMPIRE_MOUNT)
    let p = base.position;
    @else
    let p = select(base.position, position, legs);
    @if(EMPIRE_MOUNT)
    let n = base.normal;
    @else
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
