import package::daylight::folded_leaf;
import bevy_pbr::{
    prepass::io::VertexOutput,
    render::{mesh_bindings::mesh, mesh_types::MESH_FLAGS_SHADOW_RECEIVER_BIT,
        mesh_view_bindings::view, pbr_bindings, pbr_types::STANDARD_MATERIAL_FLAGS_EMISSIVE_TEXTURE_BIT},
};

struct Surface {
    @location(0) normal: vec4<f32>,
    @location(1) colour: vec4<f32>,
    @location(2) emission: vec4<f32>,
}

@fragment
fn fragment(in: VertexOutput) -> Surface {
    let m = pbr_bindings::material;
    let uv = (m.uv_transform * vec3(in.uv, 1.0)).xy;
    let texel = textureSampleBias(pbr_bindings::base_color_texture, pbr_bindings::base_color_sampler, uv, view.mip_bias);
    if m.base_color.a * texel.a < m.alpha_cutoff { discard; }
    let rgb = in.color.rgb * m.base_color.rgb * texel.rgb;
    let receives = (mesh[in.instance_index].flags & MESH_FLAGS_SHADOW_RECEIVER_BIT) != 0u;
    var glow = m.emissive;
    if (m.flags & STANDARD_MATERIAL_FLAGS_EMISSIVE_TEXTURE_BIT) != 0u {
        glow = vec4(m.emissive.rgb * texel.rgb, m.emissive.a);
    }
    return Surface(vec4(folded_leaf(in.world_normal, texel.rgb) * 0.5 + vec3(0.5), 1.0), vec4(rgb, select(0.0, 1.0, receives)), glow);
}
