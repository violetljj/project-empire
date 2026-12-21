//! Smooth the displayed path and advance the same stride on every VAT part.
use super::{
    Actor, DesktopEntityActivity, EntityView, RegimentState, TURN_RATE, VatUnitKind, activity_of,
    facing, hash01, vat,
};
use bevy::{mesh::MeshTag, prelude::*};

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

    pub fn place(
        &self,
        transform: &mut Mut<Transform>,
        mut translation: Vec3,
        e: &EntityView,
        gait: u32,
        clip: u32,
    ) -> f32 {
        let stepping =
            gait != u32::MAX && (clip == gait || e.activity == DesktopEntityActivity::Move);
        if stepping && !self.paused {
            // Filter publication jitter up to and including the last partial stride.
            // Never drag a teleport or a restored save across the map.
            let delta = translation - transform.translation;
            if delta.length_squared() < 0.25 {
                translation -= delta * (0.026 / (0.026 + self.dt));
            }
        }
        let distance = if stepping {
            transform.translation.xz().distance(translation.xz())
        } else {
            0.
        };
        let rotation = transform.rotation.slerp(facing(e), self.turn);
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
    pub tags: &'a mut Query<'w, 's, &'t mut MeshTag>,
}

impl Parts<'_, '_, '_, '_> {
    fn update(&mut self, apply: impl Fn(&MeshTag) -> MeshTag) {
        for child in self.children.into_iter().flatten() {
            if let Ok(mut tag) = self.tags.get_mut(*child) {
                let next = apply(&tag);
                if next.value != tag.value {
                    *tag = next;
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
        if (clip != self.clip && !settling) || swing_again {
            self.start = clip_start(looping && clip != gait && self.clip != gait, e.id, clock);
            self.clip = clip;
            self.pending = None;
            parts.update(|tag| vat::retag(tag, &kind.bake, clip, self.start, clock, frame.wrap));
        } else if clip == self.clip {
            self.pending = None;
        }
        if self.clip == gait && !frame.paused {
            self.feet.advance(distance, kind.figure_scale, frame.dt);
            let age = (clock - self.start).rem_euclid(frame.wrap);
            parts.update(|tag| self.feet.tag(tag, age));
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
