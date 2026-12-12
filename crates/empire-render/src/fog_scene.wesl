// Fog of war on scenery (ART_DIRECTION §9): buildings, trees, rocks and props shade exactly like the ground
// under them (terrain.wesl): in view as lit; explored but out of view dimmed, desaturated and a little
// cool; never explored sinks into the table, keeping a faint relief.
import bevy_pbr::render::{
    pbr_fragment::pbr_input_from_standard_material,
    pbr_functions::{alpha_discard, apply_pbr_lighting, main_pass_post_lighting_processing},
    forward_io::{VertexOutput, FragmentOutput},
    mesh_view_bindings::{globals, lights, view},
};

struct FogParams {
    // x, y map size in tiles, z 1 for the surface of water
    map: vec4<f32>,
    // a building under construction: x the height reached (world y), y 1 to cut above it, z its base
    cut: vec4<f32>,
}

@group(constants::MATERIAL_BIND_GROUP) @binding(120) var<uniform> fog: FogParams;
@group(constants::MATERIAL_BIND_GROUP) @binding(121) var fog_map: texture_2d<f32>;
@group(constants::MATERIAL_BIND_GROUP) @binding(122) var fog_sampler: sampler;

const TABLE_LINEAR: vec3<f32> = vec3<f32>(0.0080, 0.0063, 0.0050);

fn hash(p: vec2<f32>) -> f32 {
    // Hash lattice points in integers. The same corner must have identical bits from
    // either adjoining cell, even when the shader compiler fuses multiply-adds.
    let q = bitcast<vec2<u32>>(vec2<i32>(p));
    var x = (q.x * 0x9e3779b9u) ^ (q.y * 0x85ebca6bu);
    x = (x ^ (x >> 16u)) * 0x7feb352du;
    x = (x ^ (x >> 15u)) * 0x846ca68bu;
    return f32(x ^ (x >> 16u)) * (1.0 / 4294967296.0);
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
    // A shallow blue-green edge, dark channels, and two crossing trains of small ripples.
    // r/g are interpolated depth and bank proximity, shared on both sides of a tile edge.
    var reflection = vec3<f32>(0.0);
@if(VERTEX_COLORS)
    if fog.map.z > 0.5 {
        let pos = in.world_position.xz;
        let t = globals.time;
        // Bend two independent wave fields around slow eddies. The old diagonal
        // basis aligned exactly with the camera, leaving rows of horizontal dashes.
        let shoal = value_noise(pos * 0.77);
        let swell = value_noise(pos * 1.23 + vec2<f32>(-t * 0.13, t * 0.07));
        let bend = pos + vec2<f32>(swell * 0.39, shoal * 0.26);
        let flow = vec2<f32>(bend.x - 0.44 * bend.y, bend.y + 0.44 * bend.x);
        let ripple = value_noise(flow * vec2<f32>(2.1, 6.7) + vec2<f32>(-t * 0.44, t * 0.67));
        let cross_wave = value_noise(vec2<f32>(flow.x + flow.y * 0.87, flow.y - flow.x * 0.87)
            * vec2<f32>(4.9, 1.7) + vec2<f32>(t * 0.77, -t * 0.15));
        let crest = ripple * 0.57 + cross_wave * 0.43;
        let deep = smoothstep(0.12, 0.96, in.color.r + 0.31 * (shoal - 0.5));
        // Blue marks only the rim that touches land, independently of the bank's
        // convexity. The last pixels must reach zero coverage even at an inside corner.
        let edge = in.color.b;
        let bank = smoothstep(0.02, 0.67, edge * 0.76 + in.color.g * 0.48 + 0.14 * (ripple - 0.5));
        let body = mix(vec3<f32>(0.036, 0.161, 0.145), vec3<f32>(0.006, 0.052, 0.071), deep);
        let wash = edge + (shoal - 0.5) * 0.45 + (crest - 0.5) * 0.28;
        let lip = 1.0 - smoothstep(0.02, 0.20, abs(wash - 0.46));
        let foam = lip * smoothstep(0.42, 0.91, crest + (swell - 0.5) * 0.39);
        let light = smoothstep(0.71, 0.96, crest + (swell - 0.5) * 0.19);
        let shore = smoothstep(0.18, 1.0, mix(wash, edge, smoothstep(0.67, 1.0, edge)));
        let shallows = mix(body, vec3<f32>(0.154, 0.221, 0.128), bank * (0.36 + 0.54 * shoal));
        pbr_input.N = normalize(vec3<f32>(0.13 * (cross_wave - 0.5), 1.0, 0.18 * (ripple - 0.5)));
        pbr_input.material.base_color = vec4<f32>(shallows * (0.55 + swell * 0.42 + crest * 0.42) + foam * 0.23,
            (0.74 + 0.19 * deep - 0.19 * bank) * (1.0 - shore));
        reflection = (vec3<f32>(0.009, 0.052, 0.057) * (0.22 + 0.58 * swell + 0.61 * crest) + vec3<f32>(0.32, 0.31, 0.24) * light)
            * lights.ambient_color.rgb * view.exposure;
    }
    // Keep bounced skylight on timber, even where the baked crevice map and SSAO overlap.
    pbr_input.diffuse_occlusion = max(pbr_input.diffuse_occlusion, vec3<f32>(0.38));
    var out: FragmentOutput;
    out.color = apply_pbr_lighting(pbr_input);
    let bounce = pbr_input.material.base_color.rgb * lights.ambient_color.rgb * (0.105 * view.exposure);
    out.color = vec4<f32>(max(out.color.rgb, bounce) + reflection, out.color.a);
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
