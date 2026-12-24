@if(VERTEX_TANGENTS && VERTEX_OUTPUT_INSTANCE_INDEX && !EMPIRE_LEAVES)
import package::finish::{weathered, ford_finish, bole};
@if(VERTEX_TANGENTS && VERTEX_OUTPUT_INSTANCE_INDEX && !EMPIRE_LEAVES)
import bevy_pbr::render::mesh_functions::get_world_from_local;
@if(VERTEX_UVS_A && VERTEX_UVS_B && !EMPIRE_LEAVES)
import package::finish::fleck;
import package::daylight::{FOCUS, airlight, skylight, leaf_light, folded_leaf, sky_return};
// Fog of war on scenery (ART_DIRECTION §9): buildings, trees, rocks and props shade exactly like the ground
// under them (terrain.wesl): in view as lit; explored but out of view dimmed, desaturated and a little
// cool; never explored is covered in mist.
import package::veil::{DUSK, memory_light, overcast, veil};
import bevy_pbr::render::{
    pbr_fragment::pbr_input_from_standard_material, pbr_bindings,
    pbr_functions::{alpha_discard, apply_pbr_lighting, main_pass_post_lighting_processing},
    forward_io::{VertexOutput, FragmentOutput},
    mesh_view_bindings::{globals, lights, view},
};

@if(EMPIRE_LEAVES)
import bevy_pbr::render::{
    pbr_fragment::pbr_input_from_vertex_output,
    pbr_types::{PbrInput, STANDARD_MATERIAL_FLAGS_EMISSIVE_TEXTURE_BIT},
};
@if(EMPIRE_LEAVES && SCREEN_SPACE_AMBIENT_OCCLUSION)
import bevy_pbr::{
    render::{mesh_view_bindings::screen_space_ambient_occlusion_texture, pbr_lighting::perceptualRoughnessToRoughness},
    ssao::utils::ssao_multibounce,
};

struct FogParams {
    // xy map size, z water 1 / streets -1 / borders 2, w harvest or contested dash (-1 on the studio plate)
    map: vec4<f32>,
    // a building under construction: x the height reached (world y), y 1 to cut above it, z its base
    // or, if w < 0, the selected unit centre in xyz and negative opening radius in w.
    // w > 2: damaged bay in xyz, severity w - 2, map.z ember strength, map.w radius.
    cut: vec4<f32>,
}

@group(constants::MATERIAL_BIND_GROUP) @binding(120) var<uniform> fog: FogParams;
@group(constants::MATERIAL_BIND_GROUP) @binding(121) var fog_map: texture_2d<f32>;
@group(constants::MATERIAL_BIND_GROUP) @binding(122) var fog_sampler: sampler;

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

// Same inputs as Bevy's StandardMaterial for the single-texture leaf cards.
// Reject gaps before fetching normals and SSAO. Pine needles share their
// base and emission map, including the same UVs, mip bias and sampler.
@if(EMPIRE_LEAVES)
fn leaf_input(in: VertexOutput, is_front: bool) -> PbrInput {
    let m = pbr_bindings::material;
    let uv = (m.uv_transform * vec3(in.uv, 1.0)).xy;
    let texel = textureSampleBias(pbr_bindings::base_color_texture, pbr_bindings::base_color_sampler, uv, view.mip_bias);
    let colour = alpha_discard(m.flags, m.alpha_cutoff, in.color * m.base_color * texel);
    var p = pbr_input_from_vertex_output(in, is_front, false);
    p.N = folded_leaf(p.N, texel.rgb);
    p.world_normal = p.N;
    p.material = m;
    p.material.base_color = colour;
    if (m.flags & STANDARD_MATERIAL_FLAGS_EMISSIVE_TEXTURE_BIT) != 0u {
        p.material.emissive = vec4(m.emissive.rgb * texel.rgb, m.emissive.a);
    }
@if(SCREEN_SPACE_AMBIENT_OCCLUSION) {
    // Match Bevy 0.20 pbr_fragment: multibounce diffuse and specular occlusion.
    let xy = vec2<i32>(in.position.xy - view.viewport.xy);
    let ao = textureLoad(screen_space_ambient_occlusion_texture, xy, 0i).r;
    p.diffuse_occlusion = min(vec3(1.0), ssao_multibounce(ao, colour.rgb));
    let roughness = perceptualRoughnessToRoughness(m.perceptual_roughness);
    let nv = max(dot(p.N, p.V), 0.0001);
    p.specular_occlusion = saturate(pow(nv + ao, exp2(-16.0 * roughness - 1.0)) - 1.0 + ao);
}
    return p;
}

