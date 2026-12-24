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
    if w >= 8.0 {
        tint.a = 1.0;
        let height = 2.0 / max(view.clip_from_view[1][1], 0.001);
        let hinge = p - vec3(vertex.uv.x, 0.0, vertex.uv.y);
        let seed = dot(hinge.xz, vec2(4.2, 2.1));
        let a = 1.66*t + seed;
        let flight = 0.5 + 0.5 * sin(1.35*t + seed);
        let angle = 0.74 + 0.69 * sin(39.0*t + seed + 1.2 * sin(a));
        let wing = vec3(vertex.uv.x * cos(angle), abs(vertex.uv.x) * sin(angle), vertex.uv.y);
        p = hinge + vec3(0.34*sin(a), 0.22*flight + 0.06*sin(3.0*a), 0.23*cos(1.7*a))
            + wing * (1.0 - smoothstep(9.0, 16.0, height));
    } else if w >= 4.0 {
        // The low meadow is batched in world space. Fold each spray
        // back into its own root as the blades become subpixel.
        let height = 2.0 / max(view.clip_from_view[1][1], 0.001);
        let detail = w >= 6.0;
        let shrink = select(smoothstep(25.0, 38.0, height), smoothstep(12.0, 21.0, height), detail);
        // Wide enough to survive minification, fine enough not to read as
        // triangular paddles when the lens resolves an individual blade.
        let close = 1.0 - smoothstep(1.0, 9.0, height);
        let edge = vec3(w - select(4.5, 6.5, detail), 0.0, tint.a - 0.5);
        p = p - edge * (0.74 * close);
        tint = vec4(tint.rgb * mix(vec3(1.0), vec3(0.65,0.79,0.84), close), 1.0);
        let tip = clamp(phase * 5.0, 0.0, 1.0);
        let bend = 0.026 * tip * tip * (0.43 + gust + 0.24 * sin(4.1*t - dot(p.xz, vec2(1.7, 2.3))));
        p = p - vec3(vertex.uv.x, phase, vertex.uv.y) * shrink
            + (wind * bend - vec3(0.0, abs(bend)*0.28, 0.0)) * (1.0 - shrink);
    } else if w > 1.5 {
        // Two hand-keyed poses. UV0 holds lateral/reach offsets in world
        // space. The untextured fittings don't need those coordinates.
        let seconds = f32(mesh_functions::get_tag(vertex_in.instance_index)) / 256.0;
        // Lift, offer, set down, wait. Each counter has a different
        // pause; do not pump the same parcel continuously in lockstep.
        let cycle = seconds * (0.22 + 0.047 * sin(phase)) + phase;
        let beat = fract(cycle);
        let hold = 0.44 + 0.073 * sin(phase * 2.15 + floor(cycle) * 1.72);
        let pick = smoothstep(0.035, 0.24, beat) * (1.0 - smoothstep(hold, hold + 0.18, beat));
        p = p + vec3<f32>(vertex.uv.x, w - 2.0, vertex.uv.y) * pick;
    } else if w < 0.0 {
        let seed = dot(p.xz, vec2<f32>(1.31, 0.73));
        let rate = 0.195 + 0.024 * cos(seed);
        let age = fract(t * rate - w);
        // Hearths are stoked at different times. Sample the heat at the
        // wisp's birth so an older curl can linger after the fire dies down.
        let birth = t - age / rate;
        let fire = sin(seed * 2.81 + birth * 0.395) + 0.35 * sin(seed - birth * 0.74);
        let stoked = smoothstep(-0.55, 0.80, fire);
        // More samples close to the lip: even a low fire keeps a thin,
        // connected thread. Higher up, the breeze shears the widening veil.
        let heat = mix(select(0.31, 0.54, phase > 1.2), 1.0, stoked);
        let h = age * (0.48 + 0.52 * age);
        let lift = h * (2.65 + 0.34 * stoked + 0.21 * cos(seed * 2.4));
        let drift = h * h * (0.78 + 0.21 * gust);
        let eddy = sin(seed + t * 1.42 - 8.6 * age);
        let curl = h * (0.28 * eddy - h * (1.35 + 0.24 * gust));
        let roll = w * 51.3 + 1.35 * age;
        let c = cos(roll);
        let s = sin(roll);
        let uv = vertex.uv - vec2<f32>(0.5);
        let q = vec2<f32>(uv.x * c - uv.y * s, uv.y * c + uv.x * s);
        let width = 0.108 + h * (0.54 + 0.07 * eddy);
        let billow = view.world_from_view[0].xyz * (q.x + q.y * h * 1.09)
            + view.world_from_view[1].xyz * q.y * 1.87;
        p = p + phase * (wind * drift + crosswind * curl + vec3<f32>(0.0, lift, 0.0) + width * billow);
        let breath = 0.60 + 0.16 * sin(t * 1.17 + seed - 5.9 * age);
        let fade = smoothstep(0.0, 0.045, age) * (1.0 - smoothstep(0.20, 0.97, age)) * breath * heat;
        tint = vec4<f32>(tint.rgb * (0.48 + 0.55 * age), tint.a * fade);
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
    // Carry the rest-space warp down a moving fly. UV0 is only
    // sampled on smoke, whose negative motion weight stays untouched.
    out.uv = select(vertex.uv, vec2<f32>(w, vertex.position.y), w >= 0.0 && w <= 1.0);
    out.uv_b = vertex.uv_b;
    out.color = tint;
@if(VERTEX_OUTPUT_INSTANCE_INDEX)
    out.instance_index = vertex_in.instance_index;
@if(VISIBILITY_RANGE_DITHER)
    out.visibility_range_dither = mesh_functions::get_visibility_range_dither_level(vertex_in.instance_index, world_from_local[3]);
    return out;
}
