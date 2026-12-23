// The atlas shares one draw, not one finish. Preserve the baked pigment,
// normals and metal map. The geometry's tangent basis keeps the long fibres
// attached to a beam when a house rotates. No per-instance material copies.
import bevy_pbr::render::pbr_types::PbrInput;

fn fleck(p: vec2<f32>) -> f32 {
    let i = bitcast<vec2<u32>>(vec2<i32>(floor(p)));
    let a = vec2<u32>(i.x, i.x + 1u) * 0x9e3779b9u;
    let b = vec2<u32>(i.y, i.y + 1u) * 0x85ebca6bu;
    var v = a.xyxy ^ b.xxyy;
    v = (v ^ (v >> vec4<u32>(16u))) * 0x7feb352du;
    v = (v ^ (v >> vec4<u32>(15u))) * 0x846ca68bu;
    let w = vec4<f32>(v) * (1.0 / 4294967296.0);
    let f = fract(p);
    let t = f * f * (3.0 - 2.0 * f);
    return mix(mix(w.x, w.y, t.x), mix(w.z, w.w, t.x), t.y);
}

// Vary the width of the weathered skirt, not the height of the building.
// Warm grain and cool mineral pitting are continuous weights, not IDs
// inferred from the atlas layout. Neither touches the heraldry or brass.
fn weathered(unworn: PbrInput, tangent: vec4<f32>, relative: vec3<f32>,
             footprint: f32, team: f32, rock: bool) -> PbrInput {
    var p = unworn;
    let base = p.material.base_color;
    let n = normalize(p.world_normal);
    let t = tangent.xyz;
    let b = cross(n, t) * tangent.w;
    let local = vec2<f32>(dot(relative, t), dot(relative, b));
    let world = p.world_position.xyz;
    let face = vec2<f32>(world.x + 0.69 * world.z, world.y + 0.57 * world.z - 0.31 * world.x);
    let build = (1.0 - team) * (1.0 - smoothstep(0.12, 0.65, p.material.metallic));
    let warmth = (base.r - base.b) / (base.r + base.b + 0.045);
    let timber = select(smoothstep(0.17, 0.48, warmth), 0.0, rock);
    let weather = fleck(face * 3.1);
    // Run-off descends along walls, not across UV islands. Break up the
    // lower edge with the same streaks as the rain stain above it.
    let stain = fleck(world.xz * 7.2 + world.y * 0.39);
    let run = smoothstep(0.55, 0.86, stain + (weather - 0.5) * 0.24);
    let roof = select(smoothstep(0.39, 0.67, n.y) * smoothstep(0.9, 1.6, relative.y), 0.0, rock);
    let fine = 1.0 - smoothstep(0.021, 0.086, footprint);
    let knots = vec2<f32>(local.x * 3.1, local.y * 39.0 + 1.17 * weather);
    var pore = 0.5;
    var fibre = 0.5;
    if fine > 0.0 {
        pore = fleck(local * 17.7);
        if timber > 0.0 { fibre = fleck(knots); }
    }
    let grain = mix(pore, fibre, timber);
    let broken = (grain - 0.5) * fine;
    let low = 1.0 - smoothstep(0.0, 0.27 + 0.28 * stain, relative.y);
    let splash = low * (0.45 + stain * 0.55) * (1.0 - 0.56 * max(n.y, 0.0));
    let occlusion = saturate(1.0 - p.diffuse_occlusion.r);
    // Exposed oak greys on the sunward faces. Protected fibres beneath
    // the eaves hold a deep chestnut. Leave saturated painted trim alone.
    let chroma = max(base.r, max(base.g, base.b)) - min(base.r, min(base.g, base.b));
    let raw = 1.0 - smoothstep(0.60, 0.84, chroma / (max(base.r, max(base.g, base.b)) + 0.06));
    let exposed = (1.0 - occlusion) * (1.0 - low) * (0.44 + 0.56 * weather);
    let silver = raw * exposed * timber;
    let oak = mix(vec3<f32>(0.55, 0.44, 0.38), vec3<f32>(0.82, 0.90, 0.99), silver);
    let chalk = vec3<f32>(0.89, 0.916, 0.953) + (weather - 0.5) * vec3<f32>(0.16, 0.14, 0.12);
    let slate = mix(vec3<f32>(0.49, 0.56, 0.64), vec3<f32>(0.92, 0.95, 0.99), weather);
    let wear = mix(chalk, oak, timber) * mix(vec3<f32>(1.0), slate, roof * raw);
    // Rain catches in shingle laps and at damp wall feet; the exposed
    // centre of a plaster panel stays clean. Never use AO as a colour ID.
    let trapped = smoothstep(0.12, 0.62, occlusion) * roof;
    let lichen = raw * max(trapped, splash) * smoothstep(0.33, 0.73, weather + 0.21 * run);
    let moss = mix(vec3<f32>(1.0), vec3<f32>(0.64, 0.84, 0.51), lichen);
    let recess = (1.0 - 0.47 * occlusion) * (1.0 - 0.59 * splash);
    let pores = 1.0 + broken * mix(0.38, 0.73, timber) - run * raw * (0.11 + 0.13 * low);
    let grey = dot(base.rgb, vec3<f32>(0.30, 0.56, 0.14));
    // Exposed ridges grey first. Use the grain already sampled above
    // so checks in the pigment and relief coincide when the camera turns.
    let rubbed = smoothstep(0.07, 0.39, broken) * timber * exposed;
    let pigment = mix(base.rgb, vec3<f32>(grey), silver * 0.40) * (1.0 + 0.23 * rubbed);
    let patina = pigment * wear * moss * recess * pores;
    p.material.base_color = vec4<f32>(mix(base.rgb, patina, build), base.a);
    let tooth = 0.91 + 0.11 * (weather - 0.5) - 0.08 * timber + 0.14 * broken;
    p.material.perceptual_roughness = mix(p.material.perceptual_roughness,
        max(p.material.perceptual_roughness, tooth), build * 0.91);
    p.material.reflectance *= 1.0 - 0.47 * build;
    // Reinforce the scan's own grooves before adding tiny chipped facets.
    let cut = (p.N - n) * (0.52 + 0.31 * timber + 0.24 * roof);
    let ridge = b * broken * 0.46 + t * (pore - 0.5) * fine * (0.39 - 0.32 * timber);
    p.N = normalize(p.N + build * (cut + ridge));
    return p;
}