@fragment
fn fragment(in: VertexOutput, @builtin(front_facing) is_front: bool) -> FragmentOutput {
    // A building under construction stands only as high as it has been built.
@if(EMPIRE_LEAVES)
    let tree = false;
@else
    let tree = fog.cut.w < 0.0;
@if(EMPIRE_LEAVES)
    let building = false;
@else
    let building = fog.cut.w == 0.0 && fog.cut.y > 0.5;
    // A cut through the model exposes the undersides of stored goods and
    // floors. Keep wall interiors, but not those opaque caps above the soil.
    if building && (in.world_position.y > fog.cut.x || (!is_front && in.world_normal.y < -0.65)) {
        discard;
    }
@if(EMPIRE_LEAVES)
    var pbr_input = leaf_input(in, is_front);
@else
    var pbr_input = pbr_input_from_standard_material(in, is_front);
@if(!EMPIRE_LEAVES)
    pbr_input.material.base_color = alpha_discard(
        pbr_input.material.flags,
        pbr_input.material.alpha_cutoff,
        pbr_input.material.base_color,
    );
    if tree {
        // A soft aperture in the view plane, not a hole in the forest at ground level.
        // Keep the original alpha cutout on all unaffected sprays.
        let base = pbr_input.material.base_color;
        if base.a < 0.47 { discard; }
        let ray = in.world_position.xyz - fog.cut.xyz;
        let offset = vec2<f32>(dot(ray, view.world_from_view[0].xyz), dot(ray, view.world_from_view[1].xyz));
        let edge = smoothstep(0.49, 1.0, length(offset) / -fog.cut.w);
        let intact = select(1.0, edge, dot(ray, view.world_from_view[2].xyz) > 0.0);
        pbr_input.material.base_color = vec4<f32>(base.rgb, mix(0.014, 1.0, intact));
    }
@if(VERTEX_TANGENTS && VERTEX_OUTPUT_INSTANCE_INDEX && !EMPIRE_LEAVES) {
    let footprint = length(fwidth(in.world_position.xyz));
    @if(VERTEX_UVS_A) {
        var corner = vec2<f32>(0.0);
        @if(VERTEX_UVS_B) { corner = in.uv_b; }
        let pixel = fwidth(corner);
        if fog.map.z == -0.4375 {
            let origin = get_world_from_local(in.instance_index)[3].xyz;
            pbr_input = bole(pbr_input, in.world_tangent.xyz, in.uv, in.world_position.y - origin.y, footprint);
        }
        if fog.map.z == -0.125 {
            pbr_input = ford_finish(pbr_input, in.world_tangent, in.uv, footprint, corner, pixel);
        }
    }
    if fog.map.z == -0.25 || fog.map.z == -0.375 || fog.cut.w > 2.0 {
        let origin = get_world_from_local(in.instance_index)[3].xyz;
        var team = 0.0;
        @if(VERTEX_COLORS) {
            let c = in.color.rgb;
            team = smoothstep(0.035, 0.12, max(c.r, max(c.g, c.b)) - min(c.r, min(c.g, c.b)));
        }
        pbr_input = weathered(pbr_input, in.world_tangent, in.world_position.xyz - origin,
                              footprint, team, fog.map.z == -0.375);
    }
}
    let xz = in.world_position.xz;
    let field = textureSampleLevel(fog_map, fog_sampler, xz / fog.map.xy, 0.0).rg;
    let shade = select(veil(field, xz, fog.map.xy), vec4<f32>(1.0), fog.map.w < 0.0);
    let known = shade.x;
    let seen = shade.y;
@if(VERTEX_COLORS && !EMPIRE_LEAVES)
    if fog.map.z > 1.5 {
        // A curve can skim the corner of an unexplored tile. Suppress its
        // ink from the point sample, not the softened field across the seam.
        let cell = vec2<i32>(clamp(floor(xz), vec2<f32>(0.0), fog.map.xy - 1.0));
        let charted = step(0.5, textureLoad(fog_map, cell, 0).r);
        let ink = pbr_input.material.base_color;
        // A narrow cut with worn edges. The two banks have the same
        // arclength, even when one of the reports has not arrived.
        var chain = vec2<f32>(0.0);
        @if(VERTEX_UVS_A)
        { chain = in.uv; }
        let paper = value_noise(xz * 0.95);
        let tooth = value_noise(xz * 7.1);
        let grain = 0.59 * paper + 0.41 * tooth;
        let t = chain.y;
        let edge = t + 0.047 * (0.49 - grain);
        let cut = 1.0 - smoothstep(0.012, 0.049, edge);
        let shadow = 1.0 - smoothstep(0.045, 0.098, edge);
        let wash = smoothstep(0.18, 0.62, grain) * 0.28;
        let dye = mix(ink.rgb, vec3<f32>(0.19, 0.16, 0.12), 0.12);
        // Only a live contest takes the gold edge. A last-sighted
        // boundary carries the old dye but no continuous survey line.
        let archived = fog.map.w > 1.5;
        let crest = select(fog.map.w, 0.0, archived) * smoothstep(0.076, 0.103, t);
        let base = mix(dye, vec3<f32>(0.94, 0.53, 0.17), crest * 0.80);
        let line = mix(base, vec3<f32>(0.023, 0.025, 0.031), (1.0 - cut) * shadow * 0.85);
        // An inlaid kite, not a sequence of dots. Short runs and junctions
        // retain just their continuous brush stroke.
        let kite = t + abs(fract(chain.x) - 0.5) * 3.8;
        let nib = 1.0 - smoothstep(0.118, 0.163, kite);
        let leaf = 1.0 - smoothstep(0.064, 0.104, kite);
        let gilt = mix(vec3<f32>(0.024, 0.028, 0.035), vec3<f32>(0.97, 0.77, 0.42), leaf);
        let pigment = mix(line, gilt, nib);
        let strength = max(mix(0.38 * shadow + wash, 0.62 + 0.36 * tooth, cut), crest * 0.58);
        let dash = smoothstep(0.24, 0.35, abs(fract(7.0 * chain.x) - 0.5));
        let confidence = select(1.0, 0.70 - 0.64 * dash, archived);
        let alpha = ink.a * mix(strength, 1.0, nib) * charted * confidence * smoothstep(0.42, 0.86, field.r)
                  * mix(0.39, 1.0, seen) * shade.z;
        var band: FragmentOutput;
        band.color = main_pass_post_lighting_processing(pbr_input, vec4<f32>(pigment, alpha));
        return band;
    }
    // A shallow blue-green edge, dark channels, and two crossing trains of small ripples.
    // r/g are interpolated depth and bank proximity, shared on both sides of a tile edge.
    var reflection = vec3<f32>(0.0);
@if(VERTEX_COLORS && !EMPIRE_LEAVES)
    if fog.map.z < -0.5 {
        // Embedded limestone should read like its neighbours, not a decal.
        // World coordinates keep the grain still as frontage batches rebuild.
        let p = in.world_position.xz;
        let close = 1.0 - smoothstep(0.026, 0.084, length(fwidth(p)));
        let vein = value_noise(p * 10.0) - 0.5;
        let pit = value_noise(p * 34.0) - 0.5;
        let patina = 1.0 + 0.43 * vein + 0.51 * pit * close;
        let base = pbr_input.material.base_color;
        pbr_input.material.base_color = vec4<f32>(base.rgb * patina, base.a);
    }
@if(VERTEX_COLORS && !EMPIRE_LEAVES)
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
        // A reflected bank runs into the river; it doesn't tint the entire
        // tile. The same footprint is used at any zoom, with small surface
        // ripples breaking up the edge of larger, slower shelves of silt.
        let sky_view = smoothstep(0.30, 0.985, in.color.a + 0.18 * (crest - 0.51));
        let reach = value_noise(pos * 0.179 + vec2<f32>(0.0, t * 0.009));
        let deep = smoothstep(0.20, 1.04, in.color.r + 0.31 * (shoal - 0.5)
            + 0.39 * (reach - 0.48) - 0.54 * (1.0 - sky_view));
        // Blue marks only the rim that touches land, independently of the bank's
        // convexity. The last pixels must reach zero coverage even at an inside corner.
        let edge = in.color.b;
        let bank = smoothstep(0.02, 0.67, edge * 0.76 + in.color.g * 0.48 + 0.14 * (ripple - 0.5));
        let body = mix(vec3<f32>(0.052, 0.113, 0.081), vec3<f32>(0.008, 0.034, 0.042), deep);
        let wash = edge + (shoal - 0.5) * 0.45 + (crest - 0.5) * 0.28;
        let lip = 1.0 - smoothstep(0.02, 0.20, abs(wash - 0.46));
        let foam = lip * smoothstep(0.42, 0.91, crest + (swell - 0.5) * 0.39);
        // Small, broken reflections instead of white blotches on every wave.
        // The long axis lies a little off the camera; the slow ebb determines
        // which of the shorter capillary waves can pick up a point of light.
        let wind = vec2<f32>(bend.x - 0.92 * bend.y, bend.x * 0.92 + bend.y);
        let glint = value_noise(wind * vec2<f32>(2.8, 14.5) + vec2<f32>(0.17*t, 0.81*t));
        // Wind paths leave long interrupted pen strokes, often in pairs.
        // Cluster the glints; sky_view, quiet pools are just as important.
        let gust = smoothstep(0.34, 0.72, reach + 0.38 * (swell - 0.5));
        let stroke = value_noise(wind * vec2<f32>(0.69, 8.8) + vec2<f32>(0.12*t, 0.43*t));
        let shine = smoothstep(0.69, 0.88, 0.65 * stroke + 0.19 * glint + 0.16 * ripple);
        let sparkle = (0.35 + 1.34 * gust) * smoothstep(0.76, 0.925, 0.61 * glint + 0.25 * crest + 0.14 * swell);
        let shore = smoothstep(0.18, 1.0, mix(wash, edge, smoothstep(0.67, 1.0, edge)));
        let shallows = mix(body, vec3<f32>(0.12, 0.165, 0.091), bank * (0.28 + 0.53 * shoal));
        pbr_input.N = normalize(vec3<f32>(0.13 * (cross_wave - 0.5), 1.0, 0.18 * (ripple - 0.5)));
        pbr_input.material.base_color = vec4<f32>(shallows * (0.43 + swell * 0.40 + crest * 0.28 + glint * 0.24) + foam * 0.083,
            (0.74 + 0.19 * deep - 0.19 * bank) * (1.0 - shore));
        let haze = mix(vec3<f32>(0.015, 0.047, 0.054), vec3<f32>(0.078, 0.075, 0.046), 0.76 * shoal);
        reflection = (haze * (0.23 + 0.50 * swell + 0.56 * glint)
            + vec3<f32>(0.75, 0.54, 0.27) * sparkle) * (1.0 - bank * 0.79)
            * lights.ambient_color.rgb * view.exposure;
        if fog.map.w > 0.5 {
            // The reflected sky is broken into narrow, wind-stretched bands.
            // Shadowed margins pick up silt and reed colour instead of white foam.
            let sky = mix(vec3<f32>(0.019, 0.067, 0.079), vec3<f32>(0.079, 0.075, 0.045), shoal);
            let channel = mix(vec3<f32>(0.070, 0.106, 0.064), vec3<f32>(0.006, 0.032, 0.037), deep);
            pbr_input.material.base_color = vec4<f32>(
                channel * (0.48 + 0.40*swell + 0.26*glint) + foam*0.105,
                (0.65 + 0.29 * deep - 0.12 * bank) * (1.0 - shore));
            reflection = (sky * (0.19 + 0.55 * swell + 0.27 * glint)
                + vec3<f32>(0.77, 0.51, 0.24) * sparkle) * (1.0 - bank * 0.76)
                * lights.ambient_color.rgb * view.exposure;
        }
        // On water, cut.x carries the province instead of a construction
        // height. Blue-green crossings, olive grass ponds and jade longwater.
        let province = i32(fog.cut.x);
        var mineral = vec3<f32>(1.0);
        if province == 2 {
            mineral = vec3<f32>(0.67, 1.03, 1.22);
        } else if province == 4 {
            mineral = vec3<f32>(1.14, 1.03, 0.78);
        } else if province == 5 {
            mineral = vec3<f32>(0.83, 1.06, 0.94);
        }
        // Projected bank silhouettes follow visible/remembered trees. Break
        // their verticals into thin facets stretched along the surface.
        let flecks = value_noise(wind*vec2(4.8,27.0)+vec2(-0.41*t,1.08*t));
        let shift = vec2(0.24,-0.24)*(glint+flecks-1.0)
            + vec2(0.18,0.18)*(ripple+0.46*cross_wave-0.73);
        let mirror = textureSampleLevel(pbr_bindings::base_color_texture,
            pbr_bindings::base_color_sampler, (pos+shift)/fog.map.xy, 0.0).r;
        let bough = smoothstep(0.04,0.87,mirror + 0.24*(flecks-0.5));
        let bank_shadow = (0.43 + 0.57 * sky_view)*(1.0-0.44*bough);
        let water = pbr_input.material.base_color;
        let across = mix(vec3<f32>(0.022, 0.049, 0.024), water.rgb, 0.48 + 0.52 * sky_view);
        let clear = smoothstep(0.1,0.87,deep);
        let shoal_light = smoothstep(0.45,0.77,0.57*ripple+0.43*cross_wave);
        let silt = mix(vec3(0.91,1.18,0.90),vec3(1.52,1.23,0.77),shoal_light*bank);
        let tint = mix(silt,vec3(0.53,1.02,1.18),clear);
        let channel = across * mineral * bank_shadow * tint;
        pbr_input.material.base_color = vec4<f32>(channel,
            min(0.98,water.a*(0.88+0.19*clear+0.13*bough)));
        // Short foam arcs catch only the projecting bar, skipping the
        // calmer dark pools. Keep the reeds legible in front of them.
        let rim = (1.0 - smoothstep(0.0, 0.165, abs(wash - 0.22)))
            * smoothstep(0.40, 0.79, 0.58 * shoal + 0.42 * crest);
        reflection = reflection * mineral * (0.28 + (0.51 + 0.30 * reach) * sky_view)
            + vec3<f32>(0.081, 0.11, 0.097) * rim * lights.ambient_color.rgb * view.exposure
            + vec3<f32>(0.40, 0.35, 0.23) * shine * gust * sky_view
            * lights.ambient_color.rgb * view.exposure;
        let sky = vec3(0.026,0.062,0.088) * (0.44+0.61*swell+0.24*flecks);
        let grove = vec3(0.011,0.026,0.019)*(0.58+0.62*crest);
        let silk = smoothstep(0.68,0.90,0.46*glint+0.40*flecks+0.14*stroke);
        let silver = vec3(0.59,0.65,0.54)*silk*(0.21+0.73*gust);
        let gleam = mix(sky,grove,bough) * (0.13+0.66*sky_view) + silver;
        reflection = reflection * (0.74-0.56*bough)
            + gleam * lights.ambient_color.rgb * view.exposure;
    }
    // Keep bounced skylight on timber, even where the baked crevice map and SSAO overlap.
