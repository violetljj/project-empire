//! Reconcile actors that already have roots. Never touch the host view or
//! select another cast here: refits go through the normal spawn path.
use super::{
    Actor, ActorFrame, ActorMark, ActorWorld, Actors, Construction, DesktopEntityActivity,
    EntityView, FeedbackKit, Instance, KindState, Looks, ResourceChange, Subject, canopy, epoch,
    feedback, look_key, motion, traffic,
};
use crate::feedback::Corpse;
use bevy::prelude::*;
use empire_host::runner::WorldView;
use std::collections::{BTreeMap, btree_map::Entry};

impl ActorWorld<'_, '_> {
    pub(super) fn remove_gone(
        &mut self,
        actors: &mut Actors,
        current: &WorldView,
        now_s: f32,
        gone: Vec<u32>,
    ) {
        for id in gone {
            for tree in self.canopy.as_mut().map_or_else(Vec::new, |c| c.fell(id)) {
                if let Some(&Instance { root, .. }) = actors.by_id.get(&tree)
                    && let Ok(interior) = self.interiors.get(root)
                {
                    canopy::open_edge(&mut self.commands, &self.assets, root, interior);
                }
            }
            let Some(Instance { root: entity, .. }) = actors.by_id.remove(&id) else {
                continue;
            };
            match self.spawned.get_mut(entity) {
                Ok((mut actor, _, pose, ..)) if actor.dying => {
                    if let Some((_, load)) = actor.load.take() {
                        self.commands.entity(load).despawn();
                    }
                    self.commands
                        .entity(entity)
                        .remove::<ActorMark>()
                        .insert(Corpse::new(id, now_s, pose.translation.y));
                }
                // Keep the last dressed mesh only until ruin::gather has sampled it this frame.
                Ok((_, mark, ..))
                    if mark.building
                        && current.building_losses.iter().any(|loss| loss.id == id) =>
                {
                    self.commands.entity(entity).insert(crate::ruin::StruckDown);
                }
                Ok((_, mark, pose, ..)) if !mark.building && !mark.unit => {
                    self.changes
                        .write(ResourceChange(pose.translation.xz(), mark.radius));
                    self.commands.entity(entity).despawn();
                }
                _ => self.commands.entity(entity).despawn(),
            }
        }
    }

