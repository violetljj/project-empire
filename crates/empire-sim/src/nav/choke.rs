use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::generated::Vec2i;

use super::{NavGrid, TravelProfile, clear_sweep};
use crate::math::{MILLI_TILE, milli_to_tile};

const MAX_WIDTH: i32 = 3;
const PRESSURE: usize = 20;

#[derive(
    Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd, serde::Deserialize, serde::Serialize,
)]
pub enum Axis {
    X,
    Y,
}

impl Axis {
    pub fn along(self, p: &Vec2i) -> i32 {
        match self {
            Self::X => p.x,
            Self::Y => p.y,
        }
    }

    pub fn across(self, p: &Vec2i) -> i32 {
        match self {
            Self::X => p.y,
            Self::Y => p.x,
        }
    }

    pub fn point(self, along: i32, across: i32) -> Vec2i {
        match self {
            Self::X => Vec2i {
                x: along,
                y: across,
            },
            Self::Y => Vec2i {
                x: across,
                y: along,
            },
        }
    }
}

#[derive(
    Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd, serde::Deserialize, serde::Serialize,
)]
pub struct ChokePassage {
    pub axis: Axis,
    pub sign: i32,
    pub entrance: i32,
    pub exit: i32,
    pub middle: i32,
    pub width: i32,
}

impl ChokePassage {
    pub fn key(self) -> String {
        let lo = self.middle / MILLI_TILE - self.width / 2;
        let hi = lo + self.width - 1;
        let axis = match self.axis {
            Axis::X => "x",
            Axis::Y => "y",
        };
        format!(
            "{axis}/{}/{}/{}/{lo}/{hi}",
            self.sign, self.entrance, self.exit
        )
    }

    pub(crate) fn changed_since(self, nav: &NavGrid, revision: u32) -> bool {
        if revision == nav.revision {
            return false;
        }
        let extent = self.width * MILLI_TILE / 2 + MILLI_TILE;
        let a = self
            .axis
            .point(self.entrance.min(self.exit), self.middle - extent);
        let b = self
            .axis
            .point(self.entrance.max(self.exit), self.middle + extent);
        nav.area_revision(a.x, a.y, b.x, b.y) > revision
    }
}

#[derive(Clone, Copy)]
pub struct ChokeEntry<'a> {
    pub id: u32,
    pub order: u64,
    pub group: u64,
    pub shared: bool,
    pub route_epoch: u64,
    pub position: &'a Vec2i,
    pub route: &'a [Vec2i],
    pub goal: &'a Vec2i,
    pub profile: TravelProfile<'a>,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct RouteScan {
    revision: u32,
    route_epoch: u64,
    left: i32,
    top: i32,
    right: i32,
    bottom: i32,
    gate: Option<ChokePassage>,
}

impl RouteScan {
    fn new(nav: &NavGrid, e: &ChokeEntry<'_>) -> Self {
        let x = milli_to_tile(e.position.x);
        let y = milli_to_tile(e.position.y);
        let mut scan = Self {
            revision: nav.revision,
            route_epoch: e.route_epoch,
            left: x,
            top: y,
            right: x,
            bottom: y,
            gate: None,
        };
        scan.gate = locate(nav, e, &mut scan);
        scan
    }

    fn is_stale(&self, nav: &NavGrid, route_epoch: u64) -> bool {
        self.revision != nav.revision
            && (self.route_epoch != route_epoch
                || nav.area_revision(
                    self.left * MILLI_TILE,
                    self.top * MILLI_TILE,
                    self.right * MILLI_TILE,
                    self.bottom * MILLI_TILE,
                ) > self.revision)
    }
}

#[derive(Default)]
pub struct ChokeSchedule {
    pub held: BTreeSet<u32>,
    pub guides: BTreeMap<u32, Vec2i>,
    pub trim: BTreeMap<u32, usize>,
}

#[derive(Clone, Default, serde::Deserialize, serde::Serialize)]
pub struct ChokeTraffic {
    routes: BTreeMap<u64, RouteScan>,
    peaks: BTreeMap<(u64, ChokePassage), usize>,
}

impl ChokeTraffic {
    pub(super) fn keep(&mut self, orders: &[u64], groups: &[u64]) {
        self.routes.retain(|id, _| orders.binary_search(id).is_ok());
        self.peaks
            .retain(|(id, _), _| groups.binary_search(id).is_ok());
    }

    pub fn queued_passage(
        &self,
        nav: &NavGrid,
        order: u64,
        group: u64,
        position: &Vec2i,
    ) -> Option<ChokePassage> {
        let scan = self.routes.get(&order)?;
        let gate = scan.gate?;
        if scan.revision != nav.revision || gate.sign * (gate.axis.along(position) - gate.exit) >= 0
        {
            return None;
        }
        (self.peaks.get(&(group, gate)).copied().unwrap_or(0) > gate.width as usize * PRESSURE)
            .then_some(gate)
    }

