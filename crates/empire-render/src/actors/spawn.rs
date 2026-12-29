//! One root per visible or remembered entity, registered only after the
//! model is ready. A deferred VAT load stays on the ordinary retry path.
use super::{
    Actor, ActorFrame, ActorMark, ActorWorld, Actors, Built, Construction, DesktopEntityActivity,
    Instance, KindState, Look, Plot, Subject, facing, feedback, identity, look_key,
    models::seat,
    motion::{clip_start, unit_clip},
    placeholder,
    remembered::Court,
    traffic, vat, world_position,
};
use crate::{afloat::Hull, feedback::BuildingModel, traffic::Cart};
use bevy::prelude::*;

/// Per-placement choices cannot be cached along with a definition's look.
/// In particular the dye may belong to a captive's former seat.
pub(super) struct Placement<'a> {
    pub(super) subject: Subject<'a>,
    pub(super) def_id: &'a str,
    pub(super) style: Option<&'a str>,
    pub(super) team: Option<usize>,
    pub(super) built: Built,
}

impl ActorWorld<'_, '_> {
    pub(super) fn spawn(&mut self, frame: &mut ActorFrame, subject: Subject, actors: &mut Actors) {
        let Subject {
            e,
            observed,
            colours,
        } = subject;
        let current = frame.host.view;
        let field = frame.field;
        let Some(def_id) = current.model_ids.get(e.model_index as usize) else {
            return;
        };
        let key = look_key(e);
        let look = self.choose_look(frame, subject, def_id, &mut actors.looks);
        let dye = seat(field, key.1);
        let team = dye.map(|(_, colour)| colour);
        let owner = if key.1 == e.owner_id {
            dye
        } else {
            seat(field, e.owner_id)
        };
        let style = owner.and_then(|s| s.0);
        let mut built = Built::new(key);
        if observed.is_some() {
            built.remember_court(e.look);
        }
        let mut placement = Placement {
            subject,
            def_id,
            style,
            team,
            built,
        };
        // A leased street is not the solid shop behind the shared model key.
        // Select it per placement, even if this installation lacks a compact shop.
        let street = e.look.passage();
        let gallery = street.then(|| identity::crossing(style)).flatten();
        let look = if !street {
            look
        } else if gallery.is_some() {
            Look::Scene(def_id.clone())
        } else {
            Look::Placeholder
        };
        let root = match look {
            Look::Scene(key) => placement.scene(self, frame, &mut actors.epoch, &key, gallery),
            Look::Unit(name, grazer) => placement.unit(self, frame, actors, &name, grazer),
            Look::Placeholder => placement.placeholder(self, frame, actors),
            Look::Missing => {
                if actors.missing.insert(def_id.clone()) {
                    info!(target: "empire_client::render::actors", "actors: no v2 model yet for {def_id}");
                }
                None
            }
        };
        if let Some(root) = root {
            actors.by_id.insert(
                e.id,
                Instance {
                    root,
                    built: placement.built,
                    colours,
                    settled_hp: None,
                },
            );
        }
    }
}

impl Placement<'_> {
    fn unit(
        &self,
        world: &mut ActorWorld,
        frame: &mut ActorFrame,
        actors: &mut Actors,
        name: &str,
        grazer: bool,
    ) -> Option<Entity> {
        let e = self.subject.e;
        let current = frame.host.view;
        let name = world.library.cast(name, e.id);
        let Some(KindState::Ready(kind)) = world.library.0.get(name) else {
            return None;
        };
        let clip_name = unit_clip(e, grazer, &kind.bake);
        let clip = kind.bake.clip(clip_name);
        let start = clip_start(kind.bake.clip_timing(clip).1, e.id, frame.clock);
        let at = frame.interpolate(&mut actors.epoch, self.subject, None);
        let unit = vat::spawn_actor(
            &mut world.commands,
            kind,
            Transform::from_translation(at).with_rotation(facing(e)),
            self.team.unwrap_or(0),
            clip_name,
            start,
            e.id,
        );
        if actors.first_seen.insert(name.to_owned()) {
            // For review shots: where to point the camera to find each kind.
            info!(target: "empire_client::render::actors", "actors: first {name} at {:.1}, {:.1}", at.x, at.z);
        }
        let load = traffic::Cargo::visible(e, kind.bake.back.is_some()).map(|load| {
            (
                load,
                feedback::spawn_load(&mut world.commands, frame.kit, unit, load),
            )
        });
        let actor = Actor {
            unit: true,
            clip,
            start,
            dying: e.activity == DesktopEntityActivity::Death,
            load,
            feet: vat::Footfalls::start(e.id),
            ..Actor::scenery()
        };
        let mut mark = ActorMark::new(e, false, true, kind.bake.bounds.1.y * kind.figure_scale);
        mark.issued = self.subject.colours.is_some();
        world.commands.entity(unit).insert((actor, mark));
        if name.starts_with("v2_trade_cart_") || name.starts_with("v2_horse_ore_cart_") {
            world.commands.entity(unit).insert(Cart::new(at, e.id));
        }
        // Only a ship rides the swell and leaves a wake; soldiers wading a ford stay upright.
        let ship = current
            .player_view
            .as_deref()
            .and_then(|view| view.resolved_defs.get(self.def_id))
            .is_some_and(|def| def.tags.iter().any(|tag| tag == "ship"));
        if ship {
            let (low, high) = kind.bake.bounds;
            world.commands.entity(unit).insert(Hull {
                half_length: (high.z - low.z) / 2.0,
                half_beam: (high.x - low.x) / 2.0,
            });
        }
        Some(unit)
    }

    fn placeholder(
        &self,
        world: &mut ActorWorld,
        frame: &ActorFrame,
        actors: &mut Actors,
    ) -> Option<Entity> {
        let e = self.subject.e;
        let (def_id, style, team) = (self.def_id, self.style, self.team);
        let street = e.look.passage();
        let (Some(kit), Some(def)) = (
            world.placeholders.as_deref(),
            placeholder::definition(def_id),
        ) else {
            return None;
        };
        let yaw = facing(e);
        let court = Court::from_look(e.look, yaw);
        let fitted = court.as_ref().map(|c| placeholder::Definition {
            tiles: (2. * c.half.x, 2. * c.half.y),
            building: def.building,
            tags: def.tags.clone(),
        });
        let def = fitted.as_ref().unwrap_or(def);
        let landmark =
            crate::landmarks::spawn(&mut world.commands, &world.assets, def_id, style, team);
        let model = if street {
            placeholder::open_hall(&mut world.commands, kit, team)
        } else {
            landmark
                .unwrap_or_else(|| placeholder::spawn(&mut world.commands, kit, def, style, team))
        };
        let half = def.tiles.0.max(def.tiles.1) / 2.0;
        let mut plot = Plot::new(def_id, e.owner_id, e.id, half);
        if let Some(court) = court {
            plot.half = court.half;
            plot.passage = street;
        }
        if landmark.is_none() && actors.first_seen.insert(def_id.to_owned()) {
            info!(target: "empire_client::render::actors", "actors: placeholder for {def_id} ({style:?})");
        }
        let mut root = world.commands.spawn((
            Transform::from_translation(world_position(frame.field, e)).with_rotation(yaw),
            Visibility::default(),
            Actor::scenery(),
            ActorMark::new(e, true, false, feedback::estimated_height(half)),
            BuildingModel {
                model,
                half,
                height: None,
            },
            plot,
        ));
        root.add_child(model);
        if let Some(progress) = frame.site_progress(e).filter(|&p| p < 1000) {
            root.insert(Construction::new(progress));
        }
        Some(root.id())
    }
}
