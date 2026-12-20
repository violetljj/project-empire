//! Two parallel storehouses can share a roof garden. Its feet
//! are already inside the two 2x2 footprints. Never create a blocker, nav
//! link, occupant, or decoration on an unseen simulation entity.
use super::is_water;
use super::{Lot, MapDocument, Paint};
use crate::actors::v2_exists;
use crate::battlefield::ground_height;
use bevy::{prelude::*, world_serialization::WorldAssetRoot};
use std::collections::BTreeMap;

mod roofline;

#[derive(Default)]
pub(super) struct Lofts {
    spans: BTreeMap<(Entity, Entity, &'static str), Entity>,
    pub(super) doors: Vec<Portal>,
    pub(super) courts: Vec<super::landscape::Plaza>,
}

#[derive(Clone, Copy)]
pub(super) struct Portal {
    pub(super) centre: Vec2,
    pub(super) front: Vec2,
    pub(super) owner: i32,
    pub(super) gap: i32,
}

const STEP: f32 = 0.245;
const CLEARANCE: f32 = 0.16;

impl Portal {
    fn samples(self) -> impl Iterator<Item = Vec2> {
        (-2 * self.gap..=2 * self.gap).flat_map(move |i| {
            let p = self.centre + self.front.perp() * (i as f32 * 0.25);
            (-4..=4).map(move |j| p + self.front * (j as f32 * STEP))
        })
    }

