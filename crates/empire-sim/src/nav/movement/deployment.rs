use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::generated::{EntityActionState as Action, Vec2i};

use super::jobs::position;
use crate::engine::World;
use crate::nav::work::sq;
use crate::nav::{ChokePassage, MarchOrder, MarchPlanner, clear_shortcut, clear_sweep, plan_route};

#[derive(Clone, Default, serde::Deserialize, serde::Serialize)]
pub(super) struct DeploymentPlanner {
    groups: BTreeMap<u64, Option<Deployment>>,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct Deployment {
    entry: Vec2i,
    claimed: BTreeSet<u64>,
}

#[derive(Clone, Copy)]
struct Member {
    id: u32,
    future: Option<ChokePassage>,
}

impl Member {
    fn order(self, march: &MarchPlanner) -> &MarchOrder {
        let order = &march.orders[&self.id];
        if self.future.is_some() {
            order
                .after_passage
                .as_ref()
                .map_or(order, |(_, o)| o.as_ref())
        } else {
            order
        }
    }
}

impl DeploymentPlanner {
    pub fn hash_words(&self, order: Option<&MarchOrder>) -> [i32; 3] {
        let state = order
            .and_then(|o| self.groups.get(&o.group.id))
            .and_then(Option::as_ref);
        [
            state.map_or(-1, |s| s.entry.x),
            state.map_or(-1, |s| s.entry.y),
            i32::from(
                state
                    .zip(order)
                    .is_some_and(|(state, o)| state.claimed.contains(&o.serial)),
            ),
        ]
    }

