//! A shared vine trellis between two neighbouring fronts. The lintel is
//! overhead; both uprights stand *inside* existing closed house footprints.
//! Restrict this to short residential alleys, never across the high street.
use super::{Lot, MeshBuilder, Neighbours, Paint, Paving, footing};
use bevy::prelude::*;

struct Span {
    a: Vec3,
    b: Vec3,
    face: Vec3,
    length: f32,
}

fn lift(p: Vec2, h: f32) -> Vec3 {
    Vec3::new(p.x, h, p.y)
}

fn span(paint: &Paint, (lots, fixed): Neighbours<'_>, i: usize, j: usize) -> Option<Span> {
    let (left, right) = (lots[i], lots[j]);
    if !left.household()
        || !right.household()
        || left.plot.owner != right.plot.owner
        || left.front.dot(right.front) < 0.995
        || left.plot.paving != right.plot.paving
        || matches!(left.plot.paving, Paving::Caravan | Paving::Shore)
    {
        return None;
    }
    let d = right.centre - left.centre;
    let normal = left.front;
    let tangent = normal.perp() * d.dot(normal.perp()).signum();
    let gap = d.dot(tangent) - left.plot.half.x - right.plot.half.x;
    if !(0.86..=2.56).contains(&gap) || d.dot(normal).abs() > 0.16 {
        return None;
    }
    let mortise = |lot: Lot, side: Vec2| {
        lot.centre + side * (lot.plot.half.x - 0.096) + normal * (lot.plot.half.y - 0.108)
    };
    let a = mortise(left, tangent);
    let b = mortise(right, -tangent);
    let (ha, hb) = (footing(paint, a)?, footing(paint, b)?);
    if a.distance_squared(left.door()) < 0.272
        || b.distance_squared(right.door()) < 0.272
        || (ha - hb).abs() > 0.065
    {
        return None;
    }
    let mid = a.midpoint(b);
    let radius = a.distance(b) * 0.5 + 0.29;
    if lots
        .iter()
        .enumerate()
        .any(|(k, l)| k != i && k != j && l.touches(mid, radius))
        || fixed
            .iter()
            .any(|(p, r)| p.distance_squared(mid) < (radius + r).powi(2))
    {
        return None;
    }
    for n in 1..=7 {
        let p = a.lerp(b, n as f32 / 8.);
        let h = footing(paint, p)?;
        let path = paint.texel(p);
        if (h - ha).abs() > 0.08 || path[1] > 126 || path[3] > 50 {
            return None;
        }
    }
    Some(Span {
        a: lift(a, ha),
        b: lift(b, hb),
        face: lift(normal, 0.),
        length: a.distance(b),
    })
}

const WOOD: Vec3 = Vec3::new(0.437, 0.295, 0.174);
const LEAF: Vec3 = Vec3::new(0.373, 0.466, 0.184);

fn batten(mesh: &mut MeshBuilder, a: Vec3, b: Vec3, across: Vec3, tint: Vec3) {
    let side = (b - a).normalize().cross(across);
    let corners = [-side - across, -side + across, side + across, side - across];
    for i in 0..4 {
        let (x, y) = (corners[i], corners[(i + 1) % 4]);
        mesh.quad(a + x, a + y, b + y, b + x, tint * [0.75, 0.85, 1., 1.11][i]);
    }
    mesh.quad(
        b + corners[0],
        b + corners[1],
        b + corners[2],
        b + corners[3],
        tint * 1.24,
    );
}

impl Span {
    fn raise(&self, mesh: &mut MeshBuilder) {
        let up = Vec3::Y;
        let lift = up * (2.16 + 0.12 * self.length);
        let along = (self.b - self.a).normalize();
        let posts = [(self.a, along), (self.b, -along)];
        for (foot, dir) in posts {
            let top = foot + lift;
            batten(
                mesh,
                foot - up * 0.031,
                top + up * 0.12,
                self.face * 0.045,
                WOOD,
            );
            batten(
                mesh,
                foot + up * 0.025,
                foot + up * 0.246,
                self.face * 0.078,
                Vec3::new(0.48, 0.441, 0.36),
            );
            batten(
                mesh,
                top - up * 0.35,
                top + dir * 0.32,
                self.face * 0.03,
                WOOD * 0.88,
            );
            for i in 0..4 {
                let at = top - up * (0.2 + i as f32 * 0.26);
                mesh.leaves(at, Vec3::new(0.159, 0.22, 0.151), i as f32, 0, 0.79);
            }
        }
        let a = self.a + lift;
        let b = self.b + lift;
        batten(
            mesh,
            a - along * 0.12,
            b + along * 0.12,
            self.face * 0.047,
            WOOD,
        );
        let count = (self.length * 3.75).ceil() as usize;
        let flower = if (self.a.x * 1.4 + self.a.z * 0.9).sin() > 0. {
            1
        } else {
            2
        };
        for i in 0..count {
            let t = (i as f32 + 0.5) / count as f32;
            let at = a.lerp(b, t) + up * 0.066;
            let phase = (i as f32 * 2.3 + a.z).sin();
            if i.is_multiple_of(2) {
                batten(
                    mesh,
                    at - self.face * 0.18,
                    at + self.face * 0.21,
                    up * 0.026,
                    WOOD * 1.17,
                );
            }
            let tip = at + self.face * (0.11 + phase * 0.035);
            let mid = tip + up * 0.089;
            let side = along * 0.185;
            mesh.tri(at - self.face * 0.16, mid - side, mid + side, LEAF * 0.89);
            mesh.tri(
                mid + side,
                mid - side,
                tip + self.face * 0.07 - up * 0.14,
                LEAF * (0.97 + 0.13 * phase),
            );
            mesh.leaves(mid, Vec3::new(0.241, 0.195, 0.226), phase, 0, 0.85);
            if phase > -0.26 {
                mesh.leaves(
                    tip - up * 0.12,
                    Vec3::new(0.118, 0.19, 0.115),
                    phase,
                    flower,
                    0.95,
                );
            }
        }
    }
}

pub(super) fn link(
    fittings: &mut MeshBuilder,
    paint: &Paint,
    neighbours: Neighbours<'_>,
    i: usize,
    j: usize,
) -> bool {
    let Some(plan) = span(paint, neighbours, i, j) else {
        return false;
    };
    plan.raise(fittings);
    true
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::battlefield::settlement::{Plot, blank, tests::valley};

    #[test]
    fn two_fronts_can_share_a_vine_but_a_build_site_or_cart_lane_retracts_it() {
        let map = valley();
        let mut image = blank(&map);
        let paint = Paint {
            map: &map,
            pixels: image.data.as_mut().unwrap(),
            cache: None,
        };
        let mut home = Plot::new("house", 0, 12, 1.);
        home.ward = true;
        let at = |x| {
            Lot::new(
                Entity::PLACEHOLDER,
                &home,
                &Transform::from_xyz(x, 0., 5.),
                true,
            )
        };
        let pair = [at(4.), at(8.)];
        let vine = span(&paint, (&pair, &[]), 0, 1).unwrap();
        assert!(pair[0].distance(vine.a.xz()) < -0.09);
        assert!(pair[1].distance(vine.b.xz()) < -0.09);
        let mut site = at(6.);
        site.complete = false;
        assert!(span(&paint, (&[pair[0], pair[1], site], &[]), 0, 1).is_none());
        paint.pixels.fill(255);
        assert!(span(&paint, (&pair, &[]), 0, 1).is_none());
    }
}
