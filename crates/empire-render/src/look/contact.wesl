// Parallel rays, so the footprint depends on zoom, not on distance
// from the eye. Read exact texel centres; interpolated depth across a
// silhouette would invent a wall all the way to the background.
if view.clip_from_view[3][3] == 1.0 {
    let dims = vec2<f32>(textureDimensions(normals));
    let normal = load_normal_view_space((vec2<f32>(pixel_coordinates) + 0.5 + view.viewport.xy) / dims);
    let pitch = 2.0 * view.view_from_clip[1][1] / view.viewport.w;
    let radius = max(0.001, settings.radius);
    let reach = clamp(radius * 0.66 / pitch, 3.0, 48.0);
    let count = u32(2.0 * slice_count * samples_per_slice_side);
    let phase = load_noise(pixel_coordinates).x * 1.57079633;
    var spoke = vec2(cos(phase), sin(phase));
    let last = vec2<i32>(view.viewport.zw) - 1;
    var sum = 0.0;
    // Two sides per slice guarantee an even count. Issue two independent
    // texel reads together; keep the spiral and the order of accumulation.
    for (var i = 0u; i < count; i += 2u) {
        let fraction = (vec2<f32>(f32(i)) + vec2(0.5, 1.5)) / f32(count);
        let reach_px = 1.15 + fraction * fraction * reach;
        let a = round(spoke * reach_px.x);
        spoke = vec2(-0.737369 * spoke.x - 0.675490 * spoke.y, 0.675490 * spoke.x - 0.737369 * spoke.y);
        let b = round(spoke * reach_px.y);
        spoke = vec2(-0.737369 * spoke.x - 0.675490 * spoke.y, 0.675490 * spoke.x - 0.737369 * spoke.y);
        let qa = clamp(pixel_coordinates + vec2<i32>(a), vec2(0i), last);
        let qb = clamp(pixel_coordinates + vec2<i32>(b), vec2(0i), last);
        let za = textureLoad(preprocessed_depth, qa, 0).r - pixel_depth;
        let zb = textureLoad(preprocessed_depth, qb, 0).r - pixel_depth;
        let ra = vec3(a.x * pitch, -a.y * pitch, za);
        let rb = vec3(b.x * pitch, -b.y * pitch, zb);
        let len2 = vec2(dot(ra, ra), dot(rb, rb));
        let cosine = (vec2(dot(ra, normal), dot(rb, normal)) - 0.0045) * inverseSqrt(max(len2, vec2(0.000001)));
        let weight = max(cosine - 0.085, vec2(0.0)) * saturate(1.0 - len2 / (radius * radius));
        sum += weight.x;
        sum += weight.y;
    }
    let open_sky = clamp(1.0 - 2.55 * sum / f32(count), 0.14, 1.0);
    textureStore(ambient_occlusion, pixel_coordinates, vec4(open_sky, 0.0, 0.0, 0.0));
    return;
}
