//! Bed joints and hand-dressed ashlar, shared by working courtyards and ruins.
use super::Kit;
use bevy::prelude::*;

pub(crate) fn mortar<const N: usize>(k: &mut Kit, a: [Vec3; N], b: [Vec3; N], c: Vec3) {
    for i in 0..N {
        let j = (i + 1) % N;
        let gain = [1.0, 0.94, 1.045, 0.96, 1.06, 0.97, 0.92][i % 7];
        k.hewn(
            &[a[i], b[i], b[j], a[j]].map(|p| p.to_array()),
            (c * gain).to_array(),
        );
    }
}

// Chipped corners and lighter lips make the block readable at a raking angle.
pub(crate) fn ashlar(k: &mut Kit, p: Vec3, size: Vec3, c: Vec3) {
    let h = size * 0.5;
    let e = (h.min_element() * 0.28).min(0.067);
    // An exposed arris loses a flake at one end, not the same bevel
    // all the way around every block. Keep the beds level and the same
    // eight vertices per course. Even the deepest nick stays inside
    // the narrowest half extent; adjacent corners cannot exchange order.
    let seed = p.dot(Vec3::new(17.61, 31.17, -7.2)) + size.dot(Vec3::new(8.3, 2.9, 14.));
    let cuts = |offset: f32| {
        std::array::from_fn::<_, 8, _>(|i| {
            let corner = (i.div_ceil(2) % 4) as f32;
            let strike = (seed + offset + corner * 3.81).sin();
            let spall = ((strike - 0.41) * 1.69).max(0.);
            let rasp = (seed * 2.29 + offset + i as f32 * 7.63).cos();
            Vec2::new(
                0.84 + 0.34 * rasp + spall,
                0.77 + 0.22 * strike + 0.74 * spall,
            ) * e
        })
    };
    let ring = |side: f32, bevel: f32, cuts: [Vec2; 8]| {
        let x = h.x - bevel;
        let z = h.z - bevel;
        std::array::from_fn(|i| {
            let cut = cuts[i];
            let y = if bevel > 0. { h.y } else { h.y - cut.y };
            let a = cut.x;
            let (u, v) = match i {
                0 => (-x + a, -z),
                1 => (x - a, -z),
                2 => (x, -z + a),
                3 => (x, z - a),
                4 => (x - a, z),
                5 => (-x + a, z),
                6 => (-x, z - a),
                _ => (-x, -z + a),
            };
            p + Vec3::new(u, side * y, v)
        })
    };
    let toe = cuts(0.);
    let lip = cuts(1.61);
    let base: [Vec3; 8] = ring(-1., e * 0.62, toe);
    let low = ring(-1., 0., toe);
    let high = ring(1., 0., lip);
    let mut cap = ring(1., e, lip);
    mortar(k, base, low, c * 0.73);
    mortar(k, low, high, c);
    mortar(k, high, cap, c * 1.15);
    cap.reverse();
    k.hewn(&cap.map(|v| v.to_array()), (c * 1.07).to_array());
    k.hewn(&base.map(|v| v.to_array()), (c * 0.68).to_array());
}