// MAT_FORD uses the six-column swatch book exported by ford_bake.py.
// Unlike the legacy atlas, flags are a separate primitive. Keep the
// inset UVs: U follows the beam and the offset varies from board to board.
fn ford_finish(source: PbrInput, tangent: vec4<f32>, uv: vec2<f32>, footprint: f32,
               corner: vec2<f32>, pixel: vec2<f32>) -> PbrInput {
    let sheet = uv * 6.0;
    let cell = vec2<i32>(floor(sheet));
    let id = cell.x + 6 * cell.y;
    let wood = (id >= 1 && id <= 3) || id == 28;
    let tile = id == 8 || id == 9 || id == 25 || id == 26;
    let stone = (id >= 5 && id <= 7) || id == 27 || id == 30 || (id >= 31 && id <= 33);
    if !(wood || tile || stone) { return source; }
    var p = source;
    let base = p.material.base_color;
    let n = normalize(p.world_normal);
    let t = normalize(tangent.xyz);
    let b = cross(n, t) * tangent.w;
    let q = fract(sheet);
    let light = clamp(p.diffuse_occlusion.r, 0.0, 1.0);
    let face = smoothstep(-0.4, 0.9, n.y);
    let fine = 1.0 - smoothstep(0.017, 0.057, footprint);
    let wash = fleck(q * vec2<f32>(5.3, 8.1));
    if id == 8 && corner.x > 2.0 {
        // Hand-fired ridge caps: a smoked lip and pale mineral bloom
        // across the crown, at two scales. Do not repeat the roofing laps.
        let at = p.world_position.xyz;
        let clay = vec2<f32>(at.x - at.z * 0.73, at.y + 0.39 * (at.x + at.z));
        let kiln = fleck(clay * 4.2);
        let pore = (fleck(clay * 53.0) - 0.5) * fine;
        let salt = smoothstep(0.55, 0.92, kiln + 0.28 * pore);
        let lip = smoothstep(0.64, 1.0, 4.0 - corner.x);
        let earth = mix(vec3<f32>(0.57, 0.45, 0.46), vec3<f32>(0.74, 0.88, 1.01), salt);
        let baked = base.rgb * earth * (0.78 + kiln * 0.34 + 0.48 * pore - 0.27 * lip);
        p.material.base_color = vec4<f32>(baked,base.a);
        p.N = normalize(n + 0.38 * (p.N - n) + t * (0.17 * pore - 0.26 * lip));
        p.material.perceptual_roughness = 0.93;
        p.material.reflectance *= 0.38;
        return p;
    }
    // Rounded arrises catch light only on the outward-facing side.
    // Reduce the roll on thin or foreshortened members before they shimmer.
    let roll = clamp(pixel * (1.57 + 0.86 * wash), vec2<f32>(0.013), vec2<f32>(0.60));
    let reach = smoothstep(vec2<f32>(1.0) - roll, vec2<f32>(1.0), abs(corner));
    let weight = reach * (vec2<f32>(1.0) - smoothstep(vec2<f32>(0.44), vec2<f32>(1.15), pixel));
    let edge = weight * sign(corner);
    let bevel = (edge.x * t + edge.y * b) * (0.39 + 0.61 * fine);
    if wood {
        // Long split fibres and grey sun-struck crowns, not a wash of
        // black pores. Narrow checks merge back into the grain at distance.
        let ripple = fleck(q * vec2<f32>(6.4, 21.0));
        let line = q.y * 54.0 + 0.97 * ripple + 1.36 * wash;
        let fibre = fleck(vec2<f32>(q.x * 7.3, line));
        let vein = fleck(vec2<f32>(q.x * 3.4, line * 0.33));
        let split = (1.0 - smoothstep(0.05, 0.29, fibre)) * smoothstep(0.28, 0.72, vein);
        let relief = (0.52 * (fibre - 0.5) - split * 0.41) * fine + 0.38 * (vein - 0.5);
        // Tar retains a deep brown, oxblood weathers less than bare oak;
        // the freshly cut stock at the eaves loses its orange varnish first.
        let bare = select(1.0, 0.45, id == 1 || id == 28);
        let sun = light * (0.48 + 0.52 * face);
        let old = smoothstep(0.21, 0.76, 0.53 * wash + 0.47 * vein);
        let bleach = bare * (0.21 + 0.47 * sun + 0.32 * old);
        let grey = dot(base.rgb, vec3<f32>(0.28, 0.61, 0.11));
        let ash = mix(base.rgb, vec3<f32>(grey), bleach * 0.78);
        let oak = mix(vec3<f32>(0.44, 0.33, 0.27), vec3<f32>(0.73, 0.81, 0.89), bleach);
        let chipped = max(weight.x, weight.y) * smoothstep(0.34, 0.76, ripple) * fine;
        let rubbed = mix(ash * oak, vec3<f32>(grey) * vec3<f32>(1.07, 0.99, 0.88), 0.48 * chipped);
        // The long cut through the centre of a beam stays darker
        // than the high, rubbed arris. Keep the grain visible under both.
        let shade = (0.68 + 0.32 * light) * (0.95 + 0.32 * (wash - 0.5) + relief + chipped * 0.21);
        p.material.base_color = vec4<f32>(rubbed * shade, base.a);
        p.material.perceptual_roughness = clamp(0.91 - 0.11 * relief + 0.10 * (wash - 0.5), 0.81, 0.99);
        p.material.reflectance *= 0.51;
        p.N = normalize(p.N + 0.48 * (p.N - n) + b * (relief * 0.65) + bevel * (0.53 + 0.16 * wash));
    } else {
        // Keep the original masonry coursing and slate laps. Patina sits
        // inside existing recesses rather than outlining each rectangle.
        let lap = (1.0 - light) * (0.58 + 0.42 * wash);
        let pocket = lap * smoothstep(0.24, 0.81, wash);
        let lime = vec3<f32>(0.93, 0.947, 0.98) * (0.96 + 0.10 * wash);
        let slate = vec3<f32>(0.64, 0.72, 0.81) * (0.79 + 0.37 * wash);
        let stain = mix(vec3<f32>(1.0), vec3<f32>(0.52, 0.68, 0.45), pocket);
        p.material.base_color = vec4<f32>(base.rgb * select(lime, slate, tile) * stain * (1.0 - 0.43 * lap), base.a);
        p.material.perceptual_roughness = max(p.material.perceptual_roughness, 0.85 + wash * 0.11);
        p.material.reflectance *= 0.69;
        p.N = normalize(p.N + (p.N - n) * select(0.29, 0.47, tile)
            + bevel * select(0.38, 0.22, tile));
    }
    return p;
}

