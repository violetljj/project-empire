//! Smooth the displayed path and advance the same stride on every VAT part.
use super::{
    Actor, DesktopEntityActivity, EntityView, RegimentState, TURN_RATE, VatUnitKind, activity_of,
    facing, hash01, vat,
};
use bevy::{mesh::MeshTag, prelude::*};
mod footing;
mod shift;
pub(super) use footing::Footing;
mod momentum;
mod release;
mod ride;
pub(super) use ride::Ride;
use empire_host::runner::WorldView;
pub(super) use momentum::Momentum;
pub(super) use release::Release;

pub(super) struct Frame<'a> {
    clock: f32,
    now_s: f32,
    pub dt: f32,
    paused: bool,
    turn: f32,
    wrap: f32,
    previous: &'a WorldView,
    current: &'a WorldView,
    alpha: f32,
}

impl<'a> Frame<'a> {
    pub fn new(time: &Time, clock: f32, now_s: f32, previous: &'a WorldView, current: &'a WorldView, alpha: f32) -> Self {
        let paused = current.paused;
        let dt = if paused { 0. } else { time.delta_secs() };
        Self {
            clock,
            now_s,
            dt,
            paused,
            turn: 1.0 - (-TURN_RATE * dt).exp(),
            wrap: time.wrap_period().as_secs_f32(),
            previous,
            current,
            alpha,
        }
    }
}

fn road_step(activity: DesktopEntityActivity, distance: f32, dt: f32, active: bool) -> bool {
    activity == DesktopEntityActivity::Idle && dt > 0.
        && distance > dt * if active { 0.04 } else { 0.14 }
}

#[cfg(test)]
#[test]
fn pursuit_uses_motion_without_overriding_attacks_or_shuffling_in_place() {
    use DesktopEntityActivity::*;
    for dt in [1. / 30., 1. / 60., 1. / 144.] {
        assert!(road_step(Idle, dt * 1.4, dt, false));
        assert!(!road_step(Idle, dt * 0.08, dt, false));
        assert!(road_step(Idle, dt * 0.08, dt, true));
        assert!(!road_step(Idle, dt * 0.02, dt, true));
        for action in [Attack, Gather, Death, Build] {
            assert!(!road_step(action, dt * 2., dt, true));
        }
    }
}

