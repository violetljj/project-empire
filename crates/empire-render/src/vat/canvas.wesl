import package::vat::body::Pose;

// Local pressure axis of each issued cut. It must not come from the
// vertex normal: the two skins face opposite ways and the shadow pass
// need not even sample normals. The VAT still supplies heel and yaw.
fn pressure_axis(kind: u32) -> vec3<f32> {
    switch kind {
        case 241u: { return vec3<f32>(0.669, 0.0, 0.743); }   // oblique yard
        case 242u: { return vec3<f32>(0.777, 0.0, 0.630); }   // bamboo lug
        case 243u: { return vec3<f32>(-0.296, 0.0, -0.955); } // reversed reed sail
        case 244u: { return vec3<f32>(0.977, 0.0, 0.215); }   // sprit
        case 245u: { return vec3<f32>(-0.148, 0.0, 0.989); }  // fore course
        case 246u: { return vec3<f32>(0.560, 0.0, 0.829); }   // merchant ensign
        case 247u, 249u, 250u: { return vec3<f32>(1.0, 0.0, 0.0); }
        case 248u: { return vec3<f32>(0.0, 0.0, 1.0); }
        default: { return vec3<f32>(0.243, 0.0, 0.970); }
    }
}

// xyz = signed fullness, d/du, d/dv. One slow fill arrives first;
// the smaller diagonal crease crosses the loaded cloth afterwards.
fn course(kind: u32, u: f32, v: f32, tick: f32, bias: f32) -> vec3<f32> {
    let a = tick * 7.0 + bias - 1.27 * u - 0.81 * v;
    let b = tick * 13.0 + 1.63 * bias - 7.08 * u + 2.37 * v;
    // The sculpt already carries the mean belly. Let some of its
    // load go on the downstroke rather than inflating it twice.
    let wind = 0.006 + 0.029 * sin(a) + 0.011 * sin(b);
    let slope = 0.029 * cos(a) * vec2<f32>(-1.27, -0.81)
              + 0.011 * cos(b) * vec2<f32>(-7.08, 2.37);
    // All four hems, including the oblique head and the fishing
    // boat's foot rope, stay on their original animated tracks.
    let bow = 4.0 * u * (1.0 - u);
    let fall = 4.0 * v * (1.0 - v);
    let load = bow * fall;
    let seam = vec2<f32>((4.0 - 8.0 * u) * fall, (4.0 - 8.0 * v) * bow);
    // A battened panel only takes up the slack in its existing arc.
    let give = select(select(1.0, 0.83, kind == 241u || kind == 244u), 0.39, kind == 242u);
    return vec3<f32>(wind * load, wind * seam + slope * load) * give;
}

fn pennon(kind: u32, u: f32, v: f32, tick: f32, bias: f32) -> vec3<f32> {
    // Side hoist, hanging horsehair standard, or bronze-bound top.
    let hung = kind == 248u;
    let x = max(0.0, (select(u, v, hung) - 0.042) / 0.958);
    let tail = x * x * (2.0 - x);
    let grad = (4.0 * x - 3.0 * x * x) / 0.958;
    var weight = tail;
    var edge = select(vec2<f32>(grad, 0.0), vec2<f32>(0.0, grad), hung);
    if kind == 249u {
        let free = saturate((v - 0.095) / 0.59);
        let loose = free * free * (3.0 - 2.0 * free);
        edge = edge * loose + vec2<f32>(0.0, tail * 6.0 * free * (1.0 - free) / 0.59);
        weight *= loose;
    }
    let sway = tick * 15.0 + bias - 3.64 * u - 0.72 * v;
    let flick = tick * 21.0 + 0.83 * bias - 5.62 * u + 1.47 * v;
    let wave = 0.103 * sin(sway) + 0.024 * sin(flick);
    let slope = 0.103 * cos(sway) * vec2<f32>(-3.64, -0.72)
              + 0.024 * cos(flick) * vec2<f32>(-5.62, 1.47);
    let give = select(select(0.73, 0.86, kind == 247u || kind == 250u), 0.44, hung);
    return vec3<f32>(weight * wave, edge * wave + weight * slope) * give;
}

fn billow(base: Pose, rest: vec3<f32>, cut: vec4<u32>, time: f32, strength: f32) -> Pose {
    if cut.x < 239u || cut.x > 250u || strength <= 0.0 { return base; }
    let uv = vec2<f32>(cut.yz) / 255.0;
    let span = f32(cut.w) / 128.0;
    let tick = time * 0.261799388;
    if cut.x == 239u {
        // Heavy felt over five ash ribs. The two skins are only 0.006
        // tiles apart: use one height function, never their own normals.
        let bay = 12.566371 * round(12.0 * uv.x) / 12.0;
        let side = sin(3.141593 * uv.y);
        let pulse = 0.006 * strength * side * (sin(tick*12.0 - bay*0.38) - 0.44);
        let lift = pulse*sin(bay)*sin(bay);
        let tilt = pulse*sin(2.0*bay)*12.566371 / max(span,0.1);
        let n = normalize(base.normal - vec3<f32>(0.0,0.0,tilt*base.normal.y));
        return Pose(base.position + vec3<f32>(0.0,lift,0.0), n);
    }
    let bias = rest.y * 0.92 + f32(cut.x - 240u) * 0.53;
    var response: vec3<f32>;
    if cut.x < 246u {
        response = course(cut.x, uv.x, uv.y, tick, bias);
    } else {
        response = pennon(cut.x, uv.x, uv.y, tick, bias);
    }
    let axis = pressure_axis(cut.x);
    let at = base.position + axis * (span * strength * response.x);
    // Inverse transpose of the pressure displacement. The normal
    // turns on both sides without pulling apart the sewn silhouette.
    let across = vec3<f32>(axis.z, 0.0, -axis.x) * select(1.0, -1.0, cut.x == 243u);
    let rise = select(1.0, -1.0, cut.x >= 246u);
    let gradient = across * response.y + vec3<f32>(0.0, rise * response.z, 0.0);
    let n = normalize(base.normal - gradient * (strength * dot(axis, base.normal)));
    return Pose(at, n);
}
