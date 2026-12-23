//! Re-cut the existing mount, not the rider or a separate shell. All
//! measurements below use the tall chestnut's bind millimetres as a form.
use super::*;
// Some barding uses the same eight limb bones. Only the continuous
// surface containing all four soles is flesh. Weld atlas and normal
// seams for connectivity only; indices and original UVs stay untouched.
pub(super) fn skin(rig: &Rig<'_>, panels: &[usize]) -> Option<Vec<bool>> {
    if !rig.names.contains(&Some("HorseHead")) {
        return None;
    }
    let mut soles = [None; 4];
    for (i, &[x, y, z]) in rig.positions.iter().enumerate() {
        if y < 0.006 {
            let slot = match rig.bone(i) {
                "Front.L.lower" | "Front.R.lower" if z > 0.1 => Some(usize::from(x > 0.)),
                "Hind.L.lower" | "Hind.R.lower" if z < -0.15 => Some(2 + usize::from(x > 0.)),
                _ => None,
            };
            if let Some(slot) = slot {
                soles[slot] = Some(i);
            }
        }
    }
    let [Some(a), Some(b), Some(c), Some(d)] = soles else {
        return None;
    };
    let body = panels[a];
    if [b, c, d].iter().any(|&i| panels[i] != body) {
        return None;
    }
    Some(panels.iter().map(|&id| id == body).collect())
}

fn ramp(v: f32) -> f32 {
    let t = v.clamp(0., 1.);
    t * t * (3. - 2. * t)
}

// Height, lateral and longitudinal centres, change in breadth and depth,
// then sweep towards the toe. These sections describe the limb, not its
// weights: the hock and the carpus straddle the upper/lower bone split.
const FORE: &[[f32; 6]] = &[
    [7., 64., 212., 0., 0., 0.],
    [27., 62., 203., 0.16, 0.13, 1.],
    [44., 60., 196., -0.07, -0.09, 0.],
    [70., 56., 180., 0.12, 0.12, -4.],
    [104., 56., 180., -0.06, -0.08, 0.],
    [149., 54., 181., 0.02, 0.03, 4.],
    [185., 53., 187., -0.12, 0.04, 8.],
    [211., 55., 186., -0.08, -0.07, 3.],
    [253., 63., 187., 0.21, 0.19, 1.],
    [286., 71., 192., 0.23, 0.25, -3.],
    [323., 75., 190., 0.11, 0.13, -3.],
    [364., 80., 183., 0., 0., 0.],
];

const HIND: &[[f32; 6]] = &[
    [7., 66., -292., 0., 0., 0.],
    [27., 65., -300., 0.14, 0.14, 1.],
    [44., 61., -310., -0.06, -0.1, 0.],
    [70., 58., -327., 0.09, 0.07, -4.],
    [115., 56., -334., -0.12, -0.12, 0.],
    [166., 53., -342., -0.12, -0.12, -1.],
    [207., 51., -342., -0.14, -0.10, -6.],
    [236., 57., -338., -0.08, 0.06, -9.],
    [258., 66., -323., 0.02, -0.04, 2.],
    [292., 72., -306., 0.22, 0.19, 9.],
    [330., 72., -299., 0.25, 0.25, 10.],
    [365., 75., -285., 0.09, 0.14, 5.],
    [397., 80., -280., 0., 0., 0.],
];

fn limb(p: Vec3) -> Vec3 {
    let fore = p.z > 0.;
    let sections = if fore { FORE } else { HIND };
    let Some(pair) = sections.windows(2).find(|w| p.y <= w[1][0]) else {
        return Vec3::ZERO;
    };
    let a = pair[0];
    let b = pair[1];
    let t = ((p.y - a[0]) / (b[0] - a[0])).clamp(0., 1.);
    let [_, x, z, breadth, depth, sweep]: [f32; 6] =
        std::array::from_fn(|i| a[i] + (b[i] - a[i]) * t);
    let across = (p.x.abs() - x).clamp(-38., 45.);
    let along = (p.z - z).clamp(-49., 49.);
    // Keep the flexor tendon narrower than the front of the cannon.
    // Above the elbow blend out before crossing the centre of the chest.
    let tendon = ramp((-along - 4.) / 13.) * ramp((p.y - 66.) / 25.) * ramp((174. - p.y) / 32.);
    let join = ramp(p.x.abs() / 38.) * ramp((120. - (p.z - z).abs()) / 60.);
    Vec3::new(
        p.x.signum() * across * (breadth - 0.14 * tendon),
        0.,
        sweep + depth * along - 2. * tendon,
    ) * join
}

