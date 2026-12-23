//! Recut the mounted figure in bind space. A material boundary often
//! duplicates a whole row of vertices: shape panels in position, not
//! vertex order, so piping, inlaid crosses and matching edges move together.
use super::*;

fn ramp(a: f32, b: f32, x: f32) -> f32 {
    let u = ((x - a) / (b - a)).clamp(0., 1.);
    u * u * (3. - 2. * u)
}

struct Cut {
    shoulder: f32,
    centre: f32,
    armour: f32,
}

impl Cut {
    // The short blue saddlecloth wraps over the rump in just two long
    // triangles per side. Seat the bridge high enough for the *chord* to
    // clear the hip, not just the seam at the spine. Include the cross,
    // which is cut directly into this panel.
    fn blanket(&self, p: Vec3) -> Vec3 {
        let mut q = self.cloth(p);
        let side = p.x.abs();
        let over = ramp(8., -118., p.z) * ramp(354., 492., p.y);
        let spine = ramp(0., 106., side);
        // Re-seat the centre seam on a low arch. The cantle end needs
        // more clearance than the croup: its diagonal spans the saddle.
        let ridge = ramp(480., 536., p.y) * ramp(98., 0., side);
        let arch = 557. - 0.0008 * (p.z + 190.).powi(2);
        q.y += over * 39. * spine + ridge * (arch - q.y) * 0.85;
        q.y += ramp(20., -82., p.z) * ramp(345., 434., p.y) * spine * ramp(-226., -122., p.z) * 31.;
        q.y += ramp(-170., -93., p.z) * ramp(42., -62., p.z) * ramp(421., 511., p.y) * 10.;
        q.y += ramp(-168., -89., p.z) * ramp(30., -55., p.z) * ramp(378., 429., p.y) * 27.;
        q.x += p.x.signum() * (over * ramp(15., 87., side) * 21. + ramp(-311., -331., p.z) * 4.);
        q.z -= over * ramp(122., 0., side) * 14.;

        // The decimated near-side inlay has two blue wedges across
        // the arms of the cross. Reposition the shared corners of the
        // embroidery and backing together, without changing face colours.
        if p.x > 0. && (-220.0..-145.0).contains(&p.z) {
            let corner =
                |y: f32, z: f32| ramp(7., 0., (p.y - y).abs()) * ramp(7., 0., (p.z - z).abs());
            let tip = corner(404., -164.);
            q.y += corner(377., -204.) * 24. - corner(459., -204.) * 27. - tip * 12.;
            q.z -= corner(428., -181.) * 15. + corner(400., -193.) * 10. + tip * 3.;
        }
        q
    }

    fn scout_sleeve(&self, p: Vec3, under: bool) -> Vec3 {
        let mut q = self.jacket(p);
        let side = p.x.abs();
        // The layered tunic peaks only six millimetres below the leather.
        // Pull it down inside the stiff cap rather than widening the plate.
        if under {
            q.y -= ramp(34., 75., side) * ramp(739., 783., p.y) * 14.;
        } else {
            q.y += ramp(44., 69., side)
                * ramp(743., 792., p.y)
                * ramp(141., 110., side)
                * ramp(85., 36., (p.z - self.centre).abs())
                * 8.;
        }
        q
    }

    // Mounted rigs sit at different heights. The outside of a rigid
    // pauldron extends far beyond the soft sleeve on a mounted archer.
    fn measure(rig: &Rig<'_>) -> Option<Self> {
        let mut lo = Vec3::splat(f32::MAX);
        let mut hi = Vec3::splat(f32::MIN);
        for (i, &point) in rig.positions.iter().enumerate() {
            if !matches!(rig.bone(i), "Clavicle.L" | "Clavicle.R") {
                continue;
            }
            let p = Vec3::from(point) * 1000.;
            if p.z.abs() < 105. && p.x.abs() < 170. && (680.0..880.0).contains(&p.y) {
                hi = hi.max(p);
                lo = lo.min(p);
            }
        }
        if hi.x < 65. || lo.x > -65. || hi.y - lo.y < 22. {
            return None;
        }
        Some(Self {
            shoulder: hi.y,
            centre: (lo.z + hi.z) * 0.5,
            armour: ramp(95., 137., hi.x.max(-lo.x)),
        })
    }

    fn jacket(&self, p: Vec3) -> Vec3 {
        let side = p.x.abs();
        let forward = p.z - self.centre;
        let depth = self.shoulder - p.y;
        // Let the shoulder roll over the upper arm, not out like a
        // horizontal plate. A raised ridge runs from the collar into
        // the cap. The lower lames turn down and in, clear of the elbow.
        let cap = ramp(32., 79., side)
            * ramp(199., 157., side)
            * ramp(125., 80., forward.abs())
            * ramp(115., 46., depth)
            * ramp(-23., 0., depth);
        let hard = self.armour;
        let ridge = ramp(39., 76., side) * ramp(140., 85., side) * ramp(69., 0., forward.abs());
        let dome = 17. * ridge * ramp(78., 6., depth)
            - 11. * ramp(86., 153., side)
            - 7. * ramp(24., 75., forward.abs());
        let tuck =
            (side - 46.).max(0.) * (0.064 + 0.14 * hard) + hard * 4.2 * ramp(38., 73., depth);
        let mut q = p;
        q.x -= p.x.signum() * cap * tuck;
        q.z -= forward * cap * (0.07 + 0.16 * hard);
        q.y += cap * dome * (0.41 + 0.59 * hard);

        // The gorget and the saddle stay fixed. Carry a slight medial
        // keel into the breast and a concave waist under the lower ribs.
        let torso = ramp(124., 66., side) * ramp(126., 82., forward.abs());
        let waist = ramp(74., 137., depth) * ramp(195., 145., depth);
        let breast = ramp(5., 56., depth) * ramp(137., 71., depth);
        let front = ramp(-13., 28., forward);
        q.x -= p.x * torso * (0.095 * waist + 0.055 * breast);
        q.z += torso * front * (breast * (4. + 8. * ramp(71., 0., side)) - 4. * waist);
        q
    }

