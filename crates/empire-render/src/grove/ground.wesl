import package::daylight::{airlight, ground_contact};
import package::veil::{DUSK, memory_light, overcast, veil};
import bevy_pbr::{
    prepass::utils::{prepass_depth,prepass_normal},
    render::{
        pbr_types::pbr_input_new, pbr_bindings, mesh_types::MESH_FLAGS_SHADOW_RECEIVER_BIT,
        mesh_view_bindings::{lights, view}, view_transformations::{position_ndc_to_world, frag_coord_to_ndc},
        pbr_functions::{calculate_view, apply_pbr_lighting, main_pass_post_lighting_processing},
    },
};
@if(SCREEN_SPACE_AMBIENT_OCCLUSION)
import bevy_pbr::render::{mesh_view_bindings::screen_space_ambient_occlusion_texture,
    pbr_lighting::perceptualRoughnessToRoughness};

@group(2) @binding(0) var z: texture_depth_2d;
@group(2) @binding(1) var normals: texture_2d<f32>;
@group(2) @binding(2) var colours: texture_2d<f32>;
@group(2) @binding(3) var detail: texture_2d<f32>;

struct Params {
    repeat: vec4<f32>,
    look: vec4<f32>,
    map: vec4<f32>,
    landscape: vec4<f32>,
}
@group(constants::MATERIAL_BIND_GROUP) @binding(100) var<uniform> terrain: Params;
@group(constants::MATERIAL_BIND_GROUP) @binding(116) var fog_map: texture_2d<f32>;
@group(constants::MATERIAL_BIND_GROUP) @binding(117) var fog_sampler: sampler;

struct Lit {
    @builtin(frag_depth) depth: f32,
    @location(0) color: vec4<f32>,
}

@fragment
fn fragment(@builtin(position) at: vec4<f32>) -> Lit {
    let xy = vec2<i32>(at.xy);
    let depth = textureLoad(z, xy, 0);
    // A nearer unit, tree or building already owns this pixel.
    if depth == 0.0 || prepass_depth(at,0u) > depth { discard; }
    let coord = vec4(at.xy, depth, 1.0);
    let world = position_ndc_to_world(frag_coord_to_ndc(coord));
    let field = textureSampleLevel(fog_map, fog_sampler, world.xz / terrain.map.xy, 0.0).rg;
    let shade = veil(field, world.xz, terrain.map.xy);
    let dusk = overcast(world, terrain.map.xy, shade.x, fog_map, fog_sampler);
    var p = pbr_input_new();
    p.material = pbr_bindings::material;
    p.flags = MESH_FLAGS_SHADOW_RECEIVER_BIT;
    p.world_position = vec4(world, 1.0);
    p.frag_coord = coord;
    p.is_orthographic = true;
    p.V = calculate_view(p.world_position, true);
    if shade.x == 0.0 || shade.z == 0.0 {
        let unlit = vec4(mix(DUSK, dusk, shade.z), 1.0);
        return Lit(depth, main_pass_post_lighting_processing(p, unlit));
    }
    let colour = textureLoad(colours, xy, 0);
    p.material.base_color = vec4(colour.rgb, 1.0);
    p.world_normal = prepass_normal(at, 0u);
    p.material.perceptual_roughness = colour.a;
    p.diffuse_occlusion = vec3(textureLoad(detail, xy, 0).r);
    p.N = normalize(textureLoad(normals, xy, 0).xyz * 2.0 - 1.0);
    var contact = 1.0;
@if(SCREEN_SPACE_AMBIENT_OCCLUSION) {
    let ao = textureLoad(screen_space_ambient_occlusion_texture, xy, 0i).r;
    contact = ground_contact(ao);
    // The cached scan knows the soil's pores but not who is standing
    // on it. Apply contact at relight time; never bake a passing shadow.
    p.diffuse_occlusion = min(p.diffuse_occlusion, vec3<f32>(ao));
    let roughness = perceptualRoughnessToRoughness(p.material.perceptual_roughness);
    let nv = max(dot(p.world_normal, p.V), 0.0001);
    p.specular_occlusion = saturate(pow(nv + ao, exp2(-16.0 * roughness - 1.0)) - 1.0 + ao);
}
    p.material.metallic = 0.0;
    let direct = apply_pbr_lighting(p);
    var shown = memory_light(direct.rgb, shade.w);
    if shade.y > 0.0 {
        shown = mix(shown, airlight(direct.rgb * contact, world, terrain.landscape.w), shade.y);
    }
    let rgb = mix(DUSK, mix(dusk, shown, shade.x), shade.z);
    return Lit(depth, main_pass_post_lighting_processing(p, vec4(rgb, direct.a)));
}
