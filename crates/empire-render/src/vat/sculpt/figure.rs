//! Shape the whole cut of each garment. A coat can be weighted to Neck,
//! Spine and both thighs, and a shield may use only Fore.L. Classify
//! connected pieces first, then move all layers in one continuous field.
use super::*;

pub(super) fn shape(rig: &Rig<'_>, out: &mut [Vec3], panels: &[usize], crowns: &mut Vec<u32>) {
    // Units below are thousandths of a tile on the common standing rig.
    // Locate the same stations on the taller donor by the head base,
    // ignoring the height of crests, standards and headdresses.
    let mut heads = Vec::new();
    for (i, p) in rig.positions.iter().enumerate() {
        if rig.bone(i) == "Head" {
            heads.push(p[1]);
        }
    }
    if heads.is_empty() {
        return;
    }
    let low = heads.len() / 5;
    let (_, base, _) = heads.select_nth_unstable_by(low, f32::total_cmp);
    let unit = if *base > 0.651 { 0.001055 } else { 0.001 };
    let mut cuts = HashMap::<usize, Cut>::new();
    for (i, &id) in panels.iter().enumerate() {
        let p = Vec3::from(rig.positions[i]) / unit;
        cuts.entry(id).or_default().include(p, rig.bone(i));
    }
    // The leather plates are open crescents. When the lining is tucked
    // away the sky can be seen through the top. Bridge each inner rim
    // with its own eight boundary samples, retaining their exact skinning.
    if cuts.values().any(Cut::cap) {
        for (i, &id) in panels.iter().enumerate() {
            let cut = &cuts[&id];
            if id != i || !cut.cap() || cut.count != 64 {
                continue;
            }
            let mut rim: Vec<_> = (0..panels.len())
                .filter(|&j| {
                    let [x, y, z] = rig.positions[j].map(|v| v / unit);
                    panels[j] == id && y > cut.hi.y - 10. && x.abs() < 88. && (z + 13.).abs() < 28.
                })
                .collect();
            if rim.len() != 8 {
                continue;
            }
            let centre = rim
                .iter()
                .map(|&j| Vec3::from(rig.positions[j]))
                .sum::<Vec3>()
                / 8.;
            let angle = |j: usize| {
                let d = Vec3::from(rig.positions[j]) - centre;
                d.z.atan2(d.x)
            };
            rim.sort_by(|&a, &b| angle(b).total_cmp(&angle(a)));
            for j in 1..7 {
                crowns.extend([rim[0] as u32, rim[j] as u32, rim[j + 1] as u32]);
            }
        }
    }
    let mantle = cuts.values().any(Cut::mantle);
    let plated = cuts.values().any(Cut::cap);
    // A fully extended hand reaches lower than a fist or a closed
    // shield grip. Do not tighten the pre-bent fingers round a weapon.
    let mut open = [false; 2];
    for (i, p) in rig.positions.iter().enumerate() {
        if p[1] < 0.300 && matches!(rig.bone(i), "Fingers.L" | "Fingers.R") {
            open[usize::from(p[0] > 0.)] = true;
        }
    }
    for (i, (&id, dst)) in panels.iter().zip(out.iter_mut()).enumerate() {
        let cut = &cuts[&id];
        if open[usize::from(dst.x > 0.)] && matches!(rig.bone(i), "Fingers.L" | "Fingers.R") {
            *dst += relaxed_digits(*dst * 1000.) * 0.001;
            continue;
        }
        // The leather shield straps are separate narrow Fore.L pieces.
        let grip = cut.lo.x > 121. && cut.hi.z > 42. && cut.hi.y < 500.;
        // Keep rigid quiver slats and standard poles straight behind
        // the rolling shoulder. Their fittings share the chest bone.
        let spar = cut.hi.z < -30. && cut.hi.y - cut.lo.y > 112.;
        if cut.fixed || grip || spar || cut.head * 2 > cut.count || rig.bone(i) == "Head" {
            continue;
        }
        let source = Vec3::from(rig.positions[i]);
        let p = source / unit;
        let d = if cut.leg && cut.lo.y < 155. && cut.hi.y < 380. {
            leg(p)
        } else {
            let mut delta = garment(p) + cut.layer(p, plated, mantle);
            if cut.badge() && !mantle {
                // The sewn heraldry patch has its own coarser grid. Give
                // the embroidery room over the newly vaulted rib cage,
                // with the perimeter stitched back to the coat.
                let c = p - (cut.lo + cut.hi) * 0.5;
                delta.z +=
                    1.6 + 4.1 * (1. - ramp(22., 48., c.x.abs())) * (1. - ramp(22., 42., c.y.abs()));
            }
            delta
        };
        *dst = source + d * unit;
    }
}

