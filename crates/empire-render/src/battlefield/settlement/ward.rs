//! Market frontage belongs to a connection, never to an authored map.
//! Derive it from completed, friendly lots and the very same clear routes as
//! the street mask. Survey only on changes; keep the unaffected instances.
use super::{Lot, Paint, Street, clear, streetscape::obstructed};
use crate::actors::v2_exists;
use crate::battlefield::{ground_height, is_water};
use bevy::{prelude::*, world_serialization::WorldAssetRoot};
use std::collections::{BTreeMap, BTreeSet};

type Key = (Entity, &'static str, u8);

#[derive(Resource, Default)]
pub(in crate::battlefield) struct Fronts {
    placed: BTreeMap<Key, Entity>,
    pub(super) lofts: super::lofts::Lofts,
    pub(super) landing: super::landing::Landings,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub(super) enum Use {
    Exchange,
    Bakery,
    Wharf,
    Drying,
}

impl Use {
    fn footprint(self) -> (&'static str, f32, f32, f32) {
        // Asset, half-width and half-depth before scaling, actual scale.
        match self {
            Self::Exchange => ("fair-row", 1.69, 0.62, 0.69),
            Self::Bakery => ("oven-row", 1.15, 0.50, 0.70),
            Self::Wharf => ("fish-row", 1.15, 0.49, 0.69),
            Self::Drying => ("clothline", 1.54, 0.23, 0.68),
        }
    }
}

// Shopfronts need a short, actually laid route. A market on the other side of
// a wall or a river does not qualify just because its centre is close.
pub(super) fn uses(lots: &[Lot], roads: &BTreeSet<(usize, usize)>) -> Vec<Option<(Use, Vec2)>> {
    let mut result = vec![None; lots.len()];
    let mut scores = vec![f32::NEG_INFINITY; lots.len()];
    let mut trade = vec![false; lots.len()];
    for &(i, j) in roads {
        if lots[i].complete && lots[j].complete && lots[i].plot.owner == lots[j].plot.owner {
            trade[i] |= lots[j].plot.role == "market";
            trade[j] |= lots[i].plot.role == "market";
        }
    }
    for &(i, j) in roads {
        for (a, b) in [(i, j), (j, i)] {
            let (here, there) = (lots[a], lots[b]);
            if !here.plot.ward
                || !here.complete
                || !there.complete
                || here.plot.owner != there.plot.owner
            {
                continue;
            }
            let diff = there.centre - here.centre;
            if diff.length_squared() > 9.0 * 9.0 || diff == Vec2::ZERO {
                continue;
            }
            let usage = match (here.plot.role.as_str(), there.plot.role.as_str()) {
                ("market", _) => Use::Exchange,
                ("house", "market") | ("granary", "house" | "market" | "granary" | "farm") => {
                    Use::Bakery
                }
                ("house", "house" | "town_center") => {
                    if there.plot.civic() || trade[b] {
                        Use::Bakery
                    } else if (here.centre.x as i32 + 2 * here.centre.y as i32) % 3 == 0 {
                        continue;
                    } else {
                        Use::Drying
                    }
                }
                _ => continue,
            };
            // Rank the actual connections, not the last edge in plot order.
            // Give a direct market road precedence over a domestic lane.
            let rank = if there.plot.role == "market" {
                3.
            } else if there.plot.civic() || trade[b] {
                2.
            } else {
                1.
            };
            let toward = diff.normalize();
            let score = rank * 12. - diff.length() + toward.dot(here.front).max(0.);
            if score > scores[a] {
                scores[a] = score;
                result[a] = Some((usage, toward));
            }
        }
    }
    result
}

// Scan only the preceding strip of the position-sorted street. Count actual
// installations, not blocked shop proposals. A vacant bay gets a domestic
// courtyard instead of a second identical sign immediately next door.
fn specialise(lot: Lot, kind: Use, shore: bool, open: &[(Vec2, i32, Use)]) -> Option<Use> {
    if kind == Use::Exchange {
        return Some(kind);
    }
    let near = |usage| {
        let radius = if usage == Use::Drying { 3.5 } else { 5.25 };
        open.iter()
            .rev()
            .take_while(|(p, _, _)| lot.centre.y - p.y <= radius)
            .any(|&(p, owner, business)| {
                owner == lot.plot.owner
                    && business == usage
                    && p.distance_squared(lot.centre) < radius * radius
            })
    };
    if shore && kind == Use::Bakery && !near(Use::Wharf) {
        return Some(Use::Wharf);
    }
    (!near(kind)).then_some(kind)
}

fn by_water(paint: &Paint, p: Vec2) -> bool {
    let map = paint.map;
    for z in (p.y as i32 - 4).max(0)..=(p.y as i32 + 4).min(map.height - 1) {
        for x in (p.x as i32 - 4).max(0)..=(p.x as i32 + 4).min(map.width - 1) {
            if is_water(map.terrain[(z * map.width + x) as usize]) {
                return true;
            }
        }
    }
    false
}

// The entire counter, including the posts, stays above the blocked footprint.
// A street texel cannot establish this: an unpainted verge is walkable too.
// Offsets are relative to the inset plinth in ford_lots and ford_square.
fn recess(lot: Lot, kind: Use, normal: Vec2) -> Option<Transform> {
    let (_, width, depth, scale) = kind.footprint();
    let (span, inset, sill, height) = match lot.plot.role.as_str() {
        "market" => (1.18, 0.47, 0.089, scale),
        "house" => (0.88, 0.37, 0.046, scale),
        "granary" => (0.465, 0.192, 0.405, 0.679),
        _ => return None,
    };
    let side = lot.plot.half.x - 0.026 - inset * 0.5;
    let p = lot.centre + normal * side;
    Some(
        Transform::from_xyz(p.x, sill, p.y)
            .with_rotation(Quat::from_rotation_y(normal.x.atan2(normal.y)))
            .with_scale(Vec3::new(
                (span / width).min(scale),
                height,
                (inset * 0.5 / depth).min(scale),
            )),
    )
}

fn survey(
    lot: Lot,
    kind: Use,
    toward: Vec2,
    paint: &Paint,
    lots: &[Lot],
    fixed: &[(Vec2, f32)],
) -> Option<(u8, Transform, Vec2)> {
    let right = -lot.front.perp();
    let mut sides = [(0, right), (1, -right)];
    if toward.dot(right) < 0. {
        sides.reverse();
    }
    for (slot, normal) in sides {
        if slot == 1 && lot.plot.role != "granary" {
            continue;
        }
        let mut frame = recess(lot, kind, normal)?;
        // Look out from the counter: a customer must still be able to stand here.
        let approach = lot.centre + normal * (lot.plot.half.x + 0.38);
        if approach.min_element() < 0.
            || approach.x >= paint.map.width as f32
            || approach.y >= paint.map.height as f32
            || lots
                .iter()
                .any(|l| l.root != lot.root && l.touches(approach, 0.33))
            || fixed.iter().any(|&(p, r)| p.distance(approach) < r + 0.31)
            || is_water(
                paint.map.terrain
                    [approach.y as usize * paint.map.width as usize + approach.x as usize],
            )
        {
            continue;
        }
        frame.translation.y += ground_height(paint.map, lot.centre.x, lot.centre.y);
        // A free-standing store can change frontage when a row completes.
        // Cache the world side, not a local left/right slot on the old wall.
        let side = if normal.x.abs() > normal.y.abs() {
            u8::from(normal.x < 0.)
        } else {
            2 + u8::from(normal.y < 0.)
        };
        return Some((side, frame, approach));
    }
    None
}

// A working counter is recessed into a side wall. If the street doesn't
// reach the customer already, wear a small path around the same plinth.
// Require both legs before painting either; a walled yard stays green.
fn counter_walk(paint: &mut Paint, lots: &[Lot], fixed: &[(Vec2, f32)], i: usize, customer: Vec2) {
    if paint.texel(customer)[0] > 142 {
        return;
    }
    let lot = lots[i];
    let step = lot.threshold(lot.front, 0.38);
    let corner = customer + lot.front * (lot.plot.half.y + 0.38);
    let walk = [(step, corner), (corner, customer)];
    if walk
        .iter()
        .all(|&(a, b)| clear(paint.map, lots, i, i, a, b) && !obstructed(a, b, fixed))
    {
        for (a, b) in walk {
            paint.route(a, b, Street::Foot);
        }
    }
}

impl Fronts {
    pub(super) fn occupied(&self, root: Entity) -> bool {
        self.placed
            .range((root, "", 0)..)
            .next()
            .is_some_and(|(k, _)| k.0 == root)
    }

    pub(super) fn update(
        &mut self,
        commands: &mut Commands,
        assets: &AssetServer,
        paint: &mut Paint,
        lots: &[Lot],
        roads: &BTreeSet<(usize, usize)>,
        fixed: &[(Vec2, f32)],
    ) {
        let mut old = std::mem::take(&mut self.placed);
        self.landing.update(commands, assets, paint, lots, fixed);
        if lots.iter().any(|l| l.plot.ward) {
            let arches = self.lofts.doors.len();
            let plans = uses(lots, roads);
            let mut stalls = 0;
            let mut open = Vec::new();
            for (i, (&lot, &plan)) in lots.iter().zip(&plans).enumerate() {
                let Some((kind, toward)) = plan else {
                    continue;
                };
                let shore = kind == Use::Bakery && by_water(paint, lot.centre);
                let Some(use_) = specialise(lot, kind, shore, &open) else {
                    continue;
                };
                let Some((slot, site, customer)) = survey(lot, use_, toward, paint, lots, fixed)
                else {
                    continue;
                };
                let (name, ..) = use_.footprint();
                let path = format!("patina/assets/models/{name}.glb");
                if !v2_exists(&path) {
                    continue;
                }
                let key = (lot.root, name, slot);
                let entity = old.remove(&key).unwrap_or_else(|| {
                    commands
                        .spawn((
                            site,
                            WorldAssetRoot(assets.load(GltfAssetLabel::Scene(0).from_asset(path))),
                        ))
                        .id()
                });
                if use_ != Use::Drying {
                    counter_walk(paint, lots, fixed, i, customer);
                    stalls += 1;
                }
                open.push((lot.centre, lot.plot.owner, use_));
                self.placed.insert(key, entity);
            }
            debug!(target:"empire_client::render::battlefield","ward: {arches} arches, {} lots, {} links, {} stalls, {} drying yards, {} retired",lots.len(),roads.len(),stalls,self.placed.len()-stalls,old.len());
        }
        for e in old.into_values() {
            commands.entity(e).try_despawn();
        }
    }
}

#[test]
fn trade_reaches_the_side_counter_but_not_through_a_blocked_corner() {
    use super::{Plot, blank, tests::valley};
    let map = valley();
    let mut mask = blank(&map);
    let mut paint = Paint {
        cache: None,
        pixels: mask.data.as_mut().unwrap(),
        map: &map,
    };
    let plot = Plot::new("house", 0, 7, 1.);
    let home = Lot::new(
        Entity::PLACEHOLDER,
        &plot,
        &Transform::from_xyz(4., 0., 4.),
        true,
    );
    let (_, _, customer) = survey(home, Use::Bakery, Vec2::X, &paint, &[home], &[]).unwrap();
    let corner = customer + Vec2::Y * 1.38;
    counter_walk(&mut paint, &[home], &[(corner, 0.36)], 0, customer);
    assert!(paint.pixels.iter().all(|&v| v == 0));
    counter_walk(&mut paint, &[home], &[], 0, customer);
    assert!(paint.texel(customer)[0] > 190);
    assert!(paint.texel(corner)[0] > 190);
    assert!(paint.texel(home.centre).iter().all(|&v| v == 0));
}

#[test]
fn market_lane_wins_and_the_shore_retains_a_mix_of_trades() {
    use super::Plot;
    let mut house = Plot::new("house", 0, 1, 1.);
    house.ward = true;
    let market = Plot::new("market", 0, 2, 1.5);
    let centre = Plot::new("town_center", 0, 3, 2.);
    let lots = [
        Lot::new(
            Entity::PLACEHOLDER,
            &house,
            &Transform::from_xyz(2., 0., 2.),
            true,
        ),
        Lot::new(
            Entity::PLACEHOLDER,
            &market,
            &Transform::from_xyz(10., 0., 2.),
            true,
        ),
        Lot::new(
            Entity::PLACEHOLDER,
            &centre,
            &Transform::from_xyz(2., 0., 7.),
            true,
        ),
    ];
    let roads = BTreeSet::from([(0, 1), (0, 2)]);
    assert_eq!(uses(&lots, &roads)[0], Some((Use::Bakery, Vec2::X)));
    let open = [
        (Vec2::new(0., 0.), 0, Use::Wharf),
        (Vec2::new(4., 0.), 0, Use::Bakery),
    ];
    assert_eq!(
        specialise(lots[0], Use::Bakery, true, &[]),
        Some(Use::Wharf)
    );
    assert_eq!(
        specialise(lots[0], Use::Bakery, true, &open[..1]),
        Some(Use::Bakery)
    );
    assert_eq!(specialise(lots[0], Use::Bakery, true, &open), None);
    assert_eq!(
        specialise(lots[0], Use::Drying, true, &open),
        Some(Use::Drying)
    );
}

#[test]
fn counters_keep_the_entire_walking_strip_open() {
    use super::Plot;
    for (role, half, kind) in [
        ("house", 1., Use::Drying),
        ("house", 1., Use::Bakery),
        ("market", 1.5, Use::Exchange),
        ("granary", 1., Use::Wharf),
    ] {
        let plot = Plot::new(role, 0, 1, half);
        for turn in 0..4 {
            let at = Transform::from_xyz(4., 0., 7.).with_rotation(Quat::from_rotation_y(
                turn as f32 * std::f32::consts::FRAC_PI_2,
            ));
            let lot = Lot::new(Entity::PLACEHOLDER, &plot, &at, true);
            let site = recess(lot, kind, -lot.front.perp()).expect("shop bay");
            let (_, w, d, _) = kind.footprint();
            for x in [-w, w] {
                for z in [-d, d] {
                    let p = site.transform_point(Vec3::new(x, 0., z)).xz();
                    assert!(lot.distance(p) < -0.02, "{role} {turn} {p:?}");
                }
            }
        }
    }
}
