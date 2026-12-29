//! Lived-in edges of completed lots, on the viewer's street mask only.
//! Keep a full lane in front of the actual door. Nothing here is a unit,
//! a collectible, or a change to the building's footprint.
use super::super::{Paving, ward::Fronts};
use super::{Lot, MeshBuilder, Neighbours, Paint};
use crate::battlefield::{deck_height, ground_height};
use bevy::prelude::*;
use empire_contracts::map::TerrainType;

mod craft;
mod enclosure;
mod pitches;
use crate::street_life::{Job, Pitches};

#[derive(Clone, Copy, Debug, PartialEq)]
enum Use {
    Produce,
    Linen,
    Kitchen,
    Rail,
    Pots,
    Paling,
    Dray,
    Bales,
    Armoury,
    Pitch(Job),
}

struct Site {
    origin: Vec3,
    right: Vec3,
    out: Vec3,
    seed: u32,
    scale: f32,
    kind: Use,
}
impl Site {
    fn point(&self, x: f32, y: f32, z: f32) -> Vec3 {
        self.origin + (self.right * x + Vec3::Y * y + self.out * z) * self.scale
    }
    fn random(&self, i: u32) -> f32 {
        let s = self.seed ^ i.wrapping_mul(0x9e3779b9);
        let k = (s ^ (s >> 16)).wrapping_mul(0x85ebca6b);
        (k >> 8) as f32 / 16777216.
    }
    fn size(&self) -> Vec2 {
        match self.kind {
            Use::Produce => Vec2::new(0.84, 0.396),
            Use::Linen => Vec2::new(0.75, 0.24),
            Use::Rail => Vec2::new(0.36, 0.17),
            Use::Kitchen => Vec2::new(0.71, 0.28),
            Use::Pots => Vec2::new(0.42, 0.18),
            Use::Paling => Vec2::new(0.79, 0.16),
            Use::Dray => Vec2::new(0.70, 0.35),
            Use::Bales => Vec2::new(0.49, 0.23),
            Use::Armoury => Vec2::new(0.63, 0.24),
            Use::Pitch(job) => job.extent(),
        }
    }
    fn fits(&self, lot: Lot, paint: &Paint, (lots, fixed): Neighbours<'_>) -> bool {
        let map = paint.map;
        let half = self.size();
        let pad = if matches!(self.kind, Use::Produce | Use::Linen) {
            0.72
        } else {
            0.42
        };
        for u in [-1., -0.5, 0., 0.5, 1.] {
            for v in [-1., 0., 1.] {
                let p = self.point(u * half.x, 0., v * half.y).xz();
                if p.min_element() < 0.12
                    || p.x > map.width as f32 - 0.12
                    || p.y > map.height as f32 - 0.12
                {
                    return false;
                }
                let street = paint.texel(p);
                // A working frontage may use the paved fringe of the square, not
                // the wheel tracks or the middle of a connecting street.
                let trade = matches!(self.kind, Use::Pitch(Job::Fair | Job::Stand | Job::Stores | Job::Anvil));
                let dirt_limit = if trade { 222 } else if lot.plot.field() { 193 } else { 153 };
                let stone_limit = if trade { 194 } else { 85 };
                if street[0] > dirt_limit || street[1] > stone_limit || street[2] > 173 || street[3] > 12 {
                    return false;
                }
                let terrain = map.terrain[(p.y as i32 * map.width + p.x as i32) as usize];
                if !matches!(
                    terrain,
                    TerrainType::Grass | TerrainType::Meadow | TerrainType::Sand
                ) || deck_height(map, p.x, p.y).is_some()
                    || (ground_height(map, p.x, p.y) - self.origin.y).abs() > 0.055
                    || lot.distance(p) < 0.035
                    || p.distance_squared(lot.door()) < 0.86
                    || lots
                        .iter()
                        .any(|other| other.root != lot.root && other.touches(p, pad))
                    || fixed
                        .iter()
                        .any(|&(c, r)| p.distance_squared(c) < (r + 0.11).powi(2))
                {
                    return false;
                }
            }
        }
        true
    }
    fn stamp(&self, paint: &mut Paint) {
        let half = self.size() * self.scale;
        let p = self.origin.xz();
        let x = self.right.xz() * (half.x - 0.07);
        let width = half.y + 0.28;
        paint.brush(p - x, p + x, width, |q| {
            let distance = (q - p).dot(self.right.xz()).abs() - half.x;
            let d = Vec2::new(distance.max(0.), (q - p).dot(self.out.xz())).length();
            let t = (1. - d / width).clamp(0., 1.);
            Vec4::new(t * 0.57, 0., t * t * 0.77, 0.)
        });
    }
}

