// Terrain v0 (ART_DIRECTION §5, §6, §11): four scanned CC0 layers blended in world space.
// Weights come from procedural masks for now (meadow, worn earth, forest floor, a winding road with
// gravel shoulders); later they come from the map's terrain types. Height-blending makes transitions
// follow the texture detail instead of a soft cross-fade. The environment is kept slightly desaturated
// so units and buildings carry the colour.
import bevy_pbr::render::{
    pbr_fragment::pbr_input_from_standard_material,
    pbr_functions::{apply_pbr_lighting, main_pass_post_lighting_processing},
    forward_io::{VertexOutput, FragmentOutput},
};

struct TerrainParams {
    // tiles per texture repeat: grass, dirt road, forest floor, gravel
    repeat: vec4<f32>,
    // x environment saturation, y macro variation strength, z road width, w unused
    look: vec4<f32>,
}

@group(constants::MATERIAL_BIND_GROUP) @binding(100) var<uniform> terrain: TerrainParams;
@group(constants::MATERIAL_BIND_GROUP) @binding(101) var t_sampler: sampler;
@group(constants::MATERIAL_BIND_GROUP) @binding(102) var grass_c: texture_2d<f32>;
@group(constants::MATERIAL_BIND_GROUP) @binding(103) var grass_n: texture_2d<f32>;
@group(constants::MATERIAL_BIND_GROUP) @binding(104) var grass_orm: texture_2d<f32>;
@group(constants::MATERIAL_BIND_GROUP) @binding(105) var dirt_c: texture_2d<f32>;
@group(constants::MATERIAL_BIND_GROUP) @binding(106) var dirt_n: texture_2d<f32>;
@group(constants::MATERIAL_BIND_GROUP) @binding(107) var dirt_orm: texture_2d<f32>;
@group(constants::MATERIAL_BIND_GROUP) @binding(108) var forest_c: texture_2d<f32>;
@group(constants::MATERIAL_BIND_GROUP) @binding(109) var forest_n: texture_2d<f32>;
@group(constants::MATERIAL_BIND_GROUP) @binding(110) var forest_orm: texture_2d<f32>;
@group(constants::MATERIAL_BIND_GROUP) @binding(111) var gravel_c: texture_2d<f32>;
@group(constants::MATERIAL_BIND_GROUP) @binding(112) var gravel_n: texture_2d<f32>;
@group(constants::MATERIAL_BIND_GROUP) @binding(113) var gravel_orm: texture_2d<f32>;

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

fn fbm(p: vec2<f32>) -> f32 {
    var sum = 0.0;
    var amp = 0.5;
    var q = p;
    for (var i = 0; i < 4; i++) {
        sum += value_noise(q) * amp;
        q = q * 2.03 + vec2<f32>(17.1, 9.7);
        amp *= 0.5;
    }
    return sum;
}

struct Layer {
    colour: vec3<f32>,
    normal: vec3<f32>, // tangent space, OpenGL +Y
    ao: f32,
    rough: f32,
}

// Two scales, the second rotated, mixed by a macro mask: hides the repeat of a 2 m texture over a
// 30 m view without a visible pattern.
fn sample_layer(c: texture_2d<f32>, n: texture_2d<f32>, orm: texture_2d<f32>, p: vec2<f32>, repeat: f32, mask: f32) -> Layer {
    let uv_a = p / repeat;
    let rot = mat2x2<f32>(0.8, -0.6, 0.6, 0.8);
    let uv_b = rot * p / (repeat * 3.3) + vec2<f32>(0.37, 0.71);
    let ca = textureSample(c, t_sampler, uv_a).rgb;
    let cb = textureSample(c, t_sampler, uv_b).rgb;
    let na = textureSample(n, t_sampler, uv_a).xyz * 2.0 - 1.0;
    let nb = textureSample(n, t_sampler, uv_b).xyz * 2.0 - 1.0;
    let oa = textureSample(orm, t_sampler, uv_a).rgb;
    let ob = textureSample(orm, t_sampler, uv_b).rgb;
    let m = smoothstep(0.3, 0.7, mask);
    return Layer(mix(ca, cb, m), normalize(mix(na, nb, m)), mix(oa.r, ob.r, m), mix(oa.g, ob.g, m));
}

fn luminance(c: vec3<f32>) -> f32 {
    return dot(c, vec3<f32>(0.2126, 0.7152, 0.0722));
}