struct Cut {
    lo: Vec3,
    hi: Vec3,
    count: usize,
    head: usize,
    leg: bool,
    fixed: bool,
}

impl Default for Cut {
    fn default() -> Self {
        Self {
            lo: Vec3::splat(f32::INFINITY),
            hi: Vec3::splat(f32::NEG_INFINITY),
            count: 0,
            head: 0,
            leg: false,
            fixed: false,
        }
    }
}

impl Cut {
    fn include(&mut self, p: Vec3, bone: &str) {
        self.lo = self.lo.min(p);
        self.hi = self.hi.max(p);
        self.count += 1;
        match bone {
            "Head" => self.head += 1,
            "Shin.L" | "Shin.R" | "Foot.L" | "Foot.R" | "Toes.L" | "Toes.R" => self.leg = true,
            "Thigh.L" | "Thigh.R" | "Pelvis" | "Spine" | "Chest" | "Neck" | "Clavicle.L"
            | "Clavicle.R" | "Arm.L" | "Arm.R" | "Fore.L" | "Fore.R" => (),
            // Includes palms, fingers, hands, bows, arrows and tools.
            _ => self.fixed = true,
        }
        self.fixed |= p.x.abs() > 193. || p.z.abs() > 112. || p.y > 623.;
    }

    // One-sided domed lamellae vs a single, continuous shoulder wrap.
    // Their underlying garments can share the same atlas and bones.
    fn cap(&self) -> bool {
        let span = self.hi - self.lo;
        !self.fixed
            && (self.lo.x > 26. || self.hi.x < -26.)
            && self.lo.y > 486.
            && self.hi.y < 610.
            && span.x > 72.
            && span.y > 45.
            && span.z > 112.
    }

    fn mantle(&self) -> bool {
        !self.fixed
            && self.lo.x < -115.
            && self.hi.x > 115.
            && self.lo.y > 456.
            && self.hi.y > 600.
            && self.hi.z > 82.
    }

    fn layer(&self, p: Vec3, plated: bool, mantle: bool) -> Vec3 {
        let Vec3 { x, y, z } = p;
        let u = x.abs();
        if self.cap() {
            // Crown the plate over the shoulder seam and let the turned
            // rim project past the brown sleeve at both front and back.
            let crown = ramp(self.lo.y + 7., self.hi.y, y);
            let neck = ramp(84., 41., u) * crown;
            return Vec3::new(
                x.signum() * (2.8 - 9.5 * neck),
                1.1 + 6.8 * crown - 6. * neck,
                (z + 13.) * 0.085,
            );
        }
        if self.mantle() {
            let drape = ramp(461., 510., y) * (1. - ramp(563., 598., y));
            let lap = swell(u, 52., 61.) * ramp(19., 62., z);
            return Vec3::new(0., -4.0 * lap, 11.5 * lap + 0.04 * z) * drape;
        }
        if (!plated && !mantle) || !(485.0..602.).contains(&y) {
            return Vec3::ZERO;
        }
        let coat = self.lo.x < -64. && self.hi.x > 64. && self.lo.y < 380. && self.hi.y > 540.;
        let lining = self.hi.y > 555. && self.lo.y < 478. && self.lo.z < 0. && self.hi.z > 10.;
        if !coat && !lining {
            return Vec3::ZERO;
        }
        let tuck = ramp(30., 80., u) * ramp(514., 585., y) * (1. - ramp(589., 602., y));
        // The upper coat formerly rose through the leather at the neck,
        // especially on the archer, whose smaller pads ride a little lower.
        let settle = if coat { 16. } else { 10. };
        let mut d = Vec3::new(-x.signum() * 6., -settle, -0.135 * (z + 10.)) * tuck;
        if mantle {
            d.z -= ramp(25., 61., z) * swell(y, 512., 58.) * 5.;
        }
        d
    }