@if(!EMPIRE_LEAVES)
    if fog.cut.w > 2.0 {
        // A rough-edged burn through the eaves, with hairline fractures below.
        // Project in the plane of the visible wall, not in screen coordinates.
        let wear = fog.cut.w - 2.0;
        let delta = (in.world_position.xyz - fog.cut.xyz) / max(fog.map.w, 0.58);
        let wall = vec2<f32>(delta.x - delta.z, delta.y + (delta.x + delta.z) * 0.29);
        let ash = value_noise(6.8 * wall);
        let chips = value_noise(wall * 25.3);
        let radial = length(delta * vec3<f32>(1., 0.79, 1.)) + ash * 0.28 + chips * 0.14;
        let burnt = 1.0 - smoothstep(0.12 + 0.80 * wear, 0.48 + 0.94 * wear, radial);
        let joint = abs(wall.x + 0.37 * wall.y + (ash - 0.5) * 0.31 + (chips - 0.5) * 0.067);
        let fork = abs(wall.y + 0.45 * wall.x + 0.47 * abs(wall.x) + (ash - 0.5) * 0.34);
        let split = (1.0 - smoothstep(0.004, 0.018 + wear * 0.016, min(joint, fork)))
                    * (1.0 - smoothstep(0.44, 0.96 + wear, radial));
        let base = pbr_input.material.base_color;
        let charcoal = mix(vec3<f32>(1.0), vec3<f32>(0.11, 0.066, 0.042), burnt * (0.46 + wear * 0.54));
        let smoked = base.rgb * charcoal * (1.0 - split * 0.91) * (1.0 - wear * (0.20 + ash * 0.25));
        pbr_input.material.base_color = vec4<f32>(smoked, base.a);
        pbr_input.material.perceptual_roughness = max(pbr_input.material.perceptual_roughness, 0.86);
        // Light comes through broken joints, not the whole face of the wall.
        let coal = smoothstep(0.58, 0.96, wear) * burnt * fog.map.z * seen;
        let fissure = smoothstep(0.53, 0.74, chips) * (0.36 + 2.4 * split);
        reflection += vec3<f32>(1.85, 0.16, 0.004) * coal * fissure;
    }
    pbr_input.diffuse_occlusion = max(pbr_input.diffuse_occlusion, vec3<f32>(0.38));
    var out: FragmentOutput;
    out.color = apply_pbr_lighting(pbr_input);
    let albedo = pbr_input.material.base_color.rgb;
    let openness = pbr_input.diffuse_occlusion.r;
