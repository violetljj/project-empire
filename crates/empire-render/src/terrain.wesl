// Terrain v0 (ART_DIRECTION §5, §6, §11): four scanned CC0 layers blended in world space.
// On the battlefield the weights come from the map's surface types (a per-tile splat) and the slope;
// review scenes use procedural masks (meadow, worn earth, forest floor, a winding road). Height-blending makes transitions
// follow the texture detail instead of a soft cross-fade. The environment is kept slightly desaturated
// so units and buildings carry the colour.
import bevy_pbr::render::{
    pbr_fragment::pbr_input_from_standard_material,
    pbr_functions::{apply_pbr_lighting, main_pass_post_lighting_processing},
    forward_io::{VertexOutput, FragmentOutput},
    mesh_view_bindings::{view, lights},
};

struct TerrainParams {
    // tiles per texture repeat: grass, dirt road, forest floor, gravel
    repeat: vec4<f32>,
    // x environment saturation, y macro variation strength, z road width, w snow cover
    look: vec4<f32>,
    // x, y map size in tiles; z 1 when weights come from the map's splat
    map: vec4<f32>,
    // RGB living-ground tint, w orthographic focus distance in tiles.
    landscape: vec4<f32>,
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
// One texel per tile: R meadow / worn earth, G forest floor, B rock, A damp soil / sand / bed.
@group(constants::MATERIAL_BIND_GROUP) @binding(114) var splat_map: texture_2d<f32>;
@group(constants::MATERIAL_BIND_GROUP) @binding(115) var splat_sampler: sampler;
// Fog of war, one texel per tile: 0 unexplored, ~0.5 explored, 1 in view.
@group(constants::MATERIAL_BIND_GROUP) @binding(116) var fog_map: texture_2d<f32>;
@group(constants::MATERIAL_BIND_GROUP) @binding(117) var fog_sampler: sampler;
@group(constants::MATERIAL_BIND_GROUP) @binding(118) var street_map: texture_2d<f32>;

// The table beyond the map (look.rs TABLE, linear): unexplored land fades into it.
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
    let local_b = textureSample(n, t_sampler, uv_b).xyz * 2.0 - 1.0;
    // The rotated scan's slopes have to be brought back into the terrain tangent frame.
    let nb = select(local_b, vec3<f32>(transpose(rot) * local_b.xy, local_b.z), terrain.map.z > 0.5);
    let oa = textureSample(orm, t_sampler, uv_a).rgb;
    let ob = textureSample(orm, t_sampler, uv_b).rgb;
    let m = smoothstep(0.3, 0.7, mask);
    return Layer(mix(ca, cb, m), normalize(mix(na, nb, m)), mix(oa.r, ob.r, m), mix(oa.g, ob.g, m));
}

fn luminance(c: vec3<f32>) -> f32 {
    return dot(c, vec3<f32>(0.2126, 0.7152, 0.0722));
}