fn plan(lot: Lot, paint: &Paint, neighbours: Neighbours<'_>, occupied: bool) -> Option<Site> {
    if !lot.complete || lot.plot.through() {
        return None;
    }
    let seed = crate::houses::address((lot.centre.x * 1000.) as i32, (lot.centre.y * 1000.) as i32);
    let west = lot.plot.ward || lot.plot.paving == Paving::Exchange;
    let kind = match lot.plot.role() {
        "farm" => Use::Rail,
        "town_center" | "market" if west && !occupied => Use::Produce,
        "house" if west && !occupied && !seed.is_multiple_of(3) => Use::Linen,
        "house" | "mill" | "granary" if !occupied => Use::Kitchen,
        "market" | "town_center" | "house" | "blacksmith" | "mill" => Use::Pots,
        _ => return None,
    };
    let side = lot.front.perp();
    let mut axes = [side, -side, lot.front, -lot.front];
    // Use the two exposed walls first. Keep rear courts as a fallback.
    axes.sort_by(|a, b| (b.x + b.y).total_cmp(&(a.x + a.y)));
    for style in [kind, Use::Pots] {
        if style != kind && matches!(kind, Use::Rail) {
            break;
        }
        for &axis in &axes {
            for scale in [1., 0.76] {
                if axis == lot.front && !matches!(style, Use::Pots | Use::Rail) {
                    continue;
                }
                if occupied && axis == -side {
                    continue;
                }
                let right = -axis.perp();
                let size = if axis == side || axis == -side {
                    lot.plot.half.yx()
                } else {
                    lot.plot.half
                };
                let lift = |v: Vec2| Vec3::new(v.x, 0., v.y);
                let mut site = Site {
                    origin: Vec3::ZERO,
                    right: lift(right),
                    out: lift(axis),
                    seed,
                    scale,
                    kind: style,
                };
                let spare = (size.x - site.size().x * scale).max(0.);
                let corner = style == Use::Rail;
                // Workers cross fields from several directions. Keep the
                // central cart width open even on the sides without a door.
                if corner && spare - site.size().x * scale < 0.42 {
                    continue;
                }
                let margin = if lot.plot.civic() {
                    0.68
                } else if corner {
                    0.29
                } else {
                    0.38
                };
                let centre = lot.centre + axis * (size.y + margin + site.size().y * scale);
                let offsets: &[f32] = if corner {
                    &[1., -1.]
                } else {
                    &[0.84, -0.84, 0.]
                };
                for &t in offsets {
                    let p = centre + right * (t * spare);
                    site.origin = lift(p) + Vec3::Y * ground_height(paint.map, p.x, p.y);
                    if site.fits(lot, paint, neighbours) {
                        return Some(site);
                    }
                }
            }
        }
        if style == Use::Pots {
            break;
        }
    }
    None
}

pub(super) fn dress(
    mesh: &mut MeshBuilder,
    paint: &mut Paint,
    neighbours: Neighbours<'_>,
    shops: &Fronts,
    pitches: &mut Pitches,
) {
    let mut reserved = Vec::new();
    pitches::survey(paint, neighbours, shops, &mut reserved, pitches);
    for &lot in neighbours.0 {
        if let Some(site) = plan(lot, paint, neighbours, shops.occupied(lot.root))
            && !reserved.iter().any(|other| site.overlaps(other)) {
            site.stamp(paint);
            site.build(mesh);
            reserved.push(site);
        }
    }
    // Choose the second frontage only after every main worksite
    // has claimed its space. Never squeeze out a neighbour's trade.
    enclosure::dress(mesh, paint, neighbours, shops, &mut reserved);
    pitches::lanes(paint, neighbours, &reserved, pitches);
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::battlefield::settlement::{Plot, blank, tests::valley};

    #[test]
    fn furnished_walls_respect_entrances_and_street_removal() {
        let map = valley();
        for (role, kind) in [
            ("town_center", Use::Produce),
            ("mill", Use::Kitchen),
            ("farm", Use::Rail),
            ("blacksmith", Use::Pots),
        ] {
            let mut field = Plot::new(role, 0, 1, 1.5);
            field.ward = true;
            let mut image = blank(&map);
            let mut paint = Paint {
                map: &map,
                pixels: image.data.as_mut().unwrap(),
                cache: None,
            };
            let at = Transform::from_xyz(8., 0., 6.).with_rotation(Quat::from_rotation_y(0.46));
            let lot = Lot::new(Entity::PLACEHOLDER, &field, &at, true);
            paint.yard(lot);
            let site = plan(lot, &paint, (&[lot], &[]), false).expect(role);
            assert_eq!(site.kind, kind);
            if kind == Use::Rail {
                let along = (site.origin.xz() - lot.centre).dot(site.right.xz()).abs();
                assert!(along - site.size().x * site.scale >= 0.42);
            }
            let mut m = MeshBuilder::default();
            site.build(&mut m);
            assert!(!m.points.is_empty());
            for v in m.points {
                let p = Vec3::from(v).xz();
                assert!(p.is_finite() && lot.distance(p) > 0. && p.distance(lot.door()) > 0.8);
            }
            let unfinished = Lot {
                complete: false,
                ..lot
            };
            assert!(plan(unfinished, &paint, (&[unfinished], &[]), false).is_none());
            assert!(plan(lot, &paint, (&[lot], &[(lot.centre, 10.)]), false).is_none());
            paint.pixels.fill(255);
            assert!(plan(lot, &paint, (&[lot], &[]), false).is_none());
        }
    }
}
