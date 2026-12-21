//! Smooth the displayed path and advance the same stride on every VAT part.
use super::{
    Actor, DesktopEntityActivity, EntityView, RegimentState, TURN_RATE, VatUnitKind, activity_of,
    facing, hash01, vat,
};
use bevy::{mesh::MeshTag, prelude::*};
mod momentum;
pub(super) use momentum::Momentum;

pub(super) struct Frame {
    clock: f32,
    now_s: f32,
    pub dt: f32,
    paused: bool,
    turn: f32,
    wrap: f32,
}

impl Frame {
    pub fn new(time: &Time, clock: f32, now_s: f32, paused: bool) -> Self {
        let dt = if paused { 0. } else { time.delta_secs() };
        Self {
            clock,
            now_s,
            dt,
            paused,
            turn: 1.0 - (-TURN_RATE * dt).exp(),
            wrap: time.wrap_period().as_secs_f32(),
        }
    }
}

impl Actor {
    pub(super) fn place(
        &mut self,
        frame: &Frame,
        transform: &mut Mut<Transform>,
        mut translation: Vec3,
        e: &EntityView,
        rig: Option<&VatUnitKind>,
    ) -> f32 {
        let target = facing(e);
        let mut rotation = transform.rotation.slerp(target, frame.turn);
        let mut distance = 0.;
        if let Some(kind) = rig {
            if frame.paused {
                return 0.;
            }
            let stepping =
                self.clip == kind.bake.params.gait || e.activity == DesktopEntityActivity::Move;
            // Filter publication jitter up to and including the last partial stride.
            // Never drag a teleport or a restored save across the map.
            let delta = translation - transform.translation;
            if delta.length_squared() >= 0.25 || frame.dt > 0.2 {
                self.momentum.clear();
                rotation = target;
            } else if stepping
                || self.momentum.active()
                || (!self.dying && transform.rotation.dot(target).abs() < 0.99)
            {
                if stepping {
                    translation -= delta * (0.026 / (0.026 + frame.dt));
                }
                let travel = (translation - transform.translation).xz();
                distance = travel.length();
                rotation = self.momentum.update(
                    transform.rotation,
                    target,
                    travel / kind.figure_scale,
                    frame.dt,
                    kind.style,
                    (self.clip == kind.bake.params.gait).then_some(&mut self.feet),
                );
            }
        }
        let next = Transform {
            translation,
            rotation,
            ..**transform
        };
        transform.set_if_neq(next);
        distance
    }
}

pub(super) struct Parts<'a, 'w, 's, 't> {
    pub children: Option<&'a Children>,
    pub tags: &'a mut Query<'w, 's, &'t mut vat::PoseClock>,
}

impl Parts<'_, '_, '_, '_> {
    fn update(&mut self, response: vat::Response, apply: impl Fn(&MeshTag) -> MeshTag) {
        for child in self.children.into_iter().flatten() {
            if let Ok(mut pose) = self.tags.get_mut(*child) {
                let next = apply(&pose.tag);
                if next.value != pose.tag.value || pose.response != response {
                    pose.tag = next;
                    pose.response = response;
                }
            }
        }
    }
}

