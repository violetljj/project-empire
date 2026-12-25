@group(0) @binding(0) var trees: texture_depth_2d;
@group(0) @binding(1) var tiles: texture_2d<u32>;

// One strip per tile. Integer texel boundaries, no interpolation of depth.
// Collapse empty tiles before rasterization, not after a full-map fetch.
@vertex
fn vertex(@builtin(vertex_index) corner: u32, @builtin(instance_index) index: u32)
        -> @builtin(position) vec4<f32> {
    let grid = textureDimensions(tiles, 0);
    let tile = vec2(index % grid.x, index / grid.x);
    if textureLoad(tiles, vec2<i32>(tile), 0).x == 0u {
        return vec4(0.0, 0.0, 0.0, 1.0);
    }
    let uv = vec2<f32>(tile + vec2(corner & 1u, corner >> 1u)) / vec2<f32>(grid);
    return vec4(uv * vec2(2.0, -2.0) + vec2(-1.0, 1.0), 0.0, 1.0);
}

// Shadow draws are a reverse-Z maximum. Replay the original Depth32Float
// values, with hardware depth testing against this frame's other casters.
@fragment
fn fragment(@builtin(position) position: vec4<f32>) -> @builtin(frag_depth) f32 {
    return textureLoad(trees, vec2<i32>(position.xy), 0);
}
