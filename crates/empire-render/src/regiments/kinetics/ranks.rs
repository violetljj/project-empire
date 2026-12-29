//! A line under pressure. A halt travels from the actual, visible stop
//! along the rank. It is NOT inferred from nearby riders, HP or a timer.
use super::{Action, RegimentState as State, rise};
use crate::regiments::BattleReports;
use bevy::prelude::*;
use empire_contracts::generated::SimEvent;
use empire_host::runner::{EntityView, WorldView};

impl BattleReports {
    /// The same witnessed stop for the defenders' weight and the riders'
    /// one-shot. No simulation target or hidden member is consulted.
    pub(crate) fn interceptions(&self) -> impl Iterator<Item = (i32, i32, Vec2)> + '_ {
        self.batches
            .iter()
            .flat_map(|b| &b.events)
            .filter_map(|event| {
                let SimEvent::ChargeBlocked {
                    tick,
                    regiment_id,
                    by_regiment_id,
                    at,
                } = event
                else {
                    return None;
                };
                let view = &self.sample.as_ref()?.current;
                let player = view.player_view.as_deref()?;
                if self.reloaded
                    || view.tick.abs_diff(*tick) > 4
                    || !player.is_visible(at.x.div_euclid(1000), at.y.div_euclid(1000))
                {
                    return None;
                }
                Some((
                    *regiment_id,
                    *by_regiment_id,
                    Vec2::new(at.x as f32, at.y as f32) * 0.001,
                ))
            })
    }
}

struct Check {
    tile: IVec2,
    start: f32,
    force: f32,
}

impl Check {
    fn new(at: Vec2, delta: Vec2, now: f32, habit: f32) -> Self {
        let distance = delta.length();
        // ChargeBlocked is reported at the rider, a spear's reach in front
        // of the file. The centre catches first, then the two wings close.
        let travel = (distance - 1.28).clamp(0., 5.);
        Self {
            tile: at.floor().as_ivec2(),
            start: now + 0.061 * travel + 0.016 * (habit + 1.),
            force: 1. - 0.70 * rise(distance, 1.45, 5.8),
        }
    }

    fn load(&self, now: f32, side: f32) -> Vec3 {
        let t = now - self.start;
        let shoulder = rise(t, 0., 0.112) - rise(t, 0.225, 0.545);
        let bend = rise(t, 0.015, 0.145) - rise(t, 0.31, 0.71);
        Vec3::new(0.045 * side * shoulder, 0.040 * bend, -0.155 * shoulder) * self.force
    }
}

#[derive(Default)]
pub(super) struct Rank {
    formation: Option<(i32, State)>,
    changed: f32,
    stop: Option<Check>,
    carry: Vec3,
}

pub(super) struct Step<'a> {
    pub view: &'a WorldView,
    pub checks: &'a [(i32, Vec2)],
    pub now: f32,
    pub dt: f32,
    pub reduced: bool,
}

