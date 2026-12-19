// The coordinates are in the rest frame of each plank, not a world-space
// projection. Oars keep their grain through the stroke; the heel mark and
// painted wale do not slide when the hull rolls. Distances in tiles.
struct Planking {
    albedo: vec3<f32>,
    wear: f32,
    wet: f32,
    brass: f32,
}

fn stripe(offset: f32, half_width: f32, pixel: f32) -> f32 {
    let blur = max(0.001, pixel * 0.62);
    return 1.0 - smoothstep(half_width - blur, half_width + blur, abs(offset));
}

fn careen(p: vec3<f32>, pixel: vec3<f32>, face: f32, hull: vec2<f32>,
          base: vec3<f32>, metal: f32, ao: f32) -> Planking {
    let half_length = hull.x;
    let deck = hull.y;
    // Relative red-green separation in linear light: linen ~0.15, weathered
    // oak ~0.33, planed wood ~0.42. The linen is yellow too: a blue-channel
    // key alone would paint deck seams across the steersman's awning.
    let rust = (base.r - base.g) / max(base.r, 0.001);
    let wood = smoothstep(0.19, 0.30, rust) * (1.0 - smoothstep(0.50, 0.64, rust));
    let oil = wood * (1.0 - smoothstep(0.22, 0.48, metal));
    let end = min(1.0, abs(p.z) / half_length);
    let sheer = end * end * deck * 0.29;
    let broadside = (1.0 - smoothstep(0.34, 0.88, abs(face)))
        * smoothstep(0.06, 0.17, abs(p.x) / half_length + end * end * 0.14);
    let height = p.y - sheer;
    let wet = (1.0 - smoothstep(0.004, 0.077, p.y)) * (1.0 - smoothstep(0.48, 0.94, face));
    let tread = smoothstep(0.60, 0.95, face);
    let pitch = smoothstep(-0.008, 0.022, height - 0.61 * deck) * broadside;
    let trim = stripe(height - deck * 0.71, 0.013, pixel.y + pixel.z * 0.11)
        * broadside * (1.0 - smoothstep(0.035, 0.12, pixel.y));
    let seam = abs(fract(p.x * 8.0 + 0.5) - 0.5) * 0.125;
    let caulk = stripe(seam, 0.0032, pixel.x) * tread
        * (1.0 - smoothstep(1.45 * deck, 1.95 * deck, height))
        * (1.0 - smoothstep(0.014, 0.054, pixel.x));
    // Sun-bleached deck over a darker band of tarred, water-worn planks.
    let dry = mix(vec3<f32>(0.41, 0.31, 0.29), vec3<f32>(0.74, 0.61, 0.51), tread);
    let stain = mix(dry, vec3<f32>(0.29, 0.205, 0.185), pitch * 0.71);
    let timber = base * stain * (0.69 + ao * 0.38) * (1.0 - caulk * 0.64);
    let tar = mix(timber, timber * vec3<f32>(0.32, 0.45, 0.55), wet);
    let rubbing = vec3<f32>(0.45, 0.222, 0.061) * (0.69 + 1.74 * base.r);
    return Planking(mix(base, mix(tar, rubbing, trim), oil), oil, wet * oil, trim * oil);
}
