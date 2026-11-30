@group(0) @binding(0) var image: texture_2d<f32>;
@group(0) @binding(1) var filter_samp: sampler;
struct UV { @builtin(position) p: vec4<f32>, @location(0) uv: vec2<f32> };
@vertex fn vs(@builtin(vertex_index) index:u32) -> UV {
    let t=vec2<f32>(f32((index<<1u)&2u), f32(index&2u));
    return UV(vec4(t*vec2(2.,-2.)+vec2(-1.,1.),0.,1.),t);
}
@fragment fn fs(i:UV) -> @location(0) vec4<f32> {
    return textureSampleLevel(image,filter_samp,i.uv,0.);
}