    pub fn schedule(&mut self, nav: &NavGrid, entries: &[ChokeEntry<'_>]) -> ChokeSchedule {
        self.schedule_rows(nav, entries.iter().copied())
    }

    /// Consume each approach immediately. Only shared units actually at
    /// a choke need to survive the scan, and only as ID, radius and pose.
    pub(super) fn schedule_rows<'a>(
        &mut self,
        nav: &NavGrid,
        entries: impl Iterator<Item = ChokeEntry<'a>>,
    ) -> ChokeSchedule {
        let mut result = ChokeSchedule::default();
        let mut batches = BTreeMap::<(u64, ChokePassage), Vec<_>>::new();
        let mut count = 0;
        for e in entries {
            count += 1;
            if e.route.is_empty() {
                continue;
            }
            let slot = self
                .routes
                .entry(e.order)
                .or_insert_with(|| RouteScan::new(nav, &e));
            if slot.is_stale(nav, e.route_epoch) {
                *slot = RouteScan::new(nav, &e);
            }
            slot.revision = nav.revision;
            let Some(gate) = slot.gate else { continue };
            if guide_lane(nav, &e, gate, &mut result) {
                self.routes.remove(&e.order);
            }
            if e.shared {
                batches.entry((e.group, gate)).or_default().push((
                    e.id,
                    e.profile.radius,
                    e.position,
                ));
            }
        }
        // The threshold uses the complete input, not just those with a
        // passage or those with a non-empty route.
        if count <= PRESSURE {
            return result;
        }
        for ((group, gate), members) in batches {
            let peak = self.peaks.entry((group, gate)).or_default();
            *peak = (*peak).max(members.len());
            if *peak <= gate.width as usize * PRESSURE {
                continue;
            }
            let (mut spacing, mut at_entrance) = (0, 0);
            let mut pending = Vec::new();
            for (id, radius, position) in members {
                spacing = spacing.max(2 * radius + 90);
                let depth = gate.sign * (gate.entrance - gate.axis.along(position));
                if depth <= 0 {
                    at_entrance += usize::from(-depth < 2 * radius);
                } else {
                    let offset = gate.axis.across(position) - gate.middle;
                    pending.push((i64::from(depth).pow(2) + i64::from(offset).pow(2), id));
                }
            }
            pending.sort_unstable();
            for (i, (distance_sq, id)) in pending.into_iter().enumerate() {
                let row = (i + at_entrance) as i64 / i64::from(gate.width);
                if row > 0 && (row * i64::from(spacing)).pow(2) > distance_sq {
                    result.held.insert(id);
                }
            }
        }
        result
    }
}

fn guide_lane(
    nav: &NavGrid,
    e: &ChokeEntry<'_>,
    gate: ChokePassage,
    result: &mut ChokeSchedule,
) -> bool {
    let r = e.profile.radius;
    let length = (gate.exit - gate.entrance).abs();
    if length < 3 * MILLI_TILE || gate.width < 2 || 4 * r + 80 > gate.width * MILLI_TILE {
        return false;
    }
    let along = gate.axis.along(e.position);
    let depth = gate.sign * (gate.entrance - along);
    if depth < -length {
        if gate.sign * (gate.axis.along(&e.route[0]) - gate.exit) <= 0
            && let Some(i) = e.route.iter().enumerate().skip(1).find_map(|(i, pt)| {
                (gate.sign * (gate.axis.along(pt) - gate.exit) >= 0
                    && clear_sweep(nav, e.position, pt, e.profile))
                .then_some(i)
            })
        {
            result.trim.insert(e.id, i);
        } else if let Some(guide) = outlet(nav, e, gate) {
            result.guides.insert(e.id, guide);
            return false;
        }
        return true;
    }
    if depth > 3 * MILLI_TILE {
        return false;
    }
    let side = if gate.axis == Axis::X {
        gate.sign
    } else {
        -gate.sign
    };
    let middle = gate.middle + side * (gate.width * MILLI_TILE / 4);
    let ahead = along + gate.sign * MILLI_TILE;
    let merge = (gate.axis.across(e.position) - middle).abs() > 80;
    let end = gate.exit + gate.sign * (r + 300);
    let aim = gate.axis.point(
        if merge && (end - ahead) * gate.sign > 0 {
            ahead
        } else {
            end
        },
        middle,
    );
    if clear_sweep(nav, e.position, &aim, e.profile) {
        result.guides.insert(e.id, aim);
    } else if depth <= 0 {
        if let Some(guide) = outlet(nav, e, gate) {
            result.guides.insert(e.id, guide);
        }
    } else {
        let entrance = gate
            .axis
            .point(gate.entrance - gate.sign * (r + 100), middle);
        if clear_sweep(nav, e.position, &entrance, e.profile) {
            result.guides.insert(e.id, entrance);
        }
    }
    false
}

