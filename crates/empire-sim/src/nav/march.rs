use std::collections::BTreeMap;
use std::sync::Arc;

mod relief;

use empire_contracts::generated::{FormationType, Vec2i};

use super::clearance::tile_center;
use super::{
    ChokePassage, ChokeTraffic, FlowField, FlowFieldCache, FormationMember, NavGrid, TravelProfile,
    plan_drawn_line_spaced, plan_formation_spaced, plan_route, standing_point,
};
use crate::math::{cos_deg_milli, dist_sq_big_int, milli_to_tile, sin_deg_milli};

#[derive(Clone, serde::Deserialize, serde::Serialize)]
pub struct MarchGroup {
    pub id: u64,
    pub size: usize,
    pub target: Vec2i,
    pub facing: Vec2i,
    pub arrival_facing_milli_deg: Option<i32>,
    pub attack_move: bool,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
pub struct MarchOrder {
    pub serial: u64,
    #[serde(with = "crate::engine::save::arc")]
    pub group: Arc<MarchGroup>,
    #[serde(with = "saved_profile")]
    pub profile: TravelProfile<'static>,
    pub goal: Vec2i,
    pub shared: bool,
    pub revision: u32,
    pub after_passage: Option<(ChokePassage, Box<MarchOrder>)>,
}

mod saved_profile {
    use super::TravelProfile;
    use serde::{Deserialize, Deserializer, Serialize, Serializer};

    pub fn serialize<S: Serializer>(
        profile: &TravelProfile<'_>,
        serializer: S,
    ) -> Result<S::Ok, S::Error> {
        (profile.mask, profile.radius, profile.team).serialize(serializer)
    }

    pub fn deserialize<'de, D: Deserializer<'de>>(
        deserializer: D,
    ) -> Result<TravelProfile<'static>, D::Error> {
        let (mask, radius, team) = Deserialize::deserialize(deserializer)?;
        Ok(TravelProfile {
            mask,
            radius,
            team,
            excluded_tiles: None,
        })
    }
}

#[cfg_attr(test, derive(serde::Deserialize))]
pub struct MarchUnit {
    pub id: u32,
    pub position: Vec2i,
    pub rank: i32,
    pub mask: i32,
    pub radius: i32,
    /// A movement order with waypoints and no active unit target.
    pub on_march: bool,
}

pub struct MarchRequest {
    pub target: Vec2i,
    pub formation: FormationType,
    pub attack_move: bool,
    pub team: i32,
    pub facing: Option<Vec2i>,
    pub deployment: Option<(i32, Option<Vec2i>)>,
}

pub struct MarchIssue {
    pub id: u32,
    pub goal: Vec2i,
    /// None keeps the current path through a queued choke.
    pub route: Option<Vec<Vec2i>>,
}

#[derive(Default, serde::Deserialize, serde::Serialize)]
pub struct MarchPlanner {
    pub orders: crate::engine::IdRows<u32, MarchOrder>,
    #[serde(skip)]
    pub fields: FlowFieldCache,
    pub traffic: ChokeTraffic,
    next_key: u64,
    #[serde(skip)]
    active_serials: Vec<u64>,
    #[serde(skip)]
    active_groups: Vec<u64>,
}

impl MarchPlanner {
    pub(super) fn save(&self) -> Self {
        Self {
            orders: self.orders.clone(),
            traffic: self.traffic.clone(),
            next_key: self.next_key,
            fields: FlowFieldCache::default(),
            active_serials: Vec::new(),
            active_groups: Vec::new(),
        }
    }
}

struct Reservation {
    point: Vec2i,
    radius: i32,
}

fn centroid(points: impl Iterator<Item = Vec2i>) -> Vec2i {
    let (x, y, n) = points.fold((0i64, 0i64, 0i64), |(x, y, n), p| {
        (x + i64::from(p.x), y + i64::from(p.y), n + 1)
    });
    Vec2i {
        x: (x / n) as i32,
        y: (y / n) as i32,
    }
}

