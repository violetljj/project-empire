import package::vat::body::{Pose, pivot_pose, effort, hem, follow, ride, rotate_yz, legs, striking, travelling, collapse, pinch};

import package::vat::joints::skin;
import package::vat::pennon::let_fall;
import package::vat::canvas::billow;
import package::vat::oxen::drive;

// Colour, depth, motion vectors and shadows share a clock and one reaction
// buffer. Direct bakes always have a row, even at rest (response::publish).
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
    belt: vec4<f32>,
    gait: u32,
    cut: u32,
    thrust: u32,
    actions: u32,
    guard_atlas: u32,
    canter_lag: f32,
    paired: u32,
    wind: f32,
}

struct Step {
    thigh: vec4<f32>,
    shin: vec4<f32>,
    shoe: vec4<f32>,
    weight: vec4<f32>,
}

struct Stride {
    steps: array<Step, 32>,
    braking: array<Step, 32>,
    carry: vec4<f32>,
    guard: f32,
    draw_hand: u32,
    elbows: vec2<f32>,
    pads: array<vec4<u32>, 2>,
}

struct Response {
    tag: u32,
    shoulder: f32,
    gear: f32,
    pitch: f32,
    sink: f32,
    brace: f32,
    offset: vec2<f32>,
    grade: vec4<f32>,
    focus: f32,
    pivot: f32,
    palette_id: u32,
    take: f32,
    frame: u32,
    weight: f32,
    arc: u32,
    old_frame: u32,
    old_weight: f32,
    old_arc: u32,
    fade: f32,
    mode: u32,
}

struct Pair {
    current: Response,
    previous: Response,
}

@if(!EMPIRE_MOUNT)
@group(constants::MATERIAL_BIND_GROUP) @binding(104) var<storage, read> reactions: array<Pair>;
@if(EMPIRE_MOUNT)
@group(constants::MATERIAL_BIND_GROUP) @binding(104) var<storage, read> mounted_rows: array<Response>;
@group(constants::MATERIAL_BIND_GROUP) @binding(103) var<uniform> stride: Stride;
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
    @location(9) gait_mask: vec4<u32>,
@if(EMPIRE_FORM)
    @location(10) form: vec4<u32>,
@if(VERTEX_COLORS || EMPIRE_CARVING)
    @location(5) color: vec4<f32>,
}

fn oct_decode(e: vec2<f32>) -> vec3<f32> {
    let uv = e * 2.0 - vec2<f32>(1.0);
    let h = 1.0 - abs(uv.x) - abs(uv.y);
    let fold = max(-h, 0.0);
    let signs = select(vec2<f32>(1.0), vec2<f32>(-1.0), uv >= vec2<f32>(0.0));
    return normalize(vec3<f32>(uv + fold * signs, h));
}

fn coord(id: u32, frame: u32) -> vec2<i32> {
    return vec2<i32>(i32(id % vat.width), i32((id / vat.width) * vat.total_frames + frame));
}

fn position_texel(at: vec2<i32>) -> vec3<f32> {
    return vat.position_min + textureLoad(vat_positions, at, 0).xyz * vat.position_span;
}

fn position_at(id: u32, frame: u32) -> vec3<f32> {
    return position_texel(coord(id, frame));
}

fn read_texel(at: vec2<i32>, position_only: bool) -> Pose {
    // Direct shadow casters share the full position path, including fittings
    // and contact corrections. No positions depend on the shading normal.
    @if(EMPIRE_SHADOW)
    return Pose(position_texel(at), vec3<f32>(0.0, 1.0, 0.0));
    @else
    {
        @if(EMPIRE_MOUNT)
        if position_only { return Pose(position_texel(at), vec3<f32>(0.0, 1.0, 0.0)); }
        let p = textureLoad(vat_positions, at, 0);
        let n = textureLoad(vat_normals, at, 0).xy;
        @if(EMPIRE_MOUNT)
        let uv = vec2(n.x, p.w);
        @else
        let uv = vec2(n.x, select(n.y, p.w, vat.paired != 0u));
        return Pose(vat.position_min + p.xyz * vat.position_span, oct_decode(uv));
    }
}

fn read_frame(id: u32, frame: u32) -> Pose {
    return read_texel(coord(id, frame), false);
}

// Small fittings have no independent baked track. Reconstruct their
// rigid frame from the same three anchors at each animation key, before
// applying any procedural motion, including the infantry walk reference.
fn fitted_frame(v: Vertex, frame: u32) -> Pose {
    let id = v.vat_id & 0xffffffu;
    @if(EMPIRE_CARVING && !EMPIRE_DIRECT) {
        if v.color.r < 0.0 {
            let a = position_at(id, frame);
            let along = position_at(u32(v.uv.x), frame) - a;
            let up = cross(along, position_at(u32(v.uv.y), frame) - a);
            if dot(up, up) > 1e-14 {
                let x = normalize(along);
                let z = normalize(up);
                let axes = mat3x3<f32>(x, cross(z, x), z);
                return Pose(a + axes * v.color.gba, axes * v.normal);
            }
            return Pose(a, v.normal);
        }
    }
    var pose = read_frame(id, frame);
    @if(EMPIRE_FORM) {
        // Rotate the rest-space edit, not the baked vertex itself: even
        // blended elbows keep the original motion and contact trajectory.
        if v.form.x != 0u {
            let second = v.form.y >> 16u;
            if second != 0u {
                let other = read_frame(second, frame);
                let n = pose.normal + other.normal;
                pose.position = 0.5 * (pose.position + other.position);
                pose.normal = normalize(select(pose.normal, n, dot(n,n) > 0.000001));
            }
            let a = position_at(v.form.x & 65535u, frame);
            let ab = position_at(v.form.x >> 16u, frame) - a;
            let up = cross(ab, position_at(v.form.y & 65535u, frame) - a);
            if dot(up, up) > 1e-14 {
                let x = normalize(ab);
                let z = normalize(up);
                let delta = vec3<f32>(unpack2x16snorm(v.form.z), unpack2x16snorm(v.form.w).x);
                pose.position += mat3x3<f32>(x, cross(z, x), z) * (0.125 * delta);
            }
        }
    }
    return pose;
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
    @if(EMPIRE_SHADOW)
    return Pose(mix(a.position, b.position, w), a.normal);
    @else {
        let n = mix(a.normal, b.normal, w);
        return Pose(mix(a.position, b.position, w), normalize(select(a.normal, n, dot(n, n) > 0.00000001)));
    }
}

