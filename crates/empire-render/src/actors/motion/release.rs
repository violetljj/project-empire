//! A displayed Attack is a stance, not permission to loop an attack clip.
//! Fit the movement to an observed release. An interval only prepares the
//! next blow; the timer alone can never complete it.
mod tempo;
mod witness;

use super::{EntityView, Frame, WorldView};
use crate::vat::VatBake;
use bevy::math::Vec3Swizzles;
use empire_contracts::generated::SIM_TPS;
use tempo::Tempo;
pub(super) use witness::Sight;

// Shared meeting point of the authored takes and vat/score.rs.
const CONTACT: f32 = 0.56;

#[derive(Clone, Copy)]
struct Grip {
    tempo: Tempo,
    ranged: bool,
    own: bool,
    reach: i32,
    interval: u32,
}

// The host also uses Attack for non-weapon gestures (e.g. conversion).
// A missing view is not evidence that the actor can loop a strike.
#[derive(Clone, Copy)]
enum Role {
    Gesture,
    Fighter(Grip),
}

impl Role {
    fn read(view: &WorldView, unit: &EntityView, bake: &VatBake, clip: u32) -> Option<Self> {
        let seat = view.player_view.as_deref()?;
        let actor = [
            &seat.own_entities,
            &seat.visible_enemies,
            &seat.allied_entities,
        ]
        .into_iter()
        .find_map(|list| {
            list.binary_search_by_key(&unit.id, |u| u.id)
                .ok()
                .map(|i| &list[i])
        })?;
        let def = seat.resolved_defs.get(&actor.def_id)?;
        let Some(weapon) = def.combat.as_ref().and_then(|c| c.weapons.first()) else {
            return Some(Self::Gesture);
        };
        let action = (bake.params.actions >> (clip * 4)) & 15;
        let duration = bake.clip_timing(clip).0;
        Some(Self::Fighter(Grip {
            tempo: Tempo::new(action, bake.params.waist > 0.5, duration, unit.id),
            ranged: weapon.projectile_speed_milli_per_tick > 0,
            own: !view.observing && unit.owner_id == seat.player_id,
            reach: weapon.max_range_milli,
            interval: weapon.reload_ticks.max(1) as u32,
        }))
    }
}

#[derive(Default)]
pub(in crate::actors) struct Release {
    role: Option<Role>,
    // (observed tick, viewer, spectating)
    checked: Option<(u32, i32, bool)>,
    // Last observed edge and the interval in simulation ticks.
    fired: Option<(u32, u32)>,
    remaining: Option<u32>,
    // High-water mark while the observed arrow or bolt leaves the hand.
    flight_age: Option<f32>,
    // The next draw can learn from a previous, witnessed trajectory.
    // Never snap straight into elevation on the fog boundary.
    previous_arc: Option<f32>,
    lifting: f32,
}

pub(super) struct Stroke {
    pub start: f32,
    pub handoff: Option<f32>,
    pub lift: f32,
}

fn prepare(nock: crate::vat::Nock, previous: Option<f32>) -> f32 {
    use empire_contracts::generated::ProjectileRenderStateKind::{Arrow, Bolt, Spear};
    // Use measured elevation relative to the held shaft. Never try to
    // match an arbitrarily steep close-range arc by arching the spine.
    let limit = match nock.kind {
        Arrow if !nock.mounted => 0.51,
        Arrow => 0.43,
        Bolt => 0.39,
        Spear => 0.42,
        _ => return 0.,
    };
    let held = nock.shaft.y.atan2(nock.shaft.xz().length());
    (previous.unwrap_or(0.29) - held).clamp(0., limit)
}

fn raise(phase: f32) -> f32 {
    let ease = |x: f32| {
        let x = x.clamp(0., 1.);
        x * x * (3. - 2. * x)
    };
    ease((phase - 0.10) / 0.39) * (1. - ease((phase - 0.66) / 0.28))
}

fn reload(view: &WorldView, id: u32) -> Option<u32> {
    let own = &view.player_view.as_deref()?.own_entities;
    let i = own.binary_search_by_key(&id, |e| e.id).ok()?;
    Some(own[i].attack_cooldown_ticks.max(0) as u32)
}

fn fresh(issued: u32, checked: Option<u32>, now: u32) -> bool {
    issued <= now && checked.map_or(issued == now, |last| issued > last)
}

fn cadence(fired: Option<(u32, u32)>, now: u32, nominal: u32) -> u32 {
    // A visible pair of shots can pace the next draw. A long absence
    // between engagements is not a very slow weapon.
    fired
        .and_then(|(at, _)| now.checked_sub(at))
        .filter(|&gap| (nominal / 2..=nominal.saturating_mul(3) / 2).contains(&gap))
        .unwrap_or(nominal)
}