    fn badge(&self) -> bool {
        self.lo.z > 34.
            && self.lo.x < -34.
            && self.hi.x > 34.
            && self.lo.y > 462.
            && self.hi.y < 571.
            && self.hi.y - self.lo.y > 70.
    }
}

fn ramp(from: f32, to: f32, v: f32) -> f32 {
    let t = ((v - from) / (to - from)).clamp(0., 1.);
    t * t * (3. - 2. * t)
}

fn swell(v: f32, at: f32, radius: f32) -> f32 {
    1. - ramp(0., radius, (v - at).abs())
}

// Each atlas hand has four parallel pads on one flex track. Bring
// the long hooked tips back towards the knuckles and let the little
// finger curl first. Leave the thumb, palm seam and authored pivot alone.
fn relaxed_digits(p: Vec3) -> Vec3 {
    let left = p.x > 0.;
    let t = ramp(341., 296., p.y);
    let across = p.z - if left { 15.5 } else { 10.5 };
    let outer = ramp(4., 22., -across);
    let scallop = (across * std::f32::consts::TAU / 10.6).cos();
    let knuckle = swell(p.y, 325., 9.);
    let tuck = t * t * (1.5 + outer * 3.0);
    let pad = 1.2 * knuckle + scallop * (0.75 * t + 0.65 * knuckle);
    Vec3::new(
        p.x.signum() * (pad - tuck),
        t * (5.6 + 2.5 * outer - 0.65 * scallop),
        t * (0.085 * across - 0.57 * (across * std::f32::consts::TAU / 10.6).sin()),
    )
}

fn leg(p: Vec3) -> Vec3 {
    let Vec3 { x, y, z } = p;
    if !(14.0..310.).contains(&y) {
        return Vec3::ZERO;
    }
    // The ankle sits behind the ball of the foot. The femur descends
    // out from the hip while the tibia leans forward towards the knee.
    let centre = 61. - 17. * ramp(70., 267., y);
    let across = x.abs() - centre;
    let depth = z + 25. - 11. * ramp(108., 200., y);
    let front = ramp(-16., 22., depth);
    let calf = swell(y, 147. - across * 0.22, 56.);
    let knee = swell(y, 195., 39.);
    let thigh = swell(y, 254., 60.);
    let ankle = swell(y, 59., 45.);
    let welt = swell(y, 109., 22.);
    let width = -0.15 * ankle + 0.075 * welt + 0.15 * calf - 0.125 * knee + 0.086 * thigh;
    let dx = (across * width + calf * 1.3) * x.signum() * ramp(0., 22., x.abs());
    // Fuller outside calf, a hollow behind the knee and a forward
    // patella. Keep the shin's front straighter than the back.
    let dz = depth * (-0.105 * ankle + 0.072 * welt + 0.11 * thigh) - calf * (6.6 - 6.0 * front)
        + knee * (4.6 + 1.8 * front)
        + 2.7 * front * thigh;
    let dy = 6.0 * swell(y, 195., 92.)
        + 2.8 * swell(y, 34., 21.) * front
        + welt * (0.08 * across - 0.055 * depth);
    Vec3::new(dx, dy, dz) * ramp(14., 33., y) * (1. - ramp(263., 310., y))
}

