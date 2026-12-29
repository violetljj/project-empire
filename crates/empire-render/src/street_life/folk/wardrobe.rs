use super::{
    BOOT, BRASS, Dye, Frame, HIDE, INK, IVORY, Kit, Pose, Quat, Role, Vec3, cap, join, quad, rod,
    shade,
};

pub(super) struct Cloth {
    pub(super) skin: Dye,
    pub(super) sleeve: Dye,
    pub(super) trim: Dye,
    pub(super) legs: Dye,
    coat: Dye,
    hair: Dye,
}

impl Cloth {
    pub(super) fn cut(style: &str, role: Role, variant: u32) -> Self {
        let (main, lining, trim, skin) = match style {
            "east_asia" => (
                [0.046, 0.16, 0.21],
                [0.45, 0.057, 0.024],
                IVORY,
                [0.66, 0.34, 0.17],
            ),
            "ironforge_guild" => (
                [0.4, 0.066, 0.032],
                [0.059, 0.083, 0.081],
                BRASS,
                [0.61, 0.29, 0.137],
            ),
            "byzantine_med" => (
                [0.25, 0.052, 0.172],
                [0.063, 0.214, 0.24],
                BRASS,
                [0.55, 0.247, 0.094],
            ),
            "meso_sun" => (
                [0.031, 0.33, 0.262],
                [0.59, 0.13, 0.026],
                IVORY,
                [0.412, 0.165, 0.065],
            ),
            "steppe_nomad" => (
                [0.26, 0.09, 0.042],
                [0.068, 0.28, 0.23],
                BRASS,
                [0.58, 0.268, 0.13],
            ),
            "desert_oasis" => (
                [0.068, 0.267, 0.287],
                [0.64, 0.307, 0.067],
                IVORY,
                [0.422, 0.166, 0.065],
            ),
            "nordic_viking" => (
                [0.108, 0.206, 0.208],
                [0.423, 0.189, 0.049],
                IVORY,
                [0.77, 0.413, 0.243],
            ),
            _ => (
                [0.112, 0.2, 0.34],
                [0.461, 0.102, 0.051],
                IVORY,
                [0.704, 0.345, 0.191],
            ),
        };
        let alternate = (variant & 1 != 0) ^ matches!(role, Role::Vendor | Role::Smith);
        let coat = if alternate { lining } else { main };
        let sleeve = if matches!(role, Role::Vendor | Role::Carrier) {
            IVORY
        } else {
            coat
        };
        let hair = match style {
            "nordic_viking" => [0.48, 0.216, 0.058],
            "east_asia" | "meso_sun" | "steppe_nomad" => INK,
            _ => BOOT,
        };
        Self {
            coat,
            sleeve,
            trim,
            skin,
            legs: shade(coat, 0.36),
            hair,
        }
    }
}