impl Release {
    pub(super) fn gesture(&self) -> bool {
        matches!(self.role, Some(Role::Gesture))
    }

    pub(super) fn clear(&mut self) {
        if self.checked.is_some() {
            *self = Self::default();
        }
    }

    fn observe(&mut self, f: &Frame, e: &EntityView, grip: Grip) {
        let now = f.current.tick;
        let last = self.checked.map(|check| check.0);
        let paired = (1..=4).contains(&now.saturating_sub(f.previous.tick))
            && f.previous.observing == f.current.observing
            && f.previous.player_view.as_ref().map(|p| p.player_id)
                == f.current.player_view.as_ref().map(|p| p.player_id);
        self.remaining = if grip.own {
            reload(f.current, e.id)
        } else {
            None
        };

        if grip.ranged
            && self
                .fired
                .is_some_and(|(at, _)| now.checked_sub(at) == Some(1))
        {
            self.previous_arc = f.sight.elevation(f.current, e.id);
        }
        let continuous = || {
            paired
                && f.previous
                    .entities
                    .binary_search_by_key(&e.id, |v| v.id)
                    .is_ok_and(|i| witness::shown(f.previous, &f.previous.entities[i]))
        };
        // A burst has a single draw. If the first Attack arrives over a
        // skipped display tick, count a shot in between only when the
        // source was already visible. Never play stale flights on reveal.
        let launch = f.sight.launch(f.current, e.id).filter(|&at| {
            let before = last.or_else(|| continuous().then_some(f.previous.tick));
            fresh(at, before, now)
        });
        let reset = paired
            && !grip.ranged
            && self
                .remaining
                .is_some_and(|left| reload(f.previous, e.id).is_some_and(|old| old < left));
        let issued = if let Some(at) = launch {
            at
        } else if reset
            || (!grip.ranged
                && !grip.own
                && self
                    .fired
                    .is_none_or(|(at, _)| now.saturating_sub(at) >= grip.interval / 2)
                && continuous()
                && f.sight.clash(f, e, grip.reach))
        {
            // Only an adjacent, facing, visible melee action. No other
            // player's cooldown or intended target is consulted.
            now
        } else {
            return;
        };
        let delay = self
            .remaining
            .filter(|&left| left > 0)
            .map(|left| left.saturating_add(now - issued))
            .unwrap_or_else(|| cadence(self.fired, issued, grip.interval));
        self.fired = Some((issued, delay));
        self.flight_age = launch.map(|_| f32::NEG_INFINITY);
    }

    fn age(&mut self, now: u32, interpolation: f32) -> Option<f32> {
        let (at, _) = self.fired?;
        let age = now.saturating_sub(at) as f32 - interpolation;
        if let Some(previous) = self.flight_age.as_mut() {
            // A changed publish interval after a pause or speed switch
            // must not reattach a spent missile to the hand.
            *previous = (*previous).max(age);
            return Some(*previous);
        }
        Some(age)
    }

