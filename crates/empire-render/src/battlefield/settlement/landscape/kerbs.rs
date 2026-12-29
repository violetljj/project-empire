//! Fractured kerbs, laid one course at a time beside paved doorways. The
//! sampled limit follows the existing curved paint, so the run fractures
//! naturally at a junction and never cuts straight across a side street.
use super::{Lot, MeshBuilder, Neighbours, Paint};
use crate::battlefield::{deck_height, ground_height, is_water};
use bevy::prelude::*;
use std::collections::BTreeSet;

fn crossing<'a>(paint: &'a Paint, p: Vec2) -> Option<&'a [u8]> {
    let map = paint.map;
    if p.min_element() < 0.14 || p.x > map.width as f32 - 0.14 || p.y > map.height as f32 - 0.14 {
        return None;
    }
    Some(paint.texel(p))
}

fn key(p: Vec2) -> (i32, i32) {
    let i = (p * 5.).floor().as_ivec2();
    (i.x, i.y)
}

fn paving_limit(paint: &Paint, from: Vec2, axis: Vec2) -> Option<Vec2> {
    let stone = crossing(paint, from)?[1];
    if stone < 76 {
        return None;
    }
    for n in 1..=15 {
        let p = from + axis * (n as f32 * 0.105);
        let t = crossing(paint, p)?;
        if t[1] > 48 {
            continue;
        }
        if n < 4 || t[2] > 63 || t[3] > 20 || t[0] > 175 {
            return None;
        }
        let terrain = paint.map.terrain[(p.y as i32 * paint.map.width + p.x as i32) as usize];
        if is_water(terrain) || deck_height(paint.map, p.x, p.y).is_some() {
            return None;
        }
        // A second path that touches the first one is a widening, not a kerb.
        let shoulder = crossing(paint, p + axis * 0.21)?;
        if shoulder[0] > 132 || shoulder[1] > 32 {
            return None;
        }
        return Some(p);
    }
    None
}

fn flag(m: &mut MeshBuilder, paint: &Paint, p: Vec2, axis: Vec2, noise: f32) {
    let x = axis * (0.111 + 0.023 * noise);
    let z = axis.perp() * (0.047 + 0.026 * noise);
    let c = Vec3::new(0.461, 0.407, 0.345) * (0.82 + 0.24 * noise);
    let base = ground_height(paint.map, p.x, p.y);
    let y = 0.004 + 0.021 * noise;
    let mut ring = [Vec3::ZERO; 5];
    for (v, d) in ring.iter_mut().zip([
        -x * 0.89 - z,
        -x + z * 0.83,
        x * (0.51 + 0.26 * noise) + z,
        x + z * 0.28,
        x * 0.91 - z * 1.07,
    ]) {
        let q = p + d;
        let height = ground_height(paint.map, q.x, q.y);
        if (height - base).abs() > 0.05 {
            return;
        }
        let roll = axis.perp_dot(d) * (noise - 0.64) * 0.31;
        *v = Vec3::new(q.x, height + y + roll, q.y);
    }
    for i in 0..5 {
        let a = ring[i];
        let b = ring[(i + 1) % 5];
        let drop = Vec3::Y * 0.066;
        m.quad(a, a - drop, b - drop, b, c * 0.7);
        let crown = Vec3::new(p.x, base + y + 0.006, p.y);
        m.tri(a, b, crown, c * [0.84, 0.904, 0.99, 0.862, 0.953][i]);
    }
}

fn shoulder(mesh: &mut MeshBuilder, paint: &Paint, lot: Lot, used: &mut BTreeSet<(i32, i32)>) {
    let a = lot.door();
    for side in [lot.front.perp(), -lot.front.perp()] {
        // A single white prism left in grass reads as a lost brick.
        // Fit a row first and only build intact lengths of three or more.
        // The slots line up with our eleven fixed shoulder samples.
        let mut row = [None; 10];
        let mut last = None::<Vec2>;
        for i in 0..11 {
            let p = a + lot.front * (0.43 + i as f32 * 0.278);
            let Some(q) = paving_limit(paint, p, side) else {
                last = None;
                continue;
            };
            let v = last.replace(q);
            let Some(prev) = v else { continue };
            let axis = q - prev;
            if axis.length_squared() > 0.16 {
                continue;
            }
            let at = (prev + q) * 0.5 - side * 0.074;
            let n = (at.dot(Vec2::new(8.15, 13.7)) + i as f32 * 3.4).sin() * 0.5 + 0.5;
            if n <= 0.935 && !used.contains(&key(at)) {
                row[i - 1] = Some((at, axis.normalize(), n));
            }
        }
        for run in row.split(Option::is_none).filter(|r| r.len() >= 3) {
            for &(at, axis, n) in run.iter().flatten() {
                if used.insert(key(at)) {
                    flag(mesh, paint, at, axis, n);
                }
            }
        }
    }
}

pub(super) fn dress(mesh: &mut MeshBuilder, paint: &Paint, neighbours: Neighbours<'_>) {
    let mut used = BTreeSet::new();
    for &lot in neighbours.0 {
        if lot.complete && lot.connects() && !lot.plot.field() && !lot.plot.through() {
            shoulder(mesh, paint, lot, &mut used);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::battlefield::settlement::{blank, tests::valley};
    #[test]
    fn kerb_stops_at_crossing_or_unbroken_stone() {
        let map = valley();
        let mut image = blank(&map);
        let mut paint = Paint {
            map: &map,
            pixels: image.data.as_mut().unwrap(),
            cache: None,
        };
        let p = Vec2::new(8., 6.);
        paint.brush(p - Vec2::Y, p + Vec2::Y, 2., |q| {
            if (p.x - q.x).abs() < 0.77 {
                Vec4::new(1., 1., 0., 0.)
            } else {
                Vec4::ZERO
            }
        });
        assert!(paving_limit(&paint, p, Vec2::X).is_some());
        paint.pixels.fill(255);
        assert!(paving_limit(&paint, p, Vec2::X).is_none());
    }
}