pub(super) fn dress(k: &mut Kit, pose: &Pose, c: &Cloth, role: Role) {
    let b = pose.body;
    let skirt = matches!(role, Role::Sweeper | Role::Vendor);
    let apron = matches!(role, Role::Smith | Role::Vendor);
    let lower = Frame {
        root: b.root,
        q: Quat::IDENTITY,
    };
    // Uneven knife pleats loosen below the belt. The right-hand apron
    // corner hangs lower; all its seams reuse the skirt's own sections.
    let belt = b.section::<16>(0.037, 0.084, 0.062);
    // Cloth pools outwards over bent knees rather than sinking through the
    // paving when the shutters fall. The waist still follows the torso.
    let crouch = ((0.31 - b.root.y) / 0.124).clamp(0., 1.);
    let hem = if skirt {
        (0.048 - b.root.y).max(-0.248)
    } else {
        -0.069
    };
    let flare = if skirt { 0.14 + 0.035 * crouch } else { 0.098 };
    let stride = pose.feet[0].z - pose.feet[1].z;
    let mut bottom = lower.section::<16>(hem, flare, flare * 0.83);
    let mut border = bottom;
    let mut pleat = bottom;
    for (i, point) in bottom.iter_mut().enumerate() {
        let (s, t) = (i as f32 * 2.34).sin_cos();
        let p = *point - lower.root;
        let drape = Vec3::new(p.x, 0., p.z);
        let bias = Vec3::new(
            -0.35 * b.root.x,
            0.01 * t + p.x * 0.08,
            0.028 * crouch - 0.47 * p.x * stride,
        );
        *point += drape * (0.107 * s) + bias;
        border[i] = *point + Vec3::Y * 0.016;
        pleat[i] = belt[i].lerp(border[i], 0.43) + drape * (0.12 + 0.054 * s);
    }
    for i in 0..16 {
        let j = (i + 1) % 16;
        let brightness = [0.9, 1.12, 0.74, 1., 1.05, 0.82, 1.13, 0.94][i % 8];
        let covered = apron && (1..=5).contains(&i);
        let cloth = if covered {
            if skirt { shade(IVORY, 0.82) } else { HIDE }
        } else {
            c.coat
        };
        let hem_dye = if covered {
            shade(cloth, 0.73)
        } else {
            shade(c.trim, 0.82)
        };
        quad(
            k,
            [bottom[i], border[i], border[j], bottom[j]],
            shade(hem_dye, brightness),
        );
        quad(
            k,
            [border[i], pleat[i], pleat[j], border[j]],
            shade(cloth, brightness),
        );
        quad(
            k,
            [pleat[i], belt[i], belt[j], pleat[j]],
            shade(cloth, brightness * 0.83),
        );
    }
    let waist = b.section::<16>(0.065, 0.081, 0.059);
    join(k, belt, waist, BOOT);
    let gather = b.section::<8>(0.063, 0.08, 0.058);
    let tuck = b.section(0.079, 0.095, 0.066);
    let fold = b.section(0.094, 0.089, 0.064);
    let chest = b.section(0.157, 0.104, 0.073);
    let shoulders = b.section(0.198, 0.099, 0.063);
    let neck = b.section(0.223, 0.04, 0.039);
    join(k, gather, tuck, shade(c.coat, 0.66));
    join(k, tuck, fold, shade(c.coat, 1.17));
    join(k, fold, chest, c.coat);
    join(k, chest, shoulders, c.coat);
    join(k, shoulders, neck, c.coat);
    join(k, neck, b.section(0.258, 0.034, 0.033), c.skin);
    let mut shawl = b.section::<8>(0.196, 0.099, 0.078);
    for (i, edge) in shawl.iter_mut().enumerate() {
        if i == 1 || i == 2 {
            *edge += b.q * Vec3::new(-0.008, -0.038, 0.011);
        }
    }
    let neckline = b.section(0.227, 0.046, 0.046);
    join(
        k,
        shawl,
        neckline,
        if apron { shade(c.coat, 0.73) } else { c.trim },
    );
    join(
        k,
        neckline,
        b.section(0.24, 0.044, 0.046),
        shade(c.trim, 0.83),
    );
    for s in [-1., 1.] {
        let tip = b.at(0.009 * s - 0.009, 0.15, 0.08);
        quad(
            k,
            [
                tip,
                b.at(0.059 * s, 0.195, 0.059),
                b.at(0.039 * s, 0.222, 0.035),
                b.at(-0.009, 0.183, 0.085),
            ],
            c.trim,
        );
    }
    k.boxed(
        b.at(0., 0.051, 0.061).to_array(),
        [0.033, 0.023, 0.011],
        BRASS,
    );
    if apron {
        let dye = if skirt { shade(IVORY, 0.86) } else { HIDE };
        if skirt {
            let knot = b.at(-0.018, 0.051, -0.069);
            k.boxed(knot.to_array(), [0.043, 0.023, 0.03], dye);
            for side in [-1., 1.] {
                k.linen(3, 5, |i, j| {
                    let u = i as f32 / 3. - 0.5;
                    let v = j as f32 / 5.;
                    let fold = (v * 9. + 1.7 * side).sin();
                    let fall = (0.157 + side * 0.022) * (1. - 0.28 * crouch);
                    let tied = Vec3::new(
                        0.024 * u + side * v * 0.058,
                        -v * (fall + side * u * 0.019),
                        -v * (0.056 + 0.016 * fold),
                    );
                    (knot + tied, Vec3::from(dye) * (0.82 + 0.17 * fold))
                });
            }
        }
        for s in [-1., 1.] {
            quad(
                k,
                [
                    b.at(0., 0.064, 0.068),
                    b.at(0.065 * s, 0.064, 0.061),
                    b.at(0.046 * s, 0.152, 0.07),
                    b.at(0., 0.146, 0.082),
                ],
                dye,
            );
            rod(
                k,
                b.at(0.043 * s, 0.144, 0.07),
                b.at(0.06 * s, 0.205, 0.041),
                0.013,
                HIDE,
            );
        }
    }
}

