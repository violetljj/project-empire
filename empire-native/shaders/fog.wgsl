@group(0) @binding(2) var fog_field: texture_2d_array<f32>;
@group(0) @binding(3) var fog_sampler: sampler;

// Ported from 7ff0871's fog-shader.ts. Positions and radii are in logical map tiles.
fn fog_hash(p: vec2<f32>) -> f32 {
    var q = fract(p.xyx * vec3f(.1031, .11369, .13787));
    q += vec3f(dot(q, q.yzx + 19.19));
    return fract((q.x + q.y) * q.z);
}
fn fog_noise(p: vec2<f32>) -> f32 {
    let i = floor(p);
    var f = fract(p);
    f = f * f * f * (f * (f * 6. - 15.) + 10.);
    return mix(mix(fog_hash(i), fog_hash(i + vec2f(1., 0.)), f.x),
               mix(fog_hash(i + vec2f(0., 1.)), fog_hash(i + 1.), f.x), f.y);
}
fn fog_phase(seconds: f32) -> f32 {
    if globals.sunlight.w > 0.5 { return 0.; }
    return clamp(seconds * 5., 0., f32(u32(globals.sun_dir.w) - 1u));
}
fn fog_cell(p: vec2<f32>, layer: i32) -> vec4<f32> {
    let dims = vec2i(textureDimensions(fog_field));
    let cell = clamp(vec2i(floor(p)), vec2i(0), dims - 1);
    return textureLoad(fog_field, cell, layer, 0);
}
// Historical scenery-fog.ts drops uncovered parts of models (the ground remains opaque).
fn fog_unexplored(world: vec3<f32>, seconds: f32) -> bool {
    if u32(globals.sun_dir.w) == 1u { return false; }
    return fog_cell(world.xz, i32(fog_phase(seconds))).g < .1;
}
fn fog_tap(uv: vec2<f32>, layer: i32, next: i32, amount: f32) -> vec2<f32> {
    let current = textureSampleLevel(fog_field, fog_sampler, uv, layer, 0.).ba;
    let following = textureSampleLevel(fog_field, fog_sampler, uv, next, 0.).ba;
    return mix(current, following, amount);
}
fn fog_grade_visibility(world: vec3<f32>, seconds: f32) -> f32 {
    if u32(globals.sun_dir.w) == 1u { return 1.; }
    let uv = world.xz / vec2f(textureDimensions(fog_field));
    if any(uv < vec2f(0.)) || any(uv >= vec2f(1.)) { return 0.; }
    let phase = fog_phase(seconds);
    let layer = i32(floor(phase));
    let next = min(layer + 1, i32(u32(globals.sun_dir.w)) - 1);
    let ba = fog_tap(uv, layer, next, fract(phase));
    return smoothstep(.14, .88, ba.x) * smoothstep(.16, .58, ba.y);
}
// The recorded Three.js composer first renders fog into its linear HDR beauty target.
fn apply_fog(world: vec3<f32>, pigment: vec3<f32>, seconds: f32) -> vec3<f32> {
    if u32(globals.sun_dir.w) == 1u { return pigment; }
    let phase = fog_phase(seconds);
    let layer = i32(floor(phase));
    let next = min(layer + 1, i32(u32(globals.sun_dir.w)) - 1);
    let amount = fract(phase);
    let p = world.xz;
    let a = fog_cell(p, layer);
    let b = fog_cell(p, next);
    if min(a.r, b.r) > .99 { return pigment; }
    let drift = vec2f(.032, .018) * seconds;
    let cloud = .65 * fog_noise(p * .14 + drift) + .35 * fog_noise(p * .34 - drift * 1.3 + 3.7);
    let ink_rgb = mix(vec3f(.048,.062,.106), vec3f(.102,.125,.192), smoothstep(.20,.80,cloud));
    let ink = ink_rgb * (.17 + .37 * ink_rgb);
    if max(a.g, b.g) < .1 { return ink; }

    let tile = 1. / vec2f(textureDimensions(fog_field));
    let uv = p * tile;
    let dx = vec2f(tile.x, 0.);
    let dz = vec2f(0., tile.y);
    var ba = fog_tap(uv, layer, next, amount) * .24;
    for (var sign = -1.; sign <= 1.; sign += 2.) {
        ba += .095 * (fog_tap(uv + sign*.85*dx, layer, next, amount) + fog_tap(uv + sign*.85*dz, layer, next, amount));
        ba += .060 * (fog_tap(uv + sign*.85*.7071*(dx+dz), layer, next, amount) + fog_tap(uv + sign*.85*.7071*(dx-dz), layer, next, amount));
        ba += .035 * (fog_tap(uv + sign*1.65*dx, layer, next, amount) + fog_tap(uv + sign*1.65*dz, layer, next, amount));
    }
    let known = smoothstep(1.05, 3.05 + (cloud - .5)*.42, ba.y * 5.);
    let lit = smoothstep(.10, .90, ba.x);
    let luma = dot(pigment, vec3f(.299,.587,.114));
    let dusk_rgb = mix(vec3f(.122,.146,.215), vec3f(.44,.468,.545), sqrt(clamp(luma,0.,1.)));
    let dusk = dusk_rgb * (.17 + .37 * dusk_rgb);
    let desaturated = clamp(mix(vec3f(luma), pigment, .44), vec3f(0.), vec3f(1.));
    let memory = mix(dusk, .72 * desaturated, .36);
    return mix(ink, mix(memory, pigment, lit), known);
}
