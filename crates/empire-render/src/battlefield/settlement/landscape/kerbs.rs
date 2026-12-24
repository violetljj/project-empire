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
    let x = axis * (0.093 + 0.041 * noise);
    let z = axis.perp() * (0.047 + 0.026 * noise);
    let c = Vec3::new(0.59, 0.516, 0.417) * (0.83 + 0.39 * noise);
    let base = ground_height(paint.map, p.x, p.y);
    let y = 0.017 + 0.024 * noise;
    let mut ring = [Vec3::ZERO; 5];
    for (v, d) in ring
        .iter_mut()
        .zip([-x - z, -x + z, x * 0.64 + z, x + z * 0.28, x - z])
    {
        let q = p + d;
        let height = ground_height(paint.map, q.x, q.y);
        if (height - base).abs() > 0.05 {
            return;
        }
        *v = Vec3::new(q.x, height + y, q.y);
    }
    for i in 0..5 {
        let a = ring[i];
        let b = ring[(i + 1) % 5];
        let drop = Vec3::Y * 0.066;
        m.quad(a, a - drop, b - drop, b, c * 0.7);
        m.tri(a, b, Vec3::new(p.x, base + y + 0.008, p.y), c);
    }
}

fn shoulder(mesh: &mut MeshBuilder, paint: &Paint, lot: Lot, used: &mut BTreeSet<(i32, i32)>) {
    let a = lot.door();
    for side in [lot.front.perp(), -lot.front.perp()] {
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
            let at = (prev + q) * 0.5;
            let n = (at.dot(Vec2::new(8.15, 13.7)) + i as f32 * 3.4).sin() * 0.5 + 0.5;
            if n > 0.92 || !used.insert(key(at)) {
                continue;
            }
            flag(mesh, paint, at, axis.normalize(), n);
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