// The right-hand lane is a preference, not an extra mandatory waypoint.
// A tree at the lip can block it just after we have passed the old head.
// Turning back to that head would re-enable the lane a tick later, forever.
fn outlet(nav: &NavGrid, e: &ChokeEntry<'_>, gate: ChokePassage) -> Option<Vec2i> {
    let forward = |p: &Vec2i| gate.sign * (gate.axis.along(p) - gate.exit);
    if !nav.street_traffic || forward(e.route.first()?) > forward(e.position) {
        return None;
    }
    let next = e.route.iter().skip(1).find(|p| forward(p) >= 0)?;
    if clear_sweep(nav, e.position, next, e.profile) {
        return Some(next.clone());
    }
    // Merge only onto an open lane with a clear continuation. The
    // scheduler must never announce a crossing or a final arrival here.
    let extra = (e.profile.radius + 300).min(forward(next));
    if forward(e.position) >= extra {
        return None;
    }
    let side = if gate.axis == Axis::X {
        gate.sign
    } else {
        -gate.sign
    };
    (0..gate.width)
        .map(|index| {
            let across = gate.middle + side * (gate.width - 1 - 2 * index) * (MILLI_TILE / 2);
            gate.axis.point(gate.exit + gate.sign * extra, across)
        })
        .find(|p| {
            clear_sweep(nav, e.position, p, e.profile) && clear_sweep(nav, p, next, e.profile)
        })
}

#[cfg(test)]
mod outlet_tests;

fn section(
    nav: &NavGrid,
    e: &ChokeEntry<'_>,
    location: &Vec2i,
    (axis, sign): (Axis, i32),
    scan: &mut RouteScan,
) -> Option<ChokePassage> {
    let along = axis.along(location);
    let across = axis.across(location);
    let mut open = |a, b| {
        let Vec2i { x, y } = axis.point(a, b);
        scan.left = scan.left.min(x);
        scan.right = scan.right.max(x);
        scan.top = scan.top.min(y);
        scan.bottom = scan.bottom.max(y);
        nav.is_walkable(x, y, e.profile.mask, e.profile.team, None)
    };
    let (mut lo, mut hi) = (across, across);
    while across - lo < MAX_WIDTH && open(along, lo - 1) {
        lo -= 1;
    }
    if across - lo >= MAX_WIDTH {
        return None;
    }
    while hi - lo < MAX_WIDTH && open(along, hi + 1) {
        hi += 1;
    }
    let width = hi - lo + 1;
    if width > MAX_WIDTH {
        return None;
    }
    let mut same = |a| !open(a, lo - 1) && !open(a, hi + 1) && (lo..=hi).all(|b| open(a, b));
    let (mut first, mut last) = (along, along);
    while same(first - 1) {
        first -= 1;
    }
    while same(last + 1) {
        last += 1;
    }
    let (entrance, exit) = if sign > 0 {
        (first, last + 1)
    } else {
        (last + 1, first)
    };
    let (entrance, exit) = (entrance * MILLI_TILE, exit * MILLI_TILE);
    let middle = (lo + hi + 1) * (MILLI_TILE / 2);
    (sign * (axis.along(e.goal) - exit) >= 0).then_some(ChokePassage {
        axis,
        entrance,
        exit,
        middle,
        width,
        sign,
    })
}

fn locate(nav: &NavGrid, e: &ChokeEntry<'_>, scan: &mut RouteScan) -> Option<ChokePassage> {
    let mut from = e.position;
    let sample = MILLI_TILE / 2;
    for to in e.route {
        let (dx, dy) = (to.x - from.x, to.y - from.y);
        let steps = (dx.abs().max(dy.abs()) + sample - 1) / sample;
        for i in 1..=steps {
            let x =
                milli_to_tile(from.x + (i64::from(dx) * i64::from(i) / i64::from(steps)) as i32);
            let y =
                milli_to_tile(from.y + (i64::from(dy) * i64::from(i) / i64::from(steps)) as i32);
            let location = Vec2i { x, y };
            for (axis, delta) in [(Axis::X, dx), (Axis::Y, dy)] {
                if delta != 0
                    && let Some(gate) = section(nav, e, &location, (axis, delta.signum()), scan)
                {
                    return Some(gate);
                }
            }
        }
        from = to;
    }
    None
}
