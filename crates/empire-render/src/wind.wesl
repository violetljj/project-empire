// Wind on reeds, tall grass and shrubs (TASK-258): main-pass vertex stage. `TEXCOORD_1.u` weights the sway,
// 0 at the root and 1 at the tip. Gusts roll across the field as a travelling wave, so a drift of grass
// bends in a visible band rather than in unison. Keep `sway` in step with wind_prepass.wesl, or shadows and
// depth drift off the swaying mesh. The fragment stage is the scenery fog (fog_scene.wesl).
import package::canopy::roots::plant;
import bevy_pbr::render::{
    mesh_functions,
    forward_io::{Vertex, VertexOutput, decompress_vertex},
    mesh_view_bindings::globals,
    view_transformations::position_world_to_clip,
};

const WIND_DIR: vec2<f32> = vec2<f32>(0.8, 0.6);

// World-space offset of a vertex with sway weight `w` on an instance at `origin` whose height scale is `tall`.
fn sway(w: f32, origin: vec3<f32>, tall: f32, t: f32) -> vec3<f32> {
    let along = dot(origin.xz, WIND_DIR);
    let gust = 0.5 + 0.5 * sin(t * 1.1 - along * 0.32);
    let flutter = sin(t * 3.7 + origin.x * 1.7 + origin.z * 2.3) * 0.35;
    let bend = w * w * tall * 0.11;
    let push = bend * (0.25 + 0.75 * gust + flutter * 0.4);
    let across = bend * flutter * 0.3;
    return vec3<f32>(WIND_DIR.x * push - WIND_DIR.y * across, -abs(push) * 0.35, WIND_DIR.y * push + WIND_DIR.x * across);
}

// Upright blades and fronds facing away from the sun would light as dark slivers; foliage reads as a
// mass, so its normals lean toward the sky.
fn foliage_normal(n: vec3<f32>) -> vec3<f32> {
    return normalize(mix(n, vec3<f32>(0.0, 1.0, 0.0), 0.55));
}

@vertex
fn vertex(vertex_in: Vertex) -> VertexOutput {
    var out: VertexOutput;
    let vertex = decompress_vertex(vertex_in, vertex_in.instance_index);
    let world_from_local = mesh_functions::get_world_from_local(vertex_in.instance_index);

    var world = mesh_functions::mesh_position_local_to_world(world_from_local, vec4<f32>(vertex.position, 1.0));
@if(VERTEX_UVS_B)
    world = world + vec4<f32>(sway(vertex.uv_b.x, world_from_local[3].xyz, length(world_from_local[1].xyz), globals.time), 0.0);
@if(!VERTEX_UVS_B)
    world = plant(world, world_from_local[3].xyz, vertex.position.y, mesh_functions::get_tag(vertex_in.instance_index));
    out.world_position = world;
    out.position = position_world_to_clip(world.xyz);

@if(VERTEX_NORMALS) {
    out.world_normal = mesh_functions::mesh_normal_local_to_world(vertex.normal, vertex_in.instance_index);
@if(VERTEX_UVS_B)
    out.world_normal = foliage_normal(out.world_normal);
}
@if(VERTEX_UVS_A)
    out.uv = vertex.uv;
@if(VERTEX_UVS_A && !VERTEX_UVS_B) {
    // Pay out bark along a descending bank instead of stretching a few
    // texels at the foot into a smooth patch. UV0 runs down the stem.
    let standing_y = world_from_local[3].y + world_from_local[1].y * vertex.position.y;
    out.uv.y += 0.82 * (standing_y - world.y);
}
@if(VERTEX_UVS_B)
    out.uv_b = vertex.uv_b;
@if(VERTEX_TANGENTS)
    out.world_tangent = mesh_functions::mesh_tangent_local_to_world(world_from_local, vertex.tangent, vertex_in.instance_index);
@if(VERTEX_COLORS)
    out.color = vertex.color;
@if(VERTEX_OUTPUT_INSTANCE_INDEX)
    out.instance_index = vertex_in.instance_index;
@if(VISIBILITY_RANGE_DITHER)
    out.visibility_range_dither = mesh_functions::get_visibility_range_dither_level(vertex_in.instance_index, world_from_local[3]);
    return out;
}