// Long plates of bark split along the scanned ridges. Keep the soil
// return local to the first few handbreadths, even on a cut bank.
fn bole(surface: PbrInput, tangent: vec3<f32>, uv: vec2<f32>, rise: f32, footprint: f32) -> PbrInput {
    var p = surface;
    let n = normalize(p.world_normal);
    let groove = dot(p.N - n, tangent);
    let sweep = fleck(uv * vec2<f32>(12.0, 3.0));
    let flake = fleck(vec2<f32>(uv.x * 52.0 + sweep * 2.3, uv.y * 9.5));
    let detail = 1.0 - smoothstep(0.013, 0.067, footprint);
    let ridge = smoothstep(0.43, 0.83, flake + 0.23 * groove);
    let skirt = 1.0 - smoothstep(0.01, 0.35, rise + (sweep - 0.58) * 0.28);
    let old = mix(vec3<f32>(0.68, 0.64, 0.55), vec3<f32>(1.18, 1.17, 1.14), sweep);
    let peat = mix(vec3<f32>(0.26, 0.24, 0.19), vec3<f32>(0.42, 0.51, 0.23), ridge);
    let colour = mix(old, peat, skirt * 0.95) * (1.0 + (ridge - 0.43) * 0.47 * detail);
    let base = p.material.base_color;
    p.material.base_color = vec4<f32>(base.rgb * colour, base.a);
    p.N = normalize(p.N + ((p.N - n) * 0.39 + tangent * (flake - 0.5) * 0.44) * detail);
    p.material.reflectance *= 0.41;
    p.material.perceptual_roughness = max(p.material.perceptual_roughness, 0.92);
    return p;
}
