// Coordinates are continuous across dye islands and mirrored skins.
// Never project the roll of fabric onto the water or the moving hull.
import package::finish::fleck;

fn seam(edge: f32, width: f32, pixel: f32) -> f32 {
    let blur = max(0.001, 0.64 * pixel);
    return (1.0 - smoothstep(width - blur, width + blur, abs(edge)))
        * min(1.0, 1.66 * width / blur);
}

// A four-point pilot's star. Keep it towards the hoist: the fly can
// have a fork, and its last few centimetres can turn edge-on entirely.
// Never overprint a raised medallion or a chevron already sewn in 3-D.
fn lodestar(base: vec3<f32>, uv: vec2<f32>, pixel: vec2<f32>) -> vec3<f32> {
    let q = abs((uv - vec2<f32>(0.358, 0.492)) * vec2<f32>(2.03, 1.0));
    let aa = max(0.007, max(1.6 * pixel.x, pixel.y));
    let rays = max(q.x, q.y) + 2.16 * min(q.x, q.y);
    let core = 1.0 - smoothstep(0.298 - aa, 0.298 + aa, rays);
    let ring = seam(length(q) - 0.198, 0.021, aa);
    let line = seam(uv.x - 0.099, 0.016, pixel.x);
    let thread = vec3<f32>(0.94, 0.743, 0.424);
    let gold = 0.76 * ring + 0.68 * line;
    let point = mix(base, thread, saturate(gold));
    return mix(point, vec3<f32>(0.979, 0.864, 0.633), 0.92 * core);
}

// Reinforced corners take tension from the bolt rope. The reef band
// and its short hanging ties are on the sail itself, not its hard yard.
fn reef(uv: vec2<f32>, edges: vec2<f32>, px: vec2<f32>, fine: f32) -> f32 {
    let corner = edges.x + 0.86 * edges.y;
    let blur = px.x + px.y;
    let facing = 1.0 - smoothstep(0.124 - blur, 0.124 + blur + 0.001, corner);
    let stitch = seam(corner - 0.128, 0.006, blur);
    let y = uv.y - 0.634 - 0.055 * (uv.x - 0.5) * (uv.x - 0.5);
    let ribbon = seam(y, 0.012, px.y);
    let tick = fract(uv.x * 8.0) - 0.5;
    let cord = seam(tick - 1.21 * y, 0.043, px.x * 8.0)
        * seam(y + 0.019, 0.028, px.y);
    return 1.0 - 0.15 * facing - 0.19 * stitch - 0.135 * ribbon - 0.53 * fine * cord;
}

// Folded cloth under the two real lashings. Continuous local coordinates
// wrap the chamfer; the small double rhombus is woven into the upper fold.
fn bale(dye: vec3<f32>, p: vec3<f32>, pixel: vec3<f32>) -> vec3<f32> {
    let footprint = max(pixel.x, max(pixel.y, pixel.z));
    let visible = 1.0 - smoothstep(0.062, 0.18, footprint);
    if visible <= 0.0 { return dye; }
    let cord = abs(p.x - 0.5) - 0.33;
    let press = 1.0 - smoothstep(0.018, 0.077, abs(cord));
    let edge = min(p.x, 1.0 - p.x);
    let top = smoothstep(0.78, 0.97, p.y);
    let seamline = seam(edge - 0.058, 0.012, pixel.x);
    let lip = seam(edge - 0.085, 0.006, pixel.x);
    let folds = sin(22.9*p.y + 0.8*sin(17.0*p.z + 3.0*p.x) + press);
    let warp = vec2<f32>(p.x + p.y*0.34, p.z + p.y*0.51);
    let flecks = (fleck(34.0*warp) - 0.5) * (1.0 - smoothstep(0.012, 0.072, footprint));
    let weave = 0.91 - 0.27*press - 0.16*lip + 0.095*folds + 0.28*flecks;
    let diamond = abs(p.x - 0.5) + 0.68*abs(p.z - 0.5);
    let seal = seam(diamond - 0.117, 0.016, footprint) + seam(diamond, 0.052, footprint);
    let brass = vec3<f32>(0.81, 0.55, 0.245) * (0.87 + 0.23*flecks);
    let trim = saturate(0.56*seamline + 0.87*top*seal);
    return mix(dye, mix(dye*weave, brass, trim), visible);
}

fn sailcloth(ink: vec3<f32>, cut: vec3<f32>, pixel: vec2<f32>, sun: f32) -> vec3<f32> {
    let uv = cut.xy;
    let fly = cut.z > 245.5;
    let footprint = max(pixel.x, pixel.y);
    let readout = 1.0 - smoothstep(0.037, 0.125, footprint);
    if readout <= 0.0 { return ink; }
    // A bolt-rope and its second row of stitches, not a black outline.
    let edges = min(uv, vec2<f32>(1.0) - uv);
    let edge = min(edges.x, edges.y);
    let binding = select(0.018, 0.046, fly);
    let rope = seam(edge - 0.48 * binding, 0.50 * binding, footprint);
    let piping = seam(edge - 1.50 * binding, 0.18 * binding, footprint);
    let turned = seam(edge - 1.14 * binding, 0.32 * binding, footprint);
    var base = ink;
    if fly {
        if abs(cut.z - 247.0) < 0.5 {
            base = lodestar(base, uv, pixel);
        }
    } else {
        // Four lengths of flax cut with a slight bias. Tension gathers
        // the corners more tightly than the middle, even seen edge on.
        let held = 1.0 - smoothstep(0.0, 0.33, edges.y);
        let pull = (uv.x - 0.5) * (0.19 + 0.115 * held);
        let warp = uv.x + (uv.y - 0.5) * pull * 0.28;
        let roll = fract(warp * 4.0 + 0.5) - 0.5;
        let stitch = seam(roll, 0.018, 4.0 * pixel.x);
        let welt = seam(roll - 0.038, 0.014, 4.0 * pixel.x);
        let wave = sin(warp * 25.13274 + 0.85 * sin(uv.y * 3.14159));
        let welt_light = 1.0 - stitch * 0.385 + welt * 0.145 + wave * 0.078;
        let fan = sin((warp + 0.038 * sin(uv.y * 5.2 + uv.x * 9.0)) * 60.32);
        let fine = 1.0 - smoothstep(0.021, 0.065, footprint);
        let damp = 1.0 - smoothstep(0.0, 0.20, uv.y);
        let lacings = select(reef(uv, edges, pixel, fine), 1.0, cut.z < 239.5 || abs(cut.z - 242.0) < 0.5);
        base *= (welt_light + fine * held * fan * 0.141) * (1.0 - 0.225 * damp) * lacings;
        base *= mix(vec3<f32>(0.93, 0.886, 0.80), vec3<f32>(1.04, 1.02, 0.985), sun);
    }
    // Wide, irregular slubs outlast the fine thread at a distance.
    let slub = fleck(uv * vec2<f32>(39.0, 8.0)) - 0.5;
    let detail = 1.0 - smoothstep(0.005, 0.024, footprint);
    var weft = 0.0;
    if detail > 0.0 { weft = (fleck(uv * vec2<f32>(84.0, 153.0)) - 0.5) * detail; }
    base *= (1.0 + 0.13 * slub + 0.23 * weft - 0.33 * turned + 0.16 * piping);
    let braid = select(base * vec3<f32>(0.82, 0.75, 0.68), vec3<f32>(0.76, 0.48, 0.18), fly);
    return mix(ink, mix(base, braid, rope), readout);
}