fn free_berth(
    nav: &NavGrid,
    mut requested: Vec2i,
    profile: TravelProfile<'_>,
    reserved: &[Reservation],
    mut field: Option<&mut FlowField>,
    retreat: &[ChokePassage],
    from_start: bool,
) -> Option<Vec2i> {
    for gate in retreat {
        let limit = gate.entrance - gate.sign * profile.radius;
        if gate.sign * (gate.axis.along(&requested) - limit) > 0 {
            requested = gate.axis.point(limit, gate.axis.across(&requested));
        }
    }
    let resolved = nav.resolve_goal(&requested, profile.mask, profile.team)?;
    let mut available = |p: &Vec2i| {
        let candidate = standing_point(nav, p, profile)?;
        let distance = field
            .as_deref_mut()
            .map_or(0, |f| f.distance(nav, &candidate));
        if distance < 0 {
            return None;
        }
        if retreat
            .iter()
            .any(|gate| gate.sign * (gate.entrance - gate.axis.along(&candidate)) < profile.radius)
        {
            return None;
        }
        if reserved.iter().any(|other| {
            dist_sq_big_int(other.point.x, other.point.y, candidate.x, candidate.y)
                < i128::from(other.radius + profile.radius + 20).pow(2)
        }) {
            return None;
        }
        Some((candidate, distance))
    };
    if let Some((direct, _)) = available(&resolved) {
        return Some(direct);
    }
    let (tx, ty) = (milli_to_tile(resolved.x), milli_to_tile(resolved.y));
    for r in 1..=nav.width.max(nav.height) {
        // Only visit the perimeter. When diverting around an island, prefer
        // the cheapest approach on the first reachable ring, not its NW corner.
        let mut best: Option<(Vec2i, i32)> = None;
        for dy in -r..=r {
            let stride = if dy.abs() == r { 1 } else { 2 * r };
            for dx in (-r..=r).step_by(stride as usize) {
                if nav.is_walkable(tx + dx, ty + dy, profile.mask, profile.team, None)
                    && let Some((berth, steps)) = available(&tile_center(tx + dx, ty + dy))
                {
                    if !from_start {
                        return Some(berth);
                    }
                    if best.as_ref().is_none_or(|(_, d)| steps < *d) {
                        best = Some((berth, steps));
                    }
                }
            }
        }
        if let Some((berth, _)) = best {
            return Some(berth);
        }
    }
    None
}

impl MarchPlanner {
    fn key(&mut self) -> u64 {
        self.next_key += 1;
        self.next_key
    }

    pub fn issue(
        &mut self,
        nav: &NavGrid,
        units: &[MarchUnit],
        request: MarchRequest,
    ) -> Vec<MarchIssue> {
        self.issue_spaced(nav, units, request, None)
    }

    pub(super) fn issue_spaced(
        &mut self,
        nav: &NavGrid,
        units: &[MarchUnit],
        request: MarchRequest,
        spacing: Option<i32>,
    ) -> Vec<MarchIssue> {
        if units.is_empty() {
            return Vec::new();
        }
        let center = centroid(units.iter().map(|u| u.position.clone()));
        let target = request
            .deployment
            .as_ref()
            .and_then(|(_, p)| p.as_ref())
            .map_or_else(
                || request.target.clone(),
                |end| centroid([request.target.clone(), end.clone()].into_iter()),
            );
        let mut facing = request.facing.unwrap_or_else(|| Vec2i {
            x: request.target.x - center.x,
            y: request.target.y - center.y,
        });
        let arrival = request.deployment.as_ref().map(|(angle, _)| *angle);
        if let Some(angle) = arrival {
            facing = Vec2i {
                x: cos_deg_milli(angle / 1000),
                y: sin_deg_milli(angle / 1000),
            };
        }
        let group = Arc::new(MarchGroup {
            id: self.key(),
            size: units.len(),
            target,
            facing,
            arrival_facing_milli_deg: arrival,
            attack_move: request.attack_move,
        });
        let mut counts = BTreeMap::<i32, usize>::new();
        let mut passages = BTreeMap::new();
        let mut retreats = BTreeMap::<i32, Vec<ChokePassage>>::new();
        let mut members = Vec::with_capacity(units.len());
        for u in units {
            *counts.entry(u.mask).or_default() += 1;
            if let Some(previous) = self.orders.get(&u.id)
                && u.on_march
                && previous.profile.mask == u.mask
                && previous.profile.team == Some(request.team)
                && previous.group.attack_move == request.attack_move
                && let Some(gate) = self.traffic.queued_passage(
                    nav,
                    previous.serial,
                    previous.group.id,
                    &u.position,
                )
            {
                passages.insert(u.id, gate);
                if gate.sign * (gate.axis.along(&group.target) - gate.entrance) < 0 {
                    let found = retreats.entry(u.mask).or_default();
                    if !found.contains(&gate) {
                        found.push(gate);
                    }
                }
            }
            members.push(FormationMember {
                id: u.id as i32,
                x: u.position.x,
                y: u.position.y,
                rank: u.rank,
                radius: u.radius,
            });
        }
        let slots = match request.deployment {
            Some((angle, Some(end))) => {
                plan_drawn_line_spaced(&members, &request.target, &end, angle, spacing)
            }
            _ => plan_formation_spaced(
                &members,
                &request.target,
                request.formation,
                Some(&group.facing),
                spacing,
            ),
        };
        let slots: BTreeMap<_, _> = slots.into_iter().collect();
        let mut reservations = BTreeMap::<i32, Vec<Reservation>>::new();
        let mut issued = Vec::with_capacity(units.len());
        for u in units {
            let profile = TravelProfile {
                mask: u.mask,
                team: Some(request.team),
                radius: u.radius,
                excluded_tiles: None,
            };
            let shared = counts[&u.mask] >= 12;
            let serial = self.key();
            let mut field = if shared {
                self.fields
                    .get(nav, &group.target, profile.mask, profile.team)
            } else {
                None
            };
            let reserved = reservations.entry(u.mask).or_default();
            let requested = slots[&(u.id as i32)].clone();
            let retreat = retreats.get(&u.mask).map_or(&[][..], Vec::as_slice);
            let berth = free_berth(
                nav,
                requested.clone(),
                profile,
                reserved,
                field.as_deref_mut(),
                retreat,
                false,
            );
            let mut goal = berth.clone().unwrap_or(requested);
            let mut order = MarchOrder {
                serial,
                group: Arc::clone(&group),
                profile,
                goal: goal.clone(),
                shared,
                revision: nav.revision,
                after_passage: None,
            };
            let retain = berth
                .as_ref()
                .and_then(|_| passages.get(&u.id))
                .copied()
                .filter(|gate| {
                    gate.sign * (gate.axis.along(&group.target) - gate.exit) >= profile.radius
                        && gate.sign * (gate.axis.along(&goal) - gate.exit) >= profile.radius
                });
            let route = if let Some(gate) = retain
                && let Some(previous) = self.orders.get_mut(&u.id)
            {
                previous.after_passage = Some((gate, Box::new(order)));
                None
            } else {
                let mut path = berth.as_ref().map_or_else(Vec::new, |b| {
                    plan_route(nav, &u.position, b, profile, field)
                });
                if nav.street_traffic
                    && path.is_empty()
                    && berth.is_some()
                    && let Some(route) = relief::outside(
                        nav,
                        &mut self.fields,
                        &mut order,
                        &u.position,
                        reserved,
                        retreat,
                    )
                {
                    goal = order.goal.clone();
                    path = route;
                }
                self.orders.insert(u.id, order);
                Some(path)
            };
            if berth.is_some() {
                reserved.push(Reservation {
                    point: goal.clone(),
                    radius: profile.radius,
                });
            }
            issued.push(MarchIssue {
                id: u.id,
                goal,
                route,
            });
        }
        issued
    }

