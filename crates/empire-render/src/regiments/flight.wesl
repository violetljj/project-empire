// A strip of cloth curves but cannot simply stretch to reach a displaced
// vertex. Integrate unit tangents from the ties along each cut warp.
// The normal uses the changing width of the same strip, not a decal.
import package::life::linen::valley_wind;

struct Fly {
    at: vec3<f32>,
    n: vec3<f32>,
    light: f32,
}

fn field_silk(
    p: vec3<f32>, rest: vec3<f32>, seed: f32, tag: u32,
    x: vec3<f32>, y: vec3<f32>, z: vec3<f32>,
) -> Fly {
    let tau = 6.283185307;
    let clock = f32(tag & 65535u) * (tau / 65536.0);
    let scale = max(0.01, length(x));
    let axis = vec2<f32>(0.86841745, -0.49583378);
    let warp = (x * axis.x + z * axis.y) / scale;
    let normal_axis = (z * axis.x - x * axis.y) / scale;
    let basis = mat3x3<f32>(warp, normalize(y), normal_axis);
    // A fork is cut out of a full sheet after draping. Its short inside
    // edge can't catch up with the corners because it has the same UV.
    let span = max(0.0, dot(rest.xz, axis));
    let height = (1.412 - rest.y) * 1.89;
    let reach = span * scale;
    let pole = p - warp * reach - y * rest.y;
    let air = valley_wind(pole, clock);
    let free = select(1.0, 0.19, (tag & 0x80000000u) != 0u);
    let tension = f32((tag >> 25u) & 63u) / 31.0 - 1.0;
    let gust = saturate(air + 0.27 * tension);
    let pull = (0.44 + 0.56 * gust) * free;
    let sag = 0.041 * (gust - 0.84) * free;
    let yarn = f32((tag >> 16u) & 511u) * (tau / 512.0);
    // The whole sheet veers with the gust. Pleats migrate diagonally but
    // the air lifts an entire cross-thread together. Lifting isolated
    // corners at opposite phases would pull the embroidery out of shape.
    let bank = free * (0.124 * sin(clock * 107.0 - dot(pole.xz, vec2<f32>(0.48,0.36)))
                       + 0.053 * cos(clock * 143.0 + yarn));
    let shear = vec2<f32>(-0.54, 0.88);
    let phase = vec2<f32>(clock * 202.0 + seed + 0.72 * air, clock * 327.0 + seed * 2.59 + yarn);
    let tilt = shear * (0.55 - height);
    let ct = cos(tilt);
    let st = sin(tilt);
    let wave = phase + shear * height;
    let hz = vec2<f32>(11.24, 19.45);
    let ripple = vec2<f32>(0.55, 0.202) * pull;
    let loft = vec2<f32>(0.04384, -0.01792) * pull;
    // Rotate the two phasors at fixed increments. Only the shallow
    // gather at the brass eyes needs a third, local harmonic.
    let step = -hz * (span * 0.125);
    let ds = sin(step);
    let dc = cos(step);
    var s = sin(wave + 0.5 * step);
    var c = cos(wave + 0.5 * step);
    var along = vec3<f32>(0.0);
    var edge = vec3<f32>(0.0);
    for (var i = 0u; i < 8u; i += 1u) {
        let u = span * ((f32(i) + 0.5) * 0.125);
        let pleat = height * 11.52 + 0.47 + u * 5.4;
        let fade = max(0.0, 1.0 - u * 4.1);
        let gather = 0.127 * fade * fade;
        let fold = bank + dot(ripple,s) + gather * sin(pleat);
        let rise = dot(loft,c * ct - s * st) + sag;
        let d = vec3<f32>(1.0,rise,fold);
        let inv = inverseSqrt(dot(d,d));
        let tangent = d * inv;
        along += tangent;
        // Differentiate the normalised tangent down the material.
        let dh = dot(ripple * shear,c) + 11.52 * gather * cos(pleat);
        edge += (vec3<f32>(0.0,0.0,dh) - tangent * (tangent.z * dh)) * inv;
        let next = s * dc + c * ds;
        c = c * dc - s * ds;
        s = next;
    }
    let stroke = along * 0.125 - vec3<f32>(1.0,0.0,0.0);
    let up = vec3<f32>(0.0,1.0,0.0) - edge * (1.89 * 0.125 * reach / max(0.01,length(y)));
    // Evaluate at the edge, not at the last quadrature midpoint.
    let ends = sin(wave - hz * span);
    let endc = cos(wave - hz * span);
    let eye = max(0.0, 1.0 - span * 4.1);
    let fold = bank + dot(ripple,ends) + 0.127 * eye * eye * sin(height * 11.52 + 0.47 + span * 5.4);
    let tip = vec3<f32>(1.0,dot(loft,endc * ct - ends * st) + sag,fold);
    let normal = normalize(basis * cross(tip,up));
    let roll = pull * dot(vec2<f32>(0.184,0.083),endc);
    let seam = smoothstep(0.0,0.18,span);
    let light = 0.78 + seam * 0.133 + roll - 0.12 * (1.0 - seam) * cos(height * 11.52);
    return Fly(p + basis * stroke * reach, normal, light);
}
