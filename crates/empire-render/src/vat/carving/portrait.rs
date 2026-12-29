//! Shallow relief in the measured sockets of the shared infantry face.
//! Leave skin, eye whites and cheek tones in the authored atlas. The
//! highlights come from a rolled plane, not a row of bright spheres.
use super::*;

pub(super) fn features(c: &mut Carver, nose: Vec3, scale: f32, brim: bool, wide: bool) {
    let Some(frame) = c.frame("Head") else {
        return;
    };
    let unit = scale * 0.001;
    let dark = if wide { [95, 62, 41] } else { [70, 46, 34] };
    let at = |x, y, z| nose + Vec3::new(x, y, z) * unit;
    for side in [-1., 1.] {
        let p = |x: f32, y, z| at(x * side, y, z);
        // The inner brow grows up from the bridge; the outer third
        // follows the orbital rim back into the temple.
        ridge(
            c,
            frame,
            [p(3., 15., -9.5), p(12., 17.5, -12.), p(23., 15., -19.5)],
            2.35 * unit,
            dark,
        );
        ridge(
            c,
            frame,
            [p(6., 9., -12.3), p(12., 10., -13.), p(20., 9., -17.)],
            1.45 * unit,
            [74, 44, 33],
        );
        ridge(
            c,
            frame,
            [p(1.4, -2.5, -4.), p(3.7, -2.3, -2.7), p(6., -2.3, -6.)],
            0.95 * unit,
            [100, 55, 40],
        );
        if !wide {
            // Split the moustache at the philtrum, leaving the mouth
            // visible. Kick the ends back into the jaw on either side.
            ridge(
                c,
                frame,
                [p(0.1, -9., -3.), p(7., -9.4, -2.8), p(16., -15., -10.)],
                3.15 * unit,
                [91, 57, 38],
            );
            ridge(
                c,
                frame,
                [p(10., -10., -5.), p(14., -13., -7.6), p(17., -19., -12.)],
                2.2 * unit,
                dark,
            );
        }
    }
    ridge(
        c,
        frame,
        [
            at(-12., -14., -11.),
            at(0., -13.3, -4.6),
            at(12., -14., -11.),
        ],
        1.0 * unit,
        [110, 59, 42],
    );
    if !brim {
        jaw(c, frame, nose, unit);
    }
}

// A five-vertex fold. Both ends disappear into the underlying sculpt.
// The tangent changes in depth as the cheek turns away from the light.
fn ridge(c: &mut Carver, frame: Frame, mut line: [Vec3; 3], h: f32, tint: [u8; 3]) {
    if line[0].x > line[2].x {
        line.reverse();
    }
    let [a, b, d] = line;
    let n = (d - a).cross(Vec3::Y).normalize();
    let base = c.vertices.len() as u32;
    let shade = tint.map(|v| (v as f32 * 0.76) as u8);
    for (p, normal, col) in [
        (a, n, shade),
        (b + h * (Vec3::Y - n * 0.50), n + Vec3::Y * 0.85, tint),
        (b + n * h * 0.32, n, tint),
        (b - h * (Vec3::Y + n * 0.72), n - Vec3::Y * 0.7, shade),
        (d, n, shade),
    ] {
        c.point(frame, p, normal.normalize(), col);
    }
    c.indices
        .extend([0, 2, 1, 0, 3, 2, 1, 2, 4, 2, 3, 4].map(|i| base + i));
}

fn jaw(c: &mut Carver, frame: Frame, nose: Vec3, unit: f32) {
    // A continuous sweep under the lower lip, through the projecting
    // chin, turning under into the neck. Keep a few lighter, uneven
    // planes on the sides instead of one smooth ball under the nose.
    for (level, (y, width, depth, turn, rise)) in [
        (-18., 26., -6., 26., 14.),
        (-23., 25., -1.4, 24., 10.),
        (-31., 21., -2.5, 20., 7.),
        (-37., 15., -9., 15., 5.),
        (-33., 13., -26., 7., 2.),
    ]
    .into_iter()
    .enumerate()
    {
        let base = c.vertices.len() as u32;
        for (j, u) in [-1.0_f32, -0.72, -0.36, 0., 0.36, 0.72, 1.]
            .into_iter()
            .enumerate()
        {
            let strand = [0., 1., -0.7, 1.4, -0.4, 0.6, 0.][j];
            let local = Vec3::new(
                width * u,
                y + rise * u * u - strand,
                depth - turn * u * u + strand,
            );
            let tilt = [0.30, 0.08, -0.25, -0.94, -3.][level];
            let n = Vec3::new(1.55 * u, tilt, 1. - 0.55 * u * u).normalize();
            let pigment = match (level, j) {
                (0 | 4, _) => [62, 40, 30],
                (_, 0 | 2 | 5) => [77, 48, 34],
                (_, _) => [91, 59, 39],
            };
            c.point(frame, nose + local * unit, n, pigment);
            if level > 0 && j > 0 {
                let i = base + j as u32;
                c.indices.extend([i - 8, i - 1, i - 7, i - 7, i - 1, i]);
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn both_brows_and_beard_fit_the_head_frame_without_degenerate_faces() {
        let frame = Frame {
            ids: [12, 25, 73],
            origin: Vec3::ZERO,
            inverse: Mat3::IDENTITY,
            mask: [0; 4],
        };
        let mut c = Carver {
            bones: BTreeMap::from([(
                "Head".to_owned(),
                Bone {
                    frame: Some(frame),
                    ..default()
                },
            )]),
            vertices: Vec::new(),
            indices: Vec::new(),
        };
        let nose = Vec3::new(0., 0.643, 0.0516);
        features(&mut c, nose, 1., false, false);
        assert!(c.indices.len() <= 96 * 3);
        assert!(c.vertices.len() > 60);
        for v in &c.vertices {
            assert_eq!(v.anchors, frame.ids);
            assert!(v.normal.is_normalized());
            assert!(v.position.distance(nose) < 0.052);
        }
        for corners in c.indices.as_chunks::<3>().0 {
            let [a, b, d] =
                [corners[0], corners[1], corners[2]].map(|i| c.vertices[i as usize].position);
            assert!((b - a).cross(d - a).length() > 1e-9);
        }
    }
}
