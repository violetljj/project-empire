//! Leather reinforcement on the backs of closed polearm gloves. Bare
//! hands get just a wrist binding above the flexing digits. No new point
//! is attached to a moving thumb, to the shaft or to the reins.
use super::*;

pub(super) fn dress(
    c: &mut Carver,
    points: &[[f32; 3]],
    joints: &[[u16; 4]],
    weights: &[[f32; 4]],
    slots: &[Option<&str>],
    tall: bool,
) {
    let unit = if tall { 0.001055 } else { 0.001 };
    for (side, palm, fore) in [(1.0, "Palm.L", "Fore.L"), (-1.0, "Palm.R", "Fore.R")] {
        let hand = c.points(palm);
        if hand.len() > 300 && hand.iter().all(|p| (0.308..0.403).contains(&p.y)) {
            gauntlet(c, palm, side);
            continue;
        }
        let (Some(frame), Some(joint)) =
            (c.frame(fore), slots.iter().position(|s| *s == Some(fore)))
        else {
            continue;
        };
        // Measure the sleeve itself, excluding the shield and extended
        // fittings on the same bone. Project samples along the ulna.
        let mut lo = Vec2::splat(f32::INFINITY);
        let mut hi = -lo;
        let mut count = 0;
        for ((point, js), ws) in points.iter().zip(joints).zip(weights) {
            let Vec3 { x, y, z } = Vec3::from(*point) / unit;
            if !(384.0..412.).contains(&y) || !(125.0..191.).contains(&(x * side)) || z.abs() > 38.
            {
                continue;
            }
            if js
                .iter()
                .zip(ws)
                .any(|(&j, &w)| j as usize == joint && w > 0.51)
            {
                let sample = Vec2::new(x * side + (y - 398.) * 0.45, z + (y - 398.) * 0.23);
                lo = lo.min(sample);
                hi = hi.max(sample);
                count += 1;
            }
        }
        let radius = (hi - lo) * 0.5;
        if count < 9 || radius.min_element() < 12. || radius.max_element() > 32. {
            continue;
        }
        let center = (lo + hi) * 0.5;
        let span = radius + Vec2::splat(2.0);
        // Dark turned edges bury into the cuff, with a narrow worn
        // leather welt across its upper edge. No cap across the arm.
        for (row, (dy, factor, tint)) in [
            (8., 0.77, [81, 50, 33]),
            (5.5, 1.10, [107, 71, 46]),
            (-5., 1.06, [78, 48, 32]),
            (-8., 0.72, [67, 40, 28]),
        ]
        .into_iter()
        .enumerate()
        {
            let base = c.vertices.len() as u32;
            for j in 0..8 {
                let (s, v) = (j as f32 * std::f32::consts::FRAC_PI_4).sin_cos();
                let normal = Vec3::new(
                    v,
                    0.45 * side * v + 0.23 * s + [0.62, 0.18, -0.1, -0.64][row],
                    s,
                )
                .normalize();
                let p = Vec3::new(
                    (center.x - 0.45 * dy) * side + v * span.x * factor,
                    398. + dy,
                    center.y - 0.23 * dy + s * span.y * factor,
                );
                c.point(frame, p * unit, normal, tint);
            }
            if row > 0 {
                c.strip(base - 8, 8);
            }
        }
    }
}

fn gauntlet(c: &mut Carver, name: &str, side: f32) {
    let Some(frame) = c.frame(name) else { return };
    let hand = c.points(name);
    // A narrow strip of lapped hide follows three measured sections
    // of the dorsal convex hull, never extending into the grip channel.
    let mut surface = [[Vec3::ZERO; 5]; 3];
    for (row, line) in surface.iter_mut().enumerate() {
        let y = [0.366, 0.353, 0.337][row];
        let mut lo = Vec2::splat(f32::INFINITY);
        let mut hi = -lo;
        for q in hand.iter().filter(|q| (q.y - y).abs() < 0.005) {
            lo = lo.min(q.xz());
            hi = hi.max(q.xz());
        }
        let radii = (hi - lo) * 0.5;
        if !(0.011..0.027).contains(&radii.min_element()) {
            return;
        }
        let center = (hi + lo) * 0.5;
        for (j, p) in line.iter_mut().enumerate() {
            let angle = (j as f32 - 2.) * 0.63 * side;
            let (s, v) = angle.sin_cos();
            let depth = if row == 1 && (1..4).contains(&j) {
                0.0034
            } else {
                -0.001
            };
            *p = Vec3::new(
                center.x + side * v * (radii.x + depth),
                y,
                center.y + s * (radii.y + depth),
            );
        }
    }
    let first = c.vertices.len() as u32;
    for (i, line) in surface.iter().enumerate() {
        for (j, &p) in line.iter().enumerate() {
            let (s, v) = ((j as f32 - 2.) * 0.63 * side).sin_cos();
            let n = Vec3::new(side * v, [0.40, 0.18, -0.10][i], s).normalize();
            let tint = [[99, 57, 33], [130, 82, 49], [77, 47, 30]][i];
            c.point(frame, p, n, tint);
            if i > 0 && j > 0 {
                let k = first + (i * 5 + j) as u32;
                c.indices.extend([k - 6, k - 5, k - 1, k - 1, k - 5, k]);
            }
        }
    }
}
