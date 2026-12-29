import package::daylight::{airlight, ground_contact};
@if(!EMPIRE_TERRAIN_BAKE && SCREEN_SPACE_AMBIENT_OCCLUSION)
import bevy_pbr::render::mesh_view_bindings::screen_space_ambient_occlusion_texture;
// Terrain v0 (ART_DIRECTION §5, §6, §11): four scanned CC0 layers blended in world space.
// On the battlefield the weights come from the map's surface types (a per-tile splat) and the slope;
// review scenes use procedural masks (meadow, worn earth, forest floor, a winding road). Height-blending makes transitions
// follow the texture detail instead of a soft cross-fade. The environment is kept slightly desaturated
// so units and buildings carry the colour.
import package::veil::{DUSK, memory_light, overcast, veil};
import package::terrain::landforms::{quiet_ground, province, strand, Cartway, carriage, worn_road};
import bevy_pbr::render::{
    pbr_fragment::pbr_input_from_standard_material,
    pbr_functions::{apply_pbr_lighting, main_pass_post_lighting_processing},
    forward_io::VertexOutput,
    mesh_view_bindings::{view, lights},
};

struct TerrainParams {
    // tiles per texture repeat: grass, dirt road, forest floor, gravel
    repeat: vec4<f32>,
    // x environment saturation, y macro variation strength, z road width, w snow cover
    look: vec4<f32>,
    // x, y map size; z 1 for a map splat; w 0 studio / 1 battlefield / 2 harvest
    map: vec4<f32>,
    // xy drawing phase, z province, w orthographic focus distance in tiles.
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
@group(constants::MATERIAL_BIND_GROUP) @binding(114) var splat_map: texture_2d_array<f32>;
@group(constants::MATERIAL_BIND_GROUP) @binding(115) var splat_sampler: sampler;
// R explored, G live sight. Unfiltered B root radius, A litter class (canopy/soil.rs).
@group(constants::MATERIAL_BIND_GROUP) @binding(116) var fog_map: texture_2d<f32>;
@group(constants::MATERIAL_BIND_GROUP) @binding(117) var fog_sampler: sampler;
@group(constants::MATERIAL_BIND_GROUP) @binding(118) var street_map: texture_2d<f32>;
@group(constants::MATERIAL_BIND_GROUP) @binding(119) var noise_lattice: texture_2d<f32>;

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

// A little pocket of exposed soil connects the fluted base to the wider
// woodland splat. Break up the edge with tufts and scatter a few fallen
// needles, sheaths or petals. No extra draw under each tree.
fn wood_floor(ground: vec2<f32>, light: vec3<f32>, frost: f32, rough: f32, detail: f32, spread: f32) -> vec3<f32> {
    // Reuse the filtered footprint for the wider penumbra. Long oak ribs
    // extend beyond the half-tile rim, especially on a cut bank.
    let shade = smoothstep(0.016, 0.159, spread * (0.89 + 0.27 * rough));
    let litter = vec3<f32>(0.76, 0.59, 0.49) + vec3<f32>(0.16, 0.14, 0.15) * rough;
    let colour = light * mix(vec3<f32>(1.0), litter, shade * (1.0 - frost));
    let cell = floor(ground);
    let bed = textureLoad(fog_map, vec2<i32>(cell), 0).ba;
    if bed.x == 0.0 { return colour; }
    let kind = u32(round(bed.y * 255.0));
    let local = fract(ground) - 0.5;
    let edge = 1.0 - smoothstep(0.397, 0.5, max(abs(local.x), abs(local.y)));
    let grain = value_noise(ground * 19.0);
    let r = length(local) + (grain - 0.5) * 0.095 + (rough - 0.5) * 0.17;
    let dirt = edge * (1.0 - smoothstep(bed.x * 0.63, bed.x + 0.24, r));
    let contact = edge * (1.0 - smoothstep(bed.x * 0.72, bed.x + 0.127, r));
    let culms = kind == 5u;
    let earth = mix(vec3<f32>(0.74, 0.48, 0.37), vec3<f32>(0.94, 0.69, 0.45), grain);
    let loam = mix(vec3<f32>(1.0), earth, dirt * (1.0 - 0.48 * frost));
    var floor_colour = colour * loam * (1.0 - contact * select(0.57, 0.25, culms));
    if detail > 0.0 {
        let uv = ground * 19.0;
        let seed = hash(floor(uv));
        let q = fract(uv) - vec2<f32>(0.30 + 0.40 * seed, 0.55 - 0.24 * fract(seed * 7.8));
        let a = seed * 31.4;
        let axis = vec2<f32>(cos(a), sin(a));
        let leaf = vec2<f32>(dot(q, axis), dot(q, vec2<f32>(-axis.y, axis.x)));
        let cherry = kind == 6u;
        let width = select(select(0.45, 0.20, kind == 3u || culms), 0.69, cherry);
        let spot = 1.0 - smoothstep(0.13, 0.34, length(vec2<f32>(leaf.x, leaf.y / width)));
        let tint = select(vec3<f32>(0.31, 0.17, 0.055), vec3<f32>(0.44, 0.29, 0.085), culms);
        let dry = select(tint, vec3<f32>(0.80, 0.38, 0.37), cherry);
        let scatter = step(0.68 + 0.31 * (rough - 0.5), seed) * edge * (0.26 + 0.74 * dirt);
        floor_colour = mix(floor_colour, dry, 0.62 * scatter * spot * detail * (1.0 - frost));
    }
    return floor_colour;
}

fn lattice_noise(p: vec2<f32>) -> f32 {
    // Gather on the junction of four texels: bias 128 + one corner.
    // WGSL returns (01,11,10,00). Use repeat, not clamp: the finer
    // octaves of the verge distortion may cross the end of the table.
    let v = textureGather(0, noise_lattice, t_sampler, (floor(p) + 129.0) / 1024.0);
    let f = fract(p);
    let u = f * f * (3.0 - 2.0 * f);
    return mix(mix(v.w, v.z, u.x), mix(v.x, v.y, u.x), u.y);
}

fn octaves(p: vec2<f32>, cached: bool) -> f32 {
    var sum = 0.0;
    var amp = 0.5;
    var q = p;
    for (var i = 0; i < 4; i++) {
        if cached {
            sum += lattice_noise(q) * amp;
        } else {
            sum += value_noise(q) * amp;
        }
        q = q * 2.03 + vec2<f32>(17.1, 9.7);
        amp *= 0.5;
    }
    return sum;
}

fn fbm(p: vec2<f32>) -> f32 {
    return octaves(p, false);
}

fn macro_fbm(p: vec2<f32>) -> f32 {
    // For input [-23,90] all four octaves and their neighbours fit in
    // [-128,895]. On larger worlds continue the original field, never wrap.
    if any(p < vec2<f32>(-23.0)) || any(p > vec2<f32>(90.0)) {
        return fbm(p);
    }
    return octaves(p, true);
}

struct Layer {
    colour: vec3<f32>,
    normal: vec3<f32>, // tangent space, OpenGL +Y
    ao: f32,
    rough: f32,
    mask: f32,
}

// Two scales, the second rotated, mixed by a macro mask: hides the repeat of a 2 m texture over a
// 30 m view without a visible pattern.
fn sample_layer(c: texture_2d<f32>, n: texture_2d<f32>, orm: texture_2d<f32>,
                p: vec2<f32>, repeat: f32, mask_uv: vec2<f32>, needed: bool) -> Layer {
    let uv_a = p / repeat;
    let rot = mat2x2<f32>(0.8, -0.6, 0.6, 0.8);
    let uv_b = rot * p / (repeat * 3.3) + vec2<f32>(0.37, 0.71);
    // Each invocation reaches these derivatives. Preserve the footprint of
    // both scans even where a neighbouring pixel does not need this layer.
    let dx_a = dpdx(uv_a);
    let dy_a = dpdy(uv_a);
    let dx_b = dpdx(uv_b);
    let dy_b = dpdy(uv_b);
    if !needed {
        return Layer(vec3<f32>(0.0), vec3<f32>(0.0), 0.0, 0.0, 0.0);
    }
    let mask = macro_fbm(mask_uv);
    let ca = textureSampleGrad(c, t_sampler, uv_a, dx_a, dy_a).rgb;
    let cb = textureSampleGrad(c, t_sampler, uv_b, dx_b, dy_b).rgb;
    let na = textureSampleGrad(n, t_sampler, uv_a, dx_a, dy_a).xyz * 2.0 - 1.0;
    let local_b = textureSampleGrad(n, t_sampler, uv_b, dx_b, dy_b).xyz * 2.0 - 1.0;
    // The rotated scan's slopes have to be brought back into the terrain tangent frame.
    let nb = select(local_b, vec3<f32>(transpose(rot) * local_b.xy, local_b.z), terrain.map.z > 0.5);
    let oa = textureSampleGrad(orm, t_sampler, uv_a, dx_a, dy_a).rgb;
    let ob = textureSampleGrad(orm, t_sampler, uv_b, dx_b, dy_b).rgb;
    let m = smoothstep(0.3, 0.7, mask);
    return Layer(mix(ca, cb, m), normalize(mix(na, nb, m)), mix(oa.r, ob.r, m), mix(oa.g, ob.g, m), mask);
}

fn luminance(c: vec3<f32>) -> f32 {
    return dot(c, vec3<f32>(0.2126, 0.7152, 0.0722));
}

// Transform the screen derivatives of a surface height (in tiles) back
// to the scan's +x/-z basis. Keep the relief fixed as the view rotates.
fn relief_slope(p: vec2<f32>, height: f32) -> vec2<f32> {
    let u = dpdx(vec3<f32>(p, height));
    let v = dpdy(vec3<f32>(p, height));
    let n = cross(u, v);
    return clamp(n.xy * sign(n.z) / max(abs(n.z), 0.0000001), vec2<f32>(-0.24), vec2<f32>(0.24));
}

// One filtered fetch for bent blades, dry heads and chipped gravel.
// Displace the bed with the same long folds as the grass. The derivative
// footprint is measured before the distortion, not across a stone edge.
fn seedbed(p: vec2<f32>, drift: vec2<f32>) -> vec3<f32> {
    let uv = p / 14.6;
    let offset = (drift - 0.5) * 0.033;
    let sample = textureSampleGrad(noise_lattice, t_sampler, uv + offset, dpdx(uv), dpdy(uv));
    return sample.gba - vec3<f32>(0.47, 0.125, 0.451);
}

// Split limestone flags. Keep the bed flat until the thin chipped edge.
// Two neighbouring stones share a cut, but not a length or surface tint.
fn paving(p: vec2<f32>, wear: f32, detail: f32) -> vec4<f32> {
    let course = p.y * 3.42;
    let row = floor(course);
    let run = p.x * (0.78 + 0.47 * hash(vec2<f32>(row, 12.0))) + hash(vec2<f32>(row, 8.0));
    let pair = vec2<f32>(floor(run), row);
    let cut = 0.31 + 0.38 * hash(pair);
    let right = fract(run) >= cut;
    let width = select(cut, 1.0 - cut, right);
    let x = fract(run) - select(0.0, cut, right) - 0.5 * width;
    let local = vec2<f32>(x, fract(course) - 0.5);
    let gap = (vec2<f32>(width, 1.0) * 0.5 - abs(local)) * vec2<f32>(3.0, 1.0);
    // A knock takes one corner off a slab, not four identical corners.
    // The tilted bed and the worn lip share its stone's original seed.
    let tone = hash(pair * 2.0 + vec2<f32>(select(0.0, 1.0, right), 5.0));
    let tool = fract(tone * 13.73);
    let heel = dot(local, vec2<f32>(tone - 0.5, tool - 0.5));
    let chip = max(0.0, 0.113 + 0.57 * heel - gap.x - gap.y);
    let tooth = (wear - 0.5) * (0.049 + 0.096 * tool);
    let edge = min(gap.x, gap.y) - chip + tooth;
    let joint = 1.0 - smoothstep(0.005, 0.052 + 0.038 * wear, edge);
    let lip = 1.0 - smoothstep(vec2<f32>(0.012), vec2<f32>(0.103), gap + tooth - chip);
    let cant = vec2<f32>(tool, tone) - 0.5;
    return vec4<f32>((sign(local) * lip + 0.18 * cant) * detail, mix(0.17, joint, detail),
        (tone - 0.5 + 0.34 * heel) * detail);
}

struct GroundOutput {
    @location(0) color: vec4<f32>,
    @if(EMPIRE_TERRAIN_BAKE)
    @location(1) albedo: vec4<f32>,
    @if(EMPIRE_TERRAIN_BAKE)
    @location(2) detail: f32,
}

@fragment
fn fragment(in: VertexOutput, @builtin(front_facing) is_front: bool) -> GroundOutput {
    var pbr_input = pbr_input_from_standard_material(in, is_front);
    // World xz, with V running towards -z so an OpenGL normal map's +Y points the right way.
    let p = vec2<f32>(in.world_position.x, -in.world_position.z);
    let harvest = terrain.map.w > 1.5;

    // Decide from the actual softened field, never the tile's discrete state.
    // Even a tiny contribution along a feathered edge keeps the full surface.
    var field = vec4<f32>(1.0, 1.0, 0.0, 0.0);
    var shade = vec4<f32>(1.0);
    if terrain.map.w > 0.5 {
        field = textureSampleLevel(fog_map, fog_sampler, in.world_position.xz / terrain.map.xy, 0.0);
        shade = veil(field.rg, in.world_position.xz, terrain.map.xy);
    }
    // Cache material inputs under moving units and across the live veil.
    // Never bake a player's visibility or illumination into this surface.
@if(EMPIRE_TERRAIN_BAKE)
    let surface = true;
@else
    let surface = shade.x > 0.0 && shade.z > 0.0;
    let grass = sample_layer(grass_c, grass_n, grass_orm, p, terrain.repeat.x, p * 0.021, surface);
    let macro_mask = grass.mask;

    // Layer weights: from the map's surface types on the battlefield, procedural masks in review scenes.
    var w = vec4<f32>(0.0);
    var sandiness = 0.0;
    var damp = 0.0;
    var sedge = 0.0;
    var submerged = 0.0;
    var moss = 0.0;
    var meadow = 0.0;
    var scarp = 0.0;
    var street = vec4<f32>(0.0);
    var land = quiet_ground();
    var cart = Cartway(vec4<f32>(0.0), 0.0, 0.0);
    var beach = vec3<f32>(0.0);
    var alluvium = vec4<f32>(0.0);
    let rough_edge = value_noise(p * 4.7 + 14.0);
    let tuft = octaves(p * 0.71 + 8.0, true);
    let streak = value_noise(p * vec2<f32>(0.28, 0.42) + 2.2);
    let bed_cut = seedbed(p, vec2(tuft, streak));
    let course = in.world_position.y * 13.5 + 3.0 * streak + 1.3 * tuft + rough_edge * 0.59;
    let course_width = fwidth(course);
    let footprint = length(fwidth(p));
    let geo_n = normalize(in.world_normal);
    if surface && terrain.map.z > 0.5 {
        // Jitter the lookup by up to ~0.6 tile so the tile grid never shows in the transitions.
        let jitter = vec2<f32>(octaves(p * 0.9 + 11.0, true), octaves(p * 0.9 + 27.0, true)) - 0.5;
        let ground = in.world_position.xz;
        let world_xz = ground + jitter * 1.04 + vec2(0.14, -0.19) * bed_cut.x;
        street = textureSampleLevel(street_map, splat_sampler, (ground + jitter * 0.32) / terrain.map.xy, 0.0);
        let splat = textureSampleLevel(splat_map, splat_sampler, world_xz / terrain.map.xy, 0, 0.0);
        let detail_uv = (ground + 0.14 * jitter) / terrain.map.xy;
        let drainage = textureSampleLevel(splat_map, splat_sampler, detail_uv, 1, 0.0) * 20.0;
        // Both wheels drift to the same side of the old surveyed path.
        // A broad continuous warp, never a per-tile offset or camera jitter.
        let sway = vec2(streak - 0.5, 0.47 - tuft) * vec2(0.43, 0.21);
        let track = textureSampleLevel(splat_map, splat_sampler,
            (ground + sway + jitter * 0.077) / terrain.map.xy, 2, 0.0);
        land = province(in.world_position.xyz, terrain.landscape.xyz, drainage,
            vec4<f32>(macro_mask, streak, tuft, rough_edge));
        // Broad landforms are painted once at map load. Keep the scanned
        // ground's close grain and let streets, rock and water win as usual.
        let wash = textureSampleLevel(splat_map, splat_sampler, (ground + jitter * 0.44) / terrain.map.xy, 3, 0.0);
        land.turf = mix(land.turf, wash.rgb * 1.6, wash.a);
        alluvium = textureSampleLevel(splat_map, splat_sampler, (ground + jitter * 0.8) / terrain.map.xy, 4, 0.0);
        cart = carriage(track, splat.r, vec3<f32>(tuft, rough_edge, streak));
        let way = cart.section;
        // Steep banks and cliffs are rock whatever the surface type says.
        scarp = 1.0 - smoothstep(0.64, 0.80, geo_n.y);
        let worn = land.exposure * (1.0 - 0.7 * splat.g);
        // Keep the wet seam on the real bank while letting the wider beach follow the noisy lookup.
        let bed = textureSampleLevel(splat_map, splat_sampler, ground / terrain.map.xy, 0, 0.0).a;
        beach = strand(bed, splat.a, drainage.x, vec3(streak, tuft, rough_edge));
        let waterline = beach.x;
        let eddies = streak * 0.44 + tuft * 0.37 + rough_edge * 0.19;
        damp = smoothstep(0.23, 0.73, waterline) * (1.0 - 0.54 * beach.y);
        sedge = smoothstep(0.025, 0.21, waterline) * (1.0 - smoothstep(0.25, 0.57, waterline));
        submerged = smoothstep(0.64, 0.99, bed);
        sandiness = max(0.84 * beach.y, smoothstep(0.20, 0.57,
            mix(splat.a, waterline, 0.48) + (eddies - 0.48) * 0.30));
        meadow = smoothstep(0.01, 0.12, splat.r) * (1.0 - smoothstep(0.14, 0.36, splat.r));
        moss = smoothstep(0.02, 0.39, splat.g) * (1.0 - smoothstep(0.44, 0.96, splat.g));
        // Raw dirt still fills gaps, junctions and very wide squares. Its
        // scalloped tile edge never paints over the smoother road shoulders.
        let soil = smoothstep(0.25, 0.98, splat.r);
        let trampled = soil * (0.37 + 0.34 * tuft + 0.26 * (rough_edge - 0.5) - 0.23 * way.z);
        let cut = (0.75 * bed_cut.x + 0.41 * bed_cut.z) * way.z;
        let wheelbed = max(trampled, way.x - cut) * (1.0 - 0.71 * cart.crown);
        let earth_weight = max(wheelbed, sandiness);
        let litter = smoothstep(0.16, 0.88, splat.g + (tuft - 0.5) * 0.15);
        let shingle = smoothstep(0.39, 0.70, eddies) * smoothstep(0.24, 0.53, waterline);
        let scree = land.scree * (1.0 - max(way.x, splat.g));
        let rock_weight = max(max(splat.b, shingle), max(scree, scarp * (1.0 - damp * 0.46)));
        let others = vec3<f32>(max(earth_weight, worn), litter, rock_weight);
        // Grass is whatever the other layers leave, so a fully earthen tile shows no turf.
        w = vec4<f32>(1.0 - max(max(others.x, others.y), others.z) * 0.85, others);
    } else if surface {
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

    // The BC7/RGBA8 scans have luminance in [0,1]. Height can add at most
    // 0.35, never subtract. A layer trailing the raw leader by more than
    // 0.35 + 0.43 cannot survive the blend below (allow 0.001 for rounding).
    // Streets sample earth and rock directly even when their weights vanish.
    let way = cart.section;
    let street_surface = street.r > 0.0 || street.b > 0.0;
    let cutoff = max(max(w.x, w.y), max(w.z, w.w)) - 0.781;
    let dirt = sample_layer(dirt_c, dirt_n, dirt_orm, p, terrain.repeat.y, p * 0.05 + 3.0, surface && (street_surface || w.y >= cutoff));
    let forest = sample_layer(forest_c, forest_n, forest_orm, p, terrain.repeat.z, p * 0.04 + 8.0, surface && w.z >= cutoff);
    let gravel = sample_layer(gravel_c, gravel_n, gravel_orm, p, terrain.repeat.w, p * 0.06 + 5.0, surface && (street_surface || alluvium.g > 0.0 || w.w >= cutoff));

    // Recover two scales of relief lost when the scanned normals mip out.
    // Aligned tufts bend around hummocks; wheel troughs catch the light on
    // just one side. Resolve both slopes before any fragment returns.
    let brush = vec2<f32>(0.84 * p.x + 0.54 * p.y, 0.84 * p.y - 0.54 * p.x);
    let comb = value_noise(brush * vec2<f32>(4.8, 10.3) + vec2<f32>(tuft * 1.4, streak * 2.6 + rough_edge * 0.62));
    let fine = 1.0 - smoothstep(0.055, 0.154, footprint);
    let grain = mix(0.5, comb, fine);
    let tuft_slope = relief_slope(p, 0.018 * rough_edge + 0.066 * tuft + 0.012 * grain + 0.023 * bed_cut.x);
    let tread = way.y + street.a * (1.0 - way.x);
    let crossfall = 0.037 * cart.crown + 0.021 * cart.scuff + 0.032 * way.z
        + 0.075 * beach.y - 0.061 * beach.z;
    let rut_slope = relief_slope(p, -0.046 * tread + 0.010 * rough_edge * way.x + crossfall);
    let chip_slope = relief_slope(p, 0.035 * bed_cut.z);

    // Every lane has now evaluated both fwidths and all four layers' UV
    // derivatives. Unknown terrain depends only on the projected cloud bank,
    // not albedo, roots, street details, lighting or live shadow casters.
    let variation = (macro_fbm(p * 0.078 + 60.0) - 0.47) * terrain.look.y + (tuft - 0.47) * 0.09;
    var out: GroundOutput;
    if !surface {
        let dusk = vec4<f32>(mix(DUSK, overcast(in.world_position.xyz, terrain.map.xy, shade.x, fog_map, fog_sampler), shade.z), 1.0);
        out.color = main_pass_post_lighting_processing(pbr_input, dusk);
        return out;
    }

    // Height-blend: each layer's own detail (luminance as a height proxy) decides where it pokes through.
    let h = vec4<f32>(luminance(grass.colour), luminance(dirt.colour), luminance(forest.colour), luminance(gravel.colour));
    let lifted = w + h * 0.35;
    let top = max(max(lifted.x, lifted.y), max(lifted.z, lifted.w));
    w = max(lifted - (top - 0.43), vec4<f32>(0.0));
    w = w / max(w.x + w.y + w.z + w.w, 0.0001);

    // One continuous colour field. Keep the crest of each clump in the
    // normal, not another highlight painted on every blade of grass.
    let lush = macro_fbm(p * 0.088 + 33.0) * 0.74 + streak * 0.26;
    let drift = smoothstep(0.26, 0.72, lush);
    let thatch = mix(vec3<f32>(0.204, 0.386, 0.330), vec3<f32>(0.493, 0.680, 0.419), drift);
    let cover = select(thatch, land.turf, terrain.landscape.z > 0.5);
    let shoulder = way.z * (1.0 - damp) * (0.11 + 0.11 * rough_edge);
    let temperate = select(1.0, 0.21, i32(terrain.landscape.z) == 3) * terrain.map.z;
    let clump = tuft + 0.21 * (rough_edge - 0.5) + 0.11 * (grain - 0.5);
    let straw = meadow * (1.0 - max(damp, moss)) * drift;
    let light = 0.97 + 0.09 * streak + 0.09 * straw;
    // Wind lays the grass over in loose ribbons a few tiles long. The
    // cooler upright fringe holds against the road, with breaks where carts
    // have climbed the bank. No additive highlights over the open meadow.
    let sweep = value_noise(brush * vec2<f32>(0.41, 1.19) + tuft * 0.83);
    let lay = smoothstep(0.29, 0.73, 0.49 * sweep + 0.33 * streak + 0.18 * clump);
    let bank = max(way.z, meadow) * smoothstep(0.23, 0.63, clump);
    let swale = mix(vec3<f32>(0.75, 0.86, 0.94), vec3<f32>(1.14, 1.10, 1.01), lay);
    let fold = mix(swale, vec3<f32>(0.61, 0.80, 0.69), bank * 0.68);
    // Let fresh turf collect in moist troughs; keep sun-cured heads
    // on crests. Follow the existing wind and soil fields at every zoom.
    let fresh = mix(vec3(0.66, 0.90, 1.02), vec3(0.99, 1.02, 0.91),
        smoothstep(0.13, 0.88, 0.52 * lay + 0.31 * drift + 0.17 * clump));
    // Keep the colour masses readable after the near grass folds away.
    // Granular edges interrupt the long sweeps; the darkest rosettes
    // favour the shaded side of a swale, not the bare cart lane.
    let grove = smoothstep(0.31, 0.71, streak * 0.36 + clump * 0.46 + 0.18 * sweep);
    let herbs = mix(vec3(0.68, 0.80, 0.88), vec3(1.18, 1.12, 0.96), grove);
    let sward = mix(vec3(1.0), fresh * herbs, temperate * (1.0 - terrain.look.w));
    // Root shade follows the same world-space drift as pasture::patch.
    // Break up broad yellow sweeps between tufts without darkening the roads.
    let bed = (sin(p.x * 1.71 - p.y * 0.81 + cos(p.y * 1.3)) -
        0.67 * sin(p.y * 3.42 + p.x * 1.73)) * 0.28 + 0.50;
    let root_shade = smoothstep(0.24, 0.87, bed * 0.68 + grain * 0.32);
    let litter = mix(vec3(0.96, 0.96, 1.03), vec3(0.60, 0.74, 0.86), root_shade)
        * (0.90 + 0.20 * grain);
    let near_meadow = temperate * fine * (1.0 - terrain.look.w);
    let turf = mix(vec3(1.0), litter, near_meadow);
    // Compress the yellow/blue ribbons under resolved leaves. Preserve
    // the scanned grass and small local variations in the exposed soil.
    let soil = mix(cover * sward * fold, vec3(0.314, 0.482, 0.311) *
        (0.78 + 0.24 * grain + 0.13 * clump), near_meadow * 0.26);
    let grass_colour = grass.colour * light * (1.0 - shoulder) * turf
        * mix(cover * sward, soil, temperate * (1.0 - max(moss, damp)));
    // Sand and river beds reuse the earth layer, bleached and warmed.
    let dye = mix(land.clay, vec3<f32>(1.08, 0.98, 0.74), sandiness);
    // Compress the pale chips in the scan before adding the road pigment.
    // A cart polishes packed clay; loose stones survive on the banks.
    let clay_scan = dirt.colour / (1.0 + 2.65 * max(0.0, h.y - 0.225));
    let silt = mix(clay_scan * dye, vec3<f32>(0.245, 0.191, 0.136),
        clamp(0.45 * sandiness + 0.43 * sedge, 0.0, 0.77));
    let earth = worn_road(silt, dye, cart, vec3<f32>(tuft, rough_edge, streak));
    // The gravel scan is pale; as rock and cliff faces it reads as sand. Darken and cool it into stone.
    let bedding = sin(course) * (1.0 - smoothstep(1.1, 3.6, course_width));
    let shelf = smoothstep(0.28, 0.62, tuft * 0.7 + 0.3 * rough_edge);
    let mud = mix(vec3<f32>(0.29, 0.32, 0.31), vec3<f32>(0.86, 0.85, 0.73), shelf);
    let stone = gravel.colour * land.rock * mix(vec3<f32>(1.), mud, max(sedge, damp))
        * (1.0 + scarp * (0.16 * bedding + 0.25 * (macro_mask - 0.5) - 0.08));
    // Under woods the ground is dark humus, not pale litter; hidden (fogged) woods must still read as woods.
    let humus = forest.colour * land.loam * mix(0.77, 1.05, drift);
    var colour = grass_colour * w.x + earth * w.y + humus * w.z + stone * w.w;
    if harvest {
        // Connected pools of sage in hollows, sun-bleached ochre on the crests.
        // Reuse the same masks that decide blade density, not a new noise layer.
        let bleached = smoothstep(0.27, 0.79, 0.66 * lush + 0.34 * streak);
        let pigment = mix(vec3<f32>(0.67, 0.89, 1.15), vec3<f32>(1.16, 0.97, 0.84), bleached);
        colour = colour * mix(vec3<f32>(1.0), pigment, w.x) * (0.87 + 0.24 * tuft);
    }
    // Green breaks along the tree line; cooler and darker silt between gravel and open water.
    let moss_tint = mix(vec3<f32>(0.55, 0.70, 0.74), vec3<f32>(0.89, 1.02, 0.72), tuft);
    colour = colour * mix(vec3<f32>(1.0), moss_tint, moss * (1.0 - w.y));
    let rushes = mix(vec3<f32>(0.44, 0.76, 0.68), vec3<f32>(0.78, 0.94, 0.93), tuft);
    colour = colour * mix(vec3<f32>(1.0), rushes, sedge);
    colour *= mix(vec3(1.0), vec3(0.53, 0.65, 0.68), damp);
    // The high edge holds roots while polished islands of warm silt show
    // through the cooler bank. Leave timber roads and exposed cliffs alone.
    let open_bar = (1.0 - max(way.x, scarp)) * (1.0 - max(submerged, w.z));
    colour *= mix(vec3(1.0), vec3(0.43, 0.56, 0.55), beach.z * open_bar);
    colour *= mix(vec3(1.0), vec3(1.33, 1.22, 1.04), beach.y * open_bar);
    // Also darken the bed at a river's open map edge, where the camera can see
    // underneath the water sheet. Dry beaches never reach this depth code.
    colour *= mix(vec3(1.0), vec3(0.29, 0.55, 0.62), submerged);
    let frost = terrain.look.w * (1.0 - 0.68 * sandiness) * (1.0 - 0.60 * w.w);
    let snow = vec3<f32>(0.73, 0.79, 0.89) * (0.78 + 0.24 * tuft + 0.16 * rough_edge);
    colour = mix(colour, snow, frost * (1.0 - 0.30 * w.z));
    var surface_n = grass.normal * w.x + dirt.normal * w.y + forest.normal * w.z + gravel.normal * w.w;
    var ao = grass.ao * w.x + dirt.ao * w.y + forest.ao * w.z + gravel.ao * w.w;
    var rough = grass.rough * w.x + dirt.rough * w.y + forest.rough * w.z + gravel.rough * w.w;
    let detail = 1.0 - smoothstep(0.038, 0.135, footprint);
    let growth = temperate * (1.0 - frost) * (1.0 - damp) * w.x * detail;
    let bristles = growth * (0.36 + 0.60 * smoothstep(0.21, 0.67, clump));
    surface_n += vec3<f32>(tuft_slope * bristles, 0.0);
    // Cold sorrel pools and dry sheaves, separated by the same
    // windrows that bend the rooted stems above them. Silt, snow,
    // courtyard stone and the polished part of a rut stay clear.
    let seed = smoothstep(0.37, 0.80, 0.47 * sweep + 0.32 * streak + 0.21 * tuft);
    let dry = (0.53 + 0.88 * seed) * bed_cut.y;
    let blade = vec3(1.44, 1.27, 0.94) * bed_cut.x + vec3(1.27, 0.78, 0.39) * dry;
    let field_tint = mix(vec3(0.65, 0.79, 0.96), vec3(1.28, 1.055, 0.84), seed);
    colour *= mix(vec3(1.0), max(field_tint + blade, vec3(0.19)), growth);
    if street_surface {
        // Weed tufts interrupt the dirt at the verge. Chips of the gravel scan
        // catch the sun along it, not over the entire street or the turf beyond.
        let broken = (tuft - 0.47) * 0.57 + (rough_edge - 0.5) * 0.43 + (h.y - h.x) * 0.29;
        // Let the last stones of a doorstep wear through individually. A
        // dirt road already has a scanned shoulder and wheel grooves; the two
        // surfaces should share that shoulder instead of drawing a second rim.
        var setts = vec4<f32>(0.0);
        if street.g > 0.01 {
            setts = paving(p + 0.049 * vec2<f32>(tuft, rough_edge), rough_edge, detail);
        }
        let meet = max(way.x, way.z * 0.65);
        let skirt = min(1.0, 4.0 * street.r) * (1.0 - street.r);
        let cuts = 1.06 * broken + 0.32 * meet - 0.34 * (grain - 0.5);
        let road = smoothstep(0.025, 0.88, street.r + skirt * cuts);
        let rim = 4.0 * road * (1.0 - road) * (1.0 - 0.84 * meet);
        let fringe = min(1.0, 3.0 * street.g) * (1.0 - street.g);
        let scuff = (setts.w * 0.74 + broken * 0.41 - way.y * 0.46) * fringe;
        let court = smoothstep(0.14, 0.84, street.g + scuff);
        let rut = street.a * (1.0 - court) * (0.60 + 0.58 * rough_edge) * (1.0 - way.x);
        let chip = smoothstep(0.33, 0.68, h.w + 0.24 * rough_edge) * rim * detail;
        // Dust beds into the joints on busy paving. Keep their darker edges
        // at the verge, not a black grid across the full width of the street.
        // Retain the wet joints beside the sill. Rub the crests pale where
        // feet cross it, carry dust into the hollows by the road.
        let traffic = max(street.a, max(way.y, road * (1.0 - street.b)));
        let scoured = traffic * (1.0 - frost);
        let dusting = scoured * smoothstep(0.13, 0.85, streak + 0.41 * broken);
        let joint = setts.z * (1.0 - 0.19 * court - 0.47 * dusting);
        let mortar = (1.0 - 0.52 * joint) * (1.0 + broken * 0.22);
        // Cool flags stay distinct from the warmer trampled earth and the
        // sunlit bridge. Worn pale centres break into deeper joints at edges.
        let quarry = vec3<f32>(1.03, 0.964, 0.875) + setts.w * vec3<f32>(0.53, 0.42, 0.30);
        let crest = scoured * (1.0 - setts.z) * 0.085;
        let flags = mix(gravel.colour, clay_scan, 0.38) * quarry * mortar;
        let stonework = mix(flags * (0.97 + crest), earth, setts.z * dusting * 0.35);
        let dust_lip = street.a * (1.0 - street.a) * (1.0 - way.x);
        let beaten = mix(earth * (0.92 + 0.19 * streak + 0.59 * dust_lip - 0.61 * rut),
            stone * 1.07, chip * 0.25);
        var lane = mix(beaten * (0.82 + 0.20 * tuft), stonework * (1.0 - 0.15 * joint), court);
        if harvest {
            // Distinguish pale dusty wheel paths, warmer packed loam and the
            // colder block paving. Preserve the low contrast in a shaded yard.
            let dust = mix(vec3<f32>(0.79, 0.72, 0.63), vec3<f32>(1.22, 1.12, 1.0), streak);
            lane = mix(beaten * dust * (1.0 - 0.23 * rut),
                stonework * vec3<f32>(0.82, 0.86, 0.94) * (1.0 - 0.14 * joint), court);
        }
        let path = mix(lane, snow, terrain.look.w * (0.23 + 0.20 * rough_edge - 0.16 * rut));
        // Break the damp edge with the same fine relief as the adjacent
        // soil. Contact stays at the actual wall, even on a narrow verge.
        let tide = street.b * (1.0 - street.b) * (1.48 * broken + 0.63 * (grain - 0.5));
        let root = saturate(street.b + tide) * (1.0 - 0.31 * street.g);
        let weeds = rim * (1.0 - rough_edge) * (1.0 - frost) * (1.0 - court) * (1.0 - street.a);
        // Dark damp stone at the sill, warm worn earth beyond. Dust eats
        // through the joint near the verge instead of ending in a hard disc.
        let grit = smoothstep(0.26, 0.69, rough_edge + broken * 0.7);
        let verge = mix(vec3<f32>(0.71, 0.65, 0.57), vec3<f32>(1.04, 1.0, 0.93), grit);
        let edge = mix(vec3<f32>(1.0), verge, rim * (1.0 - frost));
        // Broken rock against damp footings. No added scatter in the
        // middle of roads or across the player's two wheel tracks.
        let chips = root * (1.0 - court) * smoothstep(0.32, 0.68, h.w + broken + 0.17);
        let bedrock = mix(path, stone, chips * 0.64 * (1.0 - frost));
        let trapped = smoothstep(0.39, 0.76, tuft + 0.71 * broken) * (1.0 - scoured);
        let damp = mix(vec3<f32>(0.38, 0.32, 0.30), vec3<f32>(0.215, 0.364, 0.24), trapped);
        let footing = mix(vec3<f32>(1.0), damp, root);
        let sprouts = growth * weeds * smoothstep(0.42, 0.74, grain + 0.21 * tuft);
        colour = mix(colour, bedrock, road * (1.0 - sprouts)) * edge * footing * (1.0 - weeds * 0.24);
        let paved_n = vec3<f32>(gravel.normal.xy * 0.68 + setts.xy * 0.24, 1.0);
        surface_n = mix(surface_n, mix(dirt.normal, paved_n, court), road);
        ao = mix(ao, mix(dirt.ao, gravel.ao * (1.0 - 0.24 * joint), court), road);
        let dry_rock = clamp(0.48 * gravel.rough + 0.52 + 0.06 * joint - crest, 0.76, 0.98);
        rough = mix(rough, mix(dirt.rough - 0.13 * rut, dry_rock, court), road)
            - 0.11 * root * (1.0 - frost) * road;
    }
    surface_n += vec3<f32>(rut_slope * detail * (1.0 - street.g) * (1.0 - frost), 0.0);
    // Combed fibres fade before they turn into flecks in the distance.
    colour *= 1.0 + growth * (1.0 - max(street.r, street.b)) * (grain - 0.5) * (0.18 + 0.22 * lay + 0.21 * bank);
    // The edge is stony, the rut itself bare, the yard worn smooth.
    let edge_stones = max(way.z, 3.6 * street.r * (1.0 - street.r));
    let wheel = max(way.y, street.a);
    let loose = max(edge_stones, max(w.w * 0.75, w.y * 0.58));
    // The same aggregate is washed bare in pockets of the riverbank.
    // A broken high-water mark survives the small chips as they mip out.
    let gravel_bar = sedge * 0.62 + damp * (1.0 - submerged);
    let shelf_wash = smoothstep(0.25, 0.66, 0.51*tuft + 0.32*rough_edge + 0.17*streak);
    let shingle = max(loose * (1.0 - damp), gravel_bar * (0.33 + shelf_wash))
        * detail * (1.0 - frost) * (1.0 - max(wheel, street.g))
        * smoothstep(0.15, 0.63, tuft + rough_edge * 0.31);
    colour *= mix(vec3(1.0), mix(vec3(0.39,0.44,0.42),vec3(0.96,0.87,0.81),shelf_wash),
        gravel_bar * (1.0 - max(way.x, frost)));
    colour *= 1.0 + shingle * bed_cut.z * vec3(1.46, 1.73, 2.06);
    surface_n += vec3(chip_slope * shingle, 0.0);
    let close_detail = 1.0 - smoothstep(0.009, 0.033, footprint);
    if terrain.map.z > 0.5 && field.b > 0.001 {
        colour = wood_floor(in.world_position.xz, colour, frost, rough_edge, close_detail, field.b);
    }
    if way.w > 0.01 && !street_surface {
        // At bridge ends the last few courses sink into the rutted approach.
        let block = paving(p + 0.056 * vec2<f32>(tuft, rough_edge), rough_edge, 0.9);
        let show = smoothstep(0.13, 0.73, way.w + 0.37 * (block.w - 0.3) + 0.24 * (rough_edge - 0.5));
        let apron = mix(earth, vec3<f32>(0.29, 0.25, 0.19), 0.63) * (1.0 - 0.31 * block.z + 0.25 * block.w);
        colour = mix(colour, apron, show * (1.0 - frost));
    }
    // From the same runout lines as the physical rockfall. Gully mouths
    // expose fresh rock. Ochre or moss carries further than the last chip.
    if alluvium.g > 0.0 && !street_surface {
        let red = i32(terrain.landscape.z) == 3;
        let grit = (tuft - 0.50) * 0.48 + (rough_edge - 0.50) * 0.34;
        let scree_bed = smoothstep(0.09, 0.79, alluvium.r + grit);
        let under = smoothstep(0.025, 0.58, alluvium.g + grit * 0.63);
        let rim = select(vec3<f32>(0.35, 0.55, 0.40), vec3<f32>(0.97, 0.72, 0.495), red);
        let seam = select(vec3<f32>(0.184, 0.29, 0.391), vec3<f32>(0.54, 0.315, 0.20), red);
        let tone = mix(colour * rim, gravel.colour * seam, scree_bed * 0.87);
        let strength = under * (1.0 - max(way.x, damp)) * (1.0 - frost);
        colour = mix(colour, tone * (1.0 - alluvium.b * 0.62), strength);
        surface_n = mix(surface_n, gravel.normal, strength * scree_bed);
    }
    let n_ts = normalize(vec3<f32>(surface_n.xy * (1.17 - 0.10 * max(w.x, w.y) - 0.12 * way.x), surface_n.z));

    // Macro variation (sun-bleached and lush areas) and the environment's restrained saturation.
    colour = colour * (1.0 + variation) * vec3<f32>(1.0 + variation * 0.25, 1.0, 1.0 - variation * 0.3);
    // Exposed crests catch warm light; low ground retains the cooler
    // wet colour. Continuous height and slope, never a per-level stripe.
    if terrain.landscape.z > 0.5 {
        let summit = smoothstep(0.78, 2.87, in.world_position.y + (tuft - 0.5) * 0.28);
        let aspect = clamp(dot(geo_n.xz, vec2<f32>(0.95, 0.31)), -0.47, 0.47);
        let upland = mix(vec3<f32>(0.86, 0.94, 1.03), vec3<f32>(1.30, 1.15, 0.90), summit);
        let sky = mix(vec3<f32>(1.0), vec3<f32>(0.52, 0.66, 0.84), alluvium.a);
        let exposure = upland * sky * (1.0 + aspect * 0.41);
        colour *= mix(vec3<f32>(1.0), exposure, (1.0 - damp) * (1.0 - 0.42 * way.x));
    }
    colour = mix(vec3<f32>(luminance(colour)), colour, terrain.look.x);

    pbr_input.material.base_color = vec4<f32>(colour, 1.0);
    let rain = select(0.0, 0.74, i32(terrain.landscape.z) == 2);
    let wet_track = rain * wheel * (1.0 - street.g) * (1.0 - smoothstep(0.27, 0.75, streak));
    pbr_input.material.perceptual_roughness = mix(clamp(rough, 0.91, 1.0), 0.58,
        max(damp, wet_track) * (1.0 - frost));
    pbr_input.material.metallic = 0.0;
@if(!EMPIRE_TERRAIN_BAKE && SCREEN_SPACE_AMBIENT_OCCLUSION)
    let contact = ground_contact(textureLoad(screen_space_ambient_occlusion_texture,
        vec2<i32>(in.position.xy - view.viewport.xy), 0i).r);
@else
    let contact = 1.0;
@if(!EMPIRE_TERRAIN_BAKE && SCREEN_SPACE_AMBIENT_OCCLUSION)
    pbr_input.diffuse_occlusion = min(pbr_input.diffuse_occlusion, vec3<f32>(ao));
@else
    pbr_input.diffuse_occlusion = vec3<f32>(ao);
    // Tangent frame around the mesh normal: tangent along +x, bitangent towards -z (flat ground gives
    // exactly the +x / -z / +y frame the layers were authored for).
    let tangent = normalize(vec3<f32>(1.0, 0.0, 0.0) - geo_n * geo_n.x);
    let bitangent = cross(geo_n, tangent);
    pbr_input.N = normalize(tangent * n_ts.x + bitangent * n_ts.y + geo_n * n_ts.z);

@if(EMPIRE_TERRAIN_BAKE) {
    out.color = vec4(pbr_input.N * 0.5 + vec3(0.5), 1.0);
    out.albedo = vec4(colour, pbr_input.material.perceptual_roughness);
    out.detail = ao;
    return out;
}
@else {
    out.color = apply_pbr_lighting(pbr_input);
    // Fog of war (ART_DIRECTION §9): in view as lit; explored but out of view dimmed, desaturated and a
    // little cool like an old survey; never explored sinks into the table. Noise breaks the tile edges.
    if terrain.map.w > 0.5 {
        let known = shade.x;
        let seen = shade.y;
        let lit = out.color.rgb;
        let remembered = memory_light(lit, shade.w);
        // Signed distance beyond focus, not radial distance: the orthographic foreground
        // stays clear. Only visible ground picks up the cool skylight; memory is unchanged.
        let shown = mix(remembered, airlight(lit * contact, in.world_position.xyz, terrain.landscape.w), seen);
        let shaded = mix(overcast(in.world_position.xyz, terrain.map.xy, shade.x, fog_map, fog_sampler), shown, known);
        out.color = vec4<f32>(mix(DUSK, shaded, shade.z), out.color.a);
    }
    out.color = main_pass_post_lighting_processing(pbr_input, out.color);
    return out;
}
}
