//! The rider's neighbourhood includes everything around its head, arms,
//! horse and shield. Cull that list once for the rear cloth volume instead
//! of visiting all neighbours again for each fold, iteration and escape.
use super::{Contact, Frame, brush};
use bevy::prelude::*;
use std::sync::OnceLock;

const MIN: Vec3 = Vec3::new(-0.35, 0.55, -0.87);
const MAX: Vec3 = Vec3::new(0.35, 1.40, -0.04);

pub(super) struct Pocket<'a> {
    frame: &'a Frame<'a>,
    balls: u64,
    edges: u64,
    full: bool,
}

impl<'a> Pocket<'a> {
    pub(super) fn new(f: &'a Frame<'a>) -> Self {
        static PLAIN: OnceLock<bool> = OnceLock::new();
        let full = f.balls.len() > 64
            || f.weapons.len() > 64
            || *PLAIN.get_or_init(|| std::env::var("EMPIRE_LAB_FULL_BRUSH").as_deref() == Ok("1"));
        let mut pocket = Self {
            frame: f,
            balls: 0,
            edges: 0,
            full,
        };
        if full {
            return pocket;
        }
        for (i, &(p, r)) in f.balls.iter().enumerate() {
            let d = p - p.clamp(MIN, MAX);
            // A millitile of slack around the exact narrow-phase cutoff.
            if d.length_squared() <= (r + 0.019).powi(2) {
                pocket.balls |= 1 << i;
            }
        }
        for (i, &(a, b)) in f.weapons.iter().enumerate() {
            let pad = Vec3::splat(0.053);
            if a.min(b).cmple(MAX + pad).all() && a.max(b).cmpge(MIN - pad).all() {
                pocket.edges |= 1 << i;
            }
        }
        pocket
    }

    #[inline]
    pub(super) fn query(&self, p: Vec3) -> Contact {
        if self.full || !p.cmpge(MIN).all() || !p.cmple(MAX).all() {
            return brush(self.frame, p);
        }
        let mut hit = Contact::default();
        // Ascending bit order preserves tie breaking on simultaneous hits.
        let mut bits = self.balls;
        while bits != 0 {
            let (c, r) = self.frame.balls[bits.trailing_zeros() as usize];
            bits &= bits - 1;
            hit.sphere(p - c, r + 0.018, 1.);
        }
        let mut bits = self.edges;
        while bits != 0 {
            let (a, b) = self.frame.weapons[bits.trailing_zeros() as usize];
            bits &= bits - 1;
            let ab = b - a;
            let t = ((p - a).dot(ab) / ab.length_squared().max(1e-8)).clamp(0., 1.);
            hit.sphere(p - a - ab * t, 0.052, 1.);
        }
        hit
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn exact_depth_and_direction_even_outside_the_pocket() {
        let balls: Vec<_> = (0..65)
            .map(|i| {
                let t = i as f32 * 0.31;
                (
                    Vec3::new(
                        t.cos() * 0.52,
                        0.8 + t.sin() * 0.4,
                        -0.23 + (t * 3.).cos() * 0.44,
                    ),
                    0.143,
                )
            })
            .collect();
        let edges = [
            (MIN - Vec3::X, MAX + Vec3::X),
            (MIN, MIN),
            (Vec3::ZERO, Vec3::Y),
        ];
        for n in [0, 17, 64, 65] {
            let f = Frame {
                balls: &balls[..n],
                weapons: &edges,
                ..default()
            };
            let pocket = Pocket::new(&f);
            if n == 64 {
                assert!(pocket.balls.count_ones() < 64);
            }
            for i in -20..135 {
                for j in -2..14 {
                    let p = MIN
                        + (MAX - MIN)
                            * Vec3::new(
                                i as f32 * 0.01,
                                j as f32 * 0.1,
                                ((i + j) * 11 % 101) as f32 * 0.01,
                            );
                    let (a, b) = (brush(&f, p), pocket.query(p));
                    assert_eq!(a.depth, b.depth);
                    assert_eq!(a.offset, b.offset);
                }
            }
        }
    }
}