// A small shift onto one hip followed by the gaze. Rest-space weights keep
// boots on the authored ground plane and keep the mount out of the rider's turn.
fn idle_pose(pose: Pose, v: Vertex, phase: f32) -> Pose {
    let rest = v.position;
    let y = rest.y - vat.waist;
    let radius = length(rest.xz);
    var torso = smoothstep(-0.09, 0.13, y) * (1.0 - smoothstep(0.24, 0.42, radius));
    var head = smoothstep(0.215, 0.27, y) * (1.0 - smoothstep(0.09, 0.18, radius));
    if vat.gait < vat.clip_count {
        head = select(0.0, 1.0, v.gait_mask.w == 255u);
        torso = max(torso, abs(f32(v.gait_mask.w) - 127.0) / 128.0);
    }
    let cycle = phase * 6.2831853;
    let stance = vat.dress.w;
    // One slow weight transfer, one shorter exhale. Turn the gaze at
    // the neck rather than dragging the head sideways around the belt.
    // Settle on one leg before transferring onto the other. Leave a
    // quiet interval between glances instead of scanning like a metronome.
    let support = 2.0 * (smoothstep(0.16, 0.44, phase) - smoothstep(0.61, 0.98, phase)) - 1.0;
    let inhale = sin(cycle - 1.2) + 0.20 * sin(2.0 * cycle - 2.4);
    let glance = smoothstep(0.14, 0.25, phase) - smoothstep(0.39, 0.63, phase);
    let lean = 0.042 * support + stance * 0.064;
    let yaw = 0.060 * sin(cycle - 0.75) + stance * 0.135;
    let turn = vec3<f32>(0.034 * inhale, yaw, lean);
    var body = pivot_pose(pose, vec3<f32>(0.0, vat.waist, 0.0), turn * torso);
    body.position += torso * vec3<f32>(0.015 * support, -0.005 * inhale, 0.0);
    if head > 0.0 {
        body = pivot_pose(body, vec3<f32>(0.0, 0.581, 0.0),
            head * (vec3<f32>(0.028 * glance, 0.225 * glance, 0.0) - 0.68 * turn));
    }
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

fn pad_at(id: u32, frame: u32, w: f32) -> vec3<f32> {
    let a = position_at(id, frame);
    if w == 0.0 { return a; }
    return mix(a, position_at(id, frame + 1u), w);
}

fn grasp(pose: Pose, packed: u32, frame: u32, w: f32, phase: f32, action: u32) -> Pose {
    let code = packed >> 24u;
    if code == 0u { return pose; }
    let side = code >> 7u;
    let thumb = (code & 64u) != 0u;
    let ids = stride.pads[side];
    let root = pad_at(select(ids.x, ids.z, thumb), frame, w);
    let tip = pad_at(select(ids.y, ids.w, thumb), frame, w);
    let other = pad_at(select(ids.w, ids.y, thumb), frame, w);
    let flex = f32(code & 63u) / 63.0;
    // The draw hand has nothing to clasp at rest. Let the fingers hang
    // along the palm rather than reaching sideways for the absent string.
    // The clip crossfade brings them back to the nock before the draw.
    if stride.draw_hand != 0u && side == 0u && (action == 0u || action == 3u) {
        if thumb { return pose; }
        let palm = root - pad_at(ids.z, frame, w);
        let finger = tip - root;
        let scale = length(palm) * length(finger);
        if scale < 0.00002 { return pose; }
        let angle = cross(finger, palm) / scale;
        let hang = pivot_pose(pose, root, angle * (0.88 * smoothstep(0.0, 0.46, flex)));
        let direction = finger + 1.5 * palm;
        let line = direction / max(length(direction), 0.001);
        let delta = hang.position - root;
        var relaxed = hang;
        relaxed.position -= 0.19 * flex * (delta - line * dot(delta, line));
        return relaxed;
    }
    var tension = 0.65;
    if striking(action) || action == 2u || action == 6u {
        tension += 0.34 * min(1.0, abs(effort(phase, action)));
        // A released string or javelin cannot stay clenched in the fist.
        if side == 0u && (action == 10u || action == 13u) {
            tension *= 1.0 - smoothstep(0.49, 0.57, phase) + smoothstep(0.77, 1.0, phase);
        }
    } else if action == 9u {
        tension *= 1.0 - smoothstep(0.05, 0.63, phase);
    }
    return pinch(pose, root, tip, other, tension * flex, thumb);
}

fn stride_pose(v: Vertex, phase: f32, brace: f32) -> Pose {
    let at = phase * 32.0;
    let i = u32(at) & 31u;
    let f = fract(at);
    let j = (i + 1u) & 31u;
    var weight = mix(stride.steps[i].weight, stride.steps[j].weight, f);
    if brace > 0.0 {
        weight = mix(weight, mix(stride.braking[i].weight, stride.braking[j].weight, f), brace);
    }
    let leg = legs(v.gait_mask.xyz);
    let amount = saturate(leg.x + leg.y + leg.z);
    var lower: Pose;
    if amount > 0.0 {
        let k = i ^ select(16u, 0u, v.position.x > 0.0);
        let a = stride.steps[k];
        let next = (k + 1u) & 31u;
        let b = stride.steps[next];
        var limb = (mix(a.thigh, b.thigh, f) * leg.x + mix(a.shin, b.shin, f) * leg.y
            + mix(a.shoe, b.shoe, f) * leg.z) / amount;
        if brace > 0.0 {
            let c = stride.braking[k];
            let d = stride.braking[next];
            let short_step = (mix(c.thigh, d.thigh, f) * leg.x + mix(c.shin, d.shin, f) * leg.y
                + mix(c.shoe, d.shoe, f) * leg.z) / amount;
            limb = mix(limb, short_step, brace);
        }
        let yz = rotate_yz(v.position.yz, limb.xy) + limb.zw;
        let sway = weight.y * smoothstep(0.06, 0.34, v.position.y);
        lower = Pose(vec3<f32>(v.position.x + sway, yz),
            normalize(vec3<f32>(v.normal.x, rotate_yz(v.normal.yz, limb.xy))));
        if amount >= 0.999 { return lower; }
    }

    // The walk already rolls the shield face skyward. Start its lift from
    // the upright guard instead; other grips use the authored passing pose.
    // Register that pose once at the belt instead of adding the old crouch
    // and vertical motion to the new pelvis a second time.
    let guarding = stride.guard > 0.0 && vat.idle_clip < vat.clip_count;
    let clip = vat.clips[select(vat.gait, vat.idle_clip, guarding)];
    let frame = u32(clip.x + floor(clip.y * 0.25));
    let ref_pose = grasp(fitted_frame(v, frame), v.vat_id, frame, 0.0, phase, 3u);
    let belt = position_at(u32(vat.belt.w), frame);
    let hip = vec3<f32>(weight.y, 0.34 + weight.x, -0.015);
    let registered = ref_pose.position - belt + vat.belt.xyz;
    let bind_hip = vec3<f32>(0.0, 0.34, -0.015);
    let upper = Pose(hip + registered - bind_hip, ref_pose.normal);
    let head = v.gait_mask.w == 255u;
    let arm = select((f32(v.gait_mask.w) - 127.0) / 127.0, 0.0, head);
    // Counter-rotate the chest as the supporting foot draws back. Elbows
    // trail the shoulder; the gaze remains level through the follow-through.
    let back = max(abs(arm), smoothstep(0.30, 0.49, v.position.y));
    let shoulder = hip + vec3<f32>(sign(arm) * 0.10, 0.19, 0.0);
    // Carry the shield high and the sword loose. Keep a pike close to its
    // upright axis while the free arm actually swings through the step.
    let carry = stride.carry;
    let swing = select(carry.w, carry.z, arm > 0.0);
    let guard = select(0.24, stride.guard, arm > 0.0 && guarding);
    let stock = carry.z == 0.0 && carry.w == 0.0;
    let lift = select(guard, 0.055 + 0.029 * weight.w, stock);
    let drive = -lift * abs(arm) - swing * weight.w * arm * (1.0 - 0.65 * brace);
    // The forearm folds as the shoulder changes direction. The bow, fingers
    // and grip follow a single rigid hinge; loaded arms have less excursion.
    var bent = upper;
    let elbow = select(stride.elbows.x, stride.elbows.y, arm > 0.0);
    if all(v.gait_mask.xy == vec2<u32>(255u)) && elbow >= 0.0 {
        let pivot = position_at(u32(elbow), frame) - belt + vat.belt.xyz + hip - bind_hip;
        let lag = clamp(1.64 * weight.w - 0.78 * weight.z, -1.0, 1.0);
        let flex = swing * (0.37 + 0.45 * lag * sign(arm) + 0.18 * brace);
        bent = pivot_pose(upper, pivot, vec3<f32>(-flex * f32(v.gait_mask.z) / 255.0, 0.0, 0.0));
    }
    // The free hand swings slightly inward on the forward stroke. Use the
    // existing load mask so a strapped shield, bow or pike stays restrained.
    let inward = -0.23 * swing * arm * max(weight.w * arm, 0.0) * (1.0 - 0.55 * brace);
    let sleeve = pivot_pose(bent, shoulder, vec3<f32>(drive, 0.0, inward));
    // Rise to a walk instead of keeping the running lean over short steps.
    let compression = weight.x + mix(0.034, 0.020, brace);
    let lean = carry.x * (1.0 - 0.55 * brace) - 1.30 * compression;
    let turn = vec3<f32>(lean, -carry.y * weight.z * (1.0 - 0.26 * brace), -2.3 * weight.y);
    var body = pivot_pose(sleeve, hip, turn * back);
    if head {
        body = pivot_pose(body, hip + vec3<f32>(0.0, 0.247, 0.03), -turn * 0.78);
    }
    if amount == 0.0 { return body; }
    return mix_pose(body, lower, amount);
}

fn action_of(index: u32) -> u32 {
    return (vat.actions >> (index * 4u)) & 15u;
}

fn dressed(pose: Pose, v: Vertex, drive: f32, ripple: f32) -> Pose {
    let y = v.position.y;
    if y < 0.19 || y > 0.388 || v.gait_mask.w != 127u { return pose; }
    return hem(pose, v.position, drive, ripple, select(1.0, 0.64, stride.guard > 0.0));
}

// Only the continuous horse surface can have Y without X. Use the
// actual limb excursion, not a shared phase: the 12- and 16-key gallops
// don't reach full extension at the same time. The blade moves much
// less than the knee; shorten the lever as we approach the withers.
@if(EMPIRE_FORM)
fn flex_mount(pose: Pose, rest: vec3<f32>, envelope: u32) -> Pose {
    let upper = smoothstep(0.28, 0.40, rest.y);
    let stretch = (pose.position.z - rest.z) * sign(rest.z);
    let drive = clamp(stretch * mix(8.5, 32.0, upper), -1.0, 1.0);
    let pull = drive * (0.72 + 0.28 * drive) * (f32(envelope) / 255.0);
    let side = sign(rest.x);
    // The forearm gathers on the forward reach, the hindquarter on
    // the power stroke. Shorten the belly as the outer contour rounds.
    let lift = (0.34 - rest.y) * pull;
    let d = vec3<f32>(side * 0.009 * pull, 0.032 * lift, -0.002 * sign(rest.z) * pull);
    let turn = side * vec3<f32>(0.0, 0.028 * pull * sign(rest.z), -0.66 * lift);
    return Pose(pose.position + d, normalize(pose.normal + cross(turn, pose.normal)));
}

@if(EMPIRE_DIRECT && !EMPIRE_FORM)
fn direct_coord(id: u32, frame: u32) -> vec2<i32> {
    if vat.paired != 0u {
        return vec2<i32>(i32(id & 65535u), i32((id >> 16u) + frame));
    }
    return coord(id & 0xffffffu, frame);
}

fn interpolate_keys(vertex: Vertex, frame: u32, w: f32, curved: bool, position_only: bool) -> Pose {
    // All taps are in the same atlas column. No per-tap address division.
    @if(EMPIRE_MOUNT)
    let at = vec2<i32>(i32(vertex.vat_id & 65535u), i32((vertex.vat_id >> 16u) + frame));
    @if(EMPIRE_DIRECT && !EMPIRE_FORM && !EMPIRE_MOUNT)
    let at = direct_coord(vertex.vat_id, frame);
    @if(EMPIRE_DIRECT && !EMPIRE_FORM)
    let a = read_texel(at, position_only);
    @else
    let a = fitted_frame(vertex, frame);
    @if(EMPIRE_DIRECT && !EMPIRE_FORM)
    let b = read_texel(at + vec2<i32>(0, 1), position_only);
    @else
    let b = fitted_frame(vertex, frame + 1u);
    var pose = mix_pose(a, b, w);
    // Round the corners of fast strikes and tool arcs between their 30 Hz
    // samples. Never reach into an adjacent clip or overshoot a held pose.
    if curved {
        @if(EMPIRE_DIRECT && !EMPIRE_FORM)
        let before = position_texel(at - vec2<i32>(0, 1));
        @if(EMPIRE_DIRECT && EMPIRE_FORM)
        let before = position_at(vertex.vat_id, frame - 1u);
        @if(!EMPIRE_DIRECT)
        let before = fitted_frame(vertex, frame - 1u).position;
        @if(EMPIRE_DIRECT && !EMPIRE_FORM)
        let after = position_texel(at + vec2<i32>(0, 2));
        @if(EMPIRE_DIRECT && EMPIRE_FORM)
        let after = position_at(vertex.vat_id, frame + 2u);
        @if(!EMPIRE_DIRECT)
        let after = fitted_frame(vertex, frame + 2u).position;
        let line = b.position - a.position;
        let lead = 0.5 * (b.position - before) - line;
        let trail = 0.5 * (after - a.position) - line;
        let arc = pose.position + w * (1.0 - w) * mix(lead, -trail, w);
        pose.position = clamp(arc, min(a.position, b.position), max(a.position, b.position));
    }
    return pose;
}

fn clip_pose(vertex: Vertex, index: u32, phase: f32, brace: f32) -> Pose {
    let cycle = phase * 6.2831853;
    @if(!EMPIRE_DIRECT)
    if index == vat.gait {
        let stride_body = stride_pose(vertex, phase, brace);
        let loose = 1.0 - 0.63 * brace;
        return dressed(stride_body, vertex, (0.73 + 0.30 * sin(2.0 * cycle - 0.8)) * loose, 0.82 * sin(cycle - 1.1) * loose);
    }
    let clip = vat.clips[index];
    let action = action_of(index);
    var sample_t = phase;
    // Sample rider, hands, stirrups and horse at the same corrected key.
    // Apply on both sides of a crossfade, not as a jump in the phase tag.
    if vat.guard_atlas == 5u && (action == 4u || action == 5u) {
        sample_t = fract(phase + 1.0 - vat.canter_lag);
    }
    if action == 9u && vat.waist > 0.0 { sample_t = collapse(phase, vat.waist > 0.5); }
    let ticks = sample_t * clip.z * vat.fps;
    let left = min(u32(ticks), u32(clip.y) - 2u);
    let frame = u32(clip.x) + left;
    let width = clamp(clip.z * vat.fps - f32(left), 0.0001, 1.0);
    let w = saturate((ticks - f32(left)) / width);
    var pose = interpolate_keys(vertex, frame, w, vat.waist > 0.0 && index != vat.idle_clip && left > 0u && left + 2u < u32(clip.y), false);
    @if(!EMPIRE_DIRECT)
    pose = grasp(pose, vertex.vat_id, frame, w, phase, action);
    // A fallen character no longer breathes, braces or drives equipment.
    if action == 9u || vat.guard_atlas == 5u { return pose; }
    @if(!EMPIRE_DIRECT)
    if vat.waist > 0.5 {
        @if(EMPIRE_FORM) {
            // clock.rs: charge=4, run=5. Walk, recoil and idle stay baked.
            if (action == 4u || action == 5u) && vertex.gait_mask.x == 0u && vertex.gait_mask.y != 0u {
                pose = flex_mount(pose, vertex.position, vertex.gait_mask.y);
            }
        }
        // Gaze (Y) only drives ride() when rider influence (X) is present.
        if (index != vat.idle_clip && action == 0u) || all(vertex.gait_mask.xzw == vec3<u32>(0u)) { return pose; }
        let mask = vec4<f32>(vertex.gait_mask) / 255.0;
        var seat = vat.belt.xyz;
        var delta = vec3<f32>(0.0);
        if mask.x > 0.0 {
            let ref_id = u32(vat.belt.w);
            seat = mix(position_at(ref_id, frame), position_at(ref_id, frame + 1u), w);
            if travelling(action) {
                // First and last samples of a loop coincide. Wrap both
                // taps inside the unique keys of this clip, including key 0.
                let count = u32(clip.y) - 1u;
                let past = u32(clip.x) + (left + 2u * count - 2u) % count;
                delta = seat - mix(position_at(ref_id, past), position_at(ref_id, past + 1u), w);
            }
        }
        return ride(pose, vertex.position, mask, seat, delta, phase, action, vat.waist > 0.8);
    }
    @if(!EMPIRE_DIRECT)
    if vat.waist > 0.0 && index == vat.idle_clip {
        let resting = idle_pose(pose, vertex, phase);
        return dressed(resting, vertex, 0.12 * sin(cycle - 0.9), 0.18 * sin(cycle));
    }
    @if(!EMPIRE_DIRECT)
    if action == 7u && vat.gait < vat.clip_count {
        // Transfer support side-to-side under the crouch. Both fists
        // and the spear receive the same transform; do not sway the tip.
        let arm = abs(f32(vertex.gait_mask.w) - 127.0) / 127.0;
        let weight = max(min(arm, 1.0), smoothstep(0.085, 0.34, vertex.position.y));
        pose.position += weight * vec3<f32>(0.010 * sin(cycle),
            -0.005 * sin(cycle - 0.9), 0.008 * sin(cycle + 0.6));
        return dressed(pose, vertex, 0.19 * sin(cycle - 1.2), 0.25 * sin(cycle));
    }
    @if(!EMPIRE_DIRECT)
    if index == vat.cut {
        // The left foot already steps in on the short-blade rig. Increase
        // that step while the sole is aloft, keep the other boot planted,
        // and let the hips follow. Hands and weapon move as one rigid group.
        let step_in = smoothstep(0.30, 0.53, phase) - smoothstep(0.63, 0.89, phase);
        let feet = legs(vertex.gait_mask.xyz);
        let leg = min(1.0, feet.x + feet.y + feet.z);
        let lead = smoothstep(-0.025, 0.025, vertex.position.x);
        let weight = smoothstep(0.055, 0.31, vertex.position.y);
        let shift = mix(lead * 0.10, 0.079, weight);
        pose.position.z += step_in * mix(0.079, shift, leg);
        pose.position.y += leg * lead * (1.0 - weight) * step_in * (1.0 - step_in) * 0.076;
    }
    @if(!EMPIRE_DIRECT)
    if vat.gait < vat.clip_count && (striking(action) || action == 2u || action == 6u) {
        let head = vertex.gait_mask.w == 255u;
        let arm = select((f32(vertex.gait_mask.w) - 127.0) / 127.0, 0.0, head);
        let body = follow(pose, vertex.position, arm, head, phase, action);
        // Never wrap a one-shot's trailing cloth back into its wind-up.
        let work = action == 2u || action == 6u;
        let delayed = select(max(0.0, phase - 0.065), fract(phase + 0.935), work);
        let taper = select(1.0 - smoothstep(0.88, 1.0, phase), 1.0, work);
        let lag = effort(delayed, action) * taper;
        return dressed(body, vertex, lag, 0.41 * lag);
    }
    return pose;
}

// In bind space the bowstring overlaps the spearman's toe. Test
// each kit separately across all three meshes. The loose arrow rests
// on the centreline until drawn; neither it nor the bow takes a step.
fn equipment(rest: vec3<f32>, joint: u32) -> bool {
    // Every forearm and hand turns with the object it holds, including
    // long handles that cross the torso or the opposite arm.
    @if(EMPIRE_DIRECT)
    if (joint >= 8u && joint <= 9u) || (joint >= 14u && joint <= 15u) { return true; }
    if vat.guard_atlas >= 3u { return false; }
    let bow = vat.guard_atlas == 2u && (
        (rest.x > 0.084 && rest.z > 0.086 && rest.y > 0.043)
        || (abs(rest.x) < 0.007 && rest.y < 0.008));
    return bow || (vat.guard_atlas != 0u && rest.z > 0.14);
}

@if(!EMPIRE_DIRECT)
fn blend_pose(vertex: Vertex, tag: u32, wall: f32, rewind: f32, brace: f32, take_key: f32) -> Pose {
    // CPU clip transitions and both drawing passes share one action clock.
    let dt = rewind * (1.0 - vat.playback.x);
    let raw = wall * (1.0 - vat.playback.x) - dt + vat.playback.y;
    let time = raw - floor(raw / WRAP) * WRAP;
    let index = min(tag & 7u, vat.clip_count - 1u);
    let clip = vat.clips[index];
    let duration = max(clip.z, 0.0001);
    let since = time - f32(tag >> 14u) * START_STEP;
    let elapsed = select(since, since + WRAP, since < -1.0);
    let previous = min((tag >> 6u) & 7u, vat.clip_count - 1u);
    var phase = saturate(elapsed / duration);
    let stepping = tag >= 0xc0000000u;
    var age = elapsed;
    if stepping {
        let clock = (tag >> 24u) & 63u;
        phase = f32((tag >> 14u) & 1023u) / 1024.0;
        age = f32(clock) * (0.115 / 63.0) - dt;
        if dt > 0.0 {
            let delta = (clock << 5u) | ((tag >> 9u) & 31u);
            phase = fract(phase - select(dt * 1.85, f32(delta) / 1024.0, previous == index));
        }
    } else if clip.w > 0.5 {
        let clock = loop_clock(tag, clip.w - 1.0);
        let task = action_of(index);
        let working = previous != index && (task == 2u || task == 6u);
        phase = fract(elapsed * clock.y / duration + select(clock.x, 0.045 * clock.x, working));
    }
    // Choose the original action keys before interpolating vertices.
    // Hands, shaft, arrow, rider and mount always share this sample.
    if take_key >= 1.0 { phase = take_key - 1.0; }
    let pose = clip_pose(vertex, index, phase, brace);
    let old_phase = f32((tag >> 9u) & 31u) / 31.0;
    let restart = previous == index && clip.w < 0.5 && old_phase == 1.0;
    let default_fade = select(0.105, min(0.23, duration * 0.24), clip.w > 0.5);
    let current_action = action_of(index);
    let engaging = striking(current_action);
    let take = select(default_fade, min(0.155, duration * 0.19), engaging);
    let fade = select(select(take, 0.175, current_action == 9u), 0.115, stepping);
    if age >= fade || (previous == index && !restart) {
        return pose;
    }

    // Let the outgoing limb finish its arc, braking to rest through the fade
    // instead of freezing its last sample. Before the stagger use full speed.
    let old = vat.clips[previous];
    let stopped = previous == vat.gait || (vat.waist == 0.0 && action_of(previous) == 3u)
        || (vat.guard_atlas == 5u && travelling(action_of(previous)));
    let advance = select(age - 0.5 * max(age, 0.0) * max(age, 0.0) / fade, 0.0, stopped);
    let outgoing = old_phase + advance / max(old.z, 0.0001);
    // Changing gear keeps the same supporting hoof instead of blending
    // towards an unrelated, wall-clock sample of a different gait.
    let linked = stepping && travelling(action_of(previous)) && vat.waist > 0.5;
    let old_t = select(select(saturate(outgoing), fract(outgoing), old.w > 0.5), phase, linked);
    let source = clip_pose(vertex, previous, old_t, brace);
    var mode = 1u;
    if vat.waist > 0.5 {
        mode = 2u;
    } else if vat.guard_atlas != 0u && (stepping || stopped) {
        mode = 3u;
    } else if vat.waist > 0.0 && (previous == vat.gait || index == vat.gait || engaging || striking(action_of(previous))) {
        mode = 4u;
    }
    return transition(vertex, source, pose, saturate(age / fade), mode);
}

fn transition(vertex: Vertex, source: Pose, pose: Pose, fade: f32, mode: u32) -> Pose {
    var t = fade;
    if mode == 2u {
        // Transfer support to the hooves before the rider and mantle settle.
        let load = select(f32(max(vertex.gait_mask.x, vertex.gait_mask.z)) / 255.0, 0.32, vat.guard_atlas == 5u);
        t += (0.32 - load) * 0.65 * t * (1.0 - t);
    } else if mode == 3u {
        // Catch the step with the legs before the heavy kit settles.
        let leg = select(1.0 - smoothstep(0.20, 0.46, vertex.position.y), 0.0, equipment(vertex.position, vertex.gait_mask.x));
        t += (leg - 0.36) * 0.88 * t * (1.0 - t);
    } else if mode == 4u {
        // Put the foot down before the harness comes to rest. Hold both
        // hands on their equipment through the transition into a strike.
        let leg = saturate(dot(legs(vertex.gait_mask.xyz), vec3<f32>(1.0)));
        t += (leg - 0.4) * 0.56 * t * (1.0 - t);
    }
    return mix_pose(source, pose, smoothstep(0.0, 1.0, t));
}

// Read the surface at the animated contact, not at the hip. Keep the
// authored clearance on the swing; release the correction by the pelvis.
// The same rule handles hands going to ground and the four moving hooves.
fn support(p: Pose, grade: vec4<f32>, fallen: bool) -> Pose {
    if all(grade == vec4<f32>(0.0)) { return p; }
    let mount = vat.waist > 0.5;
    let top = select(0.33, 0.62, mount);
    let weight = 1.0 - smoothstep(0.086, top, p.position.y);
    if weight == 0.0 { return p; }
    let slope = select(grade.yw, grade.xz, p.position.xz >= vec2<f32>(0.0));
    let limit = select(0.108, 0.22, mount || fallen);
    let lift = clamp(dot(slope, p.position.xz), -limit, limit);
    var supported = p;
    supported.position.y += lift * weight;
    let n = p.normal;
    supported.normal = normalize(n - vec3<f32>(slope.x, 0.0, slope.y) * n.y * weight);
    return supported;
}

// The pivot lies between the two shoulders. Keep the arrow, string
// and both gloves on one transform. Fall off across the ribcage, not
// through the arrow as it crosses the face. Nothing below the belt.
fn aim_pose(p: Pose, m: Response, mounted: bool, gear: bool) -> Pose {
    let q = m.mode >> 16u;
    if q == 0u { return p; }
    let y = select(0.607, 1.051, mounted);
    let t = select(smoothstep(y - 0.182,y,p.position.y),1.0,gear);
    let turn = vec3<f32>(-t * f32(q) / 65535.0, 0.0, 0.0);
    return pivot_pose(p, vec3<f32>(0.0,y,0.055), turn);
}

// Baked bodies have no skeleton weights. Establish the supports from
// rest coordinates; the long shaft and pennant must not bend with a knee.
fn carried_pose(input: Pose, rest: vec3<f32>, m: Response, joint: u32) -> Pose {
    var p = input;
    let guard = vat.guard_atlas != 0u;
    let side = sign(rest.x);
    let radius = length(rest.xz);
    let hardware = equipment(rest, joint);
    @if(EMPIRE_DIRECT) {
        p = aim_pose(p, m, false, hardware);
    }
    let upper = select(smoothstep(0.235, 0.477, rest.y), 1.0, hardware);
    let leg = select(1.0 - smoothstep(0.085, 0.349, rest.y), 0.0, hardware);
    // Foreshorten passing steps in the same proportion as the CPU
    // advances the gait. Never scale the foot itself about the world origin.
    if guard && m.tag >= 0xc0000000u {
        p.position.z -= (p.position.z - rest.z) * (0.40 * m.brace * leg);
    }
    let outside = max(0.0, side * m.pivot);
    p.position.y += 0.049 * outside * leg - m.sink * (1.0 - leg);
    p.position.x += side * (0.024 * outside * leg);
    let hip = vec3<f32>(0.0, 0.31, -0.015);
    let turn = vec3<f32>(m.pitch, m.shoulder, 0.34 * m.shoulder);
    p = pivot_pose(p, hip - vec3(0.0,m.sink,0.0), turn * upper);
    // Follow the displaced collar. A rest-space test excludes the spear,
    // bow and quiver even as they cross the face in a swing.
    let gaze = smoothstep(0.637,0.718,rest.y) * (1.0 - smoothstep(0.090,0.139,radius));
    if gaze > 0.0 && !hardware {
        let neck = hip + vec3<f32>(0.,0.355 - m.sink,0.024) + cross(turn,vec3(0.,0.355,0.024));
        let level = vec3(-0.73 * m.pitch, m.focus - m.shoulder, -0.22 * m.shoulder);
        p = pivot_pose(p, neck, level * gaze);
    }
    p.position += vec3(m.offset.x, 0.0, m.offset.y);
    return p;
}

// Solve the walking take *before* crossfading a stop. The standing leg
// retains its own pose even when the other tap is in mid-stride.
@if(EMPIRE_DIRECT)
fn direct_key(v: Vertex, frame: u32, w: f32, curved: bool, position_only: bool) -> Pose {
    let pose = interpolate_keys(v, frame, w, curved, position_only);
    @if(!EMPIRE_MOUNT) {
        if vat.waist == 0.0 && vat.guard_atlas == 0u && v.gait_mask.x >= 230u && v.gait_mask.x <= 237u {
            let clip = vat.clips[1];
            let offset = f32(frame) - clip.x;
            if offset >= 0.0 && offset < clip.y - 1.0 {
                return drive(pose, v.position, v.gait_mask, (offset + w) / (clip.y - 1.0), 1.0);
            }
        }
    }
    return pose;
}

// Direct bakes share frame selection across colour, depth, silhouettes and
// shadow cascades. Only the outgoing weight varies across a body.
@if(EMPIRE_DIRECT)
fn sampled_pose(vertex: Vertex, m: Response, position_only: bool) -> Pose {
    let pose = direct_key(vertex, m.frame, m.weight, m.arc != 0u, position_only);
    let mode = m.mode & 7u;
    if mode == 0u { return pose; }
    let source = direct_key(vertex, m.old_frame, m.old_weight, m.old_arc != 0u, position_only);
    // Mounted keys only emit HORSE: load == 0.32 for guard atlas 5.
    @if(EMPIRE_MOUNT)
    return mix_pose(source, pose, smoothstep(0.0, 1.0, m.fade));
    @else
    return transition(vertex, source, pose, m.fade, mode);
}

// Motion load on the RIDER, never on the horse. Direct bakes keep their
// fitted chest, glove, pennant, mantle and rein links at every LOD. The
// older skinning rigs already supply a continuous rider mask and saddle.
fn rider_weight(joint: u32) -> f32 {
    if joint == 13u { return 0.5; } // leather between fist and bit
    return select(1.0, 0.0, joint == 1u || joint == 7u || joint == 8u);
}

fn yield_seat(p: Pose, mask: vec4<u32>, motion: Response) -> Pose {
    if motion.pitch == 0.0 && motion.shoulder == 0.0 && (motion.mode >> 16u) == 0u { return p; }
    var amount = f32(mask.x) / 255.0;
    var seat = vat.belt.xyz;
    if vat.guard_atlas == 5u {
        seat = vec3<f32>(0.0, 0.866, 0.0);
        amount = select(mix(rider_weight(mask.x), rider_weight(mask.y), f32(mask.z) / 255.0),
            1.0, mask.x >= 32u);
    }
    if amount == 0.0 { return p; }
    let turn = vec3<f32>(motion.pitch, 0.43 * motion.shoulder, 0.85 * motion.shoulder);
    var ready = p;
    @if(EMPIRE_DIRECT) {
        if amount > 0.99 && mask.x != 13u {
            ready = aim_pose(p, motion, true, mask.x == 15u);
        }
    }
    return pivot_pose(ready, seat, turn * amount);
}

// Same pair layout, but load just the requested 96-byte row. The history
// pass needs position only; keep its curved taps, skin and slope correction.
@if(EMPIRE_MOUNT)
fn mounted_pose(vertex: Vertex, tag: u32, rewind: f32) -> Pose {
    let previous = rewind > 0.0 && vat.playback.x < 1.0;
    let index = (tag >> 6u) & 0x3fffffu;
    let motion = mounted_rows[2u * index + select(0u, 1u, previous)];
    var pose = sampled_pose(vertex, motion, rewind > 0.0);
    let clip = motion.tag & 7u;
    if action_of(clip) == 9u {
        if vertex.gait_mask.x == 15u && vertex.gait_mask.w == 255u {
            pose = let_fall(pose, vat.clips[clip], motion.frame, motion.weight);
        }
        return support(pose, motion.grade, true);
    }
    if (motion.mode & 8u) != 0u { return pose; }
    if motion.palette_id != 0u {
        pose = skin(vertex.position, vertex.normal, pose, vertex.gait_mask, motion.palette_id, previous);
    }
    if vertex.gait_mask.x == 1u { return support(pose, motion.grade, false); }
    return yield_seat(pose, vertex.gait_mask, motion);
}

// Sail pressure, not ship velocity: retain a little wind in harbour,
// soften at the start of a broadside and spill the sail when sinking.
fn pressure(clip: u32) -> f32 {
    let family = action_of(clip);
    if family == 9u { return 0.0; }
    if family == 3u { return 1.0; }
    return select(0.42, 0.72, family == 1u);
}

@if(!EMPIRE_MOUNT)
fn animated_pose(vertex: Vertex, tag: u32, wall: f32, rewind: f32) -> Pose {
    @if(!EMPIRE_DIRECT)
    if (tag >> 28u) != 11u {
        return blend_pose(vertex, tag, wall, rewind, 0.0, 0.0);
    }
    let pair = reactions[(tag >> 6u) & 0x3fffffu];
    var motion = pair.current;
    if rewind > 0.0 && vat.playback.x < 1.0 { motion = pair.previous; }
    // The saved tag already encodes the previous stride and its blend age.
    // Only wall-clock clips need to step back in time.
    let dt = select(rewind, 0.0, vat.playback.x == 1.0);
    @if(EMPIRE_DIRECT)
    var pose = sampled_pose(vertex, motion, false);
    @else
    var pose = blend_pose(vertex, motion.tag, wall - dt, 0.0, motion.brace, motion.take);
    @if(EMPIRE_DIRECT) {
        if vat.wind > 0.0 && vertex.gait_mask.x >= 239u {
            let time = (wall - dt) * (1.0 - vat.playback.x) + vat.playback.y;
            var strength = pressure(motion.tag & 7u);
            if (motion.mode & 7u) != 0u {
                let prior = pressure((motion.tag >> 6u) & 7u);
                strength = mix(prior, strength, smoothstep(0.0, 1.0, motion.fade));
            }
            return billow(pose, vertex.position, vertex.gait_mask, time, strength);
        }
    }
    @if(EMPIRE_DIRECT)
    if (motion.mode & 8u) != 0u { return pose; }
    let fallen = action_of(motion.tag & 7u) == 9u;
    if vat.guard_atlas == 5u && !fallen && motion.palette_id != 0u {
        pose = skin(vertex.position, vertex.normal, pose, vertex.gait_mask, motion.palette_id, dt > 0.0);
    }
    if fallen { return support(pose, motion.grade, true); }
    if vat.waist > 0.5 {
        pose = yield_seat(pose, vertex.gait_mask, motion);
        if vat.guard_atlas == 5u && vertex.gait_mask.x != 1u { return pose; }
        return support(pose, motion.grade, false);
    }
    @if(!EMPIRE_DIRECT)
    if vat.gait < vat.clip_count {
        return striding_pose(pose, vertex, motion);
    }
    var body = carried_pose(pose, vertex.position, motion, vertex.gait_mask.x);
    if motion.palette_id != 0u {
        body = skin(vertex.position, vertex.normal, body, vertex.gait_mask, motion.palette_id, dt > 0.0);
    }
    if equipment(vertex.position, vertex.gait_mask.x) { return body; }
    return support(body, motion.grade, false);
}

@if(!EMPIRE_DIRECT)
fn striding_pose(input: Pose, vertex: Vertex, motion: Response) -> Pose {
    var pose = input;
    let head = vertex.gait_mask.w == 255u;
    let arm = select((f32(vertex.gait_mask.w) - 127.0) / 127.0, 0.0, head);
    let upper = max(abs(arm), smoothstep(0.28, 0.51, vertex.position.y));
    let index = motion.tag & 7u;
    // Only the first part of a turn drags the grip. Stop independent
    // shoulder lag when both hands meet on a shaft or a common stock.
    let stock = stride.carry.z == 0.0 && stride.carry.w == 0.0;
    let locked = stock || index == vat.thrust || action_of(index) == 7u;
    let drop = motion.sink * max(abs(arm), smoothstep(0.055, 0.34, vertex.position.y));
    pose.position.y -= drop;
    if upper > 0.0 {
        // Look into a turn while the ribs trail the pelvis. The load turns
        // about the shoulder, not the centre of the unit or the weapon tip.
        let hip = vec3<f32>(0.0, 0.31 - motion.sink, -0.015);
        let shoulder = hip + vec3<f32>(sign(arm) * 0.10, 0.19, 0.0);
        let drag = select(motion.gear * (1.0 - select(stride.carry.w, stride.carry.z, arm > 0.0)), 0.0, locked);
        let lag = vec3<f32>(select(-0.45 * motion.pitch, 0.0, locked), drag, -drag * 0.27);
        pose = pivot_pose(pose, shoulder, lag * abs(arm));
        let twist = vec3<f32>(motion.pitch, motion.shoulder, motion.shoulder * 0.34);
        pose = pivot_pose(pose, hip, twist * upper);
        if head {
            pose = pivot_pose(pose, hip + vec3<f32>(0.0, 0.26, 0.04), vec3(-0.83 * twist.x, motion.focus - twist.y, -twist.z));
        }
    }
    pose = dressed(pose, vertex, -2.2 * motion.pitch, 2.7 * motion.shoulder);
    pose.position += vec3<f32>(motion.offset.x, 0.0, motion.offset.y);
    return support(pose, motion.grade, false);
}

// Transport the one-ring correction just like the tangent below. It is
// expressed in the bind tangent plane, never a world-space direction.
// Near a half turn the axis is ambiguous; ease back to the baked normal.
fn sample_pose(vertex: Vertex, tag: u32, wall: f32, rewind: f32) -> Pose {
    @if(EMPIRE_MOUNT)
    var pose = mounted_pose(vertex, tag, rewind);
    @else
    var pose = animated_pose(vertex, tag, wall, rewind);
    @if(VERTEX_COLORS && !EMPIRE_DIRECT) {
        if vertex.color.g > 1.5 && vat.waist > 0.0 {
            let delta = vertex.color.gba - vec3<f32>(2.0, 0.0, 0.0);
            let alignment = 1.0 + dot(vertex.normal, pose.normal);
            let axis = (vertex.normal + pose.normal) / max(alignment, 0.02);
            let turn = delta - axis * dot(delta, pose.normal);
            pose.normal = normalize(pose.normal + turn * smoothstep(0.02, 0.21, alignment));
        }
    }
    return pose;
}

@if(VERTEX_TANGENTS)
fn pose_tangent(vertex: Vertex, normal: vec3<f32>) -> vec4<f32> {
    @if(EMPIRE_CARVING && !EMPIRE_DIRECT) {
        if vertex.color.r < 0.0 {
            let axis = select(vec3<f32>(0.0, 1.0, 0.0), vec3<f32>(1.0, 0.0, 0.0), abs(normal.y) > 0.9);
            return vec4<f32>(cross(axis, normal), 1.0);
        }
    }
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
