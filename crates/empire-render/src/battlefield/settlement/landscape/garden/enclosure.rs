//! Low, open boundaries grow along a spare wall, never from lot to lot.
//! Trades leave their equipment together rather than scattering it over the green.
use super::{Fronts, Lot, MeshBuilder, Neighbours, Paint, Site, Use, ground_height};
use bevy::prelude::*;

mod joinery;

impl Site {
    pub(super) fn overlaps(&self, other: &Site) -> bool {
        let d = self.origin - other.origin;
        if d.length_squared() > 12.25 {
            return false;
        }
        let radius = |s: &Site, axis: Vec3| {
            let h = s.size() * s.scale;
            h.x * axis.dot(s.right).abs() + h.y * axis.dot(s.out).abs()
        };
        [self.right, self.out, other.right, other.out]
            .into_iter()
            .all(|axis| d.dot(axis).abs() < radius(self, axis) + radius(other, axis) + 0.13)
    }
}

fn choose(
    lot: Lot,
    paint: &Paint,
    neighbours: Neighbours<'_>,
    occupied: bool,
    reserved: &[Site],
) -> Option<Site> {
    if !lot.complete || lot.plot.through() || lot.plot.field() {
        return None;
    }
    let seed = crate::houses::address((lot.centre.x * 1000.) as i32, (lot.centre.y * 1000.) as i32);
    let kind = match lot.plot.role() {
        "house" | "stable" => Use::Paling,
        "blacksmith" | "workshop" | "lumber_camp" => Use::Dray,
        "barracks" | "archery_range" => Use::Armoury,
        "market" | "guild_hall" | "town_center" if !occupied => Use::Dray,
        "mill" | "granary" | "market" | "town_center" => Use::Bales,
        _ => return None,
    };
    let side = lot.front.perp();
    let mut axes = [side, -side, lot.front, -lot.front];
    axes.sort_by(|a, b| (b.x + b.y).total_cmp(&(a.x + a.y)));
    let lift = |p: Vec2| Vec3::new(p.x, 0., p.y);
    for &style in match kind {
        Use::Dray => &[Use::Dray, Use::Bales][..],
        _ => std::slice::from_ref(&kind),
    } {
        for axis in axes {
            if (occupied && axis == -side) || (axis == lot.front && style != Use::Paling) {
                continue;
            }
            let size = if axis == side || axis == -side {
                lot.plot.half.yx()
            } else {
                lot.plot.half
            };
            let along = -axis.perp();
            let p = lot.centre + axis * size.y;
            for scale in [1., 0.78] {
                let mut s = Site {
                    origin: Vec3::ZERO,
                    right: lift(along),
                    out: lift(axis),
                    seed: seed ^ 0x67ef_0423,
                    kind: style,
                    scale,
                };
                let half = s.size() * scale;
                let end = size.x - half.x;
                if end < 0. {
                    continue;
                }
                let gap = if lot.plot.civic() { 0.59 } else { 0.36 };
                let direction = if s.random(5) > 0.5 { 1. } else { -1. };
                for offset in [end * direction, -end * direction, 0.] {
                    if axis == lot.front && (offset - lot.door_x()).abs() - half.x < 0.88 {
                        continue;
                    }
                    let at = p + along * offset + axis * (gap + half.y);
                    s.origin = lift(at) + Vec3::Y * ground_height(paint.map, at.x, at.y);
                    if s.fits(lot, paint, neighbours) && !reserved.iter().any(|o| s.overlaps(o)) {
                        return Some(s);
                    }
                }
            }
        }
    }
    None
}

pub(super) fn dress(
    mesh: &mut MeshBuilder,
    paint: &mut Paint,
    neighbours: Neighbours<'_>,
    shops: &Fronts,
    reserved: &mut Vec<Site>,
) {
    for &lot in neighbours.0 {
        if let Some(site) = choose(lot, paint, neighbours, shops.occupied(lot.root), reserved) {
            site.stamp(paint);
            site.build(mesh);
            reserved.push(site);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::battlefield::settlement::{Plot, blank, tests::valley};

    #[test]
    fn spare_walls_keep_an_open_lane_and_never_overwrite_a_trade() {
        let map = valley();
        for (role, kind) in [
            ("house", Use::Paling),
            ("mill", Use::Bales),
            ("market", Use::Dray),
            ("barracks", Use::Armoury),
        ] {
            let field = Plot::new(role, 0, 11, 1.5);
            let mut image = blank(&map);
            let mut paint = Paint {
                map: &map,
                cache: None,
                pixels: image.data.as_mut().unwrap(),
            };
            let at = Transform::from_xyz(8., 0., 6.).with_rotation(Quat::from_rotation_y(0.21));
            let lot = Lot::new(Entity::PLACEHOLDER, &field, &at, true);
            paint.yard(lot);
            let first = choose(lot, &paint, (&[lot], &[]), false, &[]).expect(role);
            assert_eq!(first.kind, kind);
            assert!(first.overlaps(&first));
            let mut m = MeshBuilder::default();
            first.build(&mut m);
            assert!(m.len() > 0);
            for p in m.points {
                let pos = Vec3::from(p).xz();
                assert!(
                    pos.is_finite() && lot.distance(pos) > 0. && pos.distance(lot.door()) > 0.80
                );
            }
            let reserved = [first];
            if let Some(second) = choose(lot, &paint, (&[lot], &[]), false, &reserved) {
                assert!(!second.overlaps(&reserved[0]));
            }
            for pixel in paint.pixels.as_chunks_mut::<4>().0 {
                pixel[3] = 255;
            }
            assert!(choose(lot, &paint, (&[lot], &[]), false, &[]).is_none());
        }
    }
}
