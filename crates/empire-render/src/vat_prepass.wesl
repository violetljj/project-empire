// Vertex animation textures: prepass vertex stage (depth, normals, motion vectors and shadow maps), so
// SSAO, TAA and shadows follow the animated pose. Mirrors vat.wesl; keep the sampling code in step.
import bevy_pbr::{
    render::{mesh_functions, view_transformations::position_world_to_clip},
    prepass::io::VertexOutput,
};
import bevy_render::globals::Globals;

// The prepass view bind group carries the globals at binding 1 (the main pass has them at 11).
@group(0) @binding(1) var<uniform> globals: Globals;

struct VatParams {
    position_min: vec3<f32>,
    width: u32,
    position_span: vec3<f32>,
    total_frames: u32,
    fps: f32,
    clip_count: u32,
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

const START_STEP: f32 = 0.02;
const FADE: f32 = 0.2;
// Bevy's `globals.time` wraps every hour (`Time::wrap_period`); a clip started before the wrap is still
// that far in after it, so a fallen body stays down past the hour (audit 5 P2).
const WRAP: f32 = 3600.0;

// The loop phase a start step begins at (vat.rs `loop_offset`): units set walking together stride apart.
fn loop_offset(steps: u32) -> f32 {
    let x = steps * 0x9e3779b9u;
    return f32((x ^ (x >> 16u)) & 0xffffu) / 65536.0;
}

fn clip_pose(id: u32, index: u32, seconds: f32) -> Pose {
    let clip = vat.clips[index];
    let duration = max(clip.z, 0.0001);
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

// The tag (vat.rs `vat_tag`) carries the clip, its start in 20 ms steps of wrapped app time, and the clip
// it replaced with the phase that one was left at. Loops wrap from a phase drawn from their start, one-shots
// play from their start and hold the last frame; for its first FADE seconds a clip blends in from the old
// one held still.
fn sample_pose(id: u32, tag: u32, time: f32) -> Pose {
    let index = min(tag & 7u, vat.clip_count - 1u);
    let clip = vat.clips[index];
    let duration = max(clip.z, 0.0001);
    let steps = tag >> 14u;
    let since = time - f32(steps) * START_STEP;
    let elapsed = select(since, since + WRAP, since < -1.0);
    let looped = elapsed + loop_offset(steps) * duration;
    let seconds = select(clamp(elapsed, 0.0, duration), looped - floor(looped / duration) * duration, clip.w > 0.5);
    let pose = clip_pose(id, index, seconds);
    let previous = min((tag >> 6u) & 7u, vat.clip_count - 1u);
    // Past the fade, or across the clock's wrap, there is nothing to blend from.
    if previous == index || elapsed >= FADE || elapsed < -1.0 {
        return pose;
    }
    let held = clip_pose(id, previous, f32((tag >> 9u) & 31u) / 31.0 * max(vat.clips[previous].z, 0.0001));
    let w = smoothstep(0.0, FADE, elapsed);
    let n = mix(held.normal, pose.normal, w);
    return Pose(mix(held.position, pose.position, w), normalize(select(pose.normal, n, dot(n, n) > 0.00000001)));
}

@vertex
fn vertex(vertex: Vertex) -> VertexOutput {
    var out: VertexOutput;
    let tag = mesh_functions::get_tag(vertex.instance_index);
    let pose = sample_pose(vertex.vat_id, tag, globals.time);
    let world_from_local = mesh_functions::get_world_from_local(vertex.instance_index);
    out.world_position = mesh_functions::mesh_position_local_to_world(world_from_local, vec4<f32>(pose.position, 1.0));
    out.position = position_world_to_clip(out.world_position.xyz);
@if(UNCLIPPED_DEPTH_ORTHO_EMULATION) {
    out.unclipped_depth = out.position.z;
    out.position.z = min(out.position.z, 1.0);
}
@if(VERTEX_UVS_A)
    out.uv = vertex.uv;
@if(NORMAL_PREPASS_OR_DEFERRED_PREPASS)
    out.world_normal = mesh_functions::mesh_normal_local_to_world(pose.normal, vertex.instance_index);
@if(MOTION_VECTOR_PREPASS) {
    let prev_pose = sample_pose(vertex.vat_id, tag, max(globals.time - globals.delta_time, 0.0));
    let prev_model = mesh_functions::get_previous_world_from_local(vertex.instance_index);
    out.previous_world_position = mesh_functions::mesh_position_local_to_world(prev_model, vec4<f32>(prev_pose.position, 1.0));
}
@if(VERTEX_OUTPUT_INSTANCE_INDEX)
    out.instance_index = vertex.instance_index;
@if(VISIBILITY_RANGE_DITHER)
    out.visibility_range_dither = mesh_functions::get_visibility_range_dither_level(
        vertex.instance_index, world_from_local[3]);
    return out;
}
