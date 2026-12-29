@if(VERTEX_TANGENTS && VERTEX_OUTPUT_INSTANCE_INDEX && !EMPIRE_LEAVES)
import package::finish::{weathered, ford_finish, bole, strata, joinery, outcrop};
@if(VERTEX_TANGENTS && VERTEX_OUTPUT_INSTANCE_INDEX && !EMPIRE_LEAVES)
import bevy_pbr::render::mesh_functions::get_world_from_local;
import package::finish::{fleck, guild_thread};
@if(VERTEX_COLORS && !EMPIRE_LEAVES)
import package::river::river;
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
    // xy map size, z water 1 / streets -1 / borders 2 / massif -0.5,
    // w harvest, contested dash or sandstone (-1 on the studio plate)
    map: vec4<f32>,
    // a building under construction: x the height reached (world y), y 1 to cut above it, z its base
    // or, if w < 0, the selected unit centre in xyz and negative opening radius in w.
    // w > 2: damaged bay in xyz, severity w - 2, map.z ember strength, map.w radius.
    cut: vec4<f32>,
}

@group(constants::MATERIAL_BIND_GROUP) @binding(120) var<uniform> fog: FogParams;
@group(constants::MATERIAL_BIND_GROUP) @binding(121) var fog_map: texture_2d<f32>;
@group(constants::MATERIAL_BIND_GROUP) @binding(122) var fog_sampler: sampler;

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
        @if(VERTEX_COLORS) {
            if fog.map.z == -0.0625 {
                pbr_input = joinery(pbr_input, in.color, in.uv, globals.time);
            }
        }
        if fog.map.z == -0.4375 {
            let origin = get_world_from_local(in.instance_index)[3].xyz;
            pbr_input = bole(pbr_input, in.world_tangent.xyz, in.uv, in.world_position.y - origin.y, footprint);
        }
        if fog.map.z == -0.125 {
            let origin = get_world_from_local(in.instance_index)[3].xyz;
            pbr_input = ford_finish(pbr_input, in.world_tangent, in.uv, footprint, corner, pixel,
                                    in.world_position.y - origin.y);
        }
    }
    if fog.map.z == -0.3125 {
        let height = in.world_position.y - get_world_from_local(in.instance_index)[3].y;
        pbr_input = outcrop(pbr_input, height, footprint);
    }
    if fog.map.z == -0.5 {
        pbr_input = strata(pbr_input, footprint, fog.map.w);
        if fog.map.w > 1.5 {
            // Local zero on a spring is the water surface (even on a plateau).
            let h = in.world_position.y - get_world_from_local(in.instance_index)[3].y;
            let wet = 1.0 - smoothstep(0.037, 0.278, h);
            pbr_input.material.perceptual_roughness = 0.881 - 0.48 * wet;
            pbr_input.material.reflectance = vec3<f32>(0.28 + 0.14 * wet);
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
        let paper = fleck(xz * 0.95);
        let tooth = fleck(xz * 7.1);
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
    var reflection = vec3<f32>(0.0);
@if(VERTEX_COLORS && !EMPIRE_LEAVES)
    if fog.map.z < -0.5 {
        // Embedded limestone should read like its neighbours, not a decal.
        // World coordinates keep the grain still as frontage batches rebuild.
        let p = in.world_position.xz;
        let close = 1.0 - smoothstep(0.026, 0.084, length(fwidth(p)));
        let vein = fleck(p * 10.0) - 0.5;
        let pit = fleck(p * 34.0) - 0.5;
        let patina = 1.0 + 0.43 * vein + 0.51 * pit * close;
        let base = pbr_input.material.base_color;
        pbr_input.material.base_color = vec4<f32>(base.rgb * patina, base.a);
    }
@if(VERTEX_COLORS && !EMPIRE_LEAVES)
    if fog.map.z > 0.5 {
        let sheet = river(xz, in.color, fog.map.xy, i32(fog.cut.x), fog.map.w > 0.5, fog_map);
        pbr_input.N = sheet.normal;
        pbr_input.material.base_color = sheet.water;
        reflection = sheet.reflection;
    }
    // Keep bounced skylight on timber, even where the baked crevice map and SSAO overlap.
@if(!EMPIRE_LEAVES)
    if fog.cut.w > 2.0 {
        // A rough-edged burn through the eaves, with hairline fractures below.
        // Project in the plane of the visible wall, not in screen coordinates.
        let wear = fog.cut.w - 2.0;
        let delta = (in.world_position.xyz - fog.cut.xyz) / max(fog.map.w, 0.58);
        let wall = vec2<f32>(delta.x - delta.z, delta.y + (delta.x + delta.z) * 0.29);
        let ash = fleck(6.8 * wall);
        let chips = fleck(wall * 25.3);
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
@if(VERTEX_UVS_A && VERTEX_UVS_B && !EMPIRE_LEAVES) {
    let crest_pixel = length(fwidth(in.uv));
    if fog.map.z == 0.25 && in.uv_b.x > 0.99 && in.uv_b.x < 1.01 && in.uv_b.y < -4.0 {
        // The colour and its charge are a single mipmapped weave. A
        // quiet satin response on flax and bullion, matte on dyed wool.
        let dye = pbr_input.material.base_color.rgb;
        let spun = smoothstep(0.18, 0.58, dot(dye, vec3(0.53,0.36,0.11)));
        pbr_input.material.perceptual_roughness = 0.875 - 0.235 * spun;
        pbr_input.material.metallic = 0.085 * spun;
    }
    if fog.map.z == 0.25 && in.uv_b.x > 0.99 && in.uv_b.y < -1.5 && in.uv_b.y > -3.0 {
        let base = pbr_input.material.base_color;
        let woven = guild_thread(in.uv, crest_pixel, base.rgb);
        pbr_input.material.base_color = vec4(woven, base.a);
    }
    if fog.map.z == 0.25 && in.uv_b.x == 0.0 && in.uv.x > 1.98 {
        // Rolled brass, enamel and the dark wood share one draw. UV0
        // records the finish; the stationary wear follows world surfaces.
        let p = in.world_position.xyz;
        let uv = p.xz + p.y * vec2(0.73,-0.39);
        let age = fleck(uv * 8.1);
        let nick = fleck(uv * 34.2);
        let metal = saturate(in.uv.x - 2.0);
        let patina = smoothstep(0.57,0.89,0.76*age + 0.24*nick) * metal;
        let enamel = vec3(0.146,0.305,0.274);
        let base = pbr_input.material.base_color;
        var wood = base.rgb;
        // The staff shares the material draw, not the printed cloth UV.
        @if(VERTEX_COLORS) { wood = in.color.rgb; }
        let dyed = mix(wood, enamel, 0.41*patina);
        pbr_input.material.base_color = vec4(dyed * (0.655+0.44*age+0.17*nick),base.a);
        pbr_input.material.metallic = metal * (1.0 - 0.62 * patina);
        pbr_input.material.perceptual_roughness = clamp(in.uv.y + 0.26*patina + 0.13*(nick-0.5),0.29,0.94);
    }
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
@if(!EMPIRE_LEAVES)
    if pbr_input.material.metallic > 0.14 &&
        (fog.map.z == -0.3125 || fog.map.z == -0.0625 || fog.map.z == -0.125 || fog.map.z == 0.25) {
        // A narrow return from open sky even when a fitting faces away
        // from the sun. No reflection pass; the exposed ridge follows the
        // same normal and polish as the directional light.
        let reflected = reflect(-pbr_input.V, pbr_input.N);
        let sky = lights.ambient_color.rgb * view.exposure;
        let window = smoothstep(-0.14, 0.43, reflected.y);
        let clean = saturate(1.0 - pbr_input.material.perceptual_roughness);
        let weight = pbr_input.material.metallic * openness * clean;
        // A light horizon and a darker ground return give a turned band a
        // bright lip and a shaded underside. Broaden at high roughness.
        let horizon = 1.0 - smoothstep(0.036, 0.63 - 0.43*clean, abs(reflected.y - 0.225));
        let angle = 1.0 - saturate(dot(pbr_input.V, pbr_input.N));
        let rim = angle * angle * (0.12 + 0.31 * angle);
        let alloy = mix(albedo, vec3<f32>(0.91, 0.89, 0.81), rim);
        fill += alloy * sky * (0.019 + 0.29 * window + 0.71 * clean * horizon) * weight;
    }
@if(VERTEX_UVS_A && VERTEX_UVS_B && !EMPIRE_LEAVES) {
    let cloth_pixel = length(fwidth(in.uv));
    if fog.map.z == 0.25 && fog.cut.w == 0.0 && in.uv_b.x > 0.0 && in.uv_b.x < 1.01 {
        // Only flying cloth transmits light. No extra sun through the
        // shaft, brass, stalls, traders or smoke in the shared street batch.
        let light = lights.directional_lights[0];
        let reverse = saturate(-dot(pbr_input.N, light.direction_to_light));
        let heraldry = in.uv_b.x > 0.99 && in.uv_b.y <= -0.99;
        let through = light.color.rgb * select(0.006 + 0.036 * reverse, 0.006 + 0.016 * reverse, heraldry) * view.exposure;
        let uv = in.uv;
        let pull = sin(uv.x * 13.0 + uv.y * 3.6 + select(in.uv_b.y,-0.81,heraldry));
        // Broad tension folds radiate from the hoist, while the thin
        // fibres follow the weft. Keep a saturated field at troop scale.
        var drape = 0.55 + 0.16 * pull + 0.11 * uv.x;
        if heraldry {
            // The embroidered pigment is already in albedo. The shadow
            // of the fold must travel across the thread as well as the field.
            let diagonal = uv.x * 11.5 - uv.y * 2.7;
            let roll = sin(diagonal + 0.81 * pull + 1.41 * pbr_input.N.y);
            let seam = smoothstep(0.0,0.160,uv.x);
            drape = (0.73 + 0.19*seam) * (0.96 + 0.18*roll + 0.045*pull);
            if in.uv_b.y < -4.0 {
                // The field fly has its own moving folds and woven hems.
                drape = (0.83 + 0.12*seam) * (0.97 + 0.055*roll + 0.018*pull);
            }
            if in.uv_b.y < -1.5 && in.uv_b.y > -3.0 {
                drape *= 0.935 + 0.111 * pull;
            }
        }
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
