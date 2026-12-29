// Tilt-shift miniature (ART_DIRECTION §7): a sharp horizontal band across the battlefield, a soft blur
// towards the top and bottom edges. Screen-space because an orthographic RTS camera gives a depth of
// field nothing to work with. Runs on the HDR image before tonemapping.
import bevy_core_pipeline::fullscreen_vertex_shader::FullscreenVertexOutput;

@group(0) @binding(0) var screen_texture: texture_2d<f32>;
@group(0) @binding(1) var texture_sampler: sampler;

struct TiltShift {
    /// Screen-space centre of the sharp band (0 top, 1 bottom).
    center: f32,
    /// Half-height of the fully sharp band.
    band: f32,
    /// Distance over which the blur ramps to full strength.
    falloff: f32,
    /// Blur radius at full strength, in pixels.
    max_radius: f32,
}

@group(0) @binding(2) var<uniform> settings: TiltShift;

// Two staggered rings. Paired taps have zero centroid, so a bright
// roof edge does not move as the camera brings it through the focus band.
const APERTURE: array<vec2<f32>, 6> = array(
    vec2(0.40, 0.0), vec2(0.0, 0.40),
    vec2(0.782, 0.324), vec2(0.324, 0.782),
    vec2(-0.324, 0.782), vec2(-0.782, 0.324)
);

@fragment
fn fragment(in: FullscreenVertexOutput) -> @location(0) vec4<f32> {
    let centre = textureSampleLevel(screen_texture, texture_sampler, in.uv, 0.0);
    let height = abs(in.uv.y - settings.center);
    // Slight field curvature near the corners. The whole central
    // battlefield remains sharp, even right against a side of the view.
    let side = in.uv.x * 2.0 - 1.0;
    let distance = max(height - settings.band, 0.0) * (1.0 + 0.43 * side * side);
    let amount = smoothstep(0.0, max(settings.falloff, 0.0001), distance);
    if amount <= 0.001 {
        return centre;
    }
    let texel = 1.0 / vec2<f32>(textureDimensions(screen_texture));
    let radius = amount * settings.max_radius;
    var sum = centre.rgb;
    for (var i = 0u; i < 6u; i++) {
        let offset = APERTURE[i] * radius * texel;
        sum += textureSampleLevel(screen_texture, texture_sampler, in.uv + offset, 0.0).rgb
             + textureSampleLevel(screen_texture, texture_sampler, in.uv - offset, 0.0).rgb;
    }
    return vec4<f32>(sum * (1.0 / 13.0), centre.a);
}
