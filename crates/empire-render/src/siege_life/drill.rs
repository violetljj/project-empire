//! No free-running attack loop. Drive the existing mechanism and both
//! gunners from the same observed stroke, even across a pause or a long reload.
use super::Engine;
use bevy::prelude::*;
use empire_contracts::generated::{DesktopEntityActivity as Activity, SIM_TPS};
use empire_host::runner::{ActorLook, EntityView, WorldView};

pub(super) fn entity(view: &WorldView, id: u32) -> Option<&EntityView> {
    view.entities
        .binary_search_by_key(&id, |e| e.id)
        .ok()
        .map(|i| &view.entities[i])
}

fn cooldown(view: &WorldView, id: u32) -> Option<i32> {
    let own = &view.player_view.as_ref()?.own_entities;
    let row = own.binary_search_by_key(&id, |e| e.id).ok()?;
    Some(own[row].attack_cooldown_ticks.max(0))
}

fn opening(e: &EntityView) -> f32 {
    if let ActorLook::Emplacement(value) = e.look {
        f32::from(value) / 255.
    } else {
        0.
    }
}

fn discharge(e: &EntityView, view: &WorldView, previous: &WorldView) -> bool {
    // One published, visible launch, not the first segment of another
    // gun's shot, nor a shot that just came back out of fog.
    view.launches
        .iter()
        .any(|s| s.source == e.id && s.tick > previous.tick && s.tick <= view.tick)
}

#[derive(Default)]
pub(super) struct Drill {
    last: Option<(u32, i32)>,
    fired: Option<(u32, f32)>,
    bore: Transform,
    at: Option<Vec3>,
    travel: f32,
    step: f32,
}

pub(super) struct Beat {
    pub(super) open: f32,
    pub(super) march: f32,
    pub(super) walking: bool,
    pub(super) recoil: f32,
    pub(super) heave: f32,
    pub(super) work: f32,
    pub(super) flash: f32,
    pub(super) age: f32,
    pub(super) bore: Transform,
    pub(super) clock: f32,
    pub(super) phase: Option<(u32, f32)>,
}

fn timing(age: f32, interval: f32, engine: Engine) -> (f32, f32, f32) {
    // Measured peak excursion of all 41 attack VATs is at 47–50%.
    // A ram makes contact at release; the gun slide recoils afterwards.
    let contact = match engine {
        Engine::Gun | Engine::Organ => 0.28,
        Engine::Ram => 0.48,
        _ => 0.40,
    };
    let recover = if engine == Engine::Ram { 0.56 } else { 0.83 };
    let at_rest = (age / recover).clamp(0., 1.);
    let mechanism = contact + (1. - contact) * at_rest;
    let recoil = ((age + 0.025) * 10.).clamp(0., 1.) * (1. - ((age - 0.10) * 2.45).clamp(0., 1.));
    let work = ((age - 0.52) / (interval - 0.84).clamp(0.5, 5.2)).clamp(0., 1.);
    (mechanism, recoil, work)
}

/// Bend and take the weight before the swing. A held order can brace,
/// never finish the stroke: only an observed reset earns full extension.
fn heave(age: f32, lift: f32) -> f32 {
    if age < 0.56 {
        let release = ((age - 0.055) / 0.44).clamp(0., 1.);
        return 0.11 + 0.89 * (1. - release).powi(2);
    }
    0.11 * (1. - lift) + 0.67 * ((lift - 0.39) / 0.61).clamp(0., 1.).powi(2)
}