    // A remembered root stays undisturbed until a live observation can
    // verify it. Never trade a dying soldier's standard for a fresh mesh.
    pub(super) fn existing<'a>(
        &mut self,
        index: &'a mut BTreeMap<u32, Instance>,
        frame: &ActorFrame,
        subject: Subject,
    ) -> Option<&'a mut Instance> {
        let Subject {
            e,
            observed,
            colours,
        } = subject;
        let Entry::Occupied(mut slot) = index.entry(e.id) else {
            return None;
        };
        let changing = slot.get().colours != colours && e.activity != DesktopEntityActivity::Death;
        let built = &mut slot.get_mut().built;
        if observed.is_none()
            && (changing
                || built.refit_on_reveal(e.look)
                || built.stale(look_key(e), || frame.host.entity(e).def_id))
        {
            self.commands.entity(slot.remove().root).despawn();
            None
        } else {
            Some(slot.into_mut())
        }
    }

    pub(super) fn update(
        &mut self,
        frame: &mut ActorFrame,
        subject: Subject,
        instance: &mut Instance,
        epoch: &mut epoch::Epoch,
        looks: &Looks,
    ) {
        let e = subject.e;
        let entity = instance.root;
        let Ok((mut actor, mut mark, mut transform, children, construction)) =
            self.spawned.get_mut(entity)
        else {
            return;
        };
        if e.hp_permille != mark.hp {
            if e.hp_permille < mark.hp {
                // First work replaces provisional foundation HP with
                // the fraction actually built. No combat took place.
                let foundation = construction.as_ref().is_some_and(|s| s.permille == 0)
                    && e.build_permille.is_some();
                mark.hurt_at = if foundation {
                    f32::NEG_INFINITY
                } else {
                    frame.time.elapsed_secs()
                };
            }
            mark.hp = e.hp_permille;
        }
        if !actor.unit {
            let progress = frame.site_progress(e);
            instance.settled_hp = (construction.is_none() && progress.is_none_or(|p| p >= 1000))
                .then_some(e.hp_permille);
            match (construction, progress) {
                (Some(mut site), progress) => site.permille = progress.unwrap_or(1000),
                (None, Some(progress)) if progress < 1000 => {
                    self.commands
                        .entity(entity)
                        .insert(Construction::new(progress));
                }
                _ => {}
            }
            return;
        }
        let mut translation = frame.interpolate(epoch, subject, None);
        if let Some(tick) = e.death_tick {
            let age = frame.host.view.tick.saturating_sub(tick) as f32 + frame.alpha;
            translation = crate::battlefield::deck_fall(&frame.field.document, translation, age);
        }
        let kind = match instance.colours {
            Some(name) => self.library.0.get(name).map(|kind| (kind, false)),
            None => self.library.kind(looks, e),
        };
        let rig = kind.and_then(|(k, _)| match k {
            // A warship has a rudder but no walk clip. It still needs
            // its firing bank (not the bow) to follow the bearing.
            KindState::Ready(k)
                if k.bake.battery.is_some()
                    || k.bake.gait() != u32::MAX
                    || k.bake.params.waist > 0.5 =>
            {
                Some(k)
            }
            _ => None,
        });
        let distance = actor.place(&frame.motion, &mut transform, translation, e, rig);
        actor.dying = e.activity == DesktopEntityActivity::Death;
        let socket = rig.is_some_and(|k| k.bake.back.is_some());
        actor.update_load(&mut self.commands, frame.kit, entity, e, socket);
        let Some((KindState::Ready(kind), grazer)) = kind else {
            return;
        };
        let state = e
            .regiment_id
            .and_then(|id| epoch.regiments.get(&id).copied());
        let mut parts = motion::Parts {
            children,
            tags: &mut self.tags,
        };
        if let Some(rig) = rig {
            actor.footing.fit(
                &frame.field.document,
                &transform,
                rig.bake.params.waist > 0.5,
                frame.map_changed,
            );
        }
        actor.animate(&frame.motion, e, kind, grazer, state, distance, &mut parts);
        if let Some((load, bundle)) = actor.load
            && let Ok(mut pose) = self.bundles.get_mut(bundle)
            && let Some(pose_clock) = children
                .into_iter()
                .flatten()
                .find_map(|&child| self.tags.get(child).ok())
        {
            let phase = kind.bake.phase(
                &pose_clock.tag,
                frame.clock,
                frame.time.wrap_period().as_secs_f32(),
            );
            let activity = if e.activity == DesktopEntityActivity::Move
                && actor.clip == kind.bake.params.idle_clip
            {
                DesktopEntityActivity::Idle
            } else {
                e.activity
            };
            if let Some(back) = &kind.bake.back {
                *pose = back.follow(
                    &kind.bake,
                    pose_clock,
                    phase,
                    frame.clock,
                    frame.time.wrap_period().as_secs_f32(),
                );
            } else {
                traffic::balance(
                    &mut pose,
                    load.resource,
                    activity,
                    phase,
                    frame.motion.dt,
                    pose_clock.response,
                );
            }
        }
    }
}

impl Actor {
    fn update_load(
        &mut self,
        commands: &mut Commands,
        kit: &FeedbackKit,
        entity: Entity,
        e: &EntityView,
        socket: bool,
    ) {
        let cargo = traffic::Cargo::visible(e, socket);
        if self.load.map(|(kind, _)| kind) != cargo {
            debug!(target: "empire_client::render::freight", "worker={} cargo={:?} fill={} activity={:?}",
                e.id, e.carrying, e.load_percent, e.activity);
            self.load = match (self.load.take(), cargo) {
                (Some((_, child)), Some(next)) => {
                    // Keep the same socket and transform through every tier.
                    commands.entity(child).insert(Mesh3d(kit.loads.mesh(next)));
                    Some((next, child))
                }
                (Some((_, child)), None) => {
                    commands.entity(child).despawn();
                    None
                }
                (None, next) => {
                    next.map(|kind| (kind, feedback::spawn_load(commands, kit, entity, kind)))
                }
            };
        }
    }
}
