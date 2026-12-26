mod command;
mod crossing;
mod deployment;
mod finish;
mod jobs;
mod linked_routes;
mod motions;
mod prepare;
mod recovery;
mod resting;
mod stalled;
mod state;
mod traffic;
mod unstick;

use stalled::Stalled;
use std::collections::BTreeMap;

use empire_contracts::generated::{EntityActionState as Action, SimCommand, Vec2i};

use self::deployment::DeploymentPlanner;
use self::finish::{apply, finish};
use self::jobs::{Crews, work_target};
use self::linked_routes::RouteFollowers;
use self::motions::Motions;
use self::prepare::{AgentSetup, prepare_body};
use self::recovery::{ParkedRadii, Recovery};
use self::resting::ContactActivity;
pub type MotionGrid = crate::math::FrameGrid<4_000>;
use self::state::Motion;
use self::traffic::FrameOrders;
use crate::engine::{NavigationStage, Phase, TickStage, TickSystem, World};
use crate::math::dist_milli;
use crate::nav::crowd::MotionAnswer;
use crate::nav::steering::{YieldFrame, step_with_progress, yield_from};
use crate::nav::velocities::FrameVelocities;
use crate::nav::{
    AgentFrame, ContactSolver, MarchPlanner, ParallelOrca, ParkedPath, VelocityRequest, YieldBody,
    resting_push, terrain_velocity, toward,
};

const ZERO: Vec2i = Vec2i { x: 0, y: 0 };

#[derive(Default)]
pub struct MovementSystem {
    march: MarchPlanner,
    memory: Motions,
    deployment: DeploymentPlanner,
    parked: ParkedPath,
    parked_radii: ParkedRadii,
    spatial: MotionGrid,
    frame: AgentFrame,
    movers: Vec<AgentSetup>,
    frame_orders: FrameOrders,
    ids: Vec<u32>,
    crews: Crews,
    followers: RouteFollowers,
    velocities: FrameVelocities,
    solver: ParallelOrca,
    contact: ContactSolver,
    contact_activity: ContactActivity,
    requests: Vec<VelocityRequest>,
    docking: Vec<bool>,
    answers: Vec<MotionAnswer>,
    scratch: Vec<i32>,
    stalled: Stalled,
    relays: unstick::Relays,
}

#[derive(serde::Deserialize, serde::Serialize)]
pub(crate) struct SavedMovement {
    march: MarchPlanner,
    memory: BTreeMap<u32, Motion>,
    deployment: DeploymentPlanner,
}

impl MovementSystem {
    pub(crate) fn restore(saved: SavedMovement) -> Self {
        let memory = Motions::restore(saved.memory);
        Self {
            march: saved.march,
            followers: RouteFollowers::restore(&memory),
            memory,
            deployment: saved.deployment,
            ..Self::default()
        }
    }
}

