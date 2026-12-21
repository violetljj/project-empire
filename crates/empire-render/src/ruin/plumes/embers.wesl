// UV0 is the signed stamp square. UV1 selects soot/dust, flame or spark,
// plus the advection phase. Time never advances here while the game is paused.
import bevy_pbr::render::{
    forward_io::{VertexOutput, FragmentOutput},
    mesh_view_bindings::view,
};

@group(constants::MATERIAL_BIND_GROUP) @binding(120) var fog_map: texture_2d<f32>;
@group(constants::MATERIAL_BIND_GROUP) @binding(121) var fog_sampler: sampler;
@group(constants::MATERIAL_BIND_GROUP) @binding(122) var weather: texture_2d<f32>;
@group(constants::MATERIAL_BIND_GROUP) @binding(123) var breeze: sampler;

fn gust(p: vec2<f32>) -> f32 {
    return textureSampleLevel(weather, breeze, p, 0.0).r - 0.5;
}

fn smoke(p: vec2<f32>, t: f32, tint: vec3<f32>) -> vec4<f32> {
    // A cool underside and a thin lit edge turned to the afternoon sun.
    // Curl a second octave through the first rather than moving a whole sprite.
    let q = 0.41 * p + vec2<f32>(0.31, -0.19) * t;
    let fold = gust(q);
    let thread = gust(2.13 * q + vec2<f32>(fold, -0.23 * t));
    let eddy = 0.79 * fold + 0.37 * thread;
    let d = 1.0 - dot(p, p);
    let opacity = smoothstep(-0.06, 0.97, d + 1.19 * eddy) * smoothstep(0.0, 0.38, d);
    let side = dot(p, vec2<f32>(0.29, 0.44));
    let daylight = clamp(1.17 - 39.0 * view.exposure, 0.42, 1.0);
    let light = max(0.26, 0.84 + side + 1.22 * eddy);
    return vec4<f32>(tint * light * daylight, opacity * (0.81 + 0.35 * thread));
}

// Seven depth-tested samples through a common, advected volume. Viewed
// obliquely, a surviving timber can divide the fire into separate tongues.
// Tint the thin combustion front orange; only a few folds reach yellow.
fn flame(p: vec2<f32>, t: f32, section: vec2<f32>) -> vec4<f32> {
    let z = section.x * 2.0 - 1.0;
    let h = (p.y + 0.53) * 0.69;
    let speed = t * 0.81;
    let flow = vec2<f32>(p.x * 0.38 + 0.16 * z, h * 0.92 - speed);
    let vortex = gust(flow + vec2<f32>(0.07 * t, 0.17 * z));
    let fold = gust(vec2<f32>(0.28 * z + 0.126 * t, 1.47 * h - speed) + 0.32 * vortex);
    let curl = (0.57 + 0.75 * h) * (vortex + 0.54 * fold);
    let q = vec2<f32>(p.x + curl, z + 0.69 * fold);
    let wrinkles = gust(vec2<f32>(q.x * 0.83 + q.y * 0.23, h * 1.44 - speed * 1.39));
    let fine = gust(vec2<f32>(q.y + 1.82 * q.x, 2.08 * h - 1.63 * speed) + 0.39 * wrinkles);
    let grit = 0.51 * wrinkles + 0.24 * fine;
    let radial = length(q * vec2<f32>(1.07, 0.64));
    let jet = 0.46 + 0.15 * section.y - 0.67 * h - radial + grit + 0.29 * vortex;
    let foot = smoothstep(-0.21, 0.095, h + 0.19 * wrinkles + 0.08 * fold);
    let burn = smoothstep(-0.055, 0.13, jet) * foot;
    let skin = 1.0 - smoothstep(0.018, 0.245, abs(jet - 0.115));
    let hot = smoothstep(0.29, 0.60, jet - 0.42 * h + grit);
    let rim = vec3<f32>(1.19, 0.047, 0.002);
    let tongues = mix(rim, vec3<f32>(3.28, 0.48, 0.016), 0.62 * skin + 0.24 * burn);
    let colour = mix(tongues, vec3<f32>(5.7, 1.72, 0.12), hot);
    let fade = smoothstep(0.0, 0.22, 1.0 - max(abs(p.x), abs(p.y)));
    let corona = 0.044 * foot * (1.0 - smoothstep(0.0, 0.52, abs(jet)));
    return vec4<f32>(colour, (corona + burn * (0.28 + 0.42 * skin)) * fade);
}

@fragment
fn fragment(in: VertexOutput) -> FragmentOutput {
    let span = vec2<f32>(textureDimensions(fog_map, 0));
    let sight = textureSampleLevel(fog_map, fog_sampler, in.world_position.xz / span, 0.0).g;
    let p = in.uv;
    var stamp: vec4<f32>;
    if in.uv_b.x < 0.5 {
        stamp = smoke(p, in.uv_b.y, in.color.rgb);
    } else if in.uv_b.x < 1.5 {
        stamp = flame(p, in.uv_b.y, in.color.rg);
    } else {
        stamp = vec4<f32>(in.color.rgb * 4.5, 1.0 - smoothstep(0.06, 1.0, dot(p, p)));
    }
    var out: FragmentOutput;
    out.color = vec4<f32>(stamp.rgb, min(1.0, stamp.a * in.color.a * smoothstep(0.08, 0.91, sight)));
    return out;
}
