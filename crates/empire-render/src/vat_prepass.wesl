// Follow the same pose for depth, shadows, normals and motion vectors.
import bevy_pbr::{
    render::{mesh_functions, view_transformations::position_world_to_clip},
    prepass::io::VertexOutput,
};
import bevy_render::globals::Globals;
import package::vat::pose::{Vertex, sample_pose};
@if(VERTEX_TANGENTS)
import package::vat::pose::pose_tangent;
@if(VERTEX_COLORS && !EMPIRE_SHADOW)
import package::vat::pose::team_colour;

// The prepass view bind group carries the globals at binding 1 (the main pass has them at 11).
@group(0) @binding(1) var<uniform> globals: Globals;

@vertex
fn vertex(vertex: Vertex) -> VertexOutput {
    var out: VertexOutput;
    let tag = mesh_functions::get_tag(vertex.instance_index);
    let pose = sample_pose(vertex, tag, globals.time, 0.0);
    let world_from_local = mesh_functions::get_world_from_local(vertex.instance_index);
    out.world_position = mesh_functions::mesh_position_local_to_world(world_from_local, vec4<f32>(pose.position, 1.0));
    out.position = position_world_to_clip(out.world_position.xyz);
@if(UNCLIPPED_DEPTH_ORTHO_EMULATION) {
    out.unclipped_depth = out.position.z;
    out.position.z = min(out.position.z, 1.0);
}
@if(VERTEX_UVS_A)
    out.uv = vertex.uv;
@if(VERTEX_UVS_B)
    out.uv_b = vertex.uv_b;
@if(NORMAL_PREPASS_OR_DEFERRED_PREPASS)
    out.world_normal = mesh_functions::mesh_normal_local_to_world(pose.normal, vertex.instance_index);
@if(MOTION_VECTOR_PREPASS) {
    let prev_pose = sample_pose(vertex, tag, globals.time, globals.delta_time);
    let prev_model = mesh_functions::get_previous_world_from_local(vertex.instance_index);
    out.previous_world_position = mesh_functions::mesh_position_local_to_world(prev_model, vec4<f32>(prev_pose.position, 1.0));
}
@if(VERTEX_TANGENTS)
    out.world_tangent = mesh_functions::mesh_tangent_local_to_world(
        world_from_local, pose_tangent(vertex, pose.normal), vertex.instance_index);
// team_colour always returns alpha one. Preserve texture cutouts via UVs.
@if(VERTEX_COLORS && EMPIRE_SHADOW)
    out.color = vec4<f32>(1.0);
@if(VERTEX_COLORS && !EMPIRE_SHADOW)
    out.color = team_colour(vertex, tag);
@if(VERTEX_OUTPUT_INSTANCE_INDEX)
    out.instance_index = vertex.instance_index;
@if(VISIBILITY_RANGE_DITHER)
    out.visibility_range_dither = mesh_functions::get_visibility_range_dither_level(
        vertex.instance_index, world_from_local[3]);
    return out;
}
