import package::daylight::{FOCUS, airlight, leaf_light};
import package::veil::{DUSK, memory_light, overcast, veil};
import bevy_pbr::render::{
    pbr_types::pbr_input_new, pbr_bindings, mesh_types::MESH_FLAGS_SHADOW_RECEIVER_BIT,
    mesh_view_bindings::{lights, view}, view_transformations::{position_ndc_to_world, frag_coord_to_ndc},
    pbr_functions::{calculate_view, apply_pbr_lighting, main_pass_post_lighting_processing},
};
@if(SCREEN_SPACE_AMBIENT_OCCLUSION)
import bevy_pbr::{
    render::{mesh_view_bindings::screen_space_ambient_occlusion_texture, pbr_lighting::perceptualRoughnessToRoughness},
    ssao::utils::ssao_multibounce,
};

@group(2) @binding(0) var z: texture_depth_2d;
@group(2) @binding(1) var normals: texture_2d<f32>;
@group(2) @binding(2) var colours: texture_2d<f32>;
@group(2) @binding(3) var glow: texture_2d<f32>;

struct FogParams {
    map: vec4<f32>,
    cut: vec4<f32>,
}
@group(constants::MATERIAL_BIND_GROUP) @binding(120) var<uniform> fog: FogParams;
@group(constants::MATERIAL_BIND_GROUP) @binding(121) var fog_map: texture_2d<f32>;
@group(constants::MATERIAL_BIND_GROUP) @binding(122) var fog_sampler: sampler;

struct Lit {
    @builtin(frag_depth) depth: f32,
    @location(0) color: vec4<f32>,
}

@fragment
fn fragment(@builtin(position) at: vec4<f32>) -> Lit {
    let xy = vec2<i32>(at.xy);
    let depth = textureLoad(z, xy, 0);
    if depth == 0.0 { discard; }
    let coord = vec4(at.xy, depth, 1.0);
    let world = position_ndc_to_world(frag_coord_to_ndc(coord));
    let field = textureSampleLevel(fog_map, fog_sampler, world.xz / fog.map.xy, 0.0).rg;
    let shade = veil(field, world.xz, fog.map.xy);
    let unlit = overcast(world, fog.map.xy, shade.x, fog_map, fog_sampler);

    var p = pbr_input_new();
    p.material = pbr_bindings::material;
    p.world_position = vec4(world, 1.0);
    p.frag_coord = coord;
    p.is_orthographic = true;
    p.V = calculate_view(p.world_position, true);
    if shade.x == 0.0 || shade.z == 0.0 {
        let hidden = vec4(mix(DUSK, unlit, shade.z), 1.0);
        return Lit(depth, main_pass_post_lighting_processing(p, hidden));
    }
    let colour = textureLoad(colours, xy, 0);
    p.flags = select(0u, MESH_FLAGS_SHADOW_RECEIVER_BIT, colour.a > 0.5);
    p.material.base_color = vec4(colour.rgb, 1.0);
    p.material.emissive = textureLoad(glow, xy, 0);
    p.world_normal = textureLoad(normals, xy, 0).xyz * 2.0 - 1.0;
    p.N = normalize(p.world_normal);
@if(SCREEN_SPACE_AMBIENT_OCCLUSION) {
    let ao = textureLoad(screen_space_ambient_occlusion_texture, xy, 0i).r;
    p.diffuse_occlusion = clamp(ssao_multibounce(ao, colour.rgb), vec3(0.38), vec3(1.0));
    let roughness = perceptualRoughnessToRoughness(p.material.perceptual_roughness);
    let nv = max(dot(p.N, p.V), 0.0001);
    p.specular_occlusion = saturate(pow(nv + ao, exp2(-16.0 * roughness - 1.0)) - 1.0 + ao);
}
    let direct = apply_pbr_lighting(p);
    let lit = leaf_light(direct.rgb, colour.rgb, p.N, p.diffuse_occlusion.r);
    var shown = memory_light(lit, shade.w);
    if shade.y > 0.0 {
        shown = mix(shown, airlight(lit, world, FOCUS), shade.y);
    }
    let rgb = mix(DUSK, mix(unlit, shown, shade.x), shade.z);
    return Lit(depth, main_pass_post_lighting_processing(p, vec4(rgb, direct.a)));
}
