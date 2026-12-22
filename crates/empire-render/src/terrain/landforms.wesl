// Land is drawn in three registers: broad catchments and ridgelines,
// broken runs of plants or stone, and the four scanned surfaces. Coordinates
// are world-space; no part of the drawing swims with the camera.
struct Province {
    turf: vec3<f32>,
    clay: vec3<f32>,
    rock: vec3<f32>,
    loam: vec3<f32>,
    exposure: f32,
    scree: f32,
}

fn quiet_ground() -> Province {
    return Province(vec3<f32>(1.0), vec3<f32>(0.76, 0.62, 0.48),
        vec3<f32>(0.58, 0.60, 0.64), vec3<f32>(0.50, 0.56, 0.42), 0.0, 0.0);
}

// A dry runnel or a sun-facing fold. Break the far edge before it can
// turn into parallel contour stripes. No extra texture or noise octaves.
fn runnel(t: f32, breadth: f32) -> f32 {
    return 1.0 - smoothstep(0.0, breadth, abs(t));
}

fn province(site: vec3<f32>, atlas: vec3<f32>, near: vec4<f32>, brush: vec4<f32>) -> Province {
    var land = quiet_ground();
    let id = i32(atlas.z);
    let p = site.xz + atlas.xy;
    let wide = brush.x - 0.48;
    let drift = brush.y - 0.50;
    let tuft = brush.z - 0.46;
    let grit = brush.w - 0.50;
    let grain = tuft * 0.47 + grit * 0.32;
    let sun = clamp(0.53 + 1.65 * wide + 0.36 * drift, 0.0, 1.0);
    let burn = near.x + 0.85 * drift + grain;
    let forest = 1.0 - smoothstep(0.3, 5.5, near.y + drift + grain);
    let ledge = 1.0 - smoothstep(0.5, 5.7, near.z + drift * 1.6 + grain);
    let walk = 1.0 - smoothstep(0.2, 3.4, near.w + grain);
    let rise = clamp((site.y - 0.75) * 0.56, 0.0, 1.0);

    if id == 1 {
        // Blackwood. Fern shelves stop at the contour of the pines. Warm
        // gaps in the canopy occupy a few large connected glades.
        let light = smoothstep(0.15, 0.78, sun * 0.74 + walk * 0.42 + 0.14 * drift - 0.42 * forest);
        let fringe = runnel(near.y - 2.6 + drift * 1.2 + grain, 1.2);
        let run = runnel(near.y - 1.25 + drift * 0.94 + grain, 0.78);
        let bracken = smoothstep(0.10, 0.60, 0.49 * fringe + 0.40 * drift + grain);
        land.turf = mix(vec3<f32>(0.156, 0.265, 0.336), vec3<f32>(0.469, 0.594, 0.408), light);
        land.turf = mix(land.turf, vec3<f32>(0.61, 0.571, 0.33), bracken * 0.65);
        land.turf *= 0.96 + 0.15 * fringe - 0.33 * run + 0.27 * grain;
        land.exposure = 0.30 * run * (1.0 - light);
        land.scree = 0.69 * ledge * smoothstep(-0.19, 0.20, tuft + drift * 0.61 + grit * 0.38);
        land.clay = vec3<f32>(0.63, 0.56, 0.47);
        land.loam = vec3<f32>(0.38, 0.411, 0.394);
        land.rock = vec3<f32>(0.46, 0.59, 0.68);
    } else if id == 2 {
        // Twin Rivers. The old high water mark is wider on the shallows.
        // Two discontinuous wash lines collect gravel, not a sand outline.
        let bar = burn + wide * 5.6 + 0.54 * sin(0.39 * p.y + p.x * 0.32);
        let wet = 1.0 - smoothstep(1.3, 6.5, bar);
        let flood = runnel(bar - 3.45, 1.25) * smoothstep(-0.26, 0.12, drift + grain);
        let silt = runnel(burn - 1.78 + wide * 1.3, 0.85) * (1.0 - flood);
        land.turf = mix(vec3<f32>(0.19, 0.32, 0.408), vec3<f32>(0.51, 0.654, 0.51), smoothstep(0.12, 0.85, sun + grain * 0.32));
        land.turf = mix(land.turf, vec3<f32>(0.141, 0.313, 0.407), wet * 0.83);
        land.turf *= 1.0 + 0.36 * flood + grain * 0.19;
        land.exposure = silt * (0.64 + 0.54 * drift);
        land.scree = max(flood * 0.63, silt * smoothstep(-0.23, 0.30, grain + drift));
        land.clay = vec3<f32>(0.85, 0.79, 0.67);
        land.rock = vec3<f32>(0.81, 0.86, 0.90);
    } else if id == 3 {
        // Golden Basin. The rock face dips diagonally into the valley.
        // Hard sunlit lips above long shaded fissures, dry gravel fans below.
        let strike = dot(p, vec2<f32>(0.37, -0.64)) + 0.74 * sin(p.y * 0.28) + 1.7 * wide;
        let contour = strike + site.y * 3.4 + 0.37 * drift + 0.44 * grain;
        let crop = max(ledge, smoothstep(0.49, 0.90, sun + rise * 0.42));
        let bench = (0.5 + 0.5 * sin(contour)) * crop;
        let seam = smoothstep(0.66, 0.99, cos(contour * 2.0 + 1.10 * tuft)) * crop;
        let ridge = smoothstep(0.35, 0.80, bench + grain * 0.47);
        let apron = smoothstep(-0.06, 0.24, drift + 0.6 * grain) * ledge;
        land.turf = mix(vec3<f32>(0.37, 0.49, 0.25), vec3<f32>(0.858, 0.69, 0.54), 0.27 + 0.68 * sun);
        land.turf *= 1.0 - 0.18 * seam + 0.12 * bench;
        land.scree = max(0.85 * ridge, 0.66 * apron);
        land.exposure = 0.72 * bench;
        land.rock = mix(vec3<f32>(0.41, 0.282, 0.195), vec3<f32>(0.92, 0.69, 0.45), ridge);
        land.rock *= 1.0 - 0.26 * seam + grain * 0.22;
        land.clay = vec3<f32>(0.90, 0.77, 0.61);
    } else if id == 4 {
        // Grass Sea. Common west wind, not circular tufts painted on a grid.
        let wind = dot(p, vec2<f32>(-0.36, 0.93)) + sin(0.25 * p.x) * 0.82 + 2.8 * wide;
        let fold = sin(wind * 1.32 + 0.28 * drift);
        let wave = smoothstep(-0.28, 0.87, fold + 1.25 * grain) * smoothstep(-0.19, 0.16, drift + 0.6 * grain);
        let sweep = sin(wind * 5.4 + 1.3 * grain + drift);
        let heads = smoothstep(0.18, 0.94, sweep + grain) * smoothstep(-0.16, 0.22, drift + 0.48 * grain);
        let gold = smoothstep(0.07, 0.87, 0.80 * sun + 0.21 * wave + 0.14 * heads + 0.005 - 0.30 * forest);
        land.turf = mix(vec3<f32>(0.29, 0.48, 0.34), vec3<f32>(0.96, 0.83, 0.44), gold);
        land.turf *= 0.94 + 0.08 * wave + 0.18 * heads + grain * 0.21;
        land.clay = vec3<f32>(0.90, 0.84, 0.74);
        land.scree = 0.50 * ledge * smoothstep(0.06, 0.28, grain + drift);
    } else if id == 5 {
        // Longwater. A dark old towpath runs just inland from the bright
        // bank; hay cut in open sweeps gives way to low, reedy flood turf.
        let fold = p.x * 0.81 - p.y * 0.38 + sin(p.y * 0.26) + 1.1 * wide;
        let levee = burn - 2.95 - 2.7 * wide;
        let moist = 1.0 - smoothstep(1.2, 6.9, burn + 3.3 * wide);
        let mow = smoothstep(0.1, 0.70, sun + drift * 0.25) * (1.0 - forest) * (1.0 - moist);
        let hay = smoothstep(-0.36, 0.52, sin(fold * 1.45) + 1.2 * grain);
        let rake = smoothstep(0.25, 0.87, cos(fold * 5.8 + 0.38 * drift + grain));
        let bank = runnel(levee, 1.24);
        land.turf = mix(vec3<f32>(0.137, 0.34, 0.26), vec3<f32>(0.62, 0.79, 0.47), 0.75 * sun + 0.22 * hay * mow);
        land.turf = mix(land.turf, vec3<f32>(0.12, 0.32, 0.41), moist * 0.85);
        land.turf *= 1.0 + 0.13 * rake * mow + 0.12 * grain - 0.18 * bank;
        land.exposure = 0.46 * runnel(levee + 0.90, 0.6) * (0.56 + drift);
        land.scree = 0.57 * ledge * smoothstep(-0.14, 0.30, grain + drift);
        land.clay = vec3<f32>(0.83, 0.74, 0.63);
    }
    return land;
}