pub(super) fn head(k: &mut Kit, pose: &Pose, c: &Cloth, role: Role, style: &str, variant: u32) {
    let h = Frame {
        root: pose.body.at(0., 0.285, 0.014),
        q: pose.head,
    };
    let beard = matches!(role, Role::Smith) || (matches!(role, Role::Carrier) && variant & 1 == 1);
    let jaw = h
        .section::<10>(-0.053, 0.034, 0.04)
        .map(|v| v + h.q * Vec3::Z * 0.009);
    let cheek = h.section(-0.007, 0.055, 0.059);
    let lower = h.section(-0.031, 0.045, 0.055);
    let brow = h.section(0.035, 0.056, 0.06);
    let shadow = if beard { c.hair } else { shade(c.skin, 0.82) };
    join(k, jaw, lower, shadow);
    join(
        k,
        lower,
        cheek,
        if beard { shade(c.hair, 1.27) } else { c.skin },
    );
    join(k, cheek, brow, shade(c.skin, 0.94));
    if beard {
        join(
            k,
            h.section(-0.078, 0.019, 0.022)
                .map(|p| p + h.q * Vec3::Z * 0.022),
            jaw,
            shade(c.hair, 0.8),
        );
    }
    let crown = h.section(0.072, 0.039, 0.043);
    join(k, brow, crown, c.hair);
    cap(k, crown, c.hair);
    let down = h.section::<10>(-0.039, 0.062, 0.069);
    for i in 5..10 {
        let j = (i + 1) % 10;
        quad(k, [down[i], brow[i], brow[j], down[j]], c.hair);
    }
    for side in [-1., 1.] {
        let x = 0.023 * side;
        let eye = h.at(x, 0.004, 0.055);
        quad(
            k,
            [
                h.at(0.011 * side, 0.004, 0.058),
                eye + h.q * Vec3::Y * 0.004,
                h.at(0.034 * side, 0.007, 0.05),
                eye - h.q * Vec3::Y * 0.004,
            ],
            INK,
        );
        rod(
            k,
            h.at(x * 0.49, 0.013, 0.057),
            h.at(x * 1.49, 0.016, 0.051),
            0.004,
            c.hair,
        );
        let ear = Frame {
            root: h.at(side * 0.055, -0.003, -0.002),
            q: h.q,
        };
        join(
            k,
            ear.section::<5>(-0.014, 0.006, 0.006),
            ear.section(0.011, 0.009, 0.012),
            c.skin,
        );
        k.face(
            &[
                h.at(0., 0.014, 0.057),
                h.at(0., -0.011, 0.073),
                h.at(0.012 * side, -0.014, 0.055),
            ]
            .map(|v| v.to_array()),
            shade(c.skin, 1.11),
        );
    }
    rod(
        k,
        h.at(-0.014, -0.022, 0.056),
        h.at(0.014, -0.022, 0.056),
        0.004,
        shade(c.skin, 0.42),
    );
    let band = h.section::<10>(0.021, 0.066, 0.068);
    let rim = h.section(0.044, 0.069, 0.074);
    let fabric = if matches!(role, Role::Smith) {
        c.coat
    } else {
        IVORY
    };
    match style {
        "east_asia" if !matches!(role, Role::Smith) => {
            let brim = h.section(0.016, 0.114, 0.116);
            join(k, band, brim, HIDE);
            join(k, brim, h.section(0.106, 0., 0.), [0.65, 0.434, 0.176]);
        }
        "meso_sun" => {
            join(k, band, rim, c.trim);
            for i in -1..=1 {
                let t = i as f32;
                let base = h.at(0.037, 0.034, -0.046);
                let end = h.at(0.052 + 0.051 * t, 0.143 - 0.041 * t.abs(), -0.11);
                rod(k, base, end, 0.024, if i == 0 { c.coat } else { BRASS });
            }
        }
        "desert_oasis" => {
            let mid = h.section(0.047, 0.085, 0.082);
            let top = h.section(0.09, 0.061, 0.068);
            join(k, band, mid, IVORY);
            join(k, mid, top, shade(IVORY, 0.83));
            cap(k, top, IVORY);
            k.beam(
                h.at(-0.044, 0.04, -0.044).to_array(),
                h.at(-0.079, -0.112, -0.087).to_array(),
                0.067,
                0.022,
                IVORY,
            );
        }
        "steppe_nomad" | "byzantine_med" | "ironforge_guild" => {
            let (w, y, edge) = match style {
                "steppe_nomad" => (0.009, 0.119, BOOT),
                "byzantine_med" => (0.057, 0.104, BRASS),
                _ => (0.075, 0.078, HIDE),
            };
            let top = h.section(y, w, w);
            join(k, band, rim, edge);
            join(k, rim, top, c.coat);
            cap(k, top, c.coat);
        }
        _ => {
            let crown = h
                .section(0.075, 0.059, 0.066)
                .map(|v| v - h.q * Vec3::Z * 0.011);
            let top = h
                .section(0.093, 0.031, 0.034)
                .map(|v| v - h.q * Vec3::Z * 0.019);
            join(k, band, rim, shade(fabric, 0.85));
            join(k, rim, crown, fabric);
            join(k, crown, top, shade(fabric, 1.07));
            cap(k, top, fabric);
            let knot = h.at(0., 0.012, -0.064);
            let braid = h.at(0.031, -0.114, -0.071);
            if style == "nordic_viking" || !beard {
                let braid_section = |root, r| Frame { root, q: h.q }.section::<6>(0., r, r);
                let start = braid_section(knot, 0.036);
                let mid = braid_section(knot.lerp(braid, 0.55) - h.q * Vec3::Z * 0.016, 0.026);
                let end = braid_section(braid, 0.016);
                join(k, mid, start, c.hair);
                join(k, end, mid, shade(c.hair, 1.21));
                join(k, braid_section(braid - Vec3::Y * 0.016, 0.02), end, c.trim);
            }
        }
    }
}