impl Rank {
    pub fn step(&mut self, f: &Step, e: &EntityView, order: Option<State>, speed: f32) -> Vec3 {
        let formation = e.regiment_id.zip(order);
        let Some((id, state)) = formation else {
            *self = Self::default();
            return Vec3::ZERO;
        };
        let habit = (e.id.wrapping_mul(0x9e37_79b9) >> 16) as f32 / 32768. - 1.;
        let old = self.formation.replace((id, state));
        let known = old.is_some_and(|(group, _)| group == id);
        if !known {
            self.stop = None;
            self.changed = f32::NEG_INFINITY;
        } else if old != formation {
            self.changed = f.now + 0.036 * (1. + habit);
        }
        if f.reduced || state != State::Braced {
            self.stop = None;
        } else {
            if known && !f.checks.is_empty() {
                let here = Vec2::new(e.x as f32, e.y as f32) * 0.001;
                let nearest = f
                    .checks
                    .iter()
                    .filter(|(group, _)| *group == id)
                    .map(|(_, point)| *point)
                    .min_by(|a, b| {
                        here.distance_squared(*a)
                            .total_cmp(&here.distance_squared(*b))
                    });
                if let Some(at) = nearest
                    && here.distance_squared(at) < 6.5 * 6.5
                {
                    self.stop = Some(Check::new(at, here - at, f.now, habit));
                }
            }
            if self.stop.as_ref().is_some_and(|stop| {
                f.now - stop.start > 0.71
                    || !f
                        .view
                        .player_view
                        .as_ref()
                        .is_some_and(|seat| seat.is_visible(stop.tile.x, stop.tile.y))
            }) {
                self.stop = None;
            }
        }
        let age = f.now - self.changed;
        let pulse = |peak: f32, end: f32| {
            if f.reduced {
                0.
            } else {
                rise(age, 0., peak) - rise(age, peak, end)
            }
        };
        let moving = e.activity == Action::Move;
        let goal = match state {
            State::Braced if e.activity == Action::Idle => {
                let set = pulse(0.31, 0.72);
                Vec3::new(0.024 * habit, 0.009 + 0.011 * set, 0.053 + 0.043 * set)
            }
            State::Charging if moving => {
                // The rider gathers before folding into the gallop. Never
                // pitch a stationary, path-blocked horse into a charge.
                let draw = pulse(0.118, 0.32);
                let open = rise(age, 0.07, 0.43);
                let pitch = 0.045 + 0.135 * open - 0.086 * draw;
                Vec3::new(0.026 * habit, 0., pitch) * speed.min(1.)
            }
            State::Wavering => {
                let falter = pulse(0.22, 0.84);
                Vec3::new(
                    habit * (0.087 + 0.10 * falter),
                    0.014 + 0.017 * falter,
                    -0.062 * falter,
                )
            }
            State::Withdrawing if moving => Vec3::new(habit * 0.017, 0., 0.031),
            State::Routing if moving => {
                let flee = pulse(0.33, 0.93);
                Vec3::new(habit * 0.088, 0.012, 0.15 + 0.055 * flee)
            }
            _ => Vec3::ZERO,
        };
        if goal != self.carry {
            self.carry = self.carry.lerp(goal, 1. - (-f.dt * 19.).exp());
            if self.carry.distance_squared(goal) < 1e-7 {
                self.carry = goal;
            }
        }
        let pressure = self
            .stop
            .as_ref()
            .map_or(Vec3::ZERO, |s| s.load(f.now, habit));
        self.carry + pressure
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn force_reaches_the_wing_later_and_cannot_kick_the_rank_forward() {
        let at = Vec2::splat(4.);
        let centre = Check::new(at, Vec2::Y * 1.26, 2., 0.);
        let wing = Check::new(at, Vec2::new(4., 1.26), 2., 0.);
        assert!(centre.load(2.14, 0.).z < -0.14);
        assert_eq!(wing.load(2.14, 0.), Vec3::ZERO);
        assert!(wing.load(2.39, 0.).z < -0.055);
        assert!(centre.force > wing.force);
        for time in 0..130 {
            assert!(wing.load(2. + time as f32 * 0.01, 0.).z <= 0.);
        }
        assert_eq!(wing.load(3.3, 0.), Vec3::ZERO);
    }

    #[test]
    fn an_order_alone_does_not_move_a_stalled_rider_and_a_pause_freezes_weight() {
        let view = WorldView::default();
        let mut frame = Step {
            view: &view,
            checks: &[],
            now: 2.,
            dt: 0.10,
            reduced: false,
        };
        let unit = EntityView {
            regiment_id: Some(10),
            activity: Action::Move,
            ..default()
        };
        let mut rank = Rank::default();
        assert_eq!(
            rank.step(&frame, &unit, Some(State::Charging), 0.),
            Vec3::ZERO
        );
        frame.now += frame.dt;
        let moving = rank.step(&frame, &unit, Some(State::Charging), 1.);
        assert!(moving.z > 0.13);
        frame.dt = 0.;
        assert_eq!(rank.step(&frame, &unit, Some(State::Charging), 0.), moving);
        assert_eq!(rank.step(&frame, &unit, None, 1.), Vec3::ZERO);
    }
}
