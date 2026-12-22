import package::finish::fleck;
// Shared by terrain, water, foliage, structures and the heraldic strokes.
// Match the clear colour exactly where the micro-landscape ends. The actual
// unit pass is independent: a soldier at a map edge stays fully legible.
import bevy_pbr::render::mesh_view_bindings::view;

const DUSK: vec3<f32> = vec3<f32>(0.009, 0.014, 0.021);

// x explored, y visible, z physical edge, w light on remembered terrain. The low rolling disturbance goes
// to zero on either plateau; it never shifts a line of sight by a whole tile.
fn veil(field: vec2<f32>, xz: vec2<f32>, span: vec2<f32>) -> vec4<f32> {
    let shoulder = field * (vec2<f32>(1.0) - field);
    var soft = field;
    if shoulder.x + shoulder.y > 0.001 {
        let drift = 0.22 * sin(dot(xz, vec2<f32>(0.93, 1.24)))
                  + 0.16 * sin(dot(xz, vec2<f32>(-1.61, 0.71)));
        soft += shoulder * drift;
    }
    let known = smoothstep(0.025, 0.985, soft.x);
    let seen = smoothstep(0.01, 0.99, soft.y);
    let margin = min(xz, span - xz);
    let distance_in = min(margin.x, margin.y);
    let edge = smoothstep(0.0, mix(3.65, 0.68, seen), distance_in);
    // Keep a broad, cooler penumbra *inside* the miniature. Never dim
    // the playable part of a map merely because a unit nears the edge.
    let ambient = mix(0.61, 1.0, smoothstep(0.3, 17.0, distance_in));
    return vec4<f32>(known, seen, edge, ambient);
}

// Compress the contrast of remembered roofs and pale roads in linear light.
// A cool floor keeps dark woods legible; neither curve touches live sight.
fn memory_light(lit: vec3<f32>, ambient: f32) -> vec3<f32> {
    let grey = vec3<f32>(dot(lit, vec3<f32>(0.2126, 0.7152, 0.0722)));
    let muted = mix(grey, lit, 0.24);
    let shadow = vec3<f32>(0.005, 0.008, 0.012)
               + muted * vec3<f32>(0.147, 0.215, 0.306) / (vec3<f32>(1.0) + 0.62 * grey);
    return mix(DUSK, shadow, ambient);
}

// A bank of cold mist outside the surveyed world. Project every fragment
// along the orthographic viewing ray onto the same plane: trunks, water
// and ground must not cut silhouettes out of the clouds. No albedo, height
// relief, live units or shadows are sampled to colour the unknown.
fn overcast(world: vec3<f32>, span: vec2<f32>, known: f32,
            chart: texture_2d<f32>, chart_sampler: sampler) -> vec3<f32> {
    if known >= 1.0 { return DUSK; }
    let axis = view.world_from_view[2].xyz;
    let at = world.xz - axis.xz * (world.y / max(axis.y, 0.1));
    let p = vec2<f32>(at.x - 0.54 * at.y, at.y + 0.54 * at.x);
    let bank = fleck(p * 0.115);
    let roll = fleck(at * 0.43 + bank * 2.9);
    let wisp = fleck(p * vec2<f32>(0.64, 1.18) + roll * 1.42);
    let cloud = 0.39 * bank + 0.30 * roll + 0.20 * wisp + 0.11 * fleck(p * 2.5 + wisp * 1.9);
    // Spill from the lit clearing reaches only the cloud layer. Sample
    // explored coverage, never the live channel. Do not widen visibility.
    let uv = at / span;
    let r = (2.55 + 1.15 * cloud) / span;
    var spill = 0.0;
    for (var k = 0u; k < 8u; k++) {
        let a = 0.78539816 * f32(k);
        spill += textureSampleLevel(chart, chart_sampler, uv + r * vec2<f32>(cos(a), sin(a)), 0.0).r;
    }
    let scatter = smoothstep(0.0, 4.4, spill);
    let billow = smoothstep(0.19, 0.86, cloud);
    let silver = vec3<f32>(0.026, 0.041, 0.054) * scatter * (0.22 + 0.78 * billow);
    return DUSK * (0.82 + 0.91 * billow) + silver;
}