@fragment
fn fragment(in: VertexOutput, @builtin(front_facing) is_front: bool) -> FragmentOutput {
    var pbr_input = pbr_input_from_standard_material(in, is_front);
    // World xz, with V running towards -z so an OpenGL normal map's +Y points the right way.
    let p = vec2<f32>(in.world_position.x, -in.world_position.z);

    let macro_mask = fbm(p * 0.021);
    let grass = sample_layer(grass_c, grass_n, grass_orm, p, terrain.repeat.x, macro_mask);
    let dirt = sample_layer(dirt_c, dirt_n, dirt_orm, p, terrain.repeat.y, fbm(p * 0.05 + 3.0));
    let forest = sample_layer(forest_c, forest_n, forest_orm, p, terrain.repeat.z, fbm(p * 0.04 + 8.0));
    let gravel = sample_layer(gravel_c, gravel_n, gravel_orm, p, terrain.repeat.w, fbm(p * 0.06 + 5.0));

    // Masks. A winding road across the field, worn earth patches, forest floor where woods will stand.
    let wobble = (fbm(p * 0.35) - 0.5) * 1.4;
    let road_centre = 6.0 * sin(p.x * 0.055) + 2.5 * sin(p.x * 0.017 + 1.3);
    let road_distance = abs(p.y - road_centre) + wobble;
    let road = 1.0 - smoothstep(terrain.look.z * 0.55, terrain.look.z, road_distance);
    let shoulder = smoothstep(terrain.look.z * 0.7, terrain.look.z * 1.1, road_distance)
        * (1.0 - smoothstep(terrain.look.z * 1.1, terrain.look.z * 1.9, road_distance)) * smoothstep(0.35, 0.65, fbm(p * 0.4));
    let worn = smoothstep(0.58, 0.72, fbm(p * 0.045 + 21.0));
    let woods = smoothstep(0.56, 0.68, fbm(p * 0.028 + 40.0));

    // Height-blend: each layer's own detail (luminance as a height proxy) decides where it pokes through.
    var w = vec4<f32>(1.0, max(road, worn * 0.8), woods, shoulder * 0.9);
    let h = vec4<f32>(luminance(grass.colour), luminance(dirt.colour), luminance(forest.colour), luminance(gravel.colour));
    let lifted = w + h * 0.35;
    let top = max(max(lifted.x, lifted.y), max(lifted.z, lifted.w));
    w = max(lifted - (top - 0.18), vec4<f32>(0.0));
    w = w / max(w.x + w.y + w.z + w.w, 0.0001);

    // The scan is dry khaki grass; golden light would turn it to mustard. Pull it down to a dark olive
    // meadow (north star: grass a full value step below the road) and let large patches drift between
    // lusher green and sun-dried straw so the field never reads as one flat felt.
    let lush = fbm(p * 0.017 + 33.0);
    let grass_tint = mix(vec3<f32>(0.40, 0.68, 0.55), vec3<f32>(0.58, 0.66, 0.45), smoothstep(0.35, 0.7, lush));
    let grass_colour = grass.colour * grass_tint;
    var colour = grass_colour * w.x + dirt.colour * 1.05 * w.y + forest.colour * w.z + gravel.colour * w.w;
    let n_ts = normalize(grass.normal * w.x + dirt.normal * w.y + forest.normal * w.z + gravel.normal * w.w);
    let ao = grass.ao * w.x + dirt.ao * w.y + forest.ao * w.z + gravel.ao * w.w;
    let rough = grass.rough * w.x + dirt.rough * w.y + forest.rough * w.z + gravel.rough * w.w;

    // Macro variation (sun-bleached and lush areas) and the environment's restrained saturation.
    let variation = (fbm(p * 0.009 + 60.0) - 0.5) * terrain.look.y;
    colour = colour * (1.0 + variation) * vec3<f32>(1.0 + variation * 0.25, 1.0, 1.0 - variation * 0.3);
    colour = mix(vec3<f32>(luminance(colour)), colour, terrain.look.x);

    pbr_input.material.base_color = vec4<f32>(colour, 1.0);
    pbr_input.material.perceptual_roughness = clamp(rough, 0.35, 1.0);
    pbr_input.material.metallic = 0.0;
    pbr_input.diffuse_occlusion = vec3<f32>(ao);
    // Flat ground: tangent +x, bitangent -z, normal +y.
    pbr_input.N = normalize(vec3<f32>(n_ts.x, n_ts.z, -n_ts.y));

    var out: FragmentOutput;
    out.color = apply_pbr_lighting(pbr_input);
    out.color = main_pass_post_lighting_processing(pbr_input, out.color);
    return out;
}