// Decode distance to the local spine. The rough lookup breaks the shoulder,
// while the two wheel ruts turn together and die out at junctions.
fn carriage(code: vec4<f32>, dirt: f32, brush: vec3<f32>) -> vec4<f32> {
    let wear = brush.x - 0.48;
    let speckle = brush.y - 0.50;
    let curl = brush.z - 0.5;
    let d = code.r * 3.0;
    let span = max(0.64, code.g * 2.55 * 0.86);
    // The verge is wider than a wheel. Let the rough bank wander, but
    // pin the central strip so even a narrow bend stays continuous.
    let warp = 0.79 * wear + 0.49 * speckle + 0.29 * curl;
    let edge = d - span + warp * smoothstep(0.31, 0.88, d / span);
    let core = (1.0 - smoothstep(-0.47, 0.54, edge)) * smoothstep(0.09, 0.76, dirt);
    let rut = runnel(d - min(span * 0.48, 0.62) + 0.13 * wear, 0.17) * code.b;
    let lip = runnel(edge - 0.11, 0.54) * smoothstep(0.02, 0.58, dirt);
    return vec4<f32>(core, rut, lip, code.a);
}

fn worn_road(earth: vec3<f32>, pigment: vec3<f32>, way: vec4<f32>, brush: vec3<f32>) -> vec3<f32> {
    let fine = brush.x - 0.46;
    let dust = brush.y - 0.5;
    let long_mark = 0.13 * (brush.z - 0.5);
    let packed = mix(earth, vec3<f32>(0.236, 0.202, 0.172) * pigment, 0.35);
    let light = 1.04 + long_mark + 0.49 * fine + 0.30 * dust;
    let groove = way.y * smoothstep(-0.45, 0.06, fine + dust * 0.49);
    let clay = mix(earth, packed * (light - 0.67 * groove), way.x);
    let bank = mix(vec3<f32>(0.54, 0.47, 0.42), vec3<f32>(0.99, 0.93, 0.81),
                   smoothstep(-0.23, 0.28, fine + dust));
    return clay * mix(vec3<f32>(1.0), bank, way.z);
}

// Pasture in broad, connected sweeps, with seed heads clustered on the
// drier shoulders. The same sward beds down against a tree or cart track.
// Fine marks recede first; the cool hollows still read at strategy zoom.
fn pasture_dye(swath: f32, tuft: f32, grain: f32, border: f32, temperate: f32) -> vec3<f32> {
    let swale = smoothstep(0.29, 0.69, swath + 0.27 * (tuft - 0.46));
    let fresh = vec3<f32>(0.74, 0.855, 0.99);
    let hay = vec3<f32>(1.095, 1.04, 0.985);
    let dye = mix(fresh, hay, swale);
    let rise = smoothstep(0.42, 0.66, tuft + 0.08 * swale + 0.12 * border);
    let straw = smoothstep(0.61, 0.84, grain + 0.25 * (tuft - 0.46)) * rise;
    let sheaf = mix(vec3<f32>(0.92, 0.94, 0.93), vec3<f32>(1.064, 1.04, 1.0), rise)
        + straw * vec3<f32>(0.42, 0.37, 0.25);
    return mix(vec3<f32>(1.0), dye * sheaf, temperate);
}
