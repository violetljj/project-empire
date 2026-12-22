// The canopy relight pass inherits the leaf pipeline's Equal depth test.
// Cover and relight fetch the same depth texel; keep their rasterisation invariant too.
@vertex
fn vertex(@builtin(vertex_index) index: u32) -> @invariant @builtin(position) vec4<f32> {
    let uv = vec2<f32>(f32((index << 1u) & 2u), f32(index & 2u));
    return vec4<f32>(uv * 2.0 - 1.0, 0.0, 1.0);
}
