//! The first doorstep becomes a public square. Count completed, connected
//! frontages, not units or age, so a vacant or severed road loses its trim.
use super::super::Paving;
use super::{Lot, MeshBuilder, Neighbours, Paint};
use crate::battlefield::{deck_height, ground_height, is_water};
use bevy::prelude::*;
use std::collections::BTreeSet;

mod arbour;
mod linden;

pub(super) fn dress(
    floor: &mut MeshBuilder,
    shade: &mut MeshBuilder,
    paint: &mut Paint,
    (lots, fixed): Neighbours<'_>,
    roads: &BTreeSet<(usize, usize)>,
) {
    let mut depth = vec![0_u8; lots.len()];
    let mut trellised = vec![false; lots.len()];
    for &(a, b) in roads {
        let (x, y) = (lots[a], lots[b]);
        if x.complete && y.complete && x.plot.owner == y.plot.owner {
            // Limit the elevated accents to one bay per front. The adjoining
            // lane remains open to light even in long rows of houses.
            if !trellised[a] && !trellised[b] && arbour::link(shade, paint, (lots, fixed), a, b) {
                trellised[a] = true;
                trellised[b] = true;
            }
            for i in [a, b] {
                depth[i] = (depth[i] + 1).min(3);
            }
        }
    }
    let mut crowns = Vec::new();
    for (&lot, links) in lots.iter().zip(depth) {
        let hall = lot.plot.role() == "town_center";
        if !lot.complete
            || !lot.plot.street()
            || lot.plot.through()
            || !(hall || links > 0 && matches!(lot.plot.role(), "market" | "guild_hall"))
        {
            continue;
        }
        let small = !hall;
        if hall || links >= 2 {
            linden::plant(shade, paint, (lots, fixed), lot, &mut crowns, small);
        }
        // A working camp does not lay a permanent stone court.
        if lot.plot.paving != Paving::Caravan {
            fan(floor, paint, (lots, fixed), lot, links, small);
        }
    }
}

fn footing(paint: &Paint, p: Vec2) -> Option<f32> {
    let map = paint.map;
    let extent = Vec2::new(map.width as f32, map.height as f32);
    if p.min_element() < 0.08
        || (extent - p).min_element() < 0.08
        || is_water(map.terrain[p.y as usize * map.width as usize + p.x as usize])
        || deck_height(map, p.x, p.y).is_some()
    {
        return None;
    }
    Some(ground_height(map, p.x, p.y))
}

