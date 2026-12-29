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

// Work the guild emblem into the fabric *before* lighting. A midnight
// facing, rolled brass-coloured braid, and a four-petal flax rosette.
// It uses the same dye, creases and transmitted sunlight as the pennon.
fn guild_thread(uv: vec2<f32>, footprint: f32, dye: vec3<f32>) -> vec3<f32> {
    let aa = clamp(0.36 * footprint, 0.004, 0.083);
    let edge = min(min(uv.y, 1.0 - uv.y), 1.35 * min(uv.x, 1.0 - uv.x));
    let p = abs(uv - vec2(0.389, 0.493)) * vec2(1.43, 1.0);
    let ring = abs(p.x + p.y - 0.264);
    let shield = min(edge - 0.052, ring - 0.019);
    let face = 1.0 - smoothstep(0.023, 0.023 + aa, shield);
    let braid = 1.0 - smoothstep(0.015, 0.015 + aa, min(abs(edge - 0.043), ring));
    let d = vec2(max(p.x,p.y) - 0.085, min(p.x,p.y));
    let petal = length(d * vec2(0.48,1.0)) - 0.041;
    let heart = 1.0 - smoothstep(0.0, aa, min(petal, p.x + p.y - 0.064));
    let soft = 1.0 - smoothstep(0.038, 0.15, footprint);
    let indigo = dye * vec3(0.53,0.57,0.65);
    let piping = mix(indigo, indigo * 0.27 + vec3(0.018,0.007,0.003), face * soft);
    let gilt = mix(vec3(0.59,0.273,0.049), vec3(0.97,0.72,0.288), step(edge,0.043));
    let bound = mix(piping, gilt, braid * soft);
    return mix(bound, vec3(0.939,0.787,0.499), heart);
}

// Opaque fittings in one indexed draw. Kit::finish_patch assigns one
// constant code per surface, NEVER across a shared ring of two materials.
// Read the existing texture's cavities against the original vertex dye:
// no lookup table, new sampler or procedural noise in the common case.
fn joinery(source: PbrInput, dye: vec4<f32>, uv: vec2<f32>, clock: f32) -> PbrInput {
    var p = source;
    let base = p.material.base_color.rgb;
    let grey = vec3<f32>(0.26, 0.59, 0.15);
    let tooth = clamp(dot(base, grey) / max(0.009, dot(dye.rgb, grey)) - 0.93, -0.56, 0.28);
    let n = normalize(p.world_normal);
    p.material.base_color = vec4<f32>(base, 1.0);
    if abs(dye.a - 0.5) < 0.04 {
        // Only the tiny wake ribbons use the clock. The ends dip below
        // the river and the brighter part travels along the current.
        let arc = (uv - vec2<f32>(0.54)) / 0.42;
        let stream = p.world_position.xz * 12.4 + vec2<f32>(3.8 * arc.x - 1.47 * clock, arc.y);
        let curl = fleck(stream);
        // Let lenses of river show through the broken crest. Concentrate
        // silver on the torn peaks; the trailing edge picks up blue-green.
        let bubble = fleck(stream * vec2<f32>(1.97, 2.62) + vec2<f32>(clock * 0.72, curl));
        let ridge = 1.0 - smoothstep(0.07, 0.99, abs(2.0 * arc.y - 1.0));
        let surge = curl * 0.42 + 0.69 * bubble;
        let peak = smoothstep(0.45, 0.86, surge + 0.13 * ridge) * ridge;
        let froth = mix(vec3<f32>(0.044, 0.088, 0.107), dye.rgb, peak);
        p.material.base_color = vec4<f32>(froth, 1.0);
        p.material.perceptual_roughness = 0.61 + 0.27 * peak;
        p.material.reflectance *= 0.69;
        p.N = normalize(vec3<f32>(0.14 * (curl - 0.5), 1.0, 0.21 * (arc.y - 0.5)));
        return p;
    }
    if dye.a < 0.5 {
        let brass = dye.a > 0.32;
        let metal = dye.a > 0.18;
        // Leave verdigris on the sheltered side of a cast. Only the
        // raised ridge flashes, not the whole medallion or the eyelet.
        let patina = smoothstep(0.04, 0.23, base.g - base.r);
        let hollow = smoothstep(0.06, 0.50, -tooth);
        let tarnish = select(hollow * 0.69, max(patina, hollow), brass);
        let polished = select(0.18, select(0.7, 0.83, brass), metal);
        let hue = select(vec3<f32>(0.64, 0.49, 0.39), vec3<f32>(0.11, 0.45, 0.34), brass);
        let stain = mix(base, hue * dot(base, grey), tarnish * 0.48);
        p.material.base_color = vec4<f32>(select(base, stain * (1.13 + 0.32 * tooth), metal), 1.0);
        p.material.metallic = polished * (1.0 - 0.83 * tarnish);
        p.material.perceptual_roughness = clamp(select(0.23, select(0.44, 0.35, brass), metal)
            + 0.28 * tarnish - 0.27 * tooth, 0.23, 0.81);
        p.material.reflectance = vec3<f32>(0.49);
        p.N = normalize(mix(n, p.N, select(0.12, 0.41, metal) + 0.38 * tarnish));
        return p;
    }
    let lumber = uv.x < 0.5 && uv.y < 0.5;
    let stone = uv.x < 0.5 && uv.y > 0.5;
    // The fibre is already filtered by the timber mip. Pull out the
    // dark grain on small planks without letting it shimmer at a distance.
    if lumber {
        p.material.base_color = vec4(base * (1.0 + 0.69 * tooth), 1.0);
    }
    p.material.perceptual_roughness = clamp(select(0.917, 0.839, lumber) - 0.19 * tooth, 0.72, 0.985);
    p.material.reflectance = vec3<f32>(select(0.30, 0.23, stone));
    p.N = normalize(p.N + (p.N - n) * select(0.11, 0.32, stone));
    return p;
}

