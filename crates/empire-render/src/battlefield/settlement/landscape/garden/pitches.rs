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
                pitches.0.push(Pitch {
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

#[cfg(test)]
mod tests {
    use super::*;
    use crate::battlefield::settlement::{Plot, blank, tests::valley};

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
