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
        land.turf = mix(vec3<f32>(0.187, 0.342, 0.328), vec3<f32>(0.454, 0.648, 0.401), light);
        land.turf = mix(land.turf, vec3<f32>(0.61, 0.571, 0.33), bracken * 0.29);
        land.turf *= 0.96 + 0.15 * fringe - 0.33 * run + 0.13 * grain;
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
    } else if id == 6 {
        // Six Rivers: fine alluvial soil, amber loess over the old flood
        // plain and a green-grey gravel shelf at today's waterline.
        let shelf = 1.0 - smoothstep(0.6, 4.7, burn + 2.7 * wide);
        land.turf = mix(vec3(0.54,0.70,0.39), vec3(0.13,0.33,0.32), max(shelf, forest));
        land.clay = mix(vec3(0.91,0.705,0.49), vec3(0.58,0.57,0.52), shelf);
        land.loam = vec3(0.45,0.486,0.397);
        land.rock = vec3(0.70,0.74,0.72);
        land.scree = 0.56 * shelf * smoothstep(-0.1, 0.26, grain - drift);
    }
    return land;
}

// The three parts of a strand are offset from one another: a gently
// scalloped wet foot, islands of sun-dried silt, and the darker torn edge
// behind them. On a barren inland sand tile the last two must stay zero.
fn strand(bed: f32, blurred: f32, distance: f32, brush: vec3<f32>) -> vec3<f32> {
    let eddy = brush.x - 0.5;
    let lobes = brush.y - 0.47;
    let grit = brush.z - 0.5;
    let wet = mix(bed, blurred, 0.31) + grit * 0.086;
    let near = 1.0 - smoothstep(0.86, 3.1, distance);
    let width = distance - 1.19 * eddy + 0.74 * lobes + 0.29 * grit;
    let shelf = smoothstep(-0.21, 0.12, eddy - 0.47 * lobes + 0.17 * grit);
    let bar = runnel(width - 1.01, 0.89) * shelf * near;
    let tear = runnel(width - 1.69, 0.47) * near * (0.28 + 0.72 * shelf);
    // Never tear holes in the bed under open water.
    let coast = wet + near * (0.37 * eddy - 0.22 * lobes) * (1.0 - smoothstep(0.57, 0.82, bed));
    return vec3(saturate(coast), bar, tear);
}

struct Cartway {
    section: vec4<f32>,
    crown: f32,
    scuff: f32,
}

// Decode distance to the local spine. The rough lookup breaks the shoulder,
// while the two wheel ruts turn together and die out at junctions.
fn carriage(code: vec4<f32>, dirt: f32, brush: vec3<f32>) -> Cartway {
    let wear = brush.x - 0.48;
    let speckle = brush.y - 0.50;
    let curl = brush.z - 0.5;
    let d = code.r * 3.0;
    let span = max(0.64, code.g * 2.55 * 0.86);
    // The verge is wider than a wheel. Let the rough bank wander, but
    // pin the central strip so even a narrow bend stays continuous.
    let warp = 1.08 * wear + 0.52 * speckle + 0.74 * curl;
    let edge = d - span + warp * smoothstep(0.31, 0.88, d / span);
    let core = (1.0 - smoothstep(-0.47, 0.54, edge)) * smoothstep(0.09, 0.76, dirt);
    let wheel = min(span * 0.48, 0.62);
    let axle = d - wheel + 0.14 * wear + 0.05 * speckle;
    // A narrow compressed bottom and the lighter track of carts
    // running a little wide. Both vanish at a true intersection.
    let through = code.b * smoothstep(0.06, 0.61, dirt);
    let rut = (0.70 * runnel(axle, 0.106 + 0.072 * curl)
             + 0.30 * runnel(axle - 0.031, 0.225)) * through;
    let lip = runnel(edge - 0.05, 0.52) * smoothstep(0.02, 0.58, dirt);
    // Lightly used routes regrow in the crown, never at a crossroads.
    // The pale inner shoulders are wide enough to see from command height.
    let cover = smoothstep(-0.13, 0.21, wear + 0.53 * curl + 0.37 * speckle);
    let crown = runnel(d, wheel * (0.51 + 0.43 * cover)) * through * cover;
    let scuff = runnel(axle + 0.106, 0.295) * through * (1.0 - rut);
    return Cartway(vec4(core, rut, lip, code.a), crown, scuff);
}

fn worn_road(earth: vec3<f32>, pigment: vec3<f32>, track: Cartway, brush: vec3<f32>) -> vec3<f32> {
    let way = track.section;
    let fine = brush.x - 0.46;
    let dust = brush.y - 0.5;
    let long_mark = 0.20 * (brush.z - 0.5);
    let packed = mix(earth, vec3(0.187, 0.142, 0.106) * pigment, 0.35);
    let light = 0.94 + long_mark + 0.33 * fine + 0.16 * dust;
    let groove = way.y * smoothstep(-0.52, 0.075, fine + dust * 0.51 + long_mark);
    let chalk = vec3(0.51,0.46,0.37) * track.scuff;
    let clay = mix(earth, packed * (vec3(light) + chalk) * (1.0 - 0.62 * groove), way.x);
    let bank = mix(vec3<f32>(0.47, 0.40, 0.34), vec3<f32>(0.99, 0.93, 0.81),
                   smoothstep(-0.23, 0.28, fine + dust));
    return clay * mix(vec3<f32>(1.0), bank, way.z);
}