fn garment(p: Vec3) -> Vec3 {
    let Vec3 { x, y, z } = p;
    let u = x.abs();
    if !(145.0..612.).contains(&y) {
        return Vec3::ZERO;
    }
    let mut d = Vec3::ZERO;
    if y < 380. {
        // Pin the upper folds at the belt. A higher front slit reveals
        // the knees; the heavier side and rear panels hang lower.
        let radial = Vec2::new(x, z + 9.);
        let angle = x.atan2(z + 9.);
        let wave = (7. * angle + 0.7 + (y - 310.) * 0.009).sin() + 0.40 * (11. * angle - 0.8).cos();
        let loose =
            (1. - ramp(278., 361., y)) * ramp(145., 196., y) * ramp(43., 82., radial.length());
        let hem = radial.normalize_or_zero() * (3.2 + 3.8 * wave) * loose;
        let vent = swell(x, 0., 38.) * ramp(15., 63., z);
        d += Vec3::new(hem.x, (10. * vent - 2.8 + 1.6 * wave) * loose, hem.y);
    }

    // Separate the folds in the sleeve from the flanks by following
    // the oblique humerus. Blend through the armpit rather than
    // displacing adjacent shoulder plates by different bone names.
    let arm = ramp(71., 111., u) * (1. - ramp(40., 78., (z + 12.).abs()));
    let ribs = swell(y, 516., 83.);
    let belt = swell(y, 421., 69.) * (1. - ramp(91., 125., u));
    let front = ramp(0., 62., z + 9.);
    let back = ramp(0., 62., -z - 9.);
    let sternum = swell(u, 0., 98.);
    let blade = swell(u, 48., 52.);
    let body = Vec3::new(
        x * (0.065 * ribs - 0.122 * belt),
        (2.8 * front - 2.0 * back) * ribs,
        (front * (6.3 + 9.0 * sternum) - back * (2.3 + 5.7 * blade)) * ribs
            - (z + 8.) * 0.087 * belt,
    );
    // The purse and buckle use the front band as their frame. Cinch
    // the flanks and back without moving those samples on either rig.
    let free = 1.
        - ramp(0., 30., z)
            * (1. - ramp(85., 108., u))
            * ramp(315., 360., y)
            * (1. - ramp(424., 461., y));
    let axis = 104. + (536. - y) * 0.39;
    let elbow = swell(y, 443., 34.);
    let bicep = swell(y, 491., 52.);
    let bracer = swell(y, 411., 33.);
    let bulk = 0.15 * bicep - 0.126 * elbow + 0.137 * bracer;
    let sleeve = Vec3::new(
        x.signum() * (u - axis) * bulk,
        0.0,
        (z + 13.) * bulk + 3.4 * bicep - 2.9 * elbow,
    ) * ramp(388., 413., y);
    d += body.lerp(sleeve, arm) * free;

    // A sloping shoulder and a rounded crown, not a rectangular pad.
    // The point sits lower than the neck and turns slightly forward.
    let drop = ramp(60., 148., u) * ramp(471., 556., y);
    let round = swell(y, 537., 53.) - 1.38 * ramp(547., 592., y);
    let cuff = ramp(76., 135., u) * ramp(457., 516., y);
    d.x += x.signum() * (6.0 * round - 4.5) * cuff;
    d.y -= drop * (18.0 + 4.0 * ramp(20., 71., (z + 9.).abs()));
    d.z += 3.7 * drop + 0.098 * (z + 10.) * round * cuff;
    d * (1. - ramp(580., 612., y))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn hand_edits_fade_out_at_the_knuckles_and_curl_more_on_the_outside() {
        assert_eq!(relaxed_digits(Vec3::new(190., 342., 6.)), Vec3::ZERO);
        let middle = relaxed_digits(Vec3::new(182., 296., 15.5));
        let little = relaxed_digits(Vec3::new(188., 304., -6.));
        assert!(little.y > middle.y && little.x < middle.x && middle.y > 0.);
    }

    #[test]
    fn anatomical_stations_leave_ground_and_belt_anchors_in_place() {
        assert_eq!(leg(Vec3::new(63., 9., 36.)), Vec3::ZERO);
        assert!(leg(Vec3::new(82., 55., -25.)).x < -2.);
        assert!(leg(Vec3::new(85., 145., -45.)).z < -5.);
        assert!(leg(Vec3::new(55., 195., 20.)).z > 4.);
        assert_eq!(garment(Vec3::new(-83., 407., 35.)), Vec3::ZERO);
        assert!(garment(Vec3::new(74., 424., -9.)).x < -7.);
        assert!(garment(Vec3::new(0., 516., 80.)).z > 12.);
        assert!(garment(Vec3::new(135., 560., 25.)).y < -14.);
    }
}