// The new outcrops have a single PBR surface spanning ore, milky
// quartz, split rock and earth. Read its own channels, not hue or UV
// islands. Chips catch sky above the soil; sockets keep a warm wet edge.
fn outcrop(source: PbrInput, rise: f32, footprint: f32) -> PbrInput {
    var p = source;
    let base = p.material.base_color;
    // Quartz and marble write zero here. At game scale the filtered
    // metal mask also includes a little of the adjacent quartz.
    let metal = smoothstep(0.066, 0.437, p.material.metallic);
    let grit = clamp(p.material.perceptual_roughness, 0.24, 0.98);
    let voids = 1.0 - saturate(p.diffuse_occlusion.r);
    let seam = 1.0 - smoothstep(0.0, 0.054 + 0.207 * grit + 0.115 * voids, rise);
    let wet = seam * (1.0 - metal);
    let n = normalize(p.world_normal);
    let near = 1.0 - smoothstep(0.018, 0.069, footprint);
    let cut = smoothstep(0.06, 0.61, n.y) * (1.0 - voids);
    let clay = mix(vec3<f32>(1.0), vec3<f32>(0.69, 0.587, 0.48), wet);
    let host = (0.71 + 0.235 * cut) * (1.0 - 0.41 * voids);
    // Limonite borders the quartz. Separate the amber core from the pale
    // inclusion; yellow dust on white stone reads like lichen in the shade.
    let oxide = 4.0 * metal * (1.0 - metal);
    let host_rock = base.rgb * clay * host * (vec3(1.0) - vec3(0.14, 0.32, 0.45) * oxide);
    let hue = mix(vec3(0.703, 0.218, 0.02), vec3(1.068, 0.557, 0.086), smoothstep(0.159, 0.69, base.g));
    let nugget = mix(base.rgb, hue, 0.871) * (0.896 + 0.211 * cut - 0.23 * voids);
    p.material.base_color = vec4<f32>(mix(host_rock, nugget, metal), base.a);
    p.material.metallic = mix(p.material.metallic, 0.77, metal);
    p.material.reflectance = vec3<f32>(mix(0.275, 0.47, metal));
    // At distance, widen the reflection instead of shimmering subpixel
    // flakes. In close view retain the incised front of the vein.
    p.material.perceptual_roughness = clamp(grit + 0.072 * voids - 0.09 * wet
        + (0.066 - 0.154 * near) * metal, 0.292, 0.982);
    p.N = normalize(mix(n, p.N, 0.79 + 0.41 * near - 0.28 * metal));
    return p;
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
               corner: vec2<f32>, pixel: vec2<f32>, rise: f32) -> PbrInput {
    let sheet = uv * 6.0;
    let cell = vec2<i32>(floor(sheet));
    let id = cell.x + 6 * cell.y;
    // ford_verge.py slopes the edge of the courtyard towards the bare
    // earth. Stop the repeated orange band here, not by tinting the walls.
    if id == 35 {
        var yard = source;
        let base = yard.material.base_color;
        let q = abs(fract(sheet) - vec2<f32>(0.5));
        let rim = smoothstep(0.24, 0.414, max(q.x, q.y));
        // Retain the contact darkening baked beneath each individual pier.
        let grey = dot(base.rgb, vec3<f32>(0.30, 0.57, 0.13));
        let clay = mix(base.rgb, vec3<f32>(grey), 0.21 + 0.32 * rim);
        let moss = smoothstep(0.032, 0.23, (base.g - base.r) / (grey + 0.022));
        let rain = fleck(yard.world_position.xz * 8.34);
        let silt = mix(vec3<f32>(0.57, 0.626, 0.69), vec3<f32>(0.404, 0.57, 0.348), moss);
        let light = 0.80 + 0.38 * rain;
        let soil = mix(vec3<f32>(0.84), silt, rim) * light;
        yard.material.base_color = vec4<f32>(clay * soil, base.a);
        let lip = rim * (1.0 - smoothstep(0.0, 0.069, rise));
        yard.N = normalize(mix(yard.N, vec3<f32>(0., 1., 0.), 0.31 * lip));
        yard.material.perceptual_roughness = 0.94 - 0.096 * rain;
        yard.material.reflectance *= 0.37;
        return yard;
    }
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
    // One wash sample as before, but run it down masonry in world space.
    // Otherwise a wet streak starts again on every UV island and bevel.
    let drip = p.world_position.xz * 5.6 + rise * vec2<f32>(0.46, 0.87);
    let wash = fleck(select(q * vec2<f32>(5.3, 8.1), drip, stone));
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
    if rise < 0.52 && (stone || wood) {
        // The existing vertex stain sets the broad base tint; only reach
        // into pores and low joints here. Leave horizontal steps clear.
        let base_wash = 1.0 - smoothstep(0.013, 0.12 + 0.36 * wash, rise);
        let vertical = 1.0 - 0.82 * max(0.0, n.y);
        let damp = base_wash * vertical * smoothstep(0.12, 0.89, wash + 0.45 * (1.0 - light));
        let soil = select(vec3<f32>(0.63, 0.54, 0.53), vec3<f32>(0.54, 0.64, 0.42), stone);
        let dyed = p.material.base_color.rgb * mix(vec3<f32>(1.0), soil, damp);
        p.material.base_color = vec4<f32>(dyed, base.a);
        p.material.perceptual_roughness -= 0.17 * damp;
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

// Follow continuous bedding through separate facets and arch stones.
// Phase and lips are in world space; the scan still supplies the pores.
// Only the broad iron wash should survive at the map's widest zoom.
fn strata(source: PbrInput, footprint: f32, rock_type: f32) -> PbrInput {
    let sandstone = rock_type > 0.5;
    var p = source;
    let base = p.material.base_color;
    let pos = p.world_position.xyz;
    let rock = pos.xz + pos.y * vec2(0.29, -0.21);
    let strike = select(vec2(-0.47, 0.29), vec2(0.037, -0.084), sandstone);
    let grain = dot(pos.xz, vec2(0.62, 0.79));
    let dip = pos.y + dot(pos.xz, strike);
    let flaw = fleck(rock * 0.83) - 0.5;
    let chip = fleck(rock * 3.9 + pos.y * vec2(3.1, 2.7)) - 0.5;
    let sand = fleck(rock * 14.2 + pos.y * 9.4) - 0.5;
    let close = 1.0 - smoothstep(0.023, 0.093, footprint);
    // A second family of steep fractures interrupts the ledges.
    let fault = fleck(rock * vec2(1.32, 2.24) - vec2(0.37, -0.5) * pos.y);
    let split = smoothstep(0.67, 0.86, fault + 0.17*chip + 0.24*sand*close);
    let rake = 0.19 * sin(0.43 * grain + 1.2*flaw) + 0.11*flaw
        + 0.046*chip + 0.049*split + 0.017*sand*close;
    let bed = dip + rake;
    let flow = fleck(vec2(grain*0.61, bed*2.7));
    let exposure = smoothstep(0.31, 0.81, flow + 0.42*chip + 0.22*flaw);
    let band = bed * 9.5 + 1.26 * sin(3.4*bed+flaw) + 0.19*chip;
    let fine = band * 2.92 + sand * 0.48 * close;
    let parting = smoothstep(0.65, 0.995, sin(band)) * (0.22 + 0.78*exposure);
    let thin = smoothstep(0.57, 1.0, sin(fine)) * close;
    let wall = 1.0 - smoothstep(0.53, 0.97, abs(p.world_normal.y));
    let rugged = mix(0.17, 1.0, wall);
    let tone = 0.99 + 0.19*flaw + 0.23*chip + 0.24*sand*close - 0.17*split;
    let red = mix(vec3(0.68,0.53,0.47), vec3(1.08,1.03,1.06), smoothstep(0.11,0.82,flow));
    let mineral = select(vec3(0.93,0.97,1.0), red, sandstone);
    let layer = (parting*0.49 + thin*0.19) * rugged;
    let chalk = select(vec3(0.79,0.90,0.99),vec3(1.0,0.82,0.58),sandstone);
    let salt = smoothstep(0.77,0.993,cos(band+0.14)) * exposure * rugged;
    // The rock scan already contains voids. On vertical cuts the old
    // double stain drove sheltered faces to black (especially under firs).
    // Keep a stone-coloured floor in the *albedo*, still subject to shadow.
    let ochre = select(vec3(0.12, 0.174, 0.205), vec3(0.21, 0.115, 0.058), sandstone);
    let dry = 1.0 - smoothstep(0.022, 0.17, base.g);
    let exposed = base.rgb + ochre * dry * wall * (0.29 + 0.20*flow);
    let cut = exposed * mix(vec3(1.0), mineral, rugged) * tone * (1.0-layer);
    p.material.base_color = vec4(cut + chalk * salt * (0.012+0.14*base.g), base.a);
    // The normals in the gravel scan describe horizontal loose stones.
    // All that relief on a vertical wall breaks grazing light into black
    // pinholes. Keep the fault lips, attenuate just the scanned microrelief.
    let n = normalize(p.world_normal);
    let up = normalize(vec3(strike.x,1.0,strike.y));
    let lip = cos(band) * parting * 0.43 + cos(fine) * thin * 0.17;
    let tooth = mix(0.82, 0.29, wall) * (0.78 + 0.22*close);
    let axis = up - n * dot(n, up);
    var relief = lip + (0.17*chip+0.09*sand)*close;
    if rock_type > 1.5 {
        // Pale mineral rinds collect on the lips of spring rock. Reuse
        // these exact strata and their cavities, including in the shade.
        let wash = smoothstep(0.34, 0.86, flow + 0.68*chip + sand*0.31);
        let calcite = smoothstep(0.54, 0.96, thin + sand*close*0.57 + 0.32 * chip);
        let rind = mix(vec3(0.76, 0.72, 0.704), vec3(1.158, 1.167, 1.183), wash);
        let chipped = (1.0 - 0.37 * split) * (1.0 + (sand*0.46 + chip*0.39)*close);
        let scale = vec3(0.057,0.051,0.037) * (0.51 + 0.49*exposure);
        p.material.base_color = vec4(p.material.base_color.rgb * rind * chipped + scale * calcite, base.a);
        relief += close * (0.29*chip + 0.21*sand + 0.16*calcite);
    }
    p.N = normalize(mix(n, p.N, tooth) + axis * rugged * relief);
    return p;
}
