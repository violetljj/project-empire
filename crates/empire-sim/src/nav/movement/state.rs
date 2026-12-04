use empire_contracts::generated::Vec2i;

use crate::engine::{Entity, HashWord, MotionHash};
use crate::math::dist_milli;
use crate::nav::MarchOrder;

const ZERO: Vec2i = Vec2i { x: 0, y: 0 };
const NO_MARCH_ORDER: [i32; 10] = [-1, -1, 0, -1, -1, 0, 0, 0, 0, -1];

fn set_integer_words<const N: usize>(words: &mut Vec<HashWord>, values: [i32; N]) {
    if words.len() == N {
        for (word, value) in words.iter_mut().zip(values) {
            if let HashWord::Int(old) = word {
                *old = value;
            } else {
                *word = HashWord::Int(value);
            }
        }
    } else {
        words.clear();
        words.extend(values.map(HashWord::Int));
    }
}

#[derive(Clone, Copy, PartialEq, Eq, serde::Deserialize, serde::Serialize)]
enum PointId {
    Head(u64),
    Escape,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
pub(super) struct Motion {
    pub velocity: Vec2i,
    pub no_resting_push: bool,
    pub route: Option<u64>,
    linked_target: Option<(u64, u32)>,
    head: Option<Vec2i>,
    head_route: Option<u64>,
    head_epoch: u64,
    checkpoint: Option<PointId>,
    pub remaining: i64,
    pub since: u32,
    pub attempts: u32,
    pub parked_failures: u32,
    pub revision: i32,
    pub engaged: bool,
    pub last_travel: u32,
    pub docking: bool,
    pub job: Option<Vec2i>,
    pub job_id: Option<u32>,
    pub escape: Option<Vec2i>,
    pub exit: Option<Vec2i>,
    pub side: Option<i32>,
}

impl Motion {
    pub fn new(tick: u32) -> Self {
        Self {
            velocity: ZERO,
            no_resting_push: false,
            route: None,
            linked_target: None,
            head: None,
            head_route: None,
            head_epoch: 0,
            checkpoint: None,
            remaining: 0,
            since: tick,
            attempts: 0,
            parked_failures: 0,
            revision: -1,
            engaged: false,
            last_travel: tick,
            docking: false,
            job: None,
            job_id: None,
            escape: None,
            exit: None,
            side: None,
        }
    }

    fn id(&self) -> Option<PointId> {
        if self.escape.is_some() {
            Some(PointId::Escape)
        } else {
            self.head.as_ref().map(|_| PointId::Head(self.head_epoch))
        }
    }

    pub fn observe_head(&mut self, e: &Entity, advance: bool) {
        let head = e.waypoints.first();
        let route = Some(e.waypoints_revision);
        if advance || self.head_route != route || self.head.as_ref() != head {
            self.head_epoch += 1;
            self.head = head.cloned();
            self.head_route = route;
        }
    }

    pub fn bind_target(&mut self, e: &Entity, target: Option<u32>) {
        self.linked_target = target.map(|id| (e.waypoints_revision, id));
    }

    pub fn target(&self, e: &Entity) -> Option<u32> {
        self.lookup_target(|| Some(e))
    }

    pub fn lookup_target<'a>(&self, entity: impl FnOnce() -> Option<&'a Entity>) -> Option<u32> {
        let (route, id) = self.linked_target?;
        let e = entity()?;
        (route == e.waypoints_revision && !e.waypoints.is_empty()).then_some(id)
    }

    pub fn update_linked_point(&mut self, e: &mut Entity, point: &Vec2i) {
        let is_head = e.waypoints.len() == 1;
        if let Some(tail) = e.waypoints.last_mut() {
            if is_head
                && self.head_route == Some(e.waypoints_revision)
                && self.head.as_ref() == Some(&*tail)
            {
                self.head = Some(point.clone());
            }
            *tail = point.clone();
        }
    }

    pub fn reset_route(&mut self, e: &Entity, tick: u32) {
        self.route = Some(e.waypoints_revision);
        self.escape = None;
        self.checkpoint = None;
        self.docking = false;
        self.since = tick;
        self.attempts = 0;
        self.parked_failures = 0;
        self.side = None;
        self.observe_head(e, true);
    }

    pub fn checkpoint_now(&mut self, e: &Entity) {
        self.checkpoint = self.id();
        if let Some(p) = self.escape.as_ref().or_else(|| e.waypoints.first()) {
            self.remaining = dist_milli(e.x, e.y, p.x, p.y);
        }
    }

