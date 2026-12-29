//! The animation and its resting body are a single Bevy entity. Follow its
//! generation, not a guessed number of ticks: the host can run at 8x while
//! the last VAT pose and the sink run on the pause-aware presentation clock.
use super::{DropSite, FULL, Find};
use crate::{actors::ActorMark, feedback::Corpse, vat::Playback};
use bevy::ecs::system::SystemParam;
use bevy::prelude::*;

#[cfg(test)]
mod tests;

#[derive(Clone, Copy, Debug)]
pub(super) struct Carrier {
    pub root: Entity,
    pub issued: bool,
    pub at: Vec2,
}

#[derive(SystemParam)]
pub(super) struct Presence<'w, 's> {
    units: Query<'w, 's, (Entity, &'static ActorMark, &'static Transform)>,
    fallen: Query<'w, 's, &'static Transform, With<Corpse>>,
    playback: Res<'w, Playback>,
    time: Res<'w, Time>,
    occupied: Local<'s, Occupied>,
}

#[derive(Default)]
struct Occupied {
    sampled: bool,
    bodies: Vec<(Vec2, f32)>,
}

impl Presence<'_, '_> {
    pub fn begin(&mut self) {
        self.occupied.sampled = false;
    }

    pub fn clock(&self) -> f32 {
        self.playback.elapsed(self.time.elapsed()).as_secs_f32()
    }

    /// Only invoked on a frame with new, visible losses. The issued kit
    /// lives on the actor even when its company has just lost its bearer.
    pub fn carriers(&self, out: &mut Vec<(u32, Carrier)>) {
        out.clear();
        out.extend(
            self.units
                .iter()
                .filter(|(_, m, _)| m.unit && m.hp <= 0)
                .map(|(root, m, at)| {
                    (
                        m.id,
                        Carrier {
                            root,
                            issued: m.issued,
                            at: at.translation.xz(),
                        },
                    )
                }),
        );
        out.sort_unstable_by_key(|v| v.0);
    }

    fn blocked(&mut self, site: DropSite, tall: bool) -> bool {
        // ActorMark also tags the scenery. Don't traverse a whole forest
        // for every arrow in a volley. One lazy pass per published view.
        if !self.occupied.sampled {
            self.occupied.sampled = true;
            self.occupied.bodies.clear();
            self.occupied
                .bodies
                .extend(self.fallen.iter().map(|p| (p.translation.xz(), 0.55)));
            self.occupied.bodies.extend(
                self.units
                    .iter()
                    .filter(|(_, m, _)| m.unit)
                    .map(|(_, m, p)| (p.translation.xz(), m.radius.max(if m.hp <= 0 { 0.55 } else { 0.2 }))),
            );
        }
        let pad = site.kind.radius() * site.scale() + if tall { 0.31 } else { 0. };
        self.occupied
            .bodies
            .iter()
            .any(|(at, body)| at.distance_squared(site.at) < (pad + body).powi(2))
    }
}

#[derive(Clone, Copy, Debug)]
pub(super) enum Custody {
    /// Scorch, hoof and rock marks have no second copy in the death clip.
    Ground,
    Dying,
    Resting,
    Opening(f32),
    Exposed,
    Trampled(f32, u8),
}

const OPEN: f32 = 0.81;
const RETIRE: f32 = 0.23;

impl Custody {
    pub fn start(site: DropSite, now: f32) -> Self {
        if site.carrier.is_some() {
            Self::Dying
        } else if matches!(site.kind, Find::Arrow | Find::Shaft) {
            Self::Opening(now)
        } else {
            Self::Ground
        }
    }

    /// A failed handoff is final. Never queue an object under a passing
    /// army to pop up again later, nor let a missing rig stand for a corpse.
    pub fn advance(&mut self, site: DropSite, alpha: u8, presence: &mut Presence) -> bool {
        let now = presence.clock();
        if let Some(carrier) = site.carrier
            && matches!(self, Self::Dying | Self::Resting)
        {
            if presence.units.contains(carrier.root) {
                return true;
            }
            if presence.fallen.contains(carrier.root) {
                *self = Self::Resting;
                return true;
            }
            if matches!(self, Self::Dying) {
                return false;
            }
            *self = Self::Opening(now);
        }

        if let Self::Trampled(at, _) = *self {
            return now - at < RETIRE;
        }
        let tall = matches!(site.kind, Find::Wreck | Find::Gun | Find::Cart | Find::Arrow);
        if (matches!(self, Self::Opening(_)) || tall) && presence.blocked(site, tall) {
            if alpha == 0 {
                return false;
            }
            *self = Self::Trampled(now, alpha);
        }
        if let Self::Opening(at) = *self
            && now - at >= OPEN
        {
            *self = Self::Exposed;
        }
        true
    }

    pub fn opacity(self, now: f32) -> u8 {
        let smooth = |t: f32, peak: u8| {
            let t = t.clamp(0., 1.);
            (f32::from(peak) * t * t * (3. - 2. * t)).round() as u8
        };
        match self {
            Self::Dying | Self::Resting => 0,
            Self::Opening(at) => smooth((now - at) / OPEN, FULL),
            Self::Exposed | Self::Ground => FULL,
            Self::Trampled(at, a) => smooth(1. - (now - at) / RETIRE, a),
        }
    }
}
