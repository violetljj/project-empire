// One vertex transform for both passes. Invariance is essential: if the
// compiler contracts one multiply-add differently, the equal test can open
// pinholes. Keep the same uncompressed attributes and bindings as Bevy.
import bevy_pbr::render::{mesh_functions, view_transformations::position_world_to_clip};
@if(PREPASS_PIPELINE)
import bevy_pbr::prepass::io::{Vertex, decompress_vertex};
@else
import bevy_pbr::render::forward_io::{Vertex, decompress_vertex};

struct LeafOutput {
    @invariant @builtin(position) position: vec4<f32>,
    @if(PREPASS_PIPELINE)
    @location(0) uv: vec2<f32>,
    @else
    @location(2) uv: vec2<f32>,
    @if(PREPASS_PIPELINE)
    @location(2) world_normal: vec3<f32>,
    @else
    @location(1) world_normal: vec3<f32>,
    @if(PREPASS_PIPELINE)
    @location(4) world_position: vec4<f32>,
    @else
    @location(0) world_position: vec4<f32>,
    @if(PREPASS_PIPELINE)
    @location(7) @interpolate(flat) instance_index: u32,
    @else
    @location(6) @interpolate(flat) instance_index: u32,
    @if(PREPASS_PIPELINE)
    @location(8) color: vec4<f32>,
    @else
    @location(5) color: vec4<f32>,
}

@vertex
fn vertex(v: Vertex) -> LeafOutput {
    let local = decompress_vertex(v, v.instance_index);
    let frame = mesh_functions::get_world_from_local(v.instance_index);
    let world = mesh_functions::mesh_position_local_to_world(frame, vec4<f32>(local.position, 1.0));
    var out: LeafOutput;
    out.position = position_world_to_clip(world.xyz);
    out.world_position = world;
    out.world_normal = mesh_functions::mesh_normal_local_to_world(local.normal, v.instance_index);
    out.uv = local.uv;
    out.instance_index = v.instance_index;
    out.color = local.color;
    return out;
}