    // Apply exactly the same clearance at the cursor as at groundbreaking.
    // Include rotated corners; only exact distances can veto a span.
    pub(super) fn interrupted(self, l: Lot) -> bool {
        let reach = self.front.perp().abs() * (self.gap as f32 * 0.5)
            + self.front.abs() * (4. * STEP)
            + Vec2::splat(CLEARANCE + 0.001);
        (l.centre - self.centre).abs().cmple(l.half + reach).all()
            && self.samples().any(|q| l.distance(q) < CLEARANCE)
    }
}

pub(super) fn joins(
    map: &MapDocument,
    lots: &[Lot],
    a: Lot,
    b: Lot,
    fixed: &[(Vec2, f32)],
) -> Option<(i32, Transform)> {
    let diff = b.centre - a.centre;
    let gap = diff.length().round() as i32 - 2;
    if !a.complete
        || !b.complete
        || a.plot.owner != b.plot.owner
        || a.front.dot(b.front) < 0.9999
        || diff.dot(a.front).abs() > 0.025
        || !(1..=3).contains(&gap)
        || (diff.length() - (gap + 2) as f32).abs() > 0.025
    {
        return None;
    }
    let centre = (a.centre + b.centre) * 0.5;
    let right = diff.normalize();
    let base = ground_height(map, a.centre.x, a.centre.y);
    if (base - ground_height(map, b.centre.x, b.centre.y)).abs() > 0.015 {
        return None;
    }
    let r = gap as f32 * 0.5;
    if fixed.iter().any(|&(p, w)| {
        let q = p - centre;
        q.dot(right).abs() < r + w && q.dot(a.front).abs() < w + 0.99
    }) {
        return None;
    }
    let passage = Portal {
        centre,
        front: a.front,
        owner: a.plot.owner,
        gap,
    };
    if passage.samples().any(|q| {
        q.min_element() < 0.
            || q.x >= map.width as f32
            || q.y >= map.height as f32
            || is_water(map.terrain[q.y as usize * map.width as usize + q.x as usize])
            || (ground_height(map, q.x, q.y) - base).abs() > 0.09
    }) {
        return None;
    }
    if lots
        .iter()
        .any(|&l| l.plot.id != a.plot.id && l.plot.id != b.plot.id && passage.interrupted(l))
    {
        return None;
    }
    Some((
        gap,
        Transform::from_xyz(centre.x, base + 1.302, centre.y)
            .with_rotation(Quat::from_rotation_y(a.front.x.atan2(a.front.y))),
    ))
}

// Neighbouring entrances should face the same street. Keep an existing
// run intact at a T-junction, then favour extending a row over turning both
// ends. Only the free-standing square kits have a reversible frontage.
pub(super) fn align(
    map: &MapDocument,
    lots: &mut [Lot],
    fixed: &[(Vec2, f32)],
    mut turn: impl FnMut(Entity, Quat),
) {
    if !lots.iter().any(|l| l.plot.auto_front) {
        return;
    }
    let stores: Vec<_> = lots
        .iter()
        .enumerate()
        .filter(|(_, l)| l.plot.ward && l.plot.role == "granary" && l.half.x == l.half.y)
        .map(|(i, _)| i)
        .collect();
    let mut pairs = Vec::new();
    for (n, &i) in stores.iter().enumerate() {
        for &j in &stores[n + 1..] {
            let (a, b) = (lots[i], lots[j]);
            let delta = (a.centre - b.centre).abs();
            if delta.y > 5.03 {
                break;
            }
            if a.plot.owner != b.plot.owner
                || !(a.plot.auto_front || b.plot.auto_front)
                || delta.min_element() > 0.025
                || !(2.975..=5.025).contains(&delta.max_element())
            {
                continue;
            }
            let axis = if delta.x > delta.y { Vec2::Y } else { Vec2::X };
            let front = [a, b]
                .into_iter()
                .find(|l| !l.plot.auto_front)
                .or_else(|| {
                    [a, b]
                        .into_iter()
                        .find(|l| l.front.dot(axis).abs() >= 0.9999)
                })
                .map_or(axis, |l| l.front);
            if front.dot(axis).abs() < 0.9999 {
                continue;
            }
            let changes = [a, b]
                .iter()
                .filter(|l| l.front.dot(front) < 0.9999)
                .count();
            pairs.push(((changes, delta.max_element().round() as i32, i, j), front));
        }
    }
    pairs.sort_unstable_by_key(|p| p.0);
    let mut reserved = vec![false; lots.len()];
    for ((_, _, i, j), front) in pairs {
        // Check supporting terrain, obstructions and every intervening plot
        // even on a blueprint. The span itself still requires two completions.
        if [i, j]
            .iter()
            .any(|&k| reserved[k] && lots[k].front.dot(front) < 0.9999)
        {
            continue;
        }
        let proposed = |k: usize| Lot {
            front,
            complete: true,
            ..lots[k]
        };
        if joins(map, lots, proposed(i), proposed(j), fixed).is_none() {
            continue;
        }
        for k in [i, j] {
            if lots[k].plot.auto_front && lots[k].front.dot(front) < 0.9999 {
                if lots[k].complete && (!lots[i].complete || !lots[j].complete) {
                    continue; // Do not swivel a finished store for a cancelled site.
                }
                lots[k].front = front;
                turn(lots[k].root, Quat::from_rotation_y(front.x.atan2(front.y)));
            }
            reserved[k] = true;
        }
    }
}

impl Lofts {
    pub(super) fn refresh(
        &mut self,
        commands: &mut Commands,
        assets: &AssetServer,
        paint: &mut Paint,
        lots: &[Lot],
        fixed: &[(Vec2, f32)],
        harvest: bool,
    ) {
        let mut bays = Vec::new();
        self.doors.clear();
        let mut old = std::mem::take(&mut self.spans);
        let stores: Vec<_> = lots
            .iter()
            .copied()
            .filter(|l| l.plot.ward && l.complete && l.plot.role == "granary")
            .collect();
        for (i, &a) in stores.iter().enumerate() {
            for &b in &stores[i + 1..] {
                if b.centre.y - a.centre.y > 5.03 {
                    break;
                }
                let Some((gap, frame)) = joins(paint.map, lots, a, b, fixed) else {
                    continue;
                };
                if !v2_exists(&format!("patina/assets/models/cross-{gap}.glb")) {
                    continue;
                }
                bays.push((a.root, b.root, gap, frame));
                super::thresholds::arcade(paint, a, b);
                let p = frame.translation.xz();
                self.doors.push(Portal {
                    centre: p,
                    front: a.front,
                    owner: a.plot.owner,
                    gap,
                });
                let axis = a.front.perp();
                let width = (gap as f32 * 0.5 - 0.055).min(0.91);
                paint.brush(p - a.front, p + a.front, width + 0.4, |q| {
                    let v = q - p;
                    let stone = ((width - v.dot(axis).abs()) * 5. + 0.4).clamp(0., 1.)
                        * (1.42 - v.dot(a.front).abs()).clamp(0., 1.);
                    Vec4::new(stone, stone, 0., 0.)
                });
            }
        }
        // The passage must actually be reachable from the bridge. Use the
        // very same route that was painted rather than guessing from distance.
        let (gates, courts) = if harvest || lots.iter().any(|l| l.plot.street()) {
            super::landscape::routes(paint, lots, &self.doors, fixed, harvest)
        } else {
            (Vec::new(), Vec::new())
        };
        self.courts = courts;
        let roofs = roofline::plan(&bays, &self.doors, &gates, lots);
        for ((a, b, gap, frame), prefix) in bays.into_iter().zip(roofs) {
            let path = |variant: &str| format!("patina/assets/models/cross-{variant}{gap}.glb");
            let variant = if !prefix.is_empty() && v2_exists(&path(prefix)) {
                prefix
            } else {
                ""
            };
            let key = (a, b, variant);
            let entity = old.remove(&key).unwrap_or_else(|| {
                commands
                    .spawn((
                        frame,
                        WorldAssetRoot(
                            assets.load(GltfAssetLabel::Scene(0).from_asset(path(variant))),
                        ),
                    ))
                    .id()
            });
            self.spans.insert(key, entity);
        }
        for e in old.into_values() {
            commands.entity(e).try_despawn();
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::battlefield::settlement::{Plot, tests::valley};

    #[test]
    fn player_rows_meet_an_authored_front_without_turning_through_an_obstacle() {
        let map = valley();
        let mut plots = [1, 2, 3].map(|id| Plot::new("granary", 0, id, 1.));
        for p in &mut plots {
            p.ward = true;
        }
        plots[1].auto_front = true;
        plots[2].auto_front = true;
        let mut row = [0, 1, 2].map(|i| {
            let t = Transform::from_xyz(4. + 4. * i as f32, 0., 6.).with_rotation(
                Quat::from_rotation_y(if i == 0 {
                    0.
                } else {
                    std::f32::consts::FRAC_PI_2
                }),
            );
            Lot::new(Entity::PLACEHOLDER, &plots[i], &t, true)
        });
        align(&map, &mut row, &[(Vec2::new(10., 6.), 0.4)], |_, _| {});
        assert_eq!(row[1].front, Vec2::Y);
        assert!(row[2].front.x > 0.999);
        align(&map, &mut row, &[], |_, _| {});
        assert!(row.iter().all(|l| l.front == Vec2::Y));
        align(&map, &mut row, &[], |_, _| {
            panic!("a settled row turned again")
        });
    }

    #[test]
    fn shutters_come_down_before_a_new_site_rises() {
        let map = valley();
        let store = Plot::new("granary", 0, 1, 1.);
        let other = Plot::new("granary", 0, 2, 1.);
        let house = Plot::new("house", 0, 3, 1.);
        let foreign = Plot::new("granary", 1, 4, 1.);
        let t = |x| Transform::from_xyz(x, 0., 6.);
        let a = Lot::new(Entity::PLACEHOLDER, &store, &t(4.), true);
        let b = Lot::new(Entity::PLACEHOLDER, &other, &t(8.), true);
        let c = Lot::new(Entity::PLACEHOLDER, &house, &t(6.), false);
        let d = Lot::new(Entity::PLACEHOLDER, &foreign, &t(8.), true);
        let aligned = |x, y| joins(&map, &[x, y], x, y, &[]).map(|j| j.0);
        assert_eq!(aligned(a, b), Some(2));
        assert_eq!(aligned(b, a), Some(2));
        assert!(joins(&map, &[a, b, c], a, b, &[]).is_none());
        // A completed house touches only the outermost row of samples. A
        // rotated corner can reach the balcony even where its centre is far away.
        for yaw in [0., std::f32::consts::FRAC_PI_4] {
            let frame = t(6.).with_rotation(Quat::from_rotation_y(yaw));
            let mut edge = Lot::new(Entity::PLACEHOLDER, &house, &frame, true);
            edge.centre.y += edge.half.y + 0.98 + 0.15;
            assert!(joins(&map, &[a, b, edge], a, b, &[]).is_none());
            edge.centre.y += 0.02;
            assert!(joins(&map, &[a, b, edge], a, b, &[]).is_some());
        }
        assert!(joins(&map, &[a, b], a, b, &[(Vec2::new(6., 6.), 0.5)]).is_none());
        // Trees at the outer lip must also interrupt the full-depth balcony.
        assert!(joins(&map, &[a, b], a, b, &[(Vec2::new(6., 7.2), 0.3)]).is_none());
        assert_eq!(aligned(a, d), None);
        assert_eq!(
            aligned(
                a,
                Lot {
                    complete: false,
                    ..b
                }
            ),
            None
        );
        assert_eq!(
            aligned(
                a,
                Lot {
                    front: Vec2::X,
                    ..b
                }
            ),
            None
        );
        assert_eq!(
            aligned(
                a,
                Lot {
                    centre: Vec2::new(10., 6.),
                    ..b
                }
            ),
            None
        );
    }
}