fn mass(p: Vec3) -> Vec3 {
    let side = p.x.signum();
    let x = p.x.abs();
    let lobe = |u: f32, v: f32| (1. - u * u - v * v).max(0.).powi(2);
    let outer = ramp((x - 27.) / 70.);
    // Deltoid and the longer diagonal blade behind it; leave a hollow
    // at the separation from the breast and the elbow.
    let shoulder = lobe(
        (p.y - 382.) / 113.,
        (p.z - 199. + (p.y - 382.) * 0.42) / 93.,
    );
    let blade = lobe(
        (p.y - 460.) / 125.,
        (p.z - 105. + (p.y - 460.) * 0.32) / 92.,
    );
    let chest = lobe((p.y - 397.) / 99., (x - 56.) / 67.) * ramp((p.z - 178.) / 76.);
    let seam = lobe(
        (p.y - 421.) / 100.,
        (p.z - 149. + (p.y - 421.) * 0.39) / 34.,
    );
    // Stifle projects forward of the hock; the hamstring turns back
    // into the gluteal mass rather than swelling the entire barrel.
    let thigh = lobe(
        (p.y - 394.) / 133.,
        (p.z + 253. + (p.y - 394.) * 0.32) / 101.,
    );
    let haunch = lobe((p.y - 490.) / 122., (p.z + 297.) / 111.);
    let ham = lobe((p.y - 421.) / 110., (p.z + 348.) / 67.);
    let width = 17. * shoulder + 10. * blade - 5. * seam + 18. * thigh + 15. * haunch + 10. * ham;
    Vec3::new(
        side * (outer * width + 3. * chest),
        -6. * chest + outer * (5. * haunch - 4. * shoulder),
        16. * chest + outer * (5. * shoulder + 7. * thigh - 11. * ham),
    )
}

// Conservative local clearance to tack and cloth. Inflating around a
// nearest-vertex sample alone can pierce a broad, sparsely tessellated skirt.
struct Cover {
    min: Vec3,
    max: Vec3,
}

impl Cover {
    fn room(&self, p: Vec3) -> f32 {
        (self.min - p).max(p - self.max).max_element().max(0.)
    }
}

// saddle::Part::Gaze is the only mounted part with Y, and always
// sets X as well. On welded horse skin X=0 leaves Y free for a muscle
// envelope; refine::round will interpolate it like the other weights.
fn muscle(p: Vec3, clearance: f32) -> u8 {
    let front = p.z > 0.;
    let centre = if front { 188. } else { -291. };
    let limb = ramp((p.y - 204.) / 75.) * ramp((531. - p.y) / 113.);
    let side = ramp((p.x.abs() - 39.) / 52.);
    let along = ramp((132. - (p.z - centre).abs()) / 95.);
    let room = ramp((clearance - 4.) / 14.);
    (255. * limb * side * along * room).round() as u8
}

pub(super) fn shape(rig: &Rig<'_>, out: &mut [Vec3], body: &[bool], masks: &mut [[u8; 4]]) {
    let mut low = Vec3::splat(f32::INFINITY);
    let mut high = Vec3::splat(f32::NEG_INFINITY);
    for (p, &skin) in rig.positions.iter().zip(body) {
        if skin && p[1] < 0.006 {
            low = low.min(Vec3::from(*p));
            high = high.max(Vec3::from(*p));
        }
    }
    // Hoof spacing distinguishes long-legged chestnuts, compact scouts
    // and the broader dun build, independently of armour or ear height.
    let span = high - low;
    let long = span.z / 563.17;
    let height = long * if span.x > span.z * 0.37 { 0.947 } else { 1. };
    let size = Vec3::new(span.x / 191., height, long);
    if size.min_element() < 0.00075 || size.max_element() > 0.00125 {
        return;
    }
    let mut covers = Vec::new();
    for face in rig.indices.as_chunks::<3>().0 {
        if body[face[0] as usize] {
            continue;
        }
        let point = |i: usize| Vec3::from(rig.positions[face[i] as usize]) / size;
        let (a, b, c) = (point(0), point(1), point(2));
        let min = a.min(b).min(c);
        let max = a.max(b).max(c);
        if min.y < 625. && max.y > 140. && min.x < 206. && max.x > -206. {
            covers.push(Cover { min, max });
        }
    }
    for (i, &is_body) in body.iter().enumerate() {
        if !is_body {
            continue;
        }
        let rest = Vec3::from(rig.positions[i]);
        let p = rest / size;
        if p.y <= 7. || p.y > 615. || p.z < -413. || p.z > 309. {
            continue;
        }
        let mut delta = limb(p);
        if p.y > 254. {
            delta += mass(p);
        }
        if p.y > 130. && delta.length_squared() > 0.01 {
            let room = covers.iter().map(|cover| cover.room(p)).fold(45., f32::min);
            delta = delta.clamp_length_max((room - 3.).max(0.) * 0.55);
            if let Some(mask) = masks.get_mut(i)
                && mask[0] == 0
                && mask[1] == 0
            {
                mask[1] = muscle(p, room - delta.length());
            }
        }
        out[i] = rest + delta * size;
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn upper_limb_envelope_spares_contact_points_and_covered_skin() {
        let shoulder = Vec3::new(111., 375., 195.);
        assert_eq!(muscle(shoulder, 38.), 255);
        assert_eq!(muscle(shoulder, 3.), 0);
        assert_eq!(muscle(Vec3::new(-109., 336., -278.), 27.), 255);
        assert_eq!(muscle(Vec3::new(62., 31., 203.), 44.), 0);
        assert_eq!(muscle(Vec3::new(112., 415., -34.), 44.), 0);
        assert_eq!(muscle(Vec3::new(100., 375., -422.), 44.), 0);
    }
}
