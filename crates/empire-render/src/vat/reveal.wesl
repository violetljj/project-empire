// The occupied pixels belong to the same VAT pose, including a stagger,
// carry or pivot. No proxy cylinders, no roof cutout and no extra shadow.
import package::vat::pose::{Vertex, sample_pose, vat};
import bevy_pbr::render::{
    mesh_functions, mesh_view_bindings::{globals, view},
    view_transformations::{position_world_to_clip, position_ndc_to_world, frag_coord_to_ndc},
};
@if(DEPTH_PREPASS)
import bevy_pbr::prepass::utils::prepass_depth;

struct Ink {
    @builtin(position) position: vec4<f32>,
    @location(0) world: vec3<f32>,
    @location(1) normal: vec3<f32>,
    @location(2) dye: vec3<f32>,
}

@vertex
fn vertex(v: Vertex) -> Ink {
    let id = v.instance_index;
    let tag = mesh_functions::get_tag(id);
    let pose = sample_pose(v, tag, globals.time, 0.0);
    let matrix = mesh_functions::get_world_from_local(id);
    var out: Ink;
    out.world = mesh_functions::mesh_position_local_to_world(matrix, vec4<f32>(pose.position, 1.0)).xyz;
    out.position = position_world_to_clip(out.world);
    out.normal = mesh_functions::mesh_normal_local_to_world(pose.normal, id);
    out.dye = vat.teams[(tag >> 3u) & 7u].rgb;
    return out;
}

@fragment
fn fragment(in: Ink) -> @location(0) vec4<f32> {
    // Reverse Z has already rejected exposed surfaces. Ignore an arm in
    // front of the chest, or the back of a shield against the sword belt.
    var coverage = 0.0;
@if(DEPTH_PREPASS) {
    let near_z = prepass_depth(in.position, 0u);
    let front = position_ndc_to_world(frag_coord_to_ndc(vec4<f32>(in.position.xy, near_z, 1.0)));
    let gap = dot(front - in.world, view.world_from_view[2].xyz);
    coverage = smoothstep(0.46, 0.84, gap);
}
    let side = 1.0 - saturate(abs(dot(normalize(in.normal), view.world_from_view[2].xyz)));
    let rim = smoothstep(0.37, 0.88, side);
    let silk = in.dye * 1.72 + vec3<f32>(0.07, 0.08, 0.11);
    let colour = mix(silk, vec3<f32>(1.57, 1.40, 1.01), rim * 0.86);
    return vec4<f32>(colour, coverage * (0.39 + 0.30 * rim));
}