// Rounded shoulders facing the key light, not a flat dark grid. XY slope in the
// ground tangent frame, Z joint depth, W variation between neighbouring stones.
fn paving(p: vec2<f32>, wear: f32, detail: f32) -> vec4<f32> {
    let row = floor(p.y * 3.9);
    let width = 2.2 + 0.83 * hash(vec2<f32>(row, 12.0));
    let grid = vec2<f32>(p.x * width + hash(vec2<f32>(row, 8.0)), p.y * 3.9);
    let local = fract(grid) - 0.5;
    let roll = smoothstep(vec2<f32>(0.24), vec2<f32>(0.50), abs(local) + 0.04 * wear);
    let joint = smoothstep(0.38, 1.03, max(roll.x, roll.y) + 0.32 * min(roll.x, roll.y));
    let slope = sign(local) * roll * (1.0 - joint * 0.76);
    return vec4<f32>(slope * detail, mix(0.34, joint, detail), (hash(floor(grid)) - 0.5) * detail);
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
    var damp = 0.0;
    var sedge = 0.0;
    var submerged = 0.0;
    var moss = 0.0;
    var meadow = 0.0;
    var scarp = 0.0;
    var street = vec4<f32>(0.0);
    let rough_edge = value_noise(p * 4.7 + 14.0);
    let tuft = fbm(p * 0.71 + 8.0);
    let streak = value_noise(p * vec2<f32>(0.28, 0.42) + 2.2);
    if terrain.map.z > 0.5 {
        // Jitter the lookup by up to ~0.6 tile so the tile grid never shows in the transitions.
        let jitter = vec2<f32>(fbm(p * 0.9 + 11.0), fbm(p * 0.9 + 27.0)) - 0.5;
        let ground = in.world_position.xz;
        let world_xz = ground + jitter * 1.6;
        street = textureSampleLevel(street_map, splat_sampler, (ground + jitter * 0.32) / terrain.map.xy, 0.0);
        let splat = textureSampleLevel(splat_map, splat_sampler, world_xz / terrain.map.xy, 0.0);
        // Steep banks and cliffs are rock whatever the surface type says.
        scarp = 1.0 - smoothstep(0.78, 0.92, normalize(in.world_normal).y);
        let worn = smoothstep(0.53, 0.8, tuft * 0.48 + streak * 0.34 + rough_edge * 0.18) * 0.51;
        // Keep the wet seam on the real bank while letting the wider beach follow the noisy lookup.
        let bed = textureSampleLevel(splat_map, splat_sampler, ground / terrain.map.xy, 0.0).a;
        let waterline = mix(bed, splat.a, 0.30) + (rough_edge - 0.5) * 0.09;
        let eddies = streak * 0.44 + tuft * 0.37 + rough_edge * 0.19;
        damp = smoothstep(0.19, 0.72, waterline);
        sedge = smoothstep(0.025, 0.21, waterline) * (1.0 - smoothstep(0.25, 0.57, waterline));
        submerged = smoothstep(0.64, 0.99, bed);
        sandiness = smoothstep(0.20, 0.57, mix(splat.a, bed, 0.27) + (eddies - 0.48) * 0.39);
        meadow = smoothstep(0.01, 0.12, splat.r) * (1.0 - smoothstep(0.14, 0.36, splat.r));
        moss = smoothstep(0.02, 0.39, splat.g) * (1.0 - smoothstep(0.44, 0.96, splat.g));
        let earth_weight = max(smoothstep(0.16, 0.94, splat.r) * 0.88, sandiness);
        let litter = smoothstep(0.16, 0.88, splat.g + (tuft - 0.5) * 0.15);
        let shingle = smoothstep(0.39, 0.70, eddies) * smoothstep(0.24, 0.53, waterline);
        let rock_weight = max(max(splat.b, shingle), scarp * (1.0 - damp * 0.46));
        let others = vec3<f32>(max(earth_weight, worn), litter, rock_weight);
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
    w = max(lifted - (top - 0.43), vec4<f32>(0.0));
    w = w / max(w.x + w.y + w.z + w.w, 0.0001);

    // The scan is dry khaki grass; golden light would turn it to mustard. Pull it down to a dark olive
    // meadow (north star: grass a full value step below the road) and let large patches drift between
    // lusher green and sun-dried straw so the field never reads as one flat felt.
    let lush = fbm(p * 0.109 + 33.0) * 0.53 + tuft * 0.32 + streak * 0.15;
    let grass_tint = mix(vec3<f32>(0.15, 0.40, 0.27), vec3<f32>(0.60, 0.78, 0.37), smoothstep(0.31, 0.63, lush));
    let straw = smoothstep(0.53, 0.74, lush + 0.14 * (rough_edge - 0.5));
    let meadow_light = 1.0 + meadow * (0.045 + 0.24 * (streak - 0.5));
    let blades = mix(grass_tint, vec3<f32>(0.93, 0.83, 0.49), straw * (1.0 - 0.70 * moss));
    // Mown ribbons give way to clumps of seed heads. Reuse the turf scan and the
    // damp/woodland fields so the warm patches follow the open, drier ground.
    let pasture = smoothstep(0.41, 0.69, 0.46 * streak + 0.34 * tuft + 0.20 * rough_edge);
    let oats = pasture * (1.0 - max(moss, damp)) * terrain.map.z;
    let thatch = mix(blades, vec3<f32>(0.92, 0.77, 0.44), oats * 0.46);
    let grass_colour = grass.colour * thatch * terrain.landscape.rgb * meadow_light;
    // Sand and river beds reuse the earth layer, bleached and warmed.
    let earth = dirt.colour * mix(vec3<f32>(0.76, 0.62, 0.48), vec3<f32>(1.08, 0.98, 0.74), sandiness);
    // The gravel scan is pale; as rock and cliff faces it reads as sand. Darken and cool it into stone.
    let course = in.world_position.y * 13.5 + 3.0 * streak + 1.3 * tuft + rough_edge * 0.59;
    let bedding = sin(course) * (1.0 - smoothstep(1.1, 3.6, fwidth(course)));
    let stone = gravel.colour * vec3<f32>(0.58, 0.60, 0.64)
        * (1.0 + scarp * (0.16 * bedding + 0.25 * (macro_mask - 0.5) - 0.08));
    // Under woods the ground is dark humus, not pale litter; hidden (fogged) woods must still read as woods.
    let humus = forest.colour * vec3<f32>(0.50, 0.56, 0.42);
    var colour = grass_colour * w.x + earth * w.y + humus * w.z + stone * w.w;
    // Green breaks along the tree line; cooler and darker silt between gravel and open water.
    let moss_tint = mix(vec3<f32>(0.55, 0.70, 0.74), vec3<f32>(0.89, 1.02, 0.72), tuft);
    colour = colour * mix(vec3<f32>(1.0), moss_tint, moss * (1.0 - w.y));
    let rushes = mix(vec3<f32>(0.44, 0.76, 0.68), vec3<f32>(0.78, 0.94, 0.93), tuft);
    colour = colour * mix(vec3<f32>(1.0), rushes, sedge);
    colour = colour * mix(vec3<f32>(1.0), vec3<f32>(0.46, 0.58, 0.57), damp);
    // Also darken the bed at a river's open map edge, where the camera can see
    // underneath the water sheet. Dry beaches never reach this depth code.
    colour = colour * mix(vec3<f32>(1.0), vec3<f32>(0.18, 0.41, 0.48), submerged);
    let frost = terrain.look.w * (1.0 - 0.68 * sandiness) * (1.0 - 0.60 * w.w);
    let snow = vec3<f32>(0.73, 0.79, 0.89) * (0.78 + 0.24 * tuft + 0.16 * rough_edge);
    colour = mix(colour, snow, frost * (1.0 - 0.30 * w.z));
    var surface_n = grass.normal * w.x + dirt.normal * w.y + forest.normal * w.z + gravel.normal * w.w;
    var ao = grass.ao * w.x + dirt.ao * w.y + forest.ao * w.z + gravel.ao * w.w;
    var rough = grass.rough * w.x + dirt.rough * w.y + forest.rough * w.z + gravel.rough * w.w;
    let detail = 1.0 - smoothstep(0.038, 0.135, length(fwidth(p)));
    if street.r > 0.0 || street.b > 0.0 {
        // Weed tufts interrupt the dirt at the verge. Chips of the gravel scan
        // catch the sun along it, not over the entire street or the turf beyond.
        let broken = (tuft - 0.47) * 0.57 + (rough_edge - 0.5) * 0.43 + (h.y - h.x) * 0.29;
        let road = smoothstep(0.04, 0.85, street.r + broken * min(1.0, street.r * 5.0));
        let rim = 4.0 * road * (1.0 - road);
        let court = smoothstep(0.17, 0.85, street.g + broken * min(0.49, street.g * 3.0));
        let rut = street.a * (1.0 - court) * (0.60 + 0.58 * rough_edge);
        let chip = smoothstep(0.33, 0.68, h.w + 0.24 * rough_edge) * rim * detail;
        let setts = paving(p + 0.048 * vec2<f32>(tuft, rough_edge), rough_edge, detail);
        let joint = setts.z;
        let mortar = (1.0 + setts.w * 0.35) * (1.0 - 0.30 * joint);
        let stonework = mix(gravel.colour, dirt.colour, 0.30) * vec3<f32>(0.95, 0.86, 0.77) * mortar;
        let beaten = mix(earth * (1.04 + 0.24 * streak - 0.38 * rut), stone * 1.22, chip * 0.55);
        let lane = mix(beaten, stonework, court);
        let path = mix(lane, snow, terrain.look.w * (0.23 + 0.20 * rough_edge - 0.16 * rut));
        let root = street.b * (1.0 - 0.24 * street.g);
        let weeds = rim * (1.0 - rough_edge) * (1.0 - frost) * (1.0 - court);
        colour = mix(colour, path, road) * (1.0 - root * 0.46 - weeds * 0.22);
        let paved_n = vec3<f32>(gravel.normal.xy * 0.55 + setts.xy * 0.35, 1.0);
        surface_n = mix(surface_n, mix(dirt.normal, paved_n, court), road);
        ao = mix(ao, mix(dirt.ao, gravel.ao * (1.0 - 0.24 * joint), court), road);
        rough = mix(rough, mix(dirt.rough - 0.13 * rut, gravel.rough + 0.15 * joint - 0.09, court), road);
    }
    let n_ts = normalize(surface_n);

    // Macro variation (sun-bleached and lush areas) and the environment's restrained saturation.
    let variation = (fbm(p * 0.078 + 60.0) - 0.47) * terrain.look.y + (tuft - 0.47) * 0.22;
    colour = colour * (1.0 + variation) * vec3<f32>(1.0 + variation * 0.25, 1.0, 1.0 - variation * 0.3);
    colour = mix(vec3<f32>(luminance(colour)), colour, terrain.look.x);

    pbr_input.material.base_color = vec4<f32>(colour, 1.0);
    pbr_input.material.perceptual_roughness = mix(clamp(rough, 0.74, 1.0), 0.49, damp * (1.0 - frost));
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
        // Signed distance beyond focus, not radial distance: the orthographic foreground
        // stays clear. Only visible ground picks up the cool skylight; memory is unchanged.
        let depth = dot(view.world_position - in.world_position.xyz, view.world_from_view[2].xyz);
        let air = 0.13 * smoothstep(1.0, 20.0, depth - terrain.landscape.w);
        let skylight = lights.ambient_color.rgb * view.exposure * vec3<f32>(0.19, 0.15, 0.12);
        let shown = mix(remembered, mix(lit, skylight, air), seen);
        // Unexplored land keeps a faint relief, like an unlit diorama, so the map's shape still reads.
        let unlit = mix(TABLE_LINEAR, grey * 0.10, 0.6);
        out.color = vec4<f32>(mix(unlit, shown, known), out.color.a);
    }
    out.color = main_pass_post_lighting_processing(pbr_input, out.color);
    return out;
}