fn heading(aim: Quat, delta: Vec2, dt: f32) -> Quat {
    if delta.length_squared() <= (0.22 * dt).powi(2) {
        return aim;
    }
    let along = (aim * Vec3::Z).xz().dot(delta);
    if along >= 0. && along * along >= 0.996 * delta.length_squared() {
        aim
    } else {
        Quat::from_rotation_y(delta.x.atan2(delta.y))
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
        let target = frame.workstation(e).map_or_else(|| facing(e), |(_, aim)| aim);
        let mut rotation = transform.rotation.slerp(target, frame.turn);
        let mut distance = 0.;
        if let Some(kind) = rig {
            if frame.paused {
                return 0.;
            }
            let mounted = kind.bake.params.waist > 0.5;
            let delta = translation - transform.translation;
            let following = e.activity == DesktopEntityActivity::Idle
                && (kind.style.direct || mounted)
                && delta.xz().length_squared() > (0.14 * frame.dt).powi(2);
            let stepping = following || self.clip == kind.bake.gait()
                || ride::stride(kind, self.clip).is_some()
                || e.activity == DesktopEntityActivity::Move;
            // Filter publication jitter up to and including the last partial stride.
            // Never drag a teleport or a restored save across the map.
            // Route steering and avoidance can send the body along a different
            // vector from the last published bearing. Look down the displayed
            // path while travelling, but preserve attack and work orientations.
            let target = if following || e.activity == DesktopEntityActivity::Move {
                heading(target, delta.xz(), frame.dt)
            } else {
                target
            };
            // An attack is an aim, not a guarantee that the body is parked.
            // Ease separation impulses too, without pointing at the push.
            let giving_ground = e.activity == DesktopEntityActivity::Attack
                && (kind.style.direct || mounted)
                && delta.xz().length_squared() > 0.00000036;
            if delta.length_squared() >= 0.25 || frame.dt > 0.2 {
                self.momentum.clear();
                self.ride = Ride::default();
                rotation = target;
            } else if mounted {
                self.ride.collected = e.activity == DesktopEntityActivity::Attack;
                if stepping || giving_ground {
                    translation = transform.translation
                        + self.ride.approach(delta, transform.rotation, target, frame.dt);
                }
                distance = (translation - transform.translation).xz().length();
                rotation = self.ride.turn(transform.rotation, target, distance, frame.dt);
            } else if stepping
                || giving_ground
                || self.momentum.active()
                || (!self.dying && transform.rotation.dot(target).abs() < 0.99)
            {
                if stepping || giving_ground || self.momentum.coasting() {
                    let advance = self.momentum.approach(
                        delta, transform.rotation.dot(target).abs(), frame.dt, e.carrying.is_some(),
                    );
                    translation = transform.translation + advance;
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
        if distance > 0. {
            let front = rotation * Vec3::Z;
            trace!(target: "empire_client::render::foot",
                "root {} {} {} {} {} {} {}", e.id, frame.dt, translation.x, translation.z,
                front.x, front.z, distance);
        }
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
        let mut response = self.momentum.output;
        response.grade = self.footing.grade;
        if kind.bake.back.is_some() && e.carrying.is_some() {
            // Counterbalance the pack at the hips, not by tipping the boots.
            let weight = f32::from(e.load_percent) * 0.01;
            response.pitch += 0.024 + 0.085 * weight;
            response.sink += 0.008 * weight;
        }
        if e.carrying.is_none() || kind.bake.find("gather").is_some() {
            self.momentum.counterweight(&mut response, e.carrying, frame.dt);
        }
        if frame.paused {
            if self.footing.changed {
                parts.update(response, Clone::clone);
            }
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
            .or_else(|| frame.workstation(e).and_then(|(work, _)| kind.bake.find(work)))
            .or_else(|| regiment_clip(state, e.activity).and_then(|name| kind.bake.find(name)))
            .unwrap_or_else(|| kind.bake.clip(unit_clip(e, grazer, &kind.bake)));
        // In autonomous combat, pursuit and crowd separation may move an
        // idle or braced unit without publishing a Move order. Use visible
        // travel, not the presence of an order. Never replace a strike.
        let riding = kind.bake.params.waist > 0.5;
        let was_stepping = self.clip == kind.bake.gait() || ride::stride(kind, self.clip).is_some();
        let walk = kind.bake.find("walk");
        let clip = if (kind.style.direct || riding)
            && !blocked && now_s >= self.recoil_until
            && road_step(e.activity, distance, frame.dt, was_stepping)
        {
            walk.unwrap_or(clip)
        } else {
            clip
        };
        // Preserve the same hoof clock across walk/run. Charge, blocked
        // recoil, combat and death have priority over speed alone.
        let clip = if riding
            && walk == Some(clip)
            && let Some(run) = kind.bake.find("run")
            && self.ride.running(self.clip == run)
        {
            run
        } else {
            clip
        };
        // A path order can outlive actual motion at a congested gate. Let
        // the foot settle instead of balancing indefinitely on one leg.
        let gait = kind.bake.gait();
        let clip = if (clip == gait || ride::stride(kind, clip).is_some())
            && distance < frame.dt * 0.025
        {
            kind.bake.clip("idle")
        } else {
            clip
        };
        let (duration, looping) = kind.bake.clip_timing(clip);
        let aligned = !looping && !blocked && e.activity == DesktopEntityActivity::Attack
            && kind.bake.find("attack") == Some(clip)
            // A directly baked melee body has no procedural waist either.
            // Use the witnessed impact rather than looping phantom swings.
            && (kind.bake.params.waist > 0. || kind.bake.params.guard_atlas != 0);
        if aligned && let Some(start) = self.release.start(frame, e.id, duration) {
            // The owner's reload edge is authoritative. Do not invent a
            // second strike because the authored clip finished earlier.
            self.clip = clip;
            self.start = start;
            self.pending = None;
            parts.update(response, |tag| {
                vat::vat_tag(clip, ((tag.value >> 3) & 7) as usize, start)
            });
            self.momentum.reset = false;
            return;
        }
        if !aligned { self.release = Release::default(); }
        // Attack is a one-shot swing: swing again once the last one finished, while still attacking.
        // The clock wraps (an hour by default): time since the swing is taken around the wrap.
        let since = (clock - self.start).rem_euclid(frame.wrap);
        let swing_again =
            !looping && e.activity == DesktopEntityActivity::Attack && since > duration + 0.15;
        let mounted_stride = ride::stride(kind, self.clip);
        let settling =
            clip != self.clip && clip != gait && ride::stride(kind, clip).is_none()
            && looping && kind.bake.clip_timing(self.clip).1 && {
                let since = match self.pending {
                    Some((pending, at)) if pending == clip => at,
                    _ => self.pending.insert((clip, now_s)).1,
                };
                let grace = if mounted_stride.is_some() { 0.055 }
                    else if self.clip == gait { self.momentum.landing(self.feet.phase, kind.style) }
                    else { 0.12 };
                now_s - since < grace
            };
        let change = (clip != self.clip && !settling) || swing_again;
        if change {
            let free_loop = looping && clip != gait && self.clip != gait
                && mounted_stride.is_none() && ride::stride(kind, clip).is_none();
            self.start = clip_start(free_loop, e.id, clock);
            self.clip = clip;
            self.pending = None;
        } else if clip == self.clip {
            self.pending = None;
        }
        let mounted_stride = if change { ride::stride(kind, self.clip) } else { mounted_stride };
        let walking = self.clip == gait || mounted_stride.is_some();
        if let Some(stride) = mounted_stride {
            self.feet.advance(distance, stride, frame.dt);
        } else if walking && let Some(back) = &kind.bake.back {
            self.feet.advance(distance, kind.figure_scale * back.travel, frame.dt);
        } else if walking && change {
            if kind.style.direct {
                // Push off from near mid-stance rather than resuming a suspended kick.
                self.feet.phase = kind.style.launch(self.feet.phase);
            }
            self.feet
                .advance(distance, kind.figure_scale * kind.style.travel, frame.dt);
        }
        if distance > 0. {
            trace!(target: "empire_client::render::foot",
                "stance {} {} {} {} {} {} {}", e.id, self.clip, self.feet.phase, response.brace,
                response.offset.x, response.offset.y, walking);
        }
        if change || walking || kind.bake.back.is_some() || self.footing.changed || self.momentum.active() || self.momentum.reset {
            let age = (clock - self.start).rem_euclid(frame.wrap);
            parts.update(response, |tag| {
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
pub(super) fn unit_clip(e: &EntityView, grazer: bool, bake: &vat::VatBake) -> &'static str {
    use empire_contracts::generated::VillagerRole;
    let activity = activity_of(e);
    let id = e.id;
    if activity == DesktopEntityActivity::Gather && !grazer {
        let work = match e.work_role {
            Some(VillagerRole::Lumberjack) => "gather",
            Some(VillagerRole::StoneMiner | VillagerRole::GoldMiner) => "mine",
            _ => "forage",
        };
        if bake.find(work).is_some() {
            return work;
        }
    }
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

#[cfg(test)]
mod worker_tests {
    use super::*;
    use empire_contracts::generated::{ResourceType, VillagerRole};
    use serde_json::json;

    #[test]
    fn tools_follow_current_work_not_last_cargo() {
        let clips: Vec<_> = ["idle", "walk", "gather", "mine", "forage", "build"]
            .map(|name| json!({"name":name,"firstFrame":0,"frameCount":2,"durationSeconds":1}))
            .into();
        let mut bake = vat::VatBake::read(&json!({
            "clips":clips, "primitives":[], "bounds":{"min":[0,0,0],"max":[1,1,1]},
            "frames":2, "fps":1, "atlas":{"width":1}
        }).to_string()).unwrap();
        let mut e = EntityView {
            activity: DesktopEntityActivity::Gather,
            work_role: Some(VillagerRole::Lumberjack),
            ..default()
        };
        assert_eq!(unit_clip(&e, false, &bake), "gather");
        e.carrying = Some(ResourceType::Wood);
        e.work_role = Some(VillagerRole::GoldMiner);
        assert_eq!(unit_clip(&e, false, &bake), "mine");
        e.work_role = Some(VillagerRole::Farmer);
        assert_eq!(unit_clip(&e, false, &bake), "forage");
        e.activity = DesktopEntityActivity::Move;
        assert_eq!(unit_clip(&e, false, &bake), "walk");
        e.activity = DesktopEntityActivity::Build;
        assert_eq!(unit_clip(&e, false, &bake), "build");
        e.activity = DesktopEntityActivity::Gather;
        bake.clip_names.truncate(3);
        assert_eq!(unit_clip(&e, false, &bake), "gather");
    }
}
