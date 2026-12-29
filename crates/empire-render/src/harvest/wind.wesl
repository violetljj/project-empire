// One vertex transform for the forward camera, depth, normals and shadows.
// The host's interpolated tick lives on the instance (see shift.rs). No
// app clock, so paused grain, its silhouette and its shadow all hold still.
import bevy_pbr::render::{mesh_functions, view_transformations::position_world_to_clip};
@if(PREPASS_PIPELINE)
import bevy_pbr::prepass::io::{Vertex, VertexOutput, decompress_vertex};
@else
import bevy_pbr::render::forward_io::{Vertex, VertexOutput, decompress_vertex};

const BREEZE: vec2<f32> = vec2<f32>(0.8, 0.6);

// xyz is shear per tile above this stalk's own root. w is the pale
// underside of the grain rolling briefly towards the light at the crest.
fn wave(tag: u32, at: vec2<f32>, local: vec2<f32>, reach: f32) -> vec4<f32> {
    let phase = f32(tag & 16383u) * (6.2831853 / 16384.0);
    let along = dot(at, BREEZE);
    let across = dot(at, vec2<f32>(-0.6, 0.8));
    let gust = 0.5 + 0.5 * sin(phase * 22.0 - along * 0.67 + across * 0.29);
    var ripple = 0.0;
    var flick = 0.0;
    if ((tag & 0x40000000u) == 0u) {
        ripple = 0.76 * sin(across * 2.1 + phase * 13.0);
        flick = sin(phase * 107.0 - along * 4.52 + across * 2.61);
    }
    let crest = sin(phase * 59.0 - along * 2.31 + ripple);
    let glint = (0.57 + 0.43 * gust) * crest;
    var sweep = BREEZE * (0.044 + 0.109 * gust + 0.122 * glint)
                + vec2<f32>(-0.018, 0.026) * flick;
    var press = 0.0;
    let work = (tag >> 24u) & 63u;
    if (work != 0u && reach > 0.0) {
        // The contact follows a reaching hand within the working row;
        // only a pickup lays down a wider swath.
        let hand = vec2<f32>(f32((tag >> 14u) & 31u), f32((tag >> 19u) & 31u)) * (2.0 / 31.0) - 1.0;
        let normal = normalize(hand);
        let side = vec2<f32>(-normal.y, normal.x);
        let offset = local - hand;
        let depth = dot(offset, normal);
        let span = dot(offset, side);
        var stroke = 0.0;
        var strength = 0.56 * f32(work) / 31.0;
        var width = 0.57;
        if (work >= 32u) {
            let age = f32(work - 32u) / 31.0;
            stroke = smoothstep(0.0, 0.29, age) * 2.0 - 1.0;
            strength = (0.43 + 0.57 * smoothstep(0.0, 0.15, age))
                       * (1.0 - smoothstep(0.24, 1.0, age));
            width = 0.86;
        }
        let area = vec2<f32>(depth * 1.47, (span - 0.22 * stroke) / width);
        press = reach * strength * (1.0 - smoothstep(0.04, 1.0, dot(area, area)));
        sweep = sweep + press * (0.29 * stroke * side - 0.25 * normal);
    }
    let fold = 0.5 * dot(sweep, sweep) + 0.34 * press;
    return vec4<f32>(sweep.x, -fold, sweep.y, 0.31 * glint - 0.31 * press);
}

@vertex
fn vertex(input: Vertex, @location(8) blade: vec4<f32>) -> VertexOutput {
    var out: VertexOutput;
    let v = decompress_vertex(input, input.instance_index);
    let frame = mesh_functions::get_world_from_local(input.instance_index);
    let world = mesh_functions::mesh_position_local_to_world(frame, vec4<f32>(v.position, 1.0));
    let tag = mesh_functions::get_tag(input.instance_index);
    var tilt = vec4<f32>(0.0);
    // Zero tags (including detached ruin pieces) always use the still pose.
    if (blade.z > 0.0 && (tag & 0x80000000u) != 0u) {
        let root = blade.xy * 3.0 - 1.5;
        let relative = frame[0].xz * root.x + frame[2].xz * root.y;
        tilt = wave(tag, frame[3].xz + relative, relative, blade.w);
    }
    let shift = tilt.xyz * blade.z;
    // No leaf is blown through an authored boundary into the passing lane.
    let lo = min(frame[3].xz - 1.493 - world.xz, vec2<f32>(0.0));
    let hi = max(frame[3].xz + 1.493 - world.xz, vec2<f32>(0.0));
    let bounded = clamp(shift.xz, lo, hi);
    let moved = vec4<f32>(bounded.x, shift.y, bounded.y, 0.0);
    out.world_position = world + moved;
    out.position = position_world_to_clip(out.world_position.xyz);
@if(PREPASS_PIPELINE && UNCLIPPED_DEPTH_ORTHO_EMULATION) {
    out.unclipped_depth = out.position.z;
    out.position.z = min(out.position.z, 1.0);
}
@if(VERTEX_NORMALS && (!PREPASS_PIPELINE || NORMAL_PREPASS_OR_DEFERRED_PREPASS)) {
    let n = mesh_functions::mesh_normal_local_to_world(v.normal, input.instance_index);
    out.world_normal = n;
    if (blade.z > 0.0 && tag != 0u) {
        let ny = (n.y - dot(n.xz, tilt.xz)) / (1.0 + tilt.y);
        out.world_normal = normalize(vec3<f32>(n.x, ny, n.z));
    }
}
@if(VERTEX_TANGENTS && (!PREPASS_PIPELINE || NORMAL_PREPASS_OR_DEFERRED_PREPASS))
    out.world_tangent = mesh_functions::mesh_tangent_local_to_world(frame, v.tangent, input.instance_index);
@if(VERTEX_UVS_A)
    out.uv = v.uv;
@if(VERTEX_UVS_B)
    out.uv_b = v.uv_b;
@if(VERTEX_COLORS)
    out.color = vec4<f32>(v.color.rgb * (1.0 + tilt.w * min(1.0, blade.z * 2.45)), v.color.a);
@if(PREPASS_PIPELINE && MOTION_VECTOR_PREPASS) {
    let prev = mesh_functions::get_previous_world_from_local(input.instance_index);
    out.previous_world_position = mesh_functions::mesh_position_local_to_world(prev, vec4<f32>(v.position, 1.0)) + moved;
}
@if(VERTEX_OUTPUT_INSTANCE_INDEX)
    out.instance_index = input.instance_index;
@if(VISIBILITY_RANGE_DITHER)
    out.visibility_range_dither = mesh_functions::get_visibility_range_dither_level(input.instance_index, frame[3]);
    return out;
}