    // Two panels straddle the saddle. Keep the stirrup leathers clear
    // and shape a few large flutes, opening below the seat and turning
    // back in at the braid. Shallow folds under the separately modelled
    // heraldry keep the embroidered patch against its backing.
    fn cloth(&self, p: Vec3) -> Vec3 {
        let side = p.x.abs();
        let rear = ramp(-35., -132., p.z);
        let fore = ramp(38., 108., p.z) * ramp(304., 233., p.z);
        let apron = rear + fore;
        let flank = ramp(26., 104., side) * apron;
        let drop = ramp(601., 325., p.y);
        let hem = ramp(409., 308., p.y);
        let sweep = (p.z + 0.16 * (p.y - 390.) + 8. * p.x.signum()) * 0.052;
        let tall = ramp(814., 850., self.shoulder);
        // Short blankets have a bias-cut hem made of long, fine triangles.
        // Keep it taut; the deeper panels can flare freely at the braid.
        let slack = tall + (1. - tall) * ramp(356., 450., p.y);
        let fold = slack * (sweep.sin() + 0.39 * (sweep * 1.58 + 1.).sin());
        let mut q = p;
        // The short saddle blanket lies too close to the projecting
        // hip. Lift the top course as it passes over the haunch.
        let haunch = rear * ramp(-398., -285., p.z) * ramp(349., 462., p.y);
        let lift = (1. - tall) * haunch;
        q.y += lift * (10. + 8. * ramp(115., 39., side));
        let fullness = drop * (6. + fold * (3.8 + 7.5 * hem));
        let roll = 4.5 * ramp(317., 282., p.y);
        q.x += p.x.signum() * flank * (5. + fullness - roll + 17. * lift);
        q.y += flank * hem * (13. + 8. * fold + 9. * fore);
        q.z -= flank * hem * (11. + 6. * slack * sweep.cos());
        // Roll the free inside edge under the centre binding over the
        // croup. The outer skirt and heraldry keep their original height.
        let crown = tall * rear * ramp(543., 600., p.y) * ramp(111., 65., side);
        q.y += crown * (9. - 18. * ramp(0., 46., side));
        q
    }
}

pub(super) fn shape(rig: &Rig<'_>, out: &mut [Vec3], skin: &[bool]) {
    let Some(cut) = Cut::measure(rig) else {
        return;
    };
    // This atlas island includes the whole short blanket, its turned
    // edge and heraldry. Require the complete cut; other regional kits
    // share individual coordinates but have a different panel pattern.
    let short = |i: usize| {
        let [u, v] = rig.uv[i];
        u > 0.815 && (0.284..0.334).contains(&v) && rig.bone(i) == "Withers" && !skin[i]
    };
    let scout = (0..rig.positions.len()).filter(|&i| short(i)).count() == 293;
    for (i, ((dst, &point), &horse)) in out.iter_mut().zip(rig.positions).zip(skin).enumerate() {
        if horse {
            continue;
        }
        let p = Vec3::from(point) * 1000.;
        let q = match rig.bone(i) {
            "Withers" if scout && short(i) => cut.blanket(p),
            "Withers" | "Tail" if (235.0..666.0).contains(&p.y) => cut.cloth(p),
            "Clavicle.L" | "Clavicle.R" | "Arm.L" | "Arm.R" | "Spine" | "Chest" | "Fore.L"
            | "Fore.R" | "Pelvis" | "Neck" | "Thigh.L" | "Thigh.R" => {
                if scout {
                    let [u, v] = rig.uv[i];
                    cut.scout_sleeve(p, u > 0.815 && v < 0.08)
                } else {
                    cut.jacket(p)
                }
            }
            _ => continue,
        };
        if q != p {
            *dst = q * 0.001;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_rim_rolls_below_the_cap_and_the_stirrup_stays_put() {
        let knight = Cut {
            shoulder: 854.,
            centre: -17.,
            armour: 1.,
        };
        let ridge = Vec3::new(75., 848., -14.);
        let rim = Vec3::new(147., 809., -14.);
        let leather = Vec3::new(-187., 374., -22.);
        assert!(knight.jacket(ridge).y > ridge.y + 10.);
        assert!(knight.jacket(rim).x < rim.x - 15.);
        assert!(knight.jacket(rim).y < rim.y);
        assert_eq!(knight.cloth(leather), leather);
        // An actual slender triangle along the light saddle blanket.
        // A full-length ripple here would fold it inside out.
        let scout = Cut {
            shoulder: 796.,
            ..knight
        };
        let hem = [
            Vec3::new(-144., 334., -164.),
            Vec3::new(-150., 339., -204.),
            Vec3::new(-158., 345., -238.),
        ];
        let normal = |[a, b, c]: [Vec3; 3]| (b - a).cross(c - a);
        assert!(normal(hem).dot(normal(hem.map(|v| scout.cloth(v)))) > 0.);
    }
}
