// Vertex animation textures (TASK-218 / TASK-228 bake): main-pass vertex stage. The fragment stage stays
// Bevy's StandardMaterial PBR, so lighting, shadows and fog are unchanged.
// Time comes from Bevy's globals (not the material: a modified material re-queues every mesh using it).
// Per instance, `MeshTag` packs the clip index (bits 0-2), the team (bits 3-5) and the clip's start time in ms
// of wrapped app time (the rest); a looping clip started at a small offset simply runs out of phase with its
// neighbours. Single-mesh kinds carry `COLOR_0`, whose R marks team triangles: they get the team colour
// (rim.wesl puts it in place of the atlas colour), the rest white so the standard colour multiply is a no-op.
import bevy_pbr::render::{
    mesh_functions,
    forward_io::VertexOutput,
    mesh_view_bindings::globals,
    view_transformations::position_world_to_clip,
};

struct VatParams {
    position_min: vec3<f32>,
    width: u32,
    position_span: vec3<f32>,
    total_frames: u32,
    fps: f32,
    clip_count: u32,
    // x first frame, y frame count, z duration (s), w 1 = loop
    clips: array<vec4<f32>, 8>,
    teams: array<vec4<f32>, 8>,
}

@group(constants::MATERIAL_BIND_GROUP) @binding(100) var<uniform> vat: VatParams;
@group(constants::MATERIAL_BIND_GROUP) @binding(101) var vat_positions: texture_2d<f32>;
@group(constants::MATERIAL_BIND_GROUP) @binding(102) var vat_normals: texture_2d<f32>;

struct Vertex {
    @builtin(instance_index) instance_index: u32,
    @location(0) position: vec3<f32>,
    @location(1) normal: vec3<f32>,
    @location(2) uv: vec2<f32>,
    @location(8) vat_id: u32,
@if(VERTEX_COLORS)
    @location(5) color: vec4<f32>,
}

struct Pose {
    position: vec3<f32>,
    normal: vec3<f32>,
}

fn oct_decode(e: vec2<f32>) -> vec3<f32> {
    let uv = e * 2.0 - vec2<f32>(1.0);
    let h = 1.0 - abs(uv.x) - abs(uv.y);
    let fold = max(-h, 0.0);
    let signs = select(vec2<f32>(1.0), vec2<f32>(-1.0), uv >= vec2<f32>(0.0));
    return normalize(vec3<f32>(uv + fold * signs, h));
}

fn read_frame(id: u32, frame: u32) -> Pose {
    let texel = vec2<i32>(i32(id % vat.width), i32((id / vat.width) * vat.total_frames + frame));
    let p = textureLoad(vat_positions, texel, 0).xyz;
    let n = textureLoad(vat_normals, texel, 0).xy;
    return Pose(vat.position_min + p * vat.position_span, oct_decode(n));
}

fn sample_pose(id: u32, tag: u32, time: f32) -> Pose {
    let clip = vat.clips[min(tag & 7u, vat.clip_count - 1u)];
    let duration = max(clip.z, 0.0001);
    // The tag carries the clip's start time (ms of wrapped app time): loops wrap, one-shots play from
    // their start and hold the last frame.
    let elapsed = time - f32(tag >> 6u) * 0.001;
    let seconds = select(clamp(elapsed, 0.0, duration), elapsed - floor(elapsed / duration) * duration, clip.w > 0.5);
    let frame_count = u32(clip.y);
    let left = min(u32(seconds * vat.fps), frame_count - 2u);
    let left_t = f32(left) / vat.fps;
    let right_t = min(f32(left + 1u) / vat.fps, duration);
    let blend = clamp((seconds - left_t) / max(right_t - left_t, 0.0001), 0.0, 1.0);
    let frame = u32(clip.x) + left;
    let a = read_frame(id, frame);
    let b = read_frame(id, frame + 1u);
    let n = mix(a.normal, b.normal, blend);
    return Pose(mix(a.position, b.position, blend), normalize(select(a.normal, n, dot(n, n) > 0.00000001)));
}

@vertex
fn vertex(vertex: Vertex) -> VertexOutput {
    var out: VertexOutput;
    let tag = mesh_functions::get_tag(vertex.instance_index);
    let pose = sample_pose(vertex.vat_id, tag, globals.time);
    let world_from_local = mesh_functions::get_world_from_local(vertex.instance_index);
    out.world_position = mesh_functions::mesh_position_local_to_world(world_from_local, vec4<f32>(pose.position, 1.0));
    out.position = position_world_to_clip(out.world_position.xyz);
    out.world_normal = mesh_functions::mesh_normal_local_to_world(pose.normal, vertex.instance_index);
@if(VERTEX_UVS_A)
    out.uv = vertex.uv;
@if(VERTEX_COLORS)
    out.color = select(vec4<f32>(1.0), vec4<f32>(vat.teams[(tag >> 3u) & 7u].rgb, 1.0), vertex.color.r > 0.5);
@if(VERTEX_OUTPUT_INSTANCE_INDEX)
    out.instance_index = vertex.instance_index;
@if(VISIBILITY_RANGE_DITHER)
    out.visibility_range_dither = mesh_functions::get_visibility_range_dither_level(
        vertex.instance_index, world_from_local[3]);
    return out;
}
