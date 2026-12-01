// Fog of war on scenery (ART_DIRECTION §9): buildings, trees, rocks and props shade exactly like the ground
// under them (terrain.wesl): in view as lit; explored but out of view dimmed, desaturated and a little
// cool; never explored sinks into the table, keeping a faint relief.
import bevy_pbr::render::{
    pbr_fragment::pbr_input_from_standard_material,
    pbr_functions::{alpha_discard, apply_pbr_lighting, main_pass_post_lighting_processing},
    forward_io::{VertexOutput, FragmentOutput},
};

struct FogParams {
    // x, y map size in tiles
    map: vec4<f32>,
    // a building under construction: x the height reached (world y), y 1 to cut above it, z its base
    cut: vec4<f32>,
}

@group(constants::MATERIAL_BIND_GROUP) @binding(120) var<uniform> fog: FogParams;
@group(constants::MATERIAL_BIND_GROUP) @binding(121) var fog_map: texture_2d<f32>;
@group(constants::MATERIAL_BIND_GROUP) @binding(122) var fog_sampler: sampler;

const TABLE_LINEAR: vec3<f32> = vec3<f32>(0.0080, 0.0063, 0.0050);

fn hash(p: vec2<f32>) -> f32 {
    let q = fract(p * vec2<f32>(123.34, 456.21));
    let r = q + dot(q, q + 45.32);
    return fract(r.x * r.y);
}

fn value_noise(p: vec2<f32>) -> f32 {
    let i = floor(p);
    let f = fract(p);
    let u = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), u.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x), u.y);
}

// Same edge jitter as the ground (two octaves are enough at the scale of a building).
fn jitter(p: vec2<f32>) -> vec2<f32> {
    let a = value_noise(p * 0.32 + 3.0) * 0.65 + value_noise(p * 0.65 + 7.0) * 0.35;
    let b = value_noise(p * 0.32 + 19.0) * 0.65 + value_noise(p * 0.65 + 23.0) * 0.35;
    return (vec2<f32>(a, b) - 0.5) * 2.2;
}

@fragment
fn fragment(in: VertexOutput, @builtin(front_facing) is_front: bool) -> FragmentOutput {
    // A building under construction stands only as high as it has been built.
    let building = fog.cut.y > 0.5;
    if building && in.world_position.y > fog.cut.x {
        discard;
    }
    var pbr_input = pbr_input_from_standard_material(in, is_front);
    pbr_input.material.base_color = alpha_discard(
        pbr_input.material.flags,
        pbr_input.material.alpha_cutoff,
        pbr_input.material.base_color,
    );
    var out: FragmentOutput;
    out.color = apply_pbr_lighting(pbr_input);
    if building {
        // Looking into the open shell: the inside of the walls in shade, the newest course a little
        // paler, like fresh timber and stone.
        if !is_front {
            // Daylight falls in from the open top onto bare timber framing, dim at the floor and
            // brighter toward the cut. One tone for every inside face: models hide a black blocker
            // behind their windows, and the open site must not show it as a hole.
            let up = smoothstep(fog.cut.z, fog.cut.x, in.world_position.y);
            out.color = vec4<f32>(vec3<f32>(0.30, 0.21, 0.13) * mix(0.18, 0.75, up), out.color.a);
        }
        let fresh = 1.0 - smoothstep(0.0, 0.07, fog.cut.x - in.world_position.y);
        out.color = vec4<f32>(mix(out.color.rgb, out.color.rgb * 1.3 + vec3<f32>(0.012, 0.009, 0.006), fresh * 0.7), out.color.a);
    }

    let p = vec2<f32>(in.world_position.x, -in.world_position.z);
    let xz = vec2<f32>(in.world_position.x, in.world_position.z) + jitter(p);
    let f = textureSampleLevel(fog_map, fog_sampler, xz / fog.map.xy, 0.0).r;
    let known = smoothstep(0.02, 0.48, f);
    let seen = smoothstep(0.58, 0.95, f);
    let lit = out.color.rgb;
    let grey = vec3<f32>(dot(lit, vec3<f32>(0.2126, 0.7152, 0.0722)));
    let remembered = mix(grey, lit, 0.35) * vec3<f32>(0.42, 0.44, 0.50);
    let shown = mix(remembered, lit, seen);
    let unlit = mix(TABLE_LINEAR, grey * 0.10, 0.6);
    out.color = vec4<f32>(mix(unlit, shown, known), out.color.a);

    out.color = main_pass_post_lighting_processing(pbr_input, out.color);
    return out;
}