    pub fn mark_progress(&mut self, distance: i64, tick: u32) {
        self.checkpoint = self.id();
        self.remaining = distance;
        self.since = tick;
        self.parked_failures = 0;
    }

    pub fn made_progress(&self, distance: i64, speed: i32) -> bool {
        self.id() != self.checkpoint || distance + i64::from((speed / 2).max(12)) < self.remaining
    }

    pub fn write_hash(
        &self,
        e: &mut Entity,
        order: Option<&MarchOrder>,
        deployment: [i32; 3],
        future_deployment: [i32; 3],
    ) {
        use HashWord::{Int, Text};
        let recovery = self.recovery_words(e);
        let hash = e.motion_hash.get_or_insert_with(|| MotionHash {
            deployment: Vec::with_capacity(3),
            march_and_recovery: Vec::with_capacity(29),
        });
        set_integer_words(&mut hash.deployment, deployment);
        let words = &mut hash.march_and_recovery;
        if order.is_none() && self.parked_failures == 0 {
            let mut values = [0; 29];
            values[..NO_MARCH_ORDER.len()].copy_from_slice(&NO_MARCH_ORDER);
            values[NO_MARCH_ORDER.len()..].copy_from_slice(&recovery);
            set_integer_words(words, values);
            return;
        }
        words.clear();
        words.extend(
            [
                order.map_or(-1, |o| o.group.target.x),
                order.map_or(-1, |o| o.group.target.y),
                order.map_or(0, |o| o.group.size as i32),
                order.map_or(-1, |o| o.goal.x),
                order.map_or(-1, |o| o.goal.y),
                order.map_or(0, |o| o.group.facing.x),
                order.map_or(0, |o| o.group.facing.y),
            ]
            .map(Int),
        );
        if let Some(facing) = order.and_then(|o| o.group.arrival_facing_milli_deg) {
            words.extend([Text("lineFacing".into()), Int(facing)]);
        }
        words.extend(
            [
                i32::from(order.is_some_and(|o| o.shared)),
                i32::from(order.is_some_and(|o| o.group.attack_move)),
                order.map_or(-1, |o| o.revision as i32),
            ]
            .map(Int),
        );
        if let Some((gate, next)) = order.and_then(|o| o.after_passage.as_ref()) {
            words.extend([Text("afterPassage".into()), Text(gate.key())]);
            words.extend(future_deployment.map(Int));
            words.extend(
                [
                    next.group.target.x,
                    next.group.target.y,
                    next.group.size as i32,
                    next.group.facing.x,
                    next.group.facing.y,
                    next.group.arrival_facing_milli_deg.unwrap_or(-1),
                    next.goal.x,
                    next.goal.y,
                    i32::from(next.shared),
                    next.revision as i32,
                ]
                .map(Int),
            );
        }
        words.extend(recovery.map(Int));
        if self.parked_failures != 0 {
            words.push(Int(self.parked_failures as i32));
        }
    }

    fn recovery_words(&self, e: &Entity) -> [i32; 19] {
        let checkpoint_is_head = match e.waypoints.first() {
            Some(head) => {
                // Leaving an obstruction invalidates route planning. The stored
                // checkpoint still refers to the existing waypoint until replacement.
                self.head_route == Some(e.waypoints_revision)
                    && self.head.as_ref() == Some(head)
                    && self.checkpoint == Some(PointId::Head(self.head_epoch))
            }
            None => self.checkpoint.is_none(),
        };
        [
            self.revision,
            i32::from(self.engaged),
            self.last_travel as i32,
            i32::from(self.docking),
            i32::from(checkpoint_is_head),
            self.job_id.map_or(-1, |n| n as i32),
            self.side.unwrap_or(0),
            i32::from(self.checkpoint == Some(PointId::Escape) && self.escape.is_some()),
            self.job.as_ref().map_or(-1, |p| p.x),
            self.job.as_ref().map_or(-1, |p| p.y),
            self.exit.as_ref().map_or(-1, |p| p.x),
            self.exit.as_ref().map_or(-1, |p| p.y),
            self.velocity.x,
            self.velocity.y,
            self.since as i32,
            self.remaining as i32,
            self.attempts as i32,
            self.escape.as_ref().map_or(-1, |p| p.x),
            self.escape.as_ref().map_or(-1, |p| p.y),
        ]
    }
}
