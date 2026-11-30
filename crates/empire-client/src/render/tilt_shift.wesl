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

const TAPS: u32 = 24u;
const GOLDEN_ANGLE: f32 = 2.39996323;

@fragment
fn fragment(in: FullscreenVertexOutput) -> @location(0) vec4<f32> {
    let centre = textureSample(screen_texture, texture_sampler, in.uv);
    let distance = max(abs(in.uv.y - settings.center) - settings.band, 0.0);
    let amount = smoothstep(0.0, 1.0, distance / max(settings.falloff, 0.0001));
    if amount <= 0.001 {
        return centre;
    }
    let texel = 1.0 / vec2<f32>(textureDimensions(screen_texture));
    let radius = amount * settings.max_radius;
    // Golden-angle disc: even coverage from few taps, no visible ring pattern.
    var sum = centre.rgb;
    var weight = 1.0;
    for (var i = 1u; i < TAPS; i++) {
        let r = sqrt(f32(i) / f32(TAPS)) * radius;
        let a = f32(i) * GOLDEN_ANGLE;
        let offset = vec2<f32>(cos(a), sin(a)) * r * texel;
        sum += textureSample(screen_texture, texture_sampler, in.uv + offset).rgb;
        weight += 1.0;
    }
    return vec4<f32>(sum / weight, centre.a);
}
