mod command;
mod crossing;
mod deployment;
mod finish;
mod jobs;
mod linked_routes;
mod prepare;
mod recovery;
mod resting;
mod spatial;
mod state;
mod unstick;

use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::generated::{EntityActionState as Action, SimCommand, Vec2i};

use self::deployment::DeploymentPlanner;
use self::finish::{apply, finish};
use self::jobs::{Crews, work_target};
use self::linked_routes::{RouteFollowers, refresh_targets};
use self::prepare::{AgentSetup, prepare_body};
use self::recovery::{ParkedRadii, Recovery};
use self::resting::ContactActivity;
pub use self::spatial::MotionGrid;
use self::state::Motion;
use crate::engine::{NavigationStage, Phase, TickStage, TickSystem, World};
use crate::math::dist_milli;
use crate::nav::{
    AgentFrame, ChokeEntry, ContactSolver, MarchPlanner, ParallelOrca, ParkedPath, VelocityAnswer,
    VelocityRequest, YieldBody, resting_push, terrain_velocity, toward, yield_to_traffic,
};

const ZERO: Vec2i = Vec2i { x: 0, y: 0 };

#[derive(Default)]
pub struct MovementSystem {
    march: MarchPlanner,
    memory: BTreeMap<u32, Motion>,
    deployment: DeploymentPlanner,
    parked: ParkedPath,
    parked_radii: ParkedRadii,
    spatial: MotionGrid,
    frame: AgentFrame,
    docking_frame: AgentFrame,
    movers: Vec<AgentSetup>,
    positions: Vec<Vec2i>,
    ids: Vec<u32>,
    crews: Crews,
    velocities: BTreeMap<i32, Vec2i>,
    solver: ParallelOrca,
    docking_solver: ParallelOrca,
    contact: ContactSolver,
    contact_activity: ContactActivity,
    unfiltered: Vec<VelocityRequest>,
    docking: Vec<VelocityRequest>,
    answers: Vec<VelocityAnswer>,
    docking_answers: Vec<VelocityAnswer>,
    scratch: Vec<i32>,
    stalled: BTreeSet<i32>,
}

#[derive(serde::Deserialize, serde::Serialize)]
pub(crate) struct SavedMovement {
    march: MarchPlanner,
    memory: BTreeMap<u32, Motion>,
    deployment: DeploymentPlanner,
}

impl MovementSystem {
    pub(crate) fn restore(saved: SavedMovement) -> Self {
        Self {
            march: saved.march,
            memory: saved.memory,
            deployment: saved.deployment,
            ..Self::default()
        }
    }
}

impl TickSystem for MovementSystem {
    fn save_state(&self) -> Option<crate::engine::SystemSave> {
        Some(crate::engine::SystemSave::movement(SavedMovement {
            march: self.march.save(),
            memory: self.memory.clone(),
            deployment: self.deployment.clone(),
        }))
    }

    fn run(&mut self, phase: Phase, world: &mut World) {
        if phase == Phase::Movement {
            self.step(world, |_| {});
        }
    }

    fn run_profiled(
        &mut self,
        phase: Phase,
        world: &mut World,
        observe: &mut dyn FnMut(TickStage),
    ) {
        if phase == Phase::Movement {
            self.step(world, |stage| observe(TickStage::Navigation(stage)));
        }
    }

    fn command(&mut self, command: &SimCommand, world: &mut World) -> bool {
        self.handle_command(world, command)
    }
}

