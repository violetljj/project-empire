//! Reserve a strip of usable ground before adding the still-life props.
//! Fit against the final route mask, not an assumed building orientation.
use super::{Fronts, Job, Lot, Neighbours, Paint, Pitches, Site, Use, ground_height};
use crate::street_life::Pitch;
use bevy::prelude::*;

fn jobs(role: &str, seed: u32) -> &'static [Job] {
    use Job::*;
    match role {
        "town_center" | "market" | "guild_hall" | "caravanserai_palace" => &[Fair, Stand],
        "blacksmith" | "steam_foundry" | "siege_workshop" | "bellows_foundry" => &[Anvil],
        "mill" | "granary" | "mining_camp" | "lumber_camp" | "warehouse" => &[Stores, Broom],
        "house" if seed.is_multiple_of(3) => &[Broom],
        "house" | "estate_manor" | "stable" => &[Hens, Broom],
        "farm" if seed.is_multiple_of(2) => &[Hens],
        _ => &[],
    }
}

fn choose(
    lot: Lot,
    paint: &Paint,
    neighbours: Neighbours<'_>,
    occupied: bool,
    taken: &[Site],
) -> Option<Site> {
    if !lot.complete || lot.plot.owner < 0 {
        return None;
    }
    let seed = crate::houses::address((lot.centre.x * 1000.) as i32, (lot.centre.y * 1000.) as i32);
    let side = lot.front.perp();
    let mut axes = [side, -side, lot.front, -lot.front];
    axes.sort_by(|a, b| (b.x + b.y).total_cmp(&(a.x + a.y)));
    let lift = |p: Vec2| Vec3::new(p.x, 0., p.y);
    let mut sheltered = None;
    for &job in jobs(lot.plot.role(), seed) {
        for axis in axes {
            // Through markets have two entrances and two outer solid walls.
            if (lot.plot.through() && axis.dot(lot.front).abs() > 0.5)
                || (occupied && axis == -side)
            {
                continue;
            }
            let size = if axis == side || axis == -side {
                lot.plot.half.yx()
            } else {
                lot.plot.half
            };
            let across = -axis.perp();
            for scale in [1., 0.82] {
                let half = job.extent() * scale;
                let end = size.x - half.x;
                if end < -0.06 {
                    continue;
                }
                let edge = lot.centre + axis * (size.y + half.y + 0.31);
                for offset in [0., end, -end] {
                    if axis == lot.front && (offset - lot.door_x()).abs() < half.x + 0.78 {
                        continue;
                    }
                    let p = edge + across * offset;
                    let candidate = Site {
                        origin: lift(p) + Vec3::Y * ground_height(paint.map, p.x, p.y),
                        right: lift(across),
                        out: lift(axis),
                        seed,
                        scale,
                        kind: Use::Pitch(job),
                    };
                    if !taken.iter().any(|s| candidate.overlaps(s))
                        && candidate.fits(lot, paint, neighbours)
                    {
                        // The default view looks up the diagonal. Prefer a shorter
                        // counter on a clear wall to a full stall behind a roof.
                        let hidden = [0.65, 1.35, 2.05].iter().any(|&reach| {
                            let sight = p + Vec2::splat(reach);
                            neighbours
                                .0
                                .iter()
                                .any(|other| !other.plot.field() && other.touches(sight, 0.21))
                        });
                        if !hidden {
                            return Some(candidate);
                        }
                        sheltered.get_or_insert(candidate);
                    }
                }
            }
        }
    }
    sheltered
}

pub(super) fn survey(
    paint: &mut Paint,
    neighbours: Neighbours<'_>,
    shops: &Fronts,
    reserved: &mut Vec<Site>,
    pitches: &mut Pitches,
) {
    // Give the exchanges and forges first choice of a wall. A chicken run
    // on the neighbouring plot should never displace a whole workshop.
    for housing in [false, true] {
        for &lot in neighbours.0 {
            if matches!(lot.plot.role(), "house" | "farm" | "stable") != housing {
                continue;
            }
            if let Some(site) = choose(lot, paint, neighbours, shops.occupied(lot.root), reserved)
                && let Use::Pitch(job) = site.kind
            {
                let frame = Transform::from_translation(site.origin)
                    .with_rotation(Quat::from_rotation_y(site.out.x.atan2(site.out.z)))
                    .with_scale(Vec3::splat(site.scale));
                pitches.stalls.push(Pitch {
                    job,
                    frame,
                    seed: site.seed,
                    id: lot.plot.id,
                });
                site.stamp(paint);
                reserved.push(site);
            }
        }
    }
}