@if(EMPIRE_LEAVES)
    var fill = leaf_light(out.color.rgb, albedo, pbr_input.N, openness);
@else
    var fill = skylight(out.color.rgb, albedo, pbr_input.N, openness);
@if(!EMPIRE_LEAVES)
    if (fog.map.z == -0.125 || fog.map.z == -0.25) && fog.cut.w == 0.0 {
        fill += sky_return(albedo, pbr_input.N, pbr_input.V, openness);
    }
@if(VERTEX_UVS_A && VERTEX_UVS_B && !EMPIRE_LEAVES) {
    let cloth_pixel = length(fwidth(in.uv));
    if fog.map.z == 0.25 && fog.cut.w == 0.0 && in.uv_b.x > 0.0 && in.uv_b.x <= 1.0 {
        // Only flying cloth transmits light. No extra sun through the
        // shaft, brass, stalls, traders or smoke in the shared street batch.
        let light = lights.directional_lights[0];
        let reverse = saturate(-dot(pbr_input.N, light.direction_to_light));
        let through = light.color.rgb * (0.006 + 0.036 * reverse) * view.exposure;
        let uv = in.uv;
        let pull = sin(uv.x * 13.0 + uv.y * 3.6 + in.uv_b.y);
        // Broad tension folds radiate from the hoist, while the thin
        // fibres follow the weft. Keep a saturated field at troop scale.
        let drape = 0.55 + 0.16 * pull + 0.11 * uv.x;
        var thread = 0.0;
        if cloth_pixel < 0.057 {
            let bias = vec2<f32>(uv.x + 0.015 * pull, uv.y - uv.x * 0.05);
            let slub = fleck(bias * vec2<f32>(30.0, 5.0));
            let yarn = fleck(bias * vec2<f32>(32.0, 189.0));
            thread = 0.18 * (slub - 0.5) * (1.0 - smoothstep(0.016, 0.057, cloth_pixel))
                + 0.25 * (yarn - 0.5) * (1.0 - smoothstep(0.004, 0.015, cloth_pixel));
        }
        fill = (fill + albedo * through) * (drape + thread);
    }
}
    out.color = vec4<f32>(fill + reflection, out.color.a);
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

    let lit = out.color.rgb;
    var shown = select(airlight(lit, in.world_position.xyz, FOCUS), lit, fog.map.w < 0.0);
    if seen < 1.0 {
        shown = mix(memory_light(lit, shade.w), shown, seen);
    }
    // At the edge an unseen canopy or glint cannot sketch itself against
    // the background. Terrain and the translucent river meet the same dusk.
    let unlit = overcast(in.world_position.xyz, fog.map.xy, shade.x, fog_map, fog_sampler);
    out.color = vec4<f32>(mix(DUSK, mix(unlit, shown, known), shade.z), out.color.a);

    out.color = main_pass_post_lighting_processing(pbr_input, out.color);
    return out;
}
