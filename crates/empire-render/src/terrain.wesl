// Terrain v0 (ART_DIRECTION §5, §6, §11): four scanned CC0 layers blended in world space.
// On the battlefield the weights come from the map's surface types (a per-tile splat) and the slope;
// review scenes use procedural masks (meadow, worn earth, forest floor, a winding road). Height-blending makes transitions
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
    // x, y map size in tiles; z 1 when weights come from the map's splat
    map: vec4<f32>,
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
// One texel per tile: R worn earth, G forest floor, B rock, A sand and river bed.
@group(constants::MATERIAL_BIND_GROUP) @binding(114) var splat_map: texture_2d<f32>;
@group(constants::MATERIAL_BIND_GROUP) @binding(115) var splat_sampler: sampler;
// Fog of war, one texel per tile: 0 unexplored, ~0.5 explored, 1 in view.
@group(constants::MATERIAL_BIND_GROUP) @binding(116) var fog_map: texture_2d<f32>;
@group(constants::MATERIAL_BIND_GROUP) @binding(117) var fog_sampler: sampler;

// The table beyond the map (look.rs TABLE, linear): unexplored land fades into it.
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

    // Layer weights: from the map's surface types on the battlefield, procedural masks in review scenes.
    var w: vec4<f32>;
    var sandiness = 0.0;
    if terrain.map.z > 0.5 {
        // Jitter the lookup by up to ~0.6 tile so the tile grid never shows in the transitions.
        let jitter = vec2<f32>(fbm(p * 0.9 + 11.0), fbm(p * 0.9 + 27.0)) - 0.5;
        let world_xz = vec2<f32>(in.world_position.x, in.world_position.z) + jitter * 1.2;
        let splat = textureSampleLevel(splat_map, splat_sampler, world_xz / terrain.map.xy, 0.0);
        // Steep banks and cliffs are rock whatever the surface type says.
        let steep = 1.0 - smoothstep(0.78, 0.92, normalize(in.world_normal).y);
        let worn = smoothstep(0.62, 0.76, fbm(p * 0.045 + 21.0)) * 0.5;
        sandiness = splat.a;
        let others = vec3<f32>(max(max(splat.r, splat.a), worn), splat.g, max(splat.b, steep));
        // Grass is whatever the other layers leave, so a fully earthen tile shows no turf.
        w = vec4<f32>(1.0 - max(max(others.x, others.y), others.z) * 0.85, others);
    } else {
        // A winding road across the field, worn earth patches, forest floor where woods will stand.
        let wobble = (fbm(p * 0.35) - 0.5) * 1.4;
        let road_centre = 6.0 * sin(p.x * 0.055) + 2.5 * sin(p.x * 0.017 + 1.3);
        let road_distance = abs(p.y - road_centre) + wobble;
        let road = 1.0 - smoothstep(terrain.look.z * 0.55, terrain.look.z, road_distance);
        let shoulder = smoothstep(terrain.look.z * 0.7, terrain.look.z * 1.1, road_distance)
            * (1.0 - smoothstep(terrain.look.z * 1.1, terrain.look.z * 1.9, road_distance)) * smoothstep(0.35, 0.65, fbm(p * 0.4));
        let worn = smoothstep(0.58, 0.72, fbm(p * 0.045 + 21.0));
        let woods = smoothstep(0.56, 0.68, fbm(p * 0.028 + 40.0));
        w = vec4<f32>(1.0, max(road, worn * 0.8), woods, shoulder * 0.9);
    }

    // Height-blend: each layer's own detail (luminance as a height proxy) decides where it pokes through.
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
    // Sand and river beds reuse the earth layer, bleached and warmed.
    let earth = dirt.colour * 1.05 * mix(vec3<f32>(1.0), vec3<f32>(1.3, 1.22, 1.02), sandiness);
    // The gravel scan is pale; as rock and cliff faces it reads as sand. Darken and cool it into stone.
    let stone = gravel.colour * vec3<f32>(0.58, 0.60, 0.64);
    // Under woods the ground is dark humus, not pale litter; hidden (fogged) woods must still read as woods.
    let humus = forest.colour * vec3<f32>(0.50, 0.56, 0.42);
    var colour = grass_colour * w.x + earth * w.y + humus * w.z + stone * w.w;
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
    // Tangent frame around the mesh normal: tangent along +x, bitangent towards -z (flat ground gives
    // exactly the +x / -z / +y frame the layers were authored for).
    let geo_n = normalize(in.world_normal);
    let tangent = normalize(vec3<f32>(1.0, 0.0, 0.0) - geo_n * geo_n.x);
    let bitangent = cross(geo_n, tangent);
    pbr_input.N = normalize(tangent * n_ts.x + bitangent * n_ts.y + geo_n * n_ts.z);

    var out: FragmentOutput;
    out.color = apply_pbr_lighting(pbr_input);
    // Fog of war (ART_DIRECTION §9): in view as lit; explored but out of view dimmed, desaturated and a
    // little cool like an old survey; never explored sinks into the table. Noise breaks the tile edges.
    if terrain.map.w > 0.5 {
        let fog_jitter = (vec2<f32>(fbm(p * 0.32 + 3.0), fbm(p * 0.32 + 19.0)) - 0.5) * 2.2;
        let fog_xz = vec2<f32>(in.world_position.x, in.world_position.z) + fog_jitter;
        let f = textureSampleLevel(fog_map, fog_sampler, fog_xz / terrain.map.xy, 0.0).r;
        let known = smoothstep(0.02, 0.48, f);
        let seen = smoothstep(0.58, 0.95, f);
        let lit = out.color.rgb;
        let grey = vec3<f32>(dot(lit, vec3<f32>(0.2126, 0.7152, 0.0722)));
        let remembered = mix(grey, lit, 0.35) * vec3<f32>(0.42, 0.44, 0.50);
        let shown = mix(remembered, lit, seen);
        // Unexplored land keeps a faint relief, like an unlit diorama, so the map's shape still reads.
        let unlit = mix(TABLE_LINEAR, grey * 0.10, 0.6);
        out.color = vec4<f32>(mix(unlit, shown, known), out.color.a);
    }
    out.color = main_pass_post_lighting_processing(pbr_input, out.color);
    return out;
}
