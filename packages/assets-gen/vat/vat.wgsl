// Bindings are illustrative. The mesh pipeline provides one u32 VAT vertex ID
// per source vertex, including that primitive's offset from vat.json.
struct VatAtlas {
    position_min: vec3<f32>,
    width: u32,
    position_span: vec3<f32>,
    total_frames: u32,
    fps: f32,
}

struct VatClip {
    first_frame: u32,
    frame_count: u32,
    duration: f32,
    loop_mode: u32,
}

struct VatPose {
    position: vec3<f32>,
    normal: vec3<f32>,
}

@group(3) @binding(0) var vat_position: texture_2d<u32>;
@group(3) @binding(1) var vat_normal: texture_2d<u32>;
@group(3) @binding(2) var<uniform> vat_atlas: VatAtlas;

const VAT_UNORM16: f32 = 1.0 / 65535.0;

fn vat_oct_decode(raw: vec2<u32>) -> vec3<f32> {
    let uv = vec2<f32>(raw) * (2.0 * VAT_UNORM16) - vec2<f32>(1.0);
    let height = 1.0 - abs(uv.x) - abs(uv.y);
    let fold = max(-height, 0.0);
    let signs = select(vec2<f32>(1.0), vec2<f32>(-1.0), uv >= vec2<f32>(0.0));
    return normalize(vec3<f32>(uv + fold * signs, height));
}

fn vat_read(vertex_id: u32, frame: u32) -> VatPose {
    let x = vertex_id % vat_atlas.width;
    let y = (vertex_id / vat_atlas.width) * vat_atlas.total_frames + frame;
    let texel = vec2<i32>(i32(x), i32(y));
    let xyz = vec3<f32>(textureLoad(vat_position, texel, 0).xyz) * VAT_UNORM16;
    let normal = vat_oct_decode(textureLoad(vat_normal, texel, 0).xy);
    return VatPose(vat_atlas.position_min + xyz * vat_atlas.position_span, normal);
}

fn vat_mix(a: VatPose, b: VatPose, blend: f32) -> VatPose {
    let normal = mix(a.normal, b.normal, blend);
    let length_squared = dot(normal, normal);
    let normalized = normal * inverseSqrt(max(length_squared, 0.00000001));
    return VatPose(mix(a.position, b.position, blend), select(a.normal, normalized, length_squared > 0.00000001));
}

fn vat_sample(vertex_id: u32, clip: VatClip, cursor: f32) -> VatPose {
    let elapsed = max(cursor, 0.0);
    let wrap = elapsed - floor(elapsed / clip.duration) * clip.duration;
    let seconds = select(min(elapsed, clip.duration), wrap, clip.loop_mode != 0u);
    let left = min(u32(seconds * vat_atlas.fps), clip.frame_count - 2u);
    let left_seconds = f32(left) / vat_atlas.fps;
    let right_seconds = min(f32(left + 1u) / vat_atlas.fps, clip.duration);
    let blend = clamp((seconds - left_seconds) / (right_seconds - left_seconds), 0.0, 1.0);
    let frame = clip.first_frame + left;
    return vat_mix(vat_read(vertex_id, frame), vat_read(vertex_id, frame + 1u), blend);
}

// A change of action needs a source and target cursor while the blend is active.
fn vat_transition(vertex_id: u32, start: VatClip, start_time: f32, end: VatClip, end_time: f32, blend: f32) -> VatPose {
    return vat_mix(vat_sample(vertex_id, start, start_time), vat_sample(vertex_id, end, end_time), smoothstep(0.0, 1.0, blend));
}
