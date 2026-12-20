// Wind and shadow passes use the same displacement. A root inherits the
// descending bank only; the uphill half is hidden by the terrain as usual.
// Coordinates are world axes, so a randomized yaw never rotates the slope.
fn drop(bits: u32, station: u32) -> f32 {
    // soil.rs::drops: one quarter of a 0.75-tile elevation step.
    return f32((bits >> (station * 4u)) & 15u) * 0.1875;
}

fn plant(pos: vec4<f32>, base: vec3<f32>, h: f32, bits: u32) -> vec4<f32> {
    if h >= 0.68 || bits == 0u { return pos; }
    let d = pos.xz - base.xz;
    let i = select(0u, 1u, d.x >= 0.0);
    let j = select(0u, 1u, d.y >= 0.0);
    let edge_x = drop(bits, i);
    let edge_z = drop(bits, j + 2u);
    let corner = drop(bits, 4u + i + j * 2u);
    // Same diagonal as ground_mesh ([a,c,b], [b,c,d]). An oak buttress
    // can cross into the next triangle pair. Restart the diagonal there
    // while carrying the slope from the preceding half-tile.
    let uv = abs(d) * 2.0;
    let cell = floor(uv);
    let f = uv - cell;
    let t = cell.x * uv.y + cell.y * f.x
        + select(min(f.x, f.y), max(f.x + f.y - 1.0, 0.0), i == j);
    let depth = max(0.0, dot(vec2<f32>(edge_x, edge_z), uv) + t * (corner - edge_x - edge_z));
    let pull = depth * (1.0 - smoothstep(0.04, 0.68, h));
    return pos - vec4<f32>(0.0, pull, 0.0, 0.0);
}