    pub fn update(&mut self, world: &mut World, march: &mut MarchPlanner) {
        let live_groups = march.retain_orders(|id| {
            world
                .entities
                .get(id)
                .is_some_and(|e| e.action != Action::Dead && e.motion_hash.is_some())
        });
        self.groups
            .retain(|id, _| live_groups.binary_search(id).is_ok());
        let mut batches: Vec<(u64, Vec<Member>)> = Vec::new();
        let mut indices = BTreeMap::new();
        let mut add = |group, member| {
            let index = *indices.entry(group).or_insert_with(|| {
                batches.push((group, Vec::new()));
                batches.len() - 1
            });
            batches[index].1.push(member);
        };
        for (&id, order) in &march.orders {
            let Some(e) = world.entities.get(id) else {
                continue;
            };
            if e.action == Action::Dead || e.garrisoned_in_id.is_some() {
                continue;
            }
            if order.shared && self.groups.get(&order.group.id).is_none_or(Option::is_some) {
                add(order.group.id, Member { id, future: None });
            }
            if let Some((gate, future)) = order.after_passage.as_ref()
                && future.shared
                && self
                    .groups
                    .get(&future.group.id)
                    .is_none_or(Option::is_some)
            {
                add(
                    future.group.id,
                    Member {
                        id,
                        future: Some(*gate),
                    },
                );
            }
        }
        // A newly ordered column also alerts the one already approaching.
        // Do this before claiming berths; never turn back a unit in the door.
        let eligible =
            |members: &[Member]| members.len() >= 12 && members.iter().all(|m| m.future.is_none());
        for (group, members) in &batches {
            if world.nav.street_traffic
                && !self.groups.contains_key(group)
                && eligible(members)
                && let Some(incoming) =
                    super::crossing::distribute(world, march, members.iter().map(|m| m.id), false)
                && self.groups.contains_key(&incoming)
                && let Some(&peer) = indices.get(&incoming)
                && eligible(&batches[peer].1)
            {
                super::crossing::distribute(
                    world,
                    march,
                    batches[peer].1.iter().map(|m| m.id),
                    true,
                );
            }
        }
        for (group, members) in batches {
            let Some(deploy) = self
                .groups
                .entry(group)
                .or_insert_with(|| deployment_for(world, &members))
            else {
                continue;
            };
            let mut pools: Vec<Vec<Member>> = Vec::new();
            let mut pool_indices = BTreeMap::new();
            for member in members {
                let Some(e) = world.entities.get(member.id) else {
                    continue;
                };
                let order = member.order(march);
                if e.action != Action::Moving
                    || e.target_entity_id.is_some()
                    || e.waypoints.is_empty()
                    || order.revision != world.nav.revision
                {
                    continue;
                }
                let p = order.profile;
                let rank = world.get_def_for_entity(e).formation_rank;
                let index = *pool_indices
                    .entry((rank, p.radius, p.mask, p.team))
                    .or_insert_with(|| {
                        pools.push(Vec::new());
                        pools.len() - 1
                    });
                pools[index].push(member);
            }
            for pool in pools {
                fill(world, march, &pool, deploy);
            }
        }
    }
}

fn deployment_for(world: &World, members: &[Member]) -> Option<Deployment> {
    if members.len() < 24 {
        return None;
    }
    let entry = if let Some(gate) = members.iter().find_map(|m| m.future) {
        gate.axis.point(gate.exit, gate.middle)
    } else {
        let bends: Vec<_> = members
            .iter()
            .filter_map(|m| world.entities.get(m.id))
            .filter_map(|e| {
                e.waypoints
                    .len()
                    .checked_sub(2)
                    .and_then(|i| e.waypoints.get(i))
            })
            .collect();
        if bends.len() * 4 < members.len() {
            return None;
        }
        let mut x: Vec<i32> = bends.iter().map(|p| p.x).collect();
        let mut y: Vec<i32> = bends.iter().map(|p| p.y).collect();
        let mid = bends.len() / 2;
        x.sort_unstable();
        y.sort_unstable();
        Vec2i {
            x: x[mid],
            y: y[mid],
        }
    };
    Some(Deployment {
        entry,
        claimed: BTreeSet::new(),
    })
}

fn assign(
    world: &mut World,
    march: &mut MarchPlanner,
    member: Member,
    goal: Vec2i,
    route: Option<Vec<Vec2i>>,
) {
    let Some(order) = march.orders.get_mut(&member.id) else {
        return;
    };
    let order = if member.future.is_some() {
        let Some((_, next)) = order.after_passage.as_mut() else {
            return;
        };
        next.as_mut()
    } else {
        order
    };
    order.goal = goal;
    if let Some(e) = world.entities.get_mut(member.id) {
        if let Some(route) = route {
            e.replace_waypoints(route);
        }
        if order.group.attack_move {
            e.attack_move_target = Some(
                order
                    .after_passage
                    .as_ref()
                    .map_or(&order.goal, |(_, next)| &next.goal)
                    .clone(),
            );
        }
    }
}

fn fill(world: &mut World, march: &mut MarchPlanner, pool: &[Member], state: &mut Deployment) {
    let free: Vec<_> = pool
        .iter()
        .copied()
        .filter(|m| !state.claimed.contains(&m.order(march).serial))
        .collect();
    let Some(first) = free.first() else { return };
    let target = first.order(march).group.target.clone();
    let (ax, ay) = (
        i64::from(target.x - state.entry.x),
        i64::from(target.y - state.entry.y),
    );
    let mut ready: Vec<_> = free
        .iter()
        .copied()
        .filter_map(|member| {
            let entity = world.entities.get(member.id)?;
            let p = position(entity);
            let o = member.order(march);
            (member.future.is_none()
                && entity.waypoints.len() == 1
                && i64::from(p.x - state.entry.x) * ax + i64::from(p.y - state.entry.y) * ay >= 0
                && clear_sweep(&world.nav, &p, &o.goal, o.profile))
            .then_some((sq(&p, &target), member.id, member))
        })
        .collect();
    ready.sort_by_key(|&(dist, id, _)| (dist, id));
    for (_, _, arriving) in ready {
        let o = arriving.order(march);
        let Some(entity) = world.entities.get(arriving.id) else {
            continue;
        };
        let p = position(entity);
        let profile = o.profile;
        let old = o.goal.clone();
        if entity.waypoints.len() != 1 || !clear_sweep(&world.nav, &p, &old, profile) {
            continue;
        }
        let serial = o.serial;
        // The mean remaining final leg maps this exit onto the open slots.
        // Project one more entry-to-target vector ahead so the front ranks
        // fill deep slots without taking the opposite wing's landing space.
        let (mut sx, mut sy) = (0i64, 0i64);
        let mut donors = Vec::with_capacity(free.len());
        for &member in &free {
            let order = member.order(march);
            if state.claimed.contains(&order.serial) {
                continue;
            }
            donors.push((member, order.goal.clone()));
            if !world.nav.street_traffic {
                continue;
            }
            let Some(body) = world.entities.get(member.id) else {
                continue;
            };
            let exit = if let Some(gate) = member.future {
                gate.axis.point(gate.exit, gate.middle)
            } else {
                let path = &body.waypoints;
                path.len()
                    .checked_sub(2)
                    .map_or_else(|| position(body), |i| path[i].clone())
            };
            sx += i64::from(order.goal.x - exit.x);
            sy += i64::from(order.goal.y - exit.y);
        }
        if world.nav.street_traffic {
            // The unclaimed arriving member is itself always an eligible donor.
            let n = donors.len() as i64;
            let aim = Vec2i {
                x: p.x + (ax + sx / n) as i32,
                y: p.y + (ay + sy / n) as i32,
            };
            donors.sort_unstable_by_key(|(m, q)| (sq(q, &aim), sq(q, &p), m.id));
        } else {
            // Legacy columns filled the farthest radial shell first.
            donors.sort_by_key(|(m, q)| (-sq(q, &state.entry), sq(q, &p), m.id));
        }
        for (donor, far) in donors {
            if arriving.id == donor.id && arriving.future == donor.future {
                state.claimed.insert(serial);
                break;
            }
            let d = donor.order(march);
            if !clear_shortcut(&world.nav, &p, &far, profile) {
                continue;
            }
            let route = if let Some(gate) = donor.future {
                if gate.sign * (gate.axis.along(&old) - gate.exit) < d.profile.radius {
                    continue;
                }
                None
            } else {
                let Some(body) = world.entities.get(donor.id) else {
                    continue;
                };
                let start = position(body);
                let prev = body
                    .waypoints
                    .len()
                    .checked_sub(2)
                    .and_then(|i| body.waypoints.get(i))
                    .unwrap_or(&start);
                let route = if clear_shortcut(&world.nav, prev, &old, d.profile) {
                    let mut route = body.waypoints[..body.waypoints.len() - 1].to_vec();
                    route.push(old.clone());
                    route
                } else {
                    let p = d.profile;
                    let target = d.group.target.clone();
                    let field = march.fields.get(&world.nav, &target, p.mask, p.team);
                    plan_route(&world.nav, &start, &old, p, field)
                };
                if route.is_empty() {
                    continue;
                }
                Some(route)
            };
            assign(world, march, donor, old, route);
            assign(world, march, arriving, far.clone(), Some(vec![far]));
            state.claimed.insert(serial);
            break;
        }
    }
}