impl TickSystem for MovementSystem {
    fn save_state(&self) -> Option<crate::engine::SystemSave> {
        Some(crate::engine::SystemSave::movement(SavedMovement {
            march: self.march.save(),
            memory: self.memory.save(),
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
        self.followers.refresh_targets(world, &mut self.memory);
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
                self.crews.add(target, e.id);
            }
        }
        self.spatial.finish();
        self.crews.finish();
        observe(NavigationStage::Prepare);
        let mut forgotten = Vec::new();
        self.memory.align(&self.ids, world.tick, &mut forgotten);
        let removed = forgotten.len();
        for (id, motion) in self.memory.iter_mut() {
            if let Some(body) = prepare_body(
                world,
                &mut self.march,
                motion,
                &self.spatial,
                &self.crews,
                id,
            ) {
                self.followers.record(id, motion);
                self.movers.push(body);
            } else {
                forgotten.push(id);
            }
        }
        self.memory.discard(&forgotten[removed..]);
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
        self.requests.clear();
        self.docking.clear();
        self.docking.resize(self.movers.len(), false);
        let schedule =
            self.frame_orders
                .schedule(world, &mut self.march, &self.movers, &self.memory);
        for (id, trim) in schedule.trim {
            if let Some(e) = world.entities.get_mut(id) {
                e.waypoints.drain(0..trim);
                if let Some(m) = self.memory.get_mut(&id) {
                    m.observe_head(e, true);
                }
            }
        }
        for (body, (id, m)) in self.movers.iter_mut().zip(self.memory.iter_mut()) {
            debug_assert_eq!(body.a.id as u32, id);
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
        let stable = self
            .contact_activity
            .prepare(&world.nav, &self.frame, &self.movers);
        // Route preparation doesn't move bodies. Reuse its grid whenever
        // every sampled actor also participates in avoidance. A mod with
        // zero-speed locomotion can still require two different rosters.
        let shared = stable && self.movers.len() == self.ids.len();
        let agents = self.movers.iter().map(|m| m.a);
        if shared {
            std::mem::swap(&mut self.frame.spatial, &mut self.spatial);
            self.frame.refresh_ordered(agents);
        } else {
            self.frame.rebuild_ordered(agents);
        }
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
        for (row, (body, (id, m))) in self.movers.iter().zip(self.memory.iter_mut()).enumerate() {
            let a = &body.a;
            let p = body.profile;
            debug_assert_eq!(a.id as u32, id);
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
                self.requests.push(VelocityRequest {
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
            let (distance, preferred) = step_with_progress(&pos, aim, a.speed);
            let advanced = m.made_progress(distance, a.speed);
            if advanced {
                m.mark_progress(distance, world.tick);
            }
            let preferred = if !advanced
                && world.tick - m.since >= 12 * (1 + m.parked_failures.saturating_sub(2).min(3))
            {
                recovery.recover(world, a, m, p, &mut self.scratch);
                // Only recovery can replace or remove the head in this pass.
                let Some(head) = world.entities.get(id).and_then(|e| e.waypoints.first()) else {
                    continue;
                };
                toward(&pos, m.escape.as_ref().unwrap_or(head), a.speed)
            } else if e.waypoints.is_empty() {
                continue;
            } else {
                preferred
            };
            self.docking[row] = m.docking && m.escape.is_none();
            self.requests.push(VelocityRequest {
                id: a.id,
                preferred,
            });
        }
        observe(NavigationStage::Avoidance);
        // Only the current prefix is solved or read, and every slot is reset
        // during sampling even when the corresponding actor is now idle.
        if self.answers.len() < self.requests.len() {
            self.answers
                .resize_with(self.requests.len(), MotionAnswer::default);
        }
        let answers = &mut self.answers[..self.requests.len()];
        self.solver
            .solve_motion(&self.frame, &self.requests, &self.docking, answers);
        for (req, answer) in self.requests.iter().zip(answers) {
            if let Some(row) = self.frame.index(req.id) {
                let body = &self.movers[row];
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
            let idle = |e: &crate::engine::Entity| {
                e.action == Action::Idle || prepare::stranded_march(world, &self.march, e)
            };
            let traffic = YieldFrame::new(&self.frame, |id| {
                !self.velocities.contains_key(&id)
                    && world
                        .entities
                        .get(id as u32)
                        .is_some_and(|e| e.target_entity_id.is_none() && idle(e))
            });
            yield_from(
                &world.nav,
                &traffic,
                |id| world.entities.get(id as u32),
                |&e| e.waypoints.first(),
                |e| {
                    let row = self.frame.index(e.id as i32)?;
                    let order = self.frame_orders.group(row);
                    Some(YieldBody {
                        profile: self.movers[row].profile,
                        owner: e.owner_id,
                        trader: world.nav.street_traffic && e.action == Action::Trading,
                        needs_bend: world.nav.street_traffic
                            && matches!(e.action, Action::Trading | Action::Moving)
                            && self.memory.rows.get(row).is_some_and(|m| {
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
                                    && order.is_some()
                            }),
                        may_edge: world.nav.street_traffic
                            && unstick::can_edge_aside(&self.march, world, e),
                        idle: idle(e),
                        target_id: e.target_entity_id.map(|id| id as i32),
                        goal: e.waypoints.first(),
                        group: order.map(|(id, _)| id),
                        shared: order.is_some_and(|(_, shared)| shared),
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
            // Every ORCA answer now includes the full contact neighborhood.
            // Sidesteps and exits without an order still query it on demand.
            let mut previous = self.requests.iter().zip(&self.answers).peekable();
            self.contact
                .resolve_cached(&self.frame, &mut self.velocities, |id| {
                    while previous.next_if(|(req, _)| req.id < id).is_some() {}
                    previous
                        .next_if(|(req, _)| req.id == id)
                        .map(|(_, a)| &a.contacts)
                });
        }
        observe(NavigationStage::Apply);
        let spatial = if shared {
            &self.frame.spatial
        } else {
            &self.spatial
        };
        self.followers.sample(world, &self.memory);
        for (row, body) in self.movers.iter().enumerate() {
            let id = body.a.id as u32;
            let velocity = self.velocities.get(&body.a.id).filter(|&v| *v != ZERO);
            if let Some(v) = velocity {
                let riders = apply(world, &body.a, v);
                self.followers.refresh_one(world, &mut self.memory, id);
                for rider in riders {
                    self.followers.refresh_one(world, &mut self.memory, rider);
                }
            }
            // The follower pass may update a later (or earlier) row in place;
            // never hold this borrow across it or change application order.
            let m = &mut self.memory.rows[row];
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
                finish(world, &mut self.march, m, body, spatial);
            }
            if let Some(e) = world.entities.get_mut(id) {
                e.previous_velocity = Some(m.velocity.clone());
                let order = self.frame_orders.current(row, id, &self.march);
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