impl MovementSystem {
    fn collect(&mut self, world: &mut World, observe: &mut impl FnMut(NavigationStage)) {
        observe(NavigationStage::Spatial);
        refresh_targets(world, &mut self.memory);
        self.march.keep_orders(|id| {
            world
                .entities
                .get(id)
                .is_some_and(|e| e.action != Action::Dead && e.motion_hash.is_some())
        });
        self.deployment.update(world, &mut self.march);
        self.ids.clear();
        self.crews.clear();
        self.movers.clear();
        self.spatial.begin();
        for e in world.entities.roster(crate::engine::Roster::Mobile) {
            if e.garrisoned_in_id.is_some() {
                continue;
            }
            self.ids.push(e.id);
            self.spatial.record(e.id as i32, e.x, e.y);
            if let Some(target) = work_target(e).or(e.target_entity_id) {
                self.crews.entry(target).or_default().push(e.id);
            }
        }
        self.spatial.finish();
        observe(NavigationStage::Prepare);
        let mut forgotten = Vec::new();
        let mut active_ids = self.ids.iter().copied().peekable();
        self.memory.retain(|id, _| {
            // The entity store and motion map both visit IDs in ascending order.
            while active_ids.next_if(|active| active < id).is_some() {}
            let active = active_ids.peek() == Some(id);
            if !active {
                forgotten.push(*id);
            }
            active
        });
        for &id in &self.ids {
            let motion = self
                .memory
                .entry(id)
                .or_insert_with(|| Motion::new(world.tick));
            if let Some(body) = prepare_body(
                world,
                &mut self.march,
                motion,
                &self.spatial,
                &self.crews,
                id,
            ) {
                self.movers.push(body);
            } else {
                self.memory.remove(&id);
                forgotten.push(id);
            }
        }
        for id in forgotten {
            if let Some(e) = world.entities.get_mut(id) {
                e.previous_velocity = None;
                self.refresh_hash(world, id);
            }
        }
    }