impl Actor {
    #[allow(clippy::too_many_arguments)] // State, displacement and mesh parts are independent per actor.
    pub(super) fn animate(
        &mut self,
        frame: &Frame,
        e: &EntityView,
        kind: &VatUnitKind,
        grazer: bool,
        state: Option<RegimentState>,
        distance: f32,
        parts: &mut Parts,
    ) {
        if frame.paused {
            return;
        }
        let (clock, now_s) = (frame.clock, frame.now_s);
        // A stopped charge rears the horse once; kinds without the clips keep their ordinary one.
        let blocked = state == Some(RegimentState::ChargeBlocked);
        let recoil = kind.bake.find("recoil");
        if let (true, false, Some(recoil)) = (blocked, self.blocked, recoil) {
            self.recoil_until = now_s + kind.bake.clip_timing(recoil).0;
        }
        self.blocked = blocked;
        let clip = recoil
            .filter(|_| !self.dying && now_s < self.recoil_until)
            .or_else(|| regiment_clip(state, e.activity).and_then(|name| kind.bake.find(name)))
            .unwrap_or_else(|| kind.bake.clip(unit_clip(activity_of(e), grazer, e.id)));
        // A path order can outlive actual motion at a congested gate. Let
        // the foot settle instead of balancing indefinitely on one leg.
        let gait = kind.bake.params.gait;
        let clip = if clip == gait && distance < frame.dt * 0.025 {
            kind.bake.clip("idle")
        } else {
            clip
        };
        let (duration, looping) = kind.bake.clip_timing(clip);
        // Attack is a one-shot swing: swing again once the last one finished, while still attacking.
        // The clock wraps (an hour by default): time since the swing is taken around the wrap.
        let since = (clock - self.start).rem_euclid(frame.wrap);
        let swing_again =
            !looping && e.activity == DesktopEntityActivity::Attack && since > duration + 0.15;
        let settling =
            clip != self.clip && clip != gait && looping && kind.bake.clip_timing(self.clip).1 && {
                let since = match self.pending {
                    Some((pending, at)) if pending == clip => at,
                    _ => self.pending.insert((clip, now_s)).1,
                };
                now_s - since < if self.clip == gait { 0.055 } else { 0.12 }
            };
        let change = (clip != self.clip && !settling) || swing_again;
        if change {
            self.start = clip_start(looping && clip != gait && self.clip != gait, e.id, clock);
            self.clip = clip;
            self.pending = None;
        } else if clip == self.clip {
            self.pending = None;
        }
        let walking = self.clip == gait;
        if walking && change {
            self.feet
                .advance(distance, kind.figure_scale * kind.style.travel, frame.dt);
        }
        if change || walking || self.momentum.active() || self.momentum.reset {
            let age = (clock - self.start).rem_euclid(frame.wrap);
            parts.update(self.momentum.output, |tag| {
                let updated = change
                    .then(|| vat::retag(tag, &kind.bake, clip, self.start, clock, frame.wrap));
                let tag = updated.as_ref().unwrap_or(tag);
                if walking {
                    self.feet.tag(tag, age)
                } else {
                    tag.clone()
                }
            });
            self.momentum.reset = false;
        }
    }
}

/// The VAT clip for what the simulation says a unit is doing. Units without a gather or build clip fall
/// back to idle (`VatBake::clip` returns the first clip for unknown names).
fn clip_name(activity: DesktopEntityActivity) -> &'static str {
    match activity {
        DesktopEntityActivity::Idle => "idle",
        DesktopEntityActivity::Move => "walk",
        DesktopEntityActivity::Attack => "attack",
        DesktopEntityActivity::Gather => "gather",
        DesktopEntityActivity::Build => "build",
        DesktopEntityActivity::Death => "death",
    }
}

/// Start time for a clip entered now. A loop's phase is drawn from its start step (`vat.rs`), so a few
/// tens of milliseconds per unit keep a group set walking together from striding in step.
pub(super) fn clip_start(looping: bool, id: u32, now: f32) -> f32 {
    if looping {
        now + hash01(id, 5) * 0.06
    } else {
        now
    }
}

/// The clip for an actor: what the simulation says it is doing, except that half of any idle herd
/// grazes, so a pasture is never a field of statues.
pub(super) fn unit_clip(activity: DesktopEntityActivity, grazer: bool, id: u32) -> &'static str {
    if grazer && activity == DesktopEntityActivity::Idle && hash01(id, 7) < 0.5 {
        "gather"
    } else {
        clip_name(activity)
    }
}

/// A regiment's stance shows in its members' bodies: a braced line crouches behind its pikes, a charge
/// leans into the couched lance. Fighting and dying keep their own clips.
fn regiment_clip(
    state: Option<RegimentState>,
    activity: DesktopEntityActivity,
) -> Option<&'static str> {
    match (state?, activity) {
        (RegimentState::Braced, DesktopEntityActivity::Idle) => Some("brace"),
        (RegimentState::Charging, DesktopEntityActivity::Move) => Some("charge"),
        _ => None,
    }
}