    pub fn continue_march(
        &mut self,
        nav: &NavGrid,
        id: u32,
        pos: &Vec2i,
        has_route: bool,
    ) -> Option<Vec<Vec2i>> {
        let order = self.orders.get_mut(&id)?;
        let (gate, next) = order.after_passage.as_mut()?;
        if has_route
            && gate.sign * (gate.axis.along(pos) - gate.exit) < next.profile.radius
            && !gate.changed_since(nav, next.revision)
        {
            next.revision = nav.revision;
            return None;
        }
        if let Some((_, next)) = order.after_passage.take() {
            *order = *next;
        }
        self.refresh(nav, id, pos)
    }

    pub fn refresh(&mut self, nav: &NavGrid, id: u32, position: &Vec2i) -> Option<Vec<Vec2i>> {
        let order = self.orders.get_mut(&id)?;
        let path = refresh_order(nav, &mut self.fields, order, position);
        if nav.street_traffic && path.is_empty() {
            return self.divert(nav, id, position).or(Some(path));
        }
        Some(path)
    }

    pub fn keep_orders(&mut self, live: impl Fn(u32) -> bool) {
        self.retain_orders(live);
    }

    /// Pass the same exact, sorted group membership to gate pressure and
    /// deployment. The scratch spans stop being observable at the next
    /// mutation of the planner; there is no key or generation to invalidate.
    pub(super) fn retain_orders(&mut self, live: impl Fn(u32) -> bool) -> &[u64] {
        let (orders, groups) = (&mut self.active_serials, &mut self.active_groups);
        orders.clear();
        groups.clear();
        let mut record = |o: &MarchOrder| {
            orders.push(o.serial);
            if groups.last() != Some(&o.group.id) {
                groups.push(o.group.id);
            }
        };
        self.orders.retain(|id, order| {
            if !live(*id) {
                return false;
            }
            record(order);
            if let Some((_, next)) = &order.after_passage {
                record(next);
            }
            true
        });
        orders.sort_unstable();
        groups.sort_unstable();
        groups.dedup();
        self.traffic.keep(orders, groups);
        groups
    }
}

fn refresh_order(
    nav: &NavGrid,
    fields: &mut FlowFieldCache,
    order: &mut MarchOrder,
    position: &Vec2i,
) -> Vec<Vec2i> {
    let p = order.profile;
    let field = if order.shared {
        fields.get(nav, &order.group.target, p.mask, p.team)
    } else {
        None
    };
    let berth = nav
        .resolve_goal(&order.goal, p.mask, p.team)
        .and_then(|q| standing_point(nav, &q, p));
    order.revision = nav.revision;
    berth.map_or_else(Vec::new, |berth| {
        order.goal = berth;
        plan_route(nav, position, &order.goal, p, field)
    })
}