    fn step(&mut self, world: &mut World, mut observe: impl FnMut(NavigationStage)) {
        self.collect(world, &mut observe);
        observe(NavigationStage::Traffic);
        self.stalled.clear();
        self.velocities.clear();
        self.unfiltered.clear();
        self.docking.clear();
        self.positions.clear();
        self.positions
            .extend(self.movers.iter().map(|b| b.a.position()));
        let approaches: Vec<_> = self
            .movers
            .iter()
            .zip(&self.positions)
            .filter(|(b, _)| b.a.moving)
            .filter_map(|(b, pos)| {
                let id = b.a.id as u32;
                let e = world.entities.get(id)?;
                if e.action != Action::Moving || e.waypoints.is_empty() {
                    return None;
                }
                let state = self.memory.get(&id)?;
                let o = self.march.orders.get(&id)?;
                (!state.engaged && state.exit.is_none()).then_some(ChokeEntry {
                    id,
                    order: o.serial,
                    group: o.group.id,
                    shared: o.shared,
                    route_epoch: e.waypoints_revision,
                    position: pos,
                    route: &e.waypoints,
                    goal: &o.goal,
                    profile: o.profile,
                })
            })
            .collect();
        let schedule = self.march.traffic.schedule(&world.nav, &approaches);
        for (id, trim) in schedule.trim {
            if let Some(e) = world.entities.get_mut(id) {
                e.waypoints.drain(0..trim);
                if let Some(m) = self.memory.get_mut(&id) {
                    m.observe_head(e, true);
                }
            }
        }
        for body in &mut self.movers {
            let id = body.a.id as u32;
            let Some(m) = self.memory.get_mut(&id) else {
                continue;
            };
            if schedule.held.contains(&id) {
                body.a.moving = false;
                m.since = world.tick;
            }
            // Two opposite ORCA steps can look like travel without
            // advancing the head. Let a shuffling merchant join the same
            // local queue after repeated recoveries and no net progress.
            if body.a.moving
                && (world.tick - m.last_travel >= 12
                    || (world.nav.street_traffic
                        && m.attempts >= 3
                        && world.tick.saturating_sub(m.since) >= 9
                        && world
                            .entities
                            .get(id)
                            .is_some_and(|e| e.action == Action::Trading)))
            {
                self.stalled.insert(body.a.id);
            }
        }
        self.contact_activity
            .prepare(&world.nav, &self.frame, &self.movers);
        self.frame.rebuild_ordered(self.movers.iter().map(|m| m.a));
        self.parked.keep(&self.frame);
        observe(NavigationStage::Steering);
        self.parked_radii.clear();
        let mut recovery = Recovery {
            frame: &self.frame,
            stalled: &self.stalled,
            crews: &self.crews,
            parked: &mut self.parked,
            radii: &mut self.parked_radii,
            march: &self.march,
        };
        let mut has_moving = false;
        for body in &self.movers {
            let a = &body.a;
            let p = body.profile;
            let id = a.id as u32;
            let Some(m) = self.memory.get_mut(&id) else {
                continue;
            };
            m.velocity = ZERO;
            if !a.moving {
                if a.speed <= 0 {
                    m.no_resting_push = false;
                    continue;
                }
                if m.no_resting_push && self.contact_activity.unchanged_at(&world.nav, a) {
                    continue;
                }
                let push = resting_push(a, &self.frame, self.frame.max_radius, &mut self.scratch);
                m.no_resting_push = push.is_none();
                if let Some(push) = push {
                    let mut v = terrain_velocity(&world.nav, a, push.clone(), p, &push);
                    if v == ZERO {
                        let tangent = Vec2i {
                            x: -push.y,
                            y: push.x,
                        };
                        v = terrain_velocity(&world.nav, a, tangent.clone(), p, &tangent);
                    }
                    self.velocities.insert(a.id, v);
                }
                continue;
            }
            m.no_resting_push = false;
            has_moving = true;
            let pos = a.position();
            if let Some(exit) = &m.exit {
                self.velocities.insert(a.id, toward(&pos, exit, a.speed));
                continue;
            }
            if let Some(guide) = schedule
                .guides
                .get(&id)
                .filter(|_| m.escape.is_none() && world.tick - m.last_travel < 12)
            {
                m.since = world.tick;
                m.escape = None;
                self.unfiltered.push(VelocityRequest {
                    id: a.id,
                    preferred: toward(&pos, guide, a.speed),
                });
                continue;
            }
            let Some(e) = world.entities.get(id) else {
                continue;
            };
            let Some(aim) = m.escape.as_ref().or_else(|| e.waypoints.first()) else {
                continue;
            };
            let distance = dist_milli(a.x, a.y, aim.x, aim.y);
            if m.made_progress(distance, a.speed) {
                m.mark_progress(distance, world.tick);
            } else if world.tick - m.since >= 12 * (1 + m.parked_failures.saturating_sub(2).min(3))
            {
                recovery.recover(world, a, m, p, &mut self.scratch);
            }
            if let Some(e) = world.entities.get(id)
                && let Some(head) = e.waypoints.first()
            {
                let aim = m.escape.as_ref().unwrap_or(head);
                let request = VelocityRequest {
                    id: a.id,
                    preferred: toward(&pos, aim, a.speed),
                };
                if m.docking && m.escape.is_none() {
                    self.docking.push(request);
                } else {
                    self.unfiltered.push(request);
                }
            }
        }
        observe(NavigationStage::Avoidance);
        self.solver
            .solve(&self.frame, &self.unfiltered, &mut self.answers);
        if !self.docking.is_empty() {
            self.docking_frame
                .rebuild(self.frame.agents().iter().copied().filter(|a| a.moving));
            // TS keeps the full-frame query bounds while restricting the docking candidates.
            self.docking_frame.max_radius = self.frame.max_radius;
            self.docking_frame.max_speed = self.frame.max_speed;
            self.docking_solver.solve(
                &self.docking_frame,
                &self.docking,
                &mut self.docking_answers,
            );
        } else {
            self.docking_answers.clear();
        }
        let mover = |id: i32| self.frame.index(id).map(|index| &self.movers[index]);
        for (req, answer) in self
            .unfiltered
            .iter()
            .zip(&self.answers)
            .chain(self.docking.iter().zip(&self.docking_answers))
        {
            if let Some(body) = mover(req.id) {
                let v = terrain_velocity(
                    &world.nav,
                    &body.a,
                    answer.velocity.clone(),
                    body.profile,
                    &req.preferred,
                );
                self.velocities.insert(body.a.id, v);
            }
        }
        observe(NavigationStage::Contacts);
        if has_moving {
            yield_to_traffic(
                &world.nav,
                &self.frame,
                |id| {
                    let e = world.entities.get(id as u32)?;
                    Some(YieldBody {
                        profile: mover(id)?.profile,
                        owner: e.owner_id,
                        trader: world.nav.street_traffic && e.action == Action::Trading,
                        needs_bend: world.nav.street_traffic
                            && matches!(e.action, Action::Trading | Action::Moving)
                            && self.memory.get(&e.id).is_some_and(|m| {
                                if m.escape.is_some() {
                                    return false;
                                }
                                if e.action == Action::Trading {
                                    return m.attempts >= 7
                                        || world.tick.saturating_sub(m.last_travel) >= 8;
                                }
                                m.attempts >= 3
                                    && m.exit.is_none()
                                    && !m.engaged
                                    && e.target_entity_id.is_none()
                                    && e.guard_target_id.is_none()
                                    && e.waypoints.len() > 1
                                    && self.march.orders.contains_key(&e.id)
                            }),
                        may_edge: world.nav.street_traffic
                            && unstick::can_edge_aside(&self.march, world, e),
                        idle: e.action == Action::Idle
                            || prepare::stranded_march(world, &self.march, e),
                        target_id: e.target_entity_id.map(|id| id as i32),
                        goal: e.waypoints.first(),
                        group: self.march.orders.get(&e.id).map(|o| o.group.id),
                        shared: self.march.orders.get(&e.id).is_some_and(|o| o.shared),
                    })
                },
                &mut self.velocities,
                &mut self.scratch,
            );
            if world.nav.street_traffic && !self.stalled.is_empty() {
                self.release_contacts(world);
            }
        }
        if !self.velocities.is_empty() {
            self.contact
                .resolve(&self.frame, &mut self.velocities, |id| {
                    self.unfiltered
                        .binary_search_by_key(&id, |r| r.id)
                        .ok()
                        .map(|i| &self.answers[i].contacts)
                });
        }
        observe(NavigationStage::Apply);
        let followers = RouteFollowers::new(world, &self.memory);
        for body in &self.movers {
            let id = body.a.id as u32;
            let velocity = self.velocities.get(&body.a.id).filter(|&v| *v != ZERO);
            if let Some(v) = velocity {
                let riders = apply(world, &body.a, v);
                followers.refresh_one(world, &mut self.memory, id);
                for rider in riders {
                    followers.refresh_one(world, &mut self.memory, rider);
                }
            }
            let Some(m) = self.memory.get_mut(&id) else {
                continue;
            };
            if body.a.moving
                && let Some(v) = velocity
            {
                m.velocity = v.clone();
                if v.x.abs() + v.y.abs() >= 15 {
                    m.last_travel = world.tick;
                    m.parked_failures = 0;
                }
            }
            if body.a.moving {
                finish(world, &mut self.march, m, body, &self.spatial);
            }
            if let Some(e) = world.entities.get_mut(id) {
                e.previous_velocity = Some(m.velocity.clone());
                let order = self.march.orders.get(&id);
                e.march_goal = order.map(|o| o.goal.clone());
                let future = order.and_then(|o| o.after_passage.as_ref().map(|(_, o)| o.as_ref()));
                m.write_hash(
                    e,
                    order,
                    self.deployment.hash_words(order),
                    self.deployment.hash_words(future),
                );
            }
        }
    }

    fn refresh_hash(&self, world: &mut World, id: u32) {
        let Some(e) = world.entities.get_mut(id) else {
            return;
        };
        let order = self.march.orders.get(&id);
        e.march_goal = order.map(|o| o.goal.clone());
        let remembered = self.memory.get(&id);
        if order.is_none() && remembered.is_none() {
            e.motion_hash = None;
            return;
        }
        let mut unseen = Motion::new(0);
        unseen.last_travel = u32::MAX;
        let state = remembered.unwrap_or(&unseen);
        let future = order.and_then(|o| o.after_passage.as_ref().map(|(_, o)| o.as_ref()));
        state.write_hash(
            e,
            order,
            self.deployment.hash_words(order),
            self.deployment.hash_words(future),
        );
    }
}
