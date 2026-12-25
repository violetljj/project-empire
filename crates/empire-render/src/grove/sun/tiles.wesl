@group(0) @binding(0) var trees: texture_depth_2d;
@group(0) @binding(1) var tiles: texture_storage_2d<r32uint, write>;
var<workgroup> occupied: atomic<u32>;

// One workgroup per 32x32 tile. Test every depth texel, not a sample
// pattern: even one surviving needle must keep the tile in the replay.
// Workgroup memory is zero-initialized; every output tile is overwritten.
@compute @workgroup_size(8, 8, 1)
fn classify(@builtin(workgroup_id) group: vec3<u32>,
            @builtin(local_invocation_id) lane: vec3<u32>) {
    let base = group.xy * 32u + lane.xy;
    var any_tree = false;
    for (var y = 0u; y < 32u; y += 8u) {
        for (var x = 0u; x < 32u; x += 8u) {
            let depth = textureLoad(trees, vec2<i32>(base + vec2(x, y)), 0);
            any_tree = any_tree || depth != 0.0;
        }
    }
    if any_tree { atomicStore(&occupied, 1u); }
    workgroupBarrier();
    if all(lane.xy == vec2(0u)) {
        textureStore(tiles, vec2<i32>(group.xy), vec4<u32>(atomicLoad(&occupied)));
    }
}
