// Shared by terrain, water, foliage, structures and the heraldic strokes.
// Match the clear colour exactly where the micro-landscape ends. The actual
// unit pass is independent: a soldier at a map edge stays fully legible.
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
    let muted = mix(grey, lit, 0.29);
    let shadow = vec3<f32>(0.005, 0.008, 0.012)
               + muted * vec3<f32>(0.136, 0.186, 0.267) / (vec3<f32>(1.0) + 0.62 * grey);
    return mix(DUSK, shadow, ambient);
}