// Match a real front step to a grocer's counter or a public doorway. The
// simulation owns deliveries and spending; these are short local errands only.
pub(super) fn lanes(
    paint: &mut Paint,
    (lots, fixed): Neighbours<'_>,
    reserved: &[Site],
    pitches: &mut Pitches,
) {
    use crate::street_life::{Door, Lane};
    use empire_contracts::map::TerrainType;

    const APRON: f32 = 2.65;
    let threshold = |lot: Lot| Door {
        id: lot.plot.id,
        at: lot.threshold(lot.front, 0.54),
        out: lot.front,
    };
    let map = paint.map;
    for &shop in lots {
        if !shop.complete
            || shop.plot.owner < 0
            || !shop.plot.street()
            || !matches!(
                shop.plot.role(),
                "market" | "town_center" | "guild_hall" | "caravanserai_palace"
            )
        {
            continue;
        }
        let close = |p: Vec2, r: f32| (shop.centre - p).abs().max_element() <= 14. + r;
        let homes: Vec<_> = lots
            .iter()
            .filter(|h| {
                h.complete
                    && h.plot.owner == shop.plot.owner
                    && close(h.centre, 0.)
                    && (matches!(
                        h.plot.role(),
                        "house"
                            | "estate_manor"
                            | "mill"
                            | "granary"
                            | "warehouse"
                            | "blacksmith"
                            | "lumber_camp"
                            | "mining_camp"
                    ) || (h.plot.role() == "town_center" && shop.plot.role() == "market"))
            })
            .map(|&h| threshold(h))
            .collect();
        if homes.is_empty() {
            continue;
        }
        let buildings: Vec<_> = lots
            .iter()
            .filter(|h| close(h.centre, h.half.max_element()))
            .collect();
        let trees: Vec<_> = fixed
            .iter()
            .copied()
            .filter(|&(p, r)| close(p, r))
            .collect();
        let fences: Vec<_> = reserved
            .iter()
            .filter(|s| close(s.origin.xz(), 1.6))
            .collect();
        let booth = pitches
            .stalls
            .iter()
            .find(|p| p.id == shop.plot.id)
            .map(|p| {
                let x = if p.job == Job::Fair { -0.80 } else { 0. };
                Door {
                    id: p.id,
                    at: p.frame.transform_point(Vec3::new(x, 0., 0.87)).xz(),
                    out: (p.frame.rotation * Vec3::Z).xz(),
                }
            });
        for (counter, goal) in [(true, booth), (false, Some(threshold(shop)))] {
            let Some(end) = goal else { continue };
            let ground = |p: Vec2| {
                if p.min_element() < 0.31
                    || p.x >= map.width as f32 - 0.31
                    || p.y >= map.height as f32 - 0.31
                {
                    return None;
                }
                let ink = paint.texel(p);
                // A booth occupies the dry edge of a square. The last
                // paces can wrap around its end, not through its back wall.
                if ink[0].max(ink[1]) < 49
                    && !(counter
                        && p.distance_squared(end.at) <= APRON * APRON
                        && shop.distance(p) < 2.36)
                {
                    return None;
                }
                let tile = p.y as usize * map.width as usize + p.x as usize;
                if !matches!(
                    map.terrain[tile],
                    TerrainType::Grass
                        | TerrainType::Meadow
                        | TerrainType::Dirt
                        | TerrainType::Sand
                ) || buildings.iter().any(|lot| lot.touches(p, 0.28))
                    || trees
                        .iter()
                        .any(|&(c, r)| p.distance_squared(c) < (r + 0.27).powi(2))
                    || fences.iter().any(|s| {
                        let offset = p - s.origin.xz();
                        offset.length_squared() < 3.6
                            && Vec2::new(offset.dot(s.right.xz()), offset.dot(s.out.xz()))
                                .abs()
                                .cmplt(s.size() * s.scale + 0.246)
                                .all()
                    })
                    || super::deck_height(map, p.x, p.y).is_some()
                {
                    return None;
                }
                Some(ground_height(map, p.x, p.y))
            };
            pitches
                .lanes
                .extend(Lane::survey(end, counter, &homes, ground));
        }
    }
    // Only a surveyed approach wears down this strip of turf. Apply last
    // so that one side path cannot provide a false road for another survey.
    for lane in pitches.lanes.iter().filter(|l| l.counter) {
        for p in lane.apron(APRON) {
            paint.brush(p, p, 0.53, |q| {
                let t = (1. - q.distance_squared(p) / (0.53 * 0.53)).max(0.);
                Vec4::new(t * t * 0.47, 0., 0., 0.)
            });
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::battlefield::settlement::{Plot, blank, tests::valley};

    #[test]
    fn errands_use_a_painted_street_between_open_doors_of_the_same_town() {
        let map = valley();
        let mut image = blank(&map);
        let mut paint = Paint {
            map: &map,
            pixels: image.data.as_mut().unwrap(),
            cache: None,
        };
        let mut market = Plot::new("market", 0, 9, 1.5);
        market.ward = true;
        let house = Plot::new("house", 0, 51, 1.);
        let other = Plot::new("house", 1, 52, 1.);
        let mut shop = Lot::new(
            Entity::PLACEHOLDER,
            &market,
            &Transform::from_xyz(11., 0., 5.)
                .with_rotation(Quat::from_rotation_y(-std::f32::consts::FRAC_PI_2)),
            true,
        );
        let origin = Transform::from_xyz(3., 0., 5.)
            .with_rotation(Quat::from_rotation_y(std::f32::consts::FRAC_PI_2));
        let home = Lot::new(Entity::PLACEHOLDER, &house, &origin, true);
        let test = |paint: &mut Paint, lots: &[Lot], fixed: &[(Vec2, f32)]| {
            let mut pitches = Pitches::default();
            lanes(paint, (lots, fixed), &[], &mut pitches);
            pitches.lanes.len()
        };
        assert_eq!(test(&mut paint, &[home, shop], &[]), 0);
        paint.lane(home.door(), shop.door(), true);
        assert_eq!(test(&mut paint, &[home, shop], &[]), 1);
        assert_eq!(
            test(&mut paint, &[home, shop], &[(Vec2::new(7., 5.), 1.5)]),
            0
        );
        let rival = Lot::new(Entity::PLACEHOLDER, &other, &origin, true);
        assert_eq!(test(&mut paint, &[rival, shop], &[]), 0);
        shop.complete = false;
        assert_eq!(test(&mut paint, &[home, shop], &[]), 0);
    }

    #[test]
    fn fit_a_real_wall_and_refuse_a_blocked_lane() {
        let map = valley();
        for (role, expected) in [
            ("town_center", Job::Fair),
            ("blacksmith", Job::Anvil),
            ("stable", Job::Hens),
        ] {
            let plot = Plot::new(role, 0, 7, 1.5);
            let mut image = blank(&map);
            let mut paint = Paint {
                map: &map,
                pixels: image.data.as_mut().unwrap(),
                cache: None,
            };
            let lot = Lot::new(
                Entity::PLACEHOLDER,
                &plot,
                &Transform::from_xyz(8., 0., 7.),
                true,
            );
            paint.yard(lot);
            let first = choose(lot, &paint, (&[lot], &[]), false, &[]).expect(role);
            assert_eq!(first.kind, Use::Pitch(expected));
            assert!(first.origin.xz().distance(lot.door()) > 0.8);
            let wagon = (first.origin.xz(), 0.98);
            if let Some(other) = choose(lot, &paint, (&[lot], &[wagon]), false, &[]) {
                assert!(other.origin.xz().distance(wagon.0) > 1.);
            }
            paint.pixels.fill(255);
            assert!(choose(lot, &paint, (&[lot], &[]), false, &[]).is_none());
        }
    }
}
