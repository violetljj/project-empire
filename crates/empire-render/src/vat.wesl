// VAT lighting pass. Sampling and articulation are shared with the prepass.
import bevy_pbr::render::{
    mesh_functions,
    forward_io::VertexOutput,
    mesh_view_bindings::globals,
    view_transformations::position_world_to_clip,
};
import package::vat::pose::{Vertex, sample_pose};
@if(VERTEX_TANGENTS)
import package::vat::pose::pose_tangent;
@if(VERTEX_COLORS)
import package::vat::pose::{team_colour, vat};

@vertex
fn vertex(vertex: Vertex) -> VertexOutput {
    var out: VertexOutput;
    let tag = mesh_functions::get_tag(vertex.instance_index);
    let pose = sample_pose(vertex, tag, globals.time, 0.0);
    let world_from_local = mesh_functions::get_world_from_local(vertex.instance_index);
    out.world_position = mesh_functions::mesh_position_local_to_world(world_from_local, vec4<f32>(pose.position, 1.0));
    out.position = position_world_to_clip(out.world_position.xyz);
    out.world_normal = mesh_functions::mesh_normal_local_to_world(pose.normal, vertex.instance_index);
@if(VERTEX_UVS_A)
    out.uv = vertex.uv;
@if(VERTEX_UVS_B)
    out.uv_b = vertex.uv_b;
@if(VERTEX_TANGENTS)
    out.world_tangent = mesh_functions::mesh_tangent_local_to_world(
        world_from_local, pose_tangent(vertex, pose.normal), vertex.instance_index);
@if(VERTEX_TANGENTS && EMPIRE_FORM) {
    // Tangent handedness is a sign. Use the spare magnitude for local
    // contact shading and restore that sign before material evaluation.
    let cover = f32(vertex.form.w >> 16u) / 65535.0;
    out.world_tangent.w *= 1.0 + cover;
}
@if(VERTEX_COLORS) {
    out.color = team_colour(vertex, tag);
    // Living atlases only need one scalar (negative for a seat dye,
    // positive for a civilian panel). Reuse GBA for continuous bind-space
    // tailoring, including across UV splits. Do not change prepass alpha.
    @if(VERTEX_OUTPUT_INSTANCE_INDEX && VERTEX_UVS_A) {
        if vat.waist > 0.0 || vat.guard_atlas != 0u {
            let mask = select(out.color.r - 1.0, -1.0, vertex.color.r > 0.5);
            out.color = vec4<f32>(mask, vertex.position);
            if vertex.color.r < 0.0 {
                let packed = u32(-1.0 - vertex.color.r);
                let tint = vec3<f32>(vec3<u32>(packed >> 16u, (packed >> 8u) & 255u, packed & 255u)) / 255.0;
                out.color = vec4<f32>(3.0, pow(tint, vec3<f32>(2.2)));
                out.uv = vec2<f32>(0.5);
            }
        }
    }
    // On unmasked boat triangles the colour varying is free. Pass rest
    // coordinates there without adding another interpolator to every unit.
    if vat.hull.x > 0.0 && vertex.color.r < 0.5 {
        out.color = vec4<f32>(vertex.position, 0.0);
    }
    @if(VERTEX_UVS_A && VERTEX_OUTPUT_INSTANCE_INDEX) {
        // Both sides of a sail use the same continuous panel coordinates,
        // including at the boundary between linen and the naval stripe.
        let cut = vertex.gait_mask;
        if vat.wind != 0.0 && cut.x == 238u {
            out.color = vec4<f32>(vec3<f32>(cut.yzw) / 255.0, select(-3.0, -4.0, vertex.color.r > 0.5));
        } else if vat.wind != 0.0 && cut.x >= 239u && cut.x <= 250u {
            out.color = vec4<f32>(vec2<f32>(cut.yz) / 255.0, f32(cut.x),
                                  select(-1.0, -2.0, vertex.color.r > 0.5));
        }
    }
}
@if(VERTEX_OUTPUT_INSTANCE_INDEX)
    out.instance_index = vertex.instance_index;
@if(VISIBILITY_RANGE_DITHER)
    out.visibility_range_dither = mesh_functions::get_visibility_range_dither_level(
        vertex.instance_index, world_from_local[3]);
    return out;
}
