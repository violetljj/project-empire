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
    var sum = 0.0;
    for (var i = 0u; i < count; i++) {
        let fraction = (f32(i) + 0.5) / f32(count);
        let step_px = round(spoke * (1.15 + fraction * fraction * reach));
        let q = clamp(pixel_coordinates + vec2<i32>(step_px), vec2(0i), vec2<i32>(view.viewport.zw) - 1);
        let dz = textureLoad(preprocessed_depth, q, 0).r - pixel_depth;
        let ray = vec3(step_px.x * pitch, -step_px.y * pitch, dz);
        let len2 = dot(ray, ray);
        let cosine = (dot(ray, normal) - 0.0045) * inverseSqrt(max(len2, 0.000001));
        // Reject distant occluders (crowns above a road, spear tips
        // crossing a roof) and taper the outermost samples smoothly.
        sum += max(cosine - 0.085, 0.0) * saturate(1.0 - len2 / (radius * radius));
        spoke = vec2(-0.737369 * spoke.x - 0.675490 * spoke.y, 0.675490 * spoke.x - 0.737369 * spoke.y);
    }
    let open_sky = clamp(1.0 - 2.55 * sum / f32(count), 0.14, 1.0);
    textureStore(ambient_occlusion, pixel_coordinates, vec4(open_sky, 0.0, 0.0, 0.0));
    return;
}
