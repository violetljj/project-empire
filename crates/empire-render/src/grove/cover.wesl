@group(0) @binding(0) var z: texture_depth_2d;
@group(0) @binding(1) var normals: texture_2d<f32>;
struct Coverage {
    @builtin(frag_depth) depth: f32,
    @if(!EMPIRE_Z_ONLY)
    @location(0) normal: vec4<f32>,
}
@fragment
fn fragment(@builtin(position) at: vec4<f32>) -> Coverage {
    let xy = vec2<i32>(at.xy);
    let d = textureLoad(z, xy, 0);
    if d == 0.0 { discard; }
    @if(EMPIRE_Z_ONLY)
    return Coverage(d);
    @else
    return Coverage(d, textureLoad(normals, xy, 0));
}