impl Drill {
    pub(super) fn observe(
        &mut self,
        engine: Engine,
        e: &EntityView,
        now: &WorldView,
        prev: &WorldView,
        alpha: f32,
        pose: &Transform,
    ) -> Beat {
        let tick = now.tick;
        let old = entity(prev, e.id)
            .filter(|o| o.model_index == e.model_index && o.owner_id == e.owner_id);
        let recent = old.is_some()
            && tick.checked_sub(prev.tick).is_some_and(|d| d <= 4)
            && prev.observing == now.observing
            && prev.player_view.as_ref().map(|p| p.player_id)
                == now.player_view.as_ref().map(|p| p.player_id)
            && self.last.is_none_or(|(t, _)| t <= tick);
        if !recent {
            *self = Self::default();
        }
        let clock = if recent {
            (prev.tick as f32).lerp(tick as f32, alpha)
        } else {
            tick as f32
        };
        let open = old
            .filter(|_| recent)
            .map_or_else(|| opening(e), |o| opening(o).lerp(opening(e), alpha));
        let own = now
            .player_view
            .as_ref()
            .is_some_and(|v| v.player_id == e.owner_id);
        if self.last.is_none_or(|(t, _)| t != tick) {
            let reload = cooldown(now, e.id).unwrap_or_default();
            let before = self
                .last
                .filter(|(t, _)| tick.saturating_sub(*t) <= 4)
                .map(|(_, r)| r)
                .or_else(|| cooldown(prev, e.id));
            let seen = recent
                && if own {
                    before.is_some_and(|r| reload > r)
                } else {
                    e.activity == Activity::Attack && discharge(e, now, prev)
                };
            if seen {
                self.bore = *pose;
                // Enemy presentation uses a fixed gesture, not an estimate
                // of its reload stats. One organ volley has one recoil.
                self.fired = Some((
                    tick,
                    if own {
                        reload as f32 / SIM_TPS as f32
                    } else {
                        3.
                    },
                ));
            }
            self.last = Some((tick, reload));
        }
        let at = pose.translation;
        let d = self.at.replace(at).map_or(0., |p| (at - p).xz().length());
        if d > 0.00001 && d < 0.6 && e.activity == Activity::Move {
            self.travel += d;
            self.step = clock + 1.5;
        }
        let walking = e.activity == Activity::Move && self.step > clock && open < 0.02;
        let (age, interval) = self.fired.map_or((100., 1.), |(fired, r)| {
            (((clock - fired as f32) / SIM_TPS as f32).max(0.), r)
        });
        let (stroke, recoil, work) = timing(age, interval, engine);
        let mut phase = None;
        let mut lift = 0.;
        if e.activity == Activity::Move {
            // The original 0.298-diameter wheels make one turn per clip.
            phase = Some((1, (self.travel / 0.936).fract()));
        } else if e.activity == Activity::Attack && (own || engine != Engine::Ram)
            || own && engine == Engine::Ram && age < 0.56 && e.activity == Activity::Idle
        {
            // Suppress the otherwise automatic attack on a deploying frame.
            // An opposing ram has neither a shot nor a public reload:
            // preserve the ordinary melee pose rather than guessing a hit.
            // Take up the slack before release. Even if the shot is
            // cancelled or delayed, stop short of actual contact.
            let angle = if age < 0.83 {
                stroke
            } else if own {
                let remaining = self
                    .last
                    .map_or(0., |(_, r)| r as f32 + tick as f32 - clock);
                lift = (1. - remaining / 7.).clamp(0., 1.);
                let ready = if engine == Engine::Trebuchet {
                    open
                } else {
                    1.
                };
                let tension = if engine.powder() { 0.20 } else { 0.315 };
                tension * lift * ready
            } else {
                0.
            };
            phase = Some((3, angle));
        }
        Beat {
            open,
            bore: self.bore,
            walking,
            march: (self.travel / 0.58).fract(),
            recoil,
            heave: heave(age, lift),
            work,
            age,
            flash: (1. - age / 0.135).clamp(0., 1.),
            clock: clock / SIM_TPS as f32,
            phase,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use empire_host::runner::Launch;

    #[test]
    fn no_repeat_recoil_at_end_of_slow_reload() {
        let (_, hit, _) = timing(0.09, 8., Engine::Gun);
        assert!(hit > 0.99);
        for time in [0.95, 2., 6., 8., 18.] {
            let (s, k, _) = timing(time, 8., Engine::Gun);
            assert_eq!((s, k), (1., 0.));
        }
        assert_eq!(timing(0., 4., Engine::Ram).0, 0.48);
        assert!(heave(2., 0.3) < heave(2., 0.));
        assert!(heave(2., 1.) < heave(0., 0.));
        assert!(heave(0., 0.) > 0.99);
        assert_eq!(heave(0.55, 0.), heave(2., 0.));
    }

    #[test]
    fn commanded_but_held_wheels_and_repeated_samples_stay_still() {
        let e = EntityView {
            id: 7,
            activity: Activity::Move,
            look: ActorLook::Emplacement(192),
            ..default()
        };
        let before = WorldView {
            tick: 22,
            entities: vec![e],
            ..default()
        };
        let mut now = WorldView {
            tick: 23,
            entities: vec![EntityView {
                look: ActorLook::Emplacement(128),
                ..e
            }],
            ..default()
        };
        let mut drill = Drill::default();
        for _ in 0..3 {
            let pose = drill.observe(
                Engine::Trebuchet,
                &now.entities[0],
                &now,
                &before,
                0.5,
                &Transform::IDENTITY,
            );
            assert!(pose.open > 0.62 && pose.open < 0.63 && !pose.walking);
            assert_eq!(pose.phase, Some((1, 0.)));
            assert_eq!(pose.flash, 0.);
        }
        now.tick = 2;
        let pose = drill.observe(
            Engine::Trebuchet,
            &now.entities[0],
            &now,
            &before,
            0.5,
            &Transform::from_xyz(3., 0., 0.),
        );
        assert!(!pose.walking && pose.open < 0.51);
    }

    #[test]
    fn only_an_observed_launch_can_drive_the_corresponding_foreign_carriage() {
        let e = EntityView {
            id: 17,
            owner_id: 2,
            ..default()
        };
        let before = WorldView {
            tick: 9,
            ..default()
        };
        let mut view = WorldView {
            tick: 10,
            launches: vec![Launch {
                shot: 2,
                tick: 10,
                source: 17,
                origin: [0, 0, 900],
            }],
            ..default()
        };
        assert!(discharge(&e, &view, &before));
        assert!(!discharge(&e, &view, &view));
        view.launches[0].source += 1;
        assert!(!discharge(&e, &view, &before));
        view.launches.clear();
        assert!(!discharge(&e, &view, &before));
    }
}
