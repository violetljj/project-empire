// TEXCOORD_1: zero on timber, positive weight on cloth (pinned at the hoist),
// negative birth phase on smoke. Its second channel holds the breeze phase or plume scale.
import bevy_pbr::render::{
    mesh_functions,
    forward_io::{Vertex, VertexOutput, decompress_vertex},
    mesh_view_bindings::{globals, view},
    view_transformations::position_world_to_clip,
};

@vertex
fn vertex(vertex_in: Vertex) -> VertexOutput {
    var out: VertexOutput;
    let vertex = decompress_vertex(vertex_in, vertex_in.instance_index);
    let world_from_local = mesh_functions::get_world_from_local(vertex_in.instance_index);
    let base = mesh_functions::mesh_position_local_to_world(world_from_local, vec4<f32>(vertex.position, 1.0));
    var p = base.xyz;
    var n = mesh_functions::mesh_normal_local_to_world(vertex.normal, vertex_in.instance_index);
    var tint = vertex.color;
    let t = globals.time;
    let w = vertex.uv_b.x;
    let phase = vertex.uv_b.y;
    let wind = vec3<f32>(0.8, 0.0, 0.6);
    let crosswind = vec3<f32>(-0.6, 0.0, 0.8);
    let gust = sin(t * 1.1 - dot(p.xz, wind.xz) * 0.32);
    if w < 0.0 {
        let seed = dot(p.xz, vec2<f32>(1.31, 0.73));
        let age = fract(t * (0.265 + 0.031 * cos(seed)) - w);
        let eddy = sin(t * 1.43 + seed - age * 5.4);
        let lift = age * (1.86 + 0.15 * cos(seed * 2.4));
        let drift = age * age * (1.00 + 0.25 * gust);
        let roll = w * 51.3 + 1.35 * age;
        let c = cos(roll);
        let s = sin(roll);
        let uv = vertex.uv - vec2<f32>(0.5);
        let q = vec2<f32>(uv.x * c - uv.y * s, uv.y * c + uv.x * s);
        // The view basis keeps a wisp soft at any azimuth, not just at the opening camera.
        let width = 0.235 + 0.80 * age + 0.063 * age * sin(roll * 3.4);
        let billow = view.world_from_view[0].xyz * q.x + view.world_from_view[1].xyz * q.y * 1.18;
        p = p + phase * (wind * drift + crosswind * age * (0.22 * eddy + 0.036 * sin(roll))
            + vec3<f32>(0.0, lift, 0.0) + width * billow);
        let fade = smoothstep(0.0, 0.095, age) * (1.0 - smoothstep(0.24, 0.99, age));
        tint = vec4<f32>(tint.rgb * (0.80 + 0.44 * age), tint.a * fade);
    } else if w > 0.0 {
        let a = phase + t * 4.35 - w * 6.5 + gust * 0.59;
        let b = 1.67 * a + 0.32 * sin(t * 2.6 + phase);
        let fold = sin(a) + 0.31 * sin(b);
        p = p + crosswind * w * (0.099 + 0.024 * gust) * fold
            + wind * (w * (0.031 * gust - 0.025 * abs(fold)))
            + vec3<f32>(0.0, w * (0.042 * cos(a) + 0.019 * sin(b) - 0.021), 0.0);
        n = normalize(n + wind * (w * 0.55 * (cos(a) + 0.37 * cos(b))));
    }
    out.world_position = vec4<f32>(p, 1.0);
    out.position = position_world_to_clip(p);
    out.world_normal = n;
    out.uv = vertex.uv;
    out.uv_b = vertex.uv_b;
    out.color = tint;
@if(VERTEX_OUTPUT_INSTANCE_INDEX)
    out.instance_index = vertex_in.instance_index;
@if(VISIBILITY_RANGE_DITHER)
    out.visibility_range_dither = mesh_functions::get_visibility_range_dither_level(vertex_in.instance_index, world_from_local[3]);
    return out;
}
