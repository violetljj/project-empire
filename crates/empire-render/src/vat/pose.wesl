// Shared by colour, depth, motion vectors and shadows. No animated material
// writes: a unit needs just one MeshTag, even when split into several parts.
struct VatParams {
    position_min: vec3<f32>,
    width: u32,
    position_span: vec3<f32>,
    total_frames: u32,
    fps: f32,
    clip_count: u32,
    waist: f32,
    idle_clip: u32,
    dress: vec4<f32>,
    // First frame, frame count, seconds, 0 for one-shots or 1 + cadence range.
    clips: array<vec4<f32>, 8>,
    teams: array<vec4<f32>, 8>,
    playback: vec2<f32>,
    hull: vec2<f32>,
}

@group(constants::MATERIAL_BIND_GROUP) @binding(100) var<uniform> vat: VatParams;
@group(constants::MATERIAL_BIND_GROUP) @binding(101) var vat_positions: texture_2d<f32>;
@group(constants::MATERIAL_BIND_GROUP) @binding(102) var vat_normals: texture_2d<f32>;

struct Vertex {
    @builtin(instance_index) instance_index: u32,
    @location(0) position: vec3<f32>,
    @location(1) normal: vec3<f32>,
    @location(2) uv: vec2<f32>,
@if(VERTEX_UVS_B)
    @location(3) uv_b: vec2<f32>,
@if(VERTEX_TANGENTS)
    @location(4) tangent: vec4<f32>,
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

const START_STEP: f32 = 0.02;
const WRAP: f32 = 3600.0;

// Same hash and cadence as vat/clock.rs. No instance index or camera position
// in the seed: sorting draws, panning and frustum culling cannot change a pose.
fn loop_clock(tag: u32, spread: f32) -> vec2<f32> {
    let seed = (tag >> 14u) ^ (((tag >> 9u) & 31u) * 0x85ebca6bu);
    let h = seed * 0x9e3779b9u;
    let offset = f32((h ^ (h >> 16u)) & 0xffffu) / 65536.0;
    let rate = 1.0 + (f32(h >> 16u) / 32768.0 - 1.0) * spread;
    return vec2<f32>(offset, rate);
}

fn mix_pose(a: Pose, b: Pose, w: f32) -> Pose {
    let n = mix(a.normal, b.normal, w);
    return Pose(mix(a.position, b.position, w), normalize(select(a.normal, n, dot(n, n) > 0.00000001)));
}

// Second-order small rotation around a local pivot. Moving the normal with
// the surface keeps the cloth highlights attached to the animated pose.
fn pivot_pose(pose: Pose, pivot: vec3<f32>, turn: vec3<f32>) -> Pose {
    let arc = cross(turn, pose.position - pivot);
    let p = pose.position + arc + 0.5 * cross(turn, arc);
    let n = normalize(pose.normal + cross(turn, pose.normal));
    return Pose(p, n);
}

// A small shift onto one hip followed by the gaze. Rest-space weights keep
// boots on the authored ground plane and keep the mount out of the rider's turn.
// Work and locomotion use their authored arcs without any added sway.
fn idle_pose(pose: Pose, rest: vec3<f32>, phase: f32) -> Pose {
    let y = rest.y - vat.waist;
    let radius = length(rest.xz);
    let torso = smoothstep(-0.09, 0.13, y) * (1.0 - smoothstep(0.24, 0.42, radius));
    let head = smoothstep(0.215, 0.27, y) * (1.0 - smoothstep(0.09, 0.18, radius));
    let cycle = phase * 6.2831853;
    let stance = vat.dress.w;
    let lean = (sin(cycle) * 0.036 + stance * 0.073) * torso;
    let glance = sin(cycle - 0.75);
    let yaw = glance * (0.042 * torso + 0.135 * head) + stance * 0.135 * torso;
    let turn = vec3<f32>(0.0, yaw, lean);
    let body = pivot_pose(pose, vec3<f32>(0.0, vat.waist, 0.0), turn);
    if stance == 0.0 {
        return body;
    }

    // Villagers only: a glance around the neck and a looser free arm. Stay
    // clear of the right hand, which owns the work prop, and the planted legs.
    let glance_turn = vec3<f32>(0.12 - 0.21 * abs(stance), stance * 0.31, -stance * 0.056);
    let looking = pivot_pose(body, vec3<f32>(0.0, 0.59, 0.0), glance_turn * head);
    let arm = smoothstep(0.112, 0.148, rest.x) * smoothstep(0.286, 0.334, rest.y);
    let bend = vec3<f32>(-0.24 + stance * 0.31, 0.0, 0.09 * stance);
    return pivot_pose(looking, vec3<f32>(0.12, 0.46, 0.0), bend * arm);
}

fn clip_pose(id: u32, rest: vec3<f32>, index: u32, phase: f32) -> Pose {
    let clip = vat.clips[index];
    let ticks = phase * clip.z * vat.fps;
    let left = min(u32(ticks), u32(clip.y) - 2u);
    let frame = u32(clip.x) + left;
    let width = clamp(clip.z * vat.fps - f32(left), 0.0001, 1.0);
    let w = saturate((ticks - f32(left)) / width);
    let pose = mix_pose(read_frame(id, frame), read_frame(id, frame + 1u), w);
    if vat.waist > 0.0 && index == vat.idle_clip {
        return idle_pose(pose, rest, phase);
    }
    return pose;
}

fn sample_pose(vertex: Vertex, tag: u32, wall: f32) -> Pose {
    // CPU clip transitions and both drawing passes share one action clock.
    let raw = select(wall, 0.0, vat.playback.x > 0.5) + vat.playback.y;
    let time = select(raw, raw + WRAP, raw < 0.0);
    let index = min(tag & 7u, vat.clip_count - 1u);
    let clip = vat.clips[index];
    let duration = max(clip.z, 0.0001);
    let since = time - f32(tag >> 14u) * START_STEP;
    let elapsed = select(since, since + WRAP, since < -1.0);
    var phase = saturate(elapsed / duration);
    if clip.w > 0.5 {
        let clock = loop_clock(tag, clip.w - 1.0);
        phase = fract(elapsed * clock.y / duration + clock.x);
    }
    let pose = clip_pose(vertex.vat_id, vertex.position, index, phase);
    let previous = min((tag >> 6u) & 7u, vat.clip_count - 1u);
    let old_phase = f32((tag >> 9u) & 31u) / 31.0;
    let restart = previous == index && clip.w < 0.5 && old_phase == 1.0;
    let fade = select(0.105, min(0.23, duration * 0.24), clip.w > 0.5);
    if elapsed >= fade || (previous == index && !restart) {
        return pose;
    }

    // Let the outgoing limb finish its arc, braking to rest through the fade
    // instead of freezing its last sample. Before the stagger use full speed.
    let old = vat.clips[previous];
    let advance = elapsed - 0.5 * max(elapsed, 0.0) * max(elapsed, 0.0) / fade;
    let outgoing = old_phase + advance / max(old.z, 0.0001);
    let old_t = select(saturate(outgoing), fract(outgoing), old.w > 0.5);
    let source = clip_pose(vertex.vat_id, vertex.position, previous, old_t);
    return mix_pose(source, pose, smoothstep(0.0, fade, elapsed));
}

@if(VERTEX_TANGENTS)
fn pose_tangent(vertex: Vertex, normal: vec3<f32>) -> vec4<f32> {
    // Minimal rotation from bind normal to posed normal. At a half turn,
    // project instead: the rotation axis cannot be recovered from one vector.
    let t = vertex.tangent.xyz;
    let alignment = 1.0 + dot(vertex.normal, normal);
    let axis = select(normal, (vertex.normal + normal) / max(alignment, 0.001), alignment > 0.001);
    let rotated = t - axis * dot(t, normal);
    // Several authored atlases have collapsed UV corners with a zero tangent.
    // Supply a finite frame before Bevy normalizes it for the normal map.
    if dot(rotated, rotated) < 0.00000001 {
        let ref_axis = select(vec3<f32>(0.0, 1.0, 0.0), vec3<f32>(1.0, 0.0, 0.0), abs(normal.y) > 0.9);
        return vec4<f32>(cross(ref_axis, normal), 1.0);
    }
    return vec4<f32>(rotated, vertex.tangent.w);
}

@if(VERTEX_COLORS)
fn team_colour(vertex: Vertex, tag: u32) -> vec4<f32> {
    if vertex.color.r > 0.5 {
        return vec4<f32>(vat.teams[(tag >> 3u) & 7u].rgb, 1.0);
    }
    if vat.dress.w != 0.0 {
        // The civilian blouse and upper sleeves are above the leather belt
        // and below the neckline. Paint the mask on the bind pose, not on the
        // animated body. A marker above white never collides with a team colour.
        let p = vertex.position;
        let sleeve = smoothstep(0.085, 0.116, abs(p.x));
        let panel = smoothstep(0.371 + 0.065 * sleeve, 0.405 + 0.063 * sleeve, p.y)
            * (1.0 - smoothstep(0.542, 0.584, p.y))
            * (1.0 - smoothstep(0.141, 0.158, abs(p.x)));
        return vec4<f32>(1.0 + panel, 1.0, 1.0, 1.0);
    }
    return vec4<f32>(1.0);
}