    pub(super) fn start(
        &mut self,
        f: &Frame,
        e: &EntityView,
        bake: &VatBake,
        clip: u32,
        braced: bool,
    ) -> Option<Stroke> {
        let view = f.current;
        let now = view.tick;
        let seat = view.player_view.as_deref()?.player_id;
        let key = (now, seat, view.observing);
        if self.checked != Some(key) {
            if !witness::shown(view, e) {
                self.clear();
                return None;
            }
            if self.checked.is_some_and(|(last, player, observing)| {
                player != seat
                    || view.observing != observing
                    || !(last..=last.saturating_add(4)).contains(&now)
            }) {
                self.clear();
            }
            if self.role.is_none() {
                self.role = Role::read(view, e, bake, clip);
            }
            if let Some(Role::Fighter(grip)) = self.role {
                self.observe(f, e, grip);
            }
            self.checked = Some(key);
        }
        let Role::Fighter(grip) = self.role? else {
            return None;
        };
        let step = now.saturating_sub(f.previous.tick).min(4) as f32;
        let interpolation = step * (1. - f.alpha);
        let age = self.age(now, interpolation);
        let interval = self.fired.map_or(grip.interval, |(_, delay)| delay);
        if bake.battery.is_some() {
            // The waterline rig is at battery on key 7, well before the
            // foot archer's contact. A reload isn't another broadside.
            let phase = super::helm::salvo(self.flight_age?, interval)?;
            let start = f.clock - phase * bake.clip_timing(clip).0 + 0.010;
            return Some(Stroke {
                start: start.rem_euclid(f.wrap),
                handoff: Some(phase),
                lift: 0.,
            });
        }
        let until = match self.remaining {
            Some(left) if left > 0 => left as f32 + interpolation,
            _ => interval as f32 - age?,
        };
        let level = braced && bake.params.guard_atlas == 1 && bake.params.thrust == clip;
        let p = &bake.params;
        let action = (p.actions >> (clip * 4)) & 15;
        let handoff = self.flight_age.and_then(|age| {
            grip.tempo.flight(
                age,
                interval,
                action,
                p.waist > 0.5,
                p.clips[clip as usize].y - 1.,
            )
        });
        let phase = handoff.or_else(|| grip.tempo.phase(age, until, interval, level))?;
        if !(0.36..0.94).contains(&phase) {
            self.lifting = if phase < 0.36 && grip.ranged {
                bake.release_tip(0.)
                    .map_or(0., |nock| prepare(nock, self.previous_arc))
            } else {
                0.
            };
        }
        // vat_tag stores the start in whole 20 ms steps. Round rather
        // than always leading a moving string by up to one drawing key.
        let start = f.clock - phase * bake.clip_timing(clip).0 + 0.010;
        Some(Stroke {
            start: start.rem_euclid(f.wrap),
            handoff,
            lift: self.lifting * raise(phase),
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn foot_bow_inclines_before_the_loose_and_holds_through_the_last_guided_key() {
        let bow = crate::vat::Nock {
            kind: empire_contracts::generated::ProjectileRenderStateKind::Arrow,
            shaft: bevy::prelude::Vec3::new(-0.009, -0.017, 0.391),
            tip: bevy::prelude::Vec3::new(-0.079, 0.694, 0.646),
            mounted: false,
            delay: 0.015,
        };
        assert_eq!(raise(0.), 0.);
        for key in [0.505, CONTACT, 0.60, 0.62] {
            assert_eq!(raise(key), 1.);
        }
        assert_eq!(raise(1.), 0.);
        assert!(prepare(bow, None) < prepare(bow, Some(0.49)));
        assert_eq!(prepare(bow, Some(1.3)), 0.51);
        assert_eq!(prepare(bow, Some(-0.5)), 0.);
    }

    #[test]
    fn fresh_shots_ignore_repeats_and_stale_launches_on_first_sight() {
        assert!(fresh(43, Some(40), 43));
        assert!(fresh(41, Some(40), 43));
        assert!(fresh(43, None, 43));
        assert!(!fresh(41, None, 43));
        assert!(!fresh(40, Some(40), 43));
        assert!(!fresh(46, Some(43), 45));
    }

    #[test]
    fn enemy_and_owned_shots_use_the_same_launch_and_ignore_a_held_sample() {
        use bevy::prelude::Time;
        use empire_host::runner::Launch;
        let e = EntityView {
            id: 18,
            ..Default::default()
        };
        let mut old = WorldView {
            tick: 40,
            ..Default::default()
        };
        let mut new = WorldView {
            tick: 41,
            launches: vec![Launch {
                source: 18,
                shot: 61,
                tick: 41,
                origin: [0; 3],
            }],
            ..Default::default()
        };
        let clock = Time::default();
        for own in [true, false] {
            let mut release = Release::default();
            let grip = Grip {
                tempo: Tempo::new(10, false, 50. / 30., e.id),
                ranged: true,
                own,
                reach: 4000,
                interval: 34,
            };
            release.observe(&Frame::new(&clock, 0., 0., &old, &new, 0.), &e, grip);
            assert_eq!(release.fired, Some((41, 34)));
            release.checked = Some((41, 1, false));
            assert_eq!(release.age(41, 0.), Some(0.));
            old.tick = 41;
            new.tick = 42;
            release.observe(&Frame::new(&clock, 0., 0., &old, &new, 0.), &e, grip);
            assert_eq!(release.age(42, 0.5), Some(0.5));
            assert_eq!(release.age(42, 0.9), Some(0.5));
            release.clear();
            assert!(release.age(42, 0.2).is_none());
            old.tick = 40;
            new.tick = 41;
        }
    }

    #[test]
    fn observed_cadence_can_change_without_stretching_across_battles() {
        assert_eq!(cadence(Some((44, 40)), 76, 40), 32);
        assert_eq!(cadence(Some((44, 40)), 102, 40), 58);
        assert_eq!(cadence(Some((44, 40)), 144, 40), 40);
        assert_eq!(cadence(Some((44, 40)), 46, 40), 40);
    }
}