// Alternating tapered voussoirs run directly into the ground. No centre
// medallion or full circle: those would read as an active selection ring.
// The warm exposed face and the dark worn shoulder share a joint.
fn fan(
    out: &mut MeshBuilder,
    paint: &mut Paint,
    (lots, fixed): Neighbours<'_>,
    lot: Lot,
    links: u8,
    small: bool,
) {
    let centre = lot.threshold(lot.front, 0.04);
    let Some(y) = footing(paint, centre) else {
        return;
    };
    let across = -lot.front.perp();
    let width = if small { 0.77 } else { 1. };
    let radius = (1.3 + 0.27 * f32::from(links)) * width;
    let near: Vec<_> = lots
        .iter()
        .filter(|other| other.root != lot.root && other.touches(centre, radius + 0.43))
        .collect();
    let obstacles: Vec<_> = fixed
        .iter()
        .filter(|(p, r)| p.distance_squared(centre) < (radius + r + 0.45).powi(2))
        .collect();
    let clear = |p: Vec2| {
        near.iter().all(|l| !l.touches(p, 0.145))
            && obstacles
                .iter()
                .all(|(q, r)| q.distance_squared(p) > (r + 0.08).powi(2))
    };

    // Leave the alternating shoulders of the public hall in dressed chalk;
    // the infill follows the local masonry rather than the player's colour.
    let (edge, infill) = match lot.plot.paving {
        Paving::Lane | Paving::Shore => {
            (Vec3::new(0.65, 0.65, 0.60), Vec3::new(0.36, 0.392, 0.395))
        }
        Paving::Sand | Paving::Terrace => {
            (Vec3::new(0.87, 0.738, 0.55), Vec3::new(0.60, 0.40, 0.273))
        }
        Paving::Forum => (
            Vec3::new(0.855, 0.778, 0.654),
            Vec3::new(0.535, 0.338, 0.268),
        ),
        _ => (
            Vec3::new(0.746, 0.679, 0.555),
            Vec3::new(0.44, 0.419, 0.373),
        ),
    };
    let mut laid = 0;
    for ring in 0..=links + 1 {
        let count = 8 + 2 * usize::from(ring);
        let last = ring == links + 1;
        let outer = radius - f32::from(links + 1 - ring) * 0.27 * width;
        let inner = outer - 0.248 * width;
        for i in 0..count {
            let sample = |u: f32, r: f32| {
                let angle = ((i as f32 + u) / count as f32 - 0.5) * 2.64;
                let (s, c) = angle.sin_cos();
                let p = centre + (across * s + lot.front * c) * r;
                let h = footing(paint, p)?;
                let mask = paint.texel(p);
                if !clear(p)
                    || (h - y).abs() > 0.068
                    || mask[2] > 109
                    || mask[3] > 49
                    || mask[0] < 43 && mask[1] < 61
                {
                    return None;
                }
                Some(Vec3::new(p.x, h + 0.014, p.y))
            };
            let (Some(a), Some(b), Some(c), Some(d)) = (
                sample(0.033, inner),
                sample(0.035, outer),
                sample(0.965, outer),
                sample(0.967, inner),
            ) else {
                continue;
            };
            let tone = [0.91, 1.02, 0.93, 0.84, 0.97, 0.89, 0.95][(i * 3 + ring as usize) % 7];
            let vein = edge.lerp(infill, 0.33) * tone;
            if last {
                // Two matte stone colours meeting in a chevron. Make
                // the pattern legible in a few pixels from play height.
                let point = b.lerp(c, 0.5);
                out.tri(a, b, point, vein);
                out.tri(a, point, d, infill * tone);
                out.tri(d, point, c, vein);
            } else {
                out.quad(
                    a,
                    b,
                    c,
                    d,
                    if ring == links {
                        infill * (tone + 0.07)
                    } else {
                        vein
                    },
                );
            }
            laid += 1;
        }
    }
    if laid == 0 {
        return;
    }
    paint.brush(centre, centre, radius + 0.34, |p| {
        let d = p - centre;
        let reach = d.dot(lot.front);
        if reach < 0. || !clear(p) {
            return Vec4::ZERO;
        }
        let arc = ((radius + 0.22 - d.length()) * 2.67)
            .min(reach * 2.4)
            .clamp(0., 1.);
        Vec4::new(0.82 * arc, 0.86 * arc, 0., 0.)
    });
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::battlefield::settlement::{Plot, blank, tests::valley};

    #[test]
    fn square_follows_completed_neighbours_and_yields_to_obstacles() {
        let map = valley();
        let mut hall = Plot::new("town_center", 0, 11, 2.);
        hall.ward = true;
        let mut house = Plot::new("house", 0, 12, 1.);
        house.ward = true;
        let count = |complete, owner, fixed: &[(Vec2, f32)]| {
            let mut home = house.clone();
            home.owner = owner;
            let lots = [
                Lot::new(
                    Entity::from_raw_u32(hall.id).unwrap(),
                    &hall,
                    &Transform::from_xyz(7., 0., 5.),
                    true,
                ),
                Lot::new(
                    Entity::from_raw_u32(home.id).unwrap(),
                    &home,
                    &Transform::from_xyz(12., 0., 6.),
                    complete,
                ),
            ];
            let mut mask = blank(&map);
            let mut paint = Paint {
                map: &map,
                cache: None,
                pixels: mask.data.as_mut().unwrap(),
            };
            paint.yard(lots[0]);
            let mut floor = MeshBuilder::default();
            let mut shade = MeshBuilder::default();
            dress(
                &mut floor,
                &mut shade,
                &mut paint,
                (&lots, fixed),
                &BTreeSet::from([(0, 1)]),
            );
            assert!(
                shade
                    .points
                    .iter()
                    .chain(&floor.points)
                    .flatten()
                    .all(|x| x.is_finite())
            );
            (floor.len(), shade.len())
        };
        let first = count(false, 0, &[]);
        assert!(first.0 > 0 && first.1 > 0);
        assert!(count(true, 0, &[]).0 > first.0);
        assert_eq!(count(true, 1, &[]), first);
        assert_eq!(count(true, 0, &[(Vec2::new(7., 5.), 6.)]), (0, 0));
    }
}
