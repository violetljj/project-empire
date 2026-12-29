//! Scene roots keep marks and construction fixed while the glTF child
//! rises, changes tier or opens from a forest-interior LOD.
use super::{
    ARCADE, Actor, ActorFrame, ActorMark, ActorWorld, BattlefieldMap, CanopyInterior, Construction,
    FittedExchange, Plot, ResourceChange, Team, WorldAssetRoot, canopy, epoch, facing, feedback,
    hash01, houses, identity,
    models::{ROLLING, scene_model},
    placeholder,
    remembered::Court,
    spawn::Placement,
    state_models, v2_exists, world_position,
};
use crate::{feedback::BuildingModel, houses::HouseLook, traffic::Cart};
use bevy::prelude::*;

struct Frontage<'a> {
    path: String,
    house: Option<(&'a str, Option<i32>)>,
    hall: Option<houses::TownHall>,
    lot: u32,
    fitted_exchange: bool,
}

impl<'a> Placement<'a> {
    /// A placement may use a residential tier, a town hall stage or
    /// a public lot in place of the model's default building.
    fn frontage(
        &self,
        frame: &ActorFrame,
        key: &str,
        role: &str,
        path: String,
        ordinary: bool,
    ) -> Frontage<'a> {
        let e = self.subject.e;
        let style = self.style;
        let street = e.look.passage();
        let field = frame.field;
        let current = frame.host.view;
        // Only real houses follow the city's residential tier.
        let house = style.filter(|_| key == "house" && ordinary).map(|style| {
            (
                style,
                current.city_entities.get(&e.id).and_then(|c| c.house_tier),
            )
        });
        let hall = style.filter(|_| key == "town_center").map(|style| {
            houses::TownHall::new(
                style,
                e.owner_id,
                current
                    .player_view
                    .as_deref()
                    .map(|v| (v.player_id, v.age, &v.chosen_age_branches)),
            )
        });
        let lot = if let Some((style, _)) = house {
            houses::residential_lot(style, field.document.seed, e.x, e.y)
        } else {
            houses::address(e.x, e.y)
        };
        let path = if street {
            path
        } else {
            hall.as_ref()
                .map(|h| h.path.clone())
                .or_else(|| house.and_then(|(style, tier)| houses::model(style, tier, e.id, lot)))
                .or_else(|| {
                    (role == "market"
                        && style == Some("west_europe")
                        && matches!(lot % 5, 1 | 3 | 4)
                        && v2_exists(ARCADE))
                    .then(|| ARCADE.to_owned())
                })
                .or_else(|| identity::work_yard(role, style, e.x, e.y))
                .or_else(|| houses::public_lot(style, role, lot))
                .unwrap_or(path)
        };
        let fitted_exchange = if street {
            style.is_some_and(|s| {
                path.strip_prefix("models/v2/v2_market_")
                    .and_then(|p| p.strip_suffix("_through.glb"))
                    == Some(s)
            })
        } else {
            role == "market"
                && (path == ARCADE
                    || (style != Some("west_europe") && path.starts_with("models/v2/v2_market_")))
        };
        Frontage {
            path,
            house,
            hall,
            lot,
            fitted_exchange,
        }
    }

    fn plot(
        &self,
        field: &BattlefieldMap,
        role: &str,
        half: f32,
        fitted_exchange: bool,
        court: Option<Court>,
    ) -> Plot {
        let e = self.subject.e;
        let (style, def_id) = (self.style, self.def_id);
        let street = e.look.passage();
        let mut plot = Plot::new(role, e.owner_id, e.id, half);
        plot.ward = style == Some("west_europe")
            && houses::has_ward()
            && (def_id != "granary" || v2_exists("patina/assets/models/lot-granary.glb"));
        plot.fit_street(style, fitted_exchange || street);
        if let Some(court) = court {
            plot.half = court.half;
            plot.passage = street;
        }
        // Newly built square lots have no rotate command. Keep authored
        // frontages (including zero yaw) and don't direct unseen homes.
        // Rebuilding on a cleared plot creates a new id, even at
        // identical coordinates. The old authored yaw is gone.
        plot.auto_front = self.subject.observed.is_none()
            && ((plot.ward && role == "granary") || (plot.street() && role == "house"))
            && e.facing_milli_deg == 0
            && !field.is_map_placement(e.id);
        plot
    }

    pub(super) fn scene(
        &mut self,
        world: &mut ActorWorld,
        frame: &mut ActorFrame,
        epoch: &mut epoch::Epoch,
        key: &str,
        gallery: Option<String>,
    ) -> Option<Entity> {
        let e = self.subject.e;
        let field = frame.field;
        let (style, team, def_id) = (self.style, self.team, self.def_id);
        let (path, scale) = gallery
            .map(|p| (p, 1.))
            .or_else(|| scene_model(key, e.id, style))?;
        // model_ids holds visual fallbacks, not definition IDs. Only
        // resolve aliases on spawn, from the same fog-filtered view
        // that the selection panel uses. A manor must not level as a
        // house, nor a hospice borrow a generic monastery courtyard.
        let role = if team.is_some() && matches!(key, "house" | "monastery" | "farm" | "mill") {
            self.built
                .role(self.subject.observed, || frame.host.entity(e).def_id)
        } else {
            key
        };
        let specialty = crate::architecture::Specialty::for_alias(role, key);
        let (path, scale) = match specialty {
            Some(form) => form.base(path),
            None => (path, scale),
        };
        let Frontage {
            path,
            house,
            hall,
            lot,
            fitted_exchange,
        } = self.frontage(frame, key, role, path, specialty.is_none());
        // Per-id variety for nature; buildings follow their simulation facing.
        let yaw = if team.is_some() || placeholder::definition(def_id).is_some_and(|d| d.building) {
            facing(e)
        } else {
            Quat::from_rotation_y(hash01(e.id, 3) * std::f32::consts::TAU)
        };
        let rolling = ROLLING.contains(&key);
        let building = team.is_some() && !rolling;
        let court = Court::from_look(e.look, yaw);
        let half = court
            .as_ref()
            .map_or(e.radius_milli as f32 / 1000., |c| c.half.max_element());
        // Inside a closed stand a tree stands as its card-reduced model, when it has one.
        let interior = world.canopy.as_ref().is_some_and(|c| c.is_interior(e.id));
        let scale = scale * world.canopy.as_ref().map_or(1., |c| c.growth(e.id));
        let lod = interior
            .then(|| canopy::interior_model(&path))
            .filter(|lod| v2_exists(lod));
        // The model is a child, so a building can rise out of the ground under fixed marks.
        let shown = lod.unwrap_or_else(|| path.clone());
        let house = house.map(|(style, tier)| HouseLook {
            style: style.to_owned(),
            lot,
            tier,
            path: shown.clone(),
        });
        let now = world_position(field, e);
        let deposit = if building || rolling {
            None
        } else {
            crate::battlefield::settlement::Outcrop::model(key, scale)
        };
        let (yaw, rise) = match &deposit {
            Some(bed) => bed.bedding(now.xz()),
            None => (yaw, house.as_ref().map_or(1., HouseLook::height_scale)),
        };
        // A temple's stage or a cold foundry (`state_models.rs`).
        let state = house
            .is_none()
            .then(|| state_models::look(key, style.filter(|_| building), &path))
            .flatten();
        let size =
            Vec3::new(scale, scale * rise, scale) * court.as_ref().map_or(Vec3::ONE, |c| c.scale);
        let model = world
            .commands
            .spawn((
                WorldAssetRoot(
                    world
                        .assets
                        .load(GltfAssetLabel::Scene(0).from_asset(shown)),
                ),
                Transform::from_scale(size),
            ))
            .id();
        if let Some(form) = specialty {
            world.commands.entity(model).insert(form);
        }
        if let Some(team) = team {
            world.commands.entity(model).insert(Team(team));
        }
        let mut root = world.commands.spawn((
            Transform::from_translation(now)
                .with_rotation(yaw)
                .with_scale(world.canopy.as_ref().map_or(Vec3::ONE, |c| c.aspect(e.id))),
            Visibility::default(),
            Actor {
                unit: rolling,
                ..Actor::scenery()
            },
            ActorMark::new(e, building, rolling, feedback::estimated_height(half)),
        ));
        root.add_child(model);
        if let Some(foot) = canopy::soil::Root::planted(&path, scale, now, &field.document) {
            root.insert(foot);
        }
        if rolling {
            root.insert(Cart::new(
                frame.interpolate(epoch, self.subject, Some(now)),
                e.id,
            ));
        }
        if interior {
            root.insert(CanopyInterior {
                model,
                full: path,
                scale,
            });
        }
        if let Some(hall) = hall {
            root.insert(hall);
        } else if let Some(house) = house {
            root.insert(house);
        } else if let Some(state) = state {
            root.insert(state);
        }
        if building {
            root.insert(BuildingModel {
                model,
                half,
                height: None,
            });
            if fitted_exchange {
                root.insert(FittedExchange);
            }
            root.insert(self.plot(field, role, half, fitted_exchange, court));
            if let Some(progress) = frame.site_progress(e).filter(|&p| p < 1000) {
                root.insert(Construction::new(progress));
            }
        } else if !rolling {
            if let Some(bed) = deposit {
                root.insert(bed);
            }
            world.changes.write(ResourceChange(now.xz(), half));
        }
        Some(root.id())
    }
}
