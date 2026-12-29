//! A field guide for the desktop maps. These little groups are scenery: never
//! actors, selectable targets, resources, sound emitters or sources of sight.
use bevy::camera::primitives::{Frustum, Sphere};
use bevy::prelude::*;
use empire_client_core::{BattlefieldMap, GraphicsQuality};
use empire_contracts::generated::{DesktopEntityActivity as Activity, SIM_TPS, SeasonId};

use crate::{
    ReducedEffects,
    battlefield::{ground_height, settlement::Plot},
    fog::FogImage,
    fog_material::{FogExtension, FogParams, FoggedMaterial},
    look::{CurrentPreset, Preset},
    regiments::BattleReports,
};

mod habitat;
mod models;
mod motion;

pub(crate) fn install(app: &mut App) {
    if crate::scene() == crate::Scene::Battlefield {
        app.add_systems(Update, animate.after(crate::feedback::raise_buildings));
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum Family {
    Rooks,
    Swifts,
    Kite,
    Mallards,
    Hare,
    Butterflies,
}

impl Family {
    fn members(self) -> u8 {
        match self {
            Self::Kite | Self::Hare => 1,
            Self::Swifts | Self::Butterflies => 2,
            Self::Rooks => 3,
            Self::Mallards => 4,
        }
    }

    fn radius(self) -> f32 {
        match self {
            Self::Kite => 4.1,
            Self::Swifts => 3.2,
            Self::Rooks => 2.6,
            _ => 1.3,
        }
    }
}

struct Home {
    family: Family,
    at: Vec3,
    phase: f32,
    alarm: f32,
    away: Vec2,
}

#[derive(Component)]
struct Wild;

#[derive(Default)]
struct Population {
    homes: Vec<Home>,
    last: Option<(i32, bool, u32)>,
    ink: Option<Handle<FoggedMaterial>>,
    models: models::Book,
    feet: Vec<Vec2>,
    sites: Vec<(Vec2, Vec2)>,
}

type Members<'w, 's> = Query<
    'w,
    's,
    (
        Entity,
        &'static mut Transform,
        &'static mut Visibility,
        &'static mut Mesh3d,
        &'static mut MeshMaterial3d<FoggedMaterial>,
    ),
    With<Wild>,
>;

type Lens<'w, 's> =
    Query<'w, 's, (&'static Frustum, &'static Camera, &'static Projection), With<Camera3d>>;
type Conditions<'w> = (
    Res<'w, CurrentPreset>,
    Res<'w, GraphicsQuality>,
    Res<'w, ReducedEffects>,
);
type Paint<'w> = (ResMut<'w, Assets<Mesh>>, ResMut<'w, Assets<FoggedMaterial>>);
type Plots<'w, 's> = Query<'w, 's, (&'static Transform, &'static Plot), Without<Wild>>;
type Boats<'w, 's> =
    Query<'w, 's, (&'static Transform, &'static crate::afloat::Hull), Without<Wild>>;

fn animate(
    mut commands: Commands,
    (field, fog, reports): (
        Option<Res<BattlefieldMap>>,
        Option<Res<FogImage>>,
        Res<BattleReports>,
    ),
    (look, quality, reduced): Conditions,
    (mut meshes, mut inks): Paint,
    (lens, plots, boats): (Lens, Plots, Boats),
    mut members: Members,
    mut population: Local<Population>,
) {
    let (Some(field), Some(fog), Some(sample), Ok((frustum, camera, projection))) =
        (field, fog, reports.sample.as_ref(), lens.single())
    else {
        for (entity, ..) in &mut members {
            commands.entity(entity).despawn();
        }
        population.homes.clear();
        population.last = None;
        population.ink = None;
        return;
    };
    let state = &mut *population;
    let view = &sample.current;
    let Some(player) = view.player_view.as_deref() else {
        for (_, _, mut visible, ..) in &mut members {
            visible.set_if_neq(Visibility::Hidden);
        }
        state.last = None;
        return;
    };
    let map = &field.document;
    let tick = view.tick;
    let viewer = (player.player_id, view.observing, tick);
    let reset = reports.reloaded
        || field.is_changed()
        || state.last.is_none_or(|(seat, observer, old)| {
            seat != viewer.0 || observer != viewer.1 || tick < old || tick - old > SIM_TPS
        });
    if reset {
        state.homes = habitat::roosts(&field);
    }
    if fog.is_changed() || field.is_changed() || state.ink.is_none() || state.last.is_none() {
        let extent = Vec4::new(map.width as f32, map.height as f32, 0., 0.);
        state.ink = Some(inks.add(FoggedMaterial {
            base: StandardMaterial {
                perceptual_roughness: 0.89,
                reflectance: 0.18,
                double_sided: true,
                cull_mode: None,
                ..default()
            },
            extension: FogExtension {
                params: FogParams {
                    map: extent,
                    cut: Vec4::ZERO,
                },
                fog: fog.0.clone(),
            },
        }));
    }
    let Some(ink) = &state.ink else { return };
    let latest = reset || state.last != Some(viewer);
    state.last = Some(viewer);
    let visible = |p: Vec2| {
        let cell = p.floor().as_ivec2();
        player.is_visible(cell.x, cell.y)
    };
    // Only the filtered, living mobile actors in live vision can frighten a
    // flock. No save-game opening list, remembered units or audience effects.
    if latest {
        state.feet.clear();
        state.feet.extend(view.entities.iter().filter_map(|e| {
            if e.owner_id < 0
                || e.hp_permille <= 0
                || e.death_tick.is_some()
                || !matches!(e.activity, Activity::Move | Activity::Attack)
            {
                return None;
            }
            let p = Vec2::new(e.x as f32, e.y as f32) * 0.001;
            visible(p).then_some(p)
        }));
    }
    state.sites.clear();
    state.sites.extend(
        plots
            .iter()
            .map(|(transform, plot)| (transform.translation.xz(), plot.half + Vec2::splat(0.32))),
    );
    // Ducks can paddle out of the bow wave but must not sit in a passing hull.
    state
        .sites
        .extend(boats.iter().filter_map(|(transform, hull)| {
            let p = transform.translation.xz();
            let size = Vec3::new(hull.half_beam, 0., hull.half_length);
            let half = (transform.rotation * (Vec3::X * size.x)).xz().abs()
                + (transform.rotation * (Vec3::Z * size.z)).xz().abs();
            visible(p).then_some((p, half + Vec2::splat(0.13)))
        }));

    let now = if reset || view.paused {
        tick as f32
    } else {
        (sample.previous.tick as f32).lerp(tick as f32, sample.alpha)
    } / SIM_TPS as f32;
    let density = match projection {
        Projection::Orthographic(o) => camera
            .physical_viewport_size()
            .map_or(0., |s| s.y as f32 / o.area.height().max(1.)),
        _ => 0.,
    };
    let mut left = match *quality {
        GraphicsQuality::High => 56,
        GraphicsQuality::Medium => 34,
        GraphicsQuality::Low => 18,
    };
    if reduced.0 {
        left = 10;
    }
    let winter = look.0 == Preset::WinterNight || player.season == Some(SeasonId::Winter);
    let mut pool = members.iter_mut();
    for home in &mut state.homes {
        let family = home.family;
        if left < family.members()
            || density < 18.
            || (winter && matches!(family, Family::Swifts | Family::Butterflies))
            || (family == Family::Mallards && player.water_frozen)
            || (family == Family::Butterflies && (density < 35. || reduced.0))
            || (reduced.0 && matches!(family, Family::Rooks | Family::Swifts | Family::Kite))
        {
            continue;
        }
        let centre = home.at.xz();
        if !visible(centre) {
            home.alarm = f32::NEG_INFINITY;
            continue;
        }
        let bounds = Sphere {
            center: (home.at + Vec3::Y).into(),
            radius: family.radius() + 1.7,
        };
        if !frustum.intersects_sphere(&bounds, true) {
            continue;
        }
        let blocked = |p: Vec2| {
            state
                .sites
                .iter()
                .any(|&(at, half)| (p - at).abs().cmple(half).all())
        };
        if blocked(centre) {
            continue;
        }
        if latest
            && !view.paused
            && now - home.alarm > 6.
            && let Some(near) = state
                .feet
                .iter()
                .find(|p| p.distance_squared(centre) < 2.4 * 2.4)
        {
            home.alarm = now;
            home.away = (centre - *near).normalize_or(Vec2::X);
        }
        for member in 0..family.members() {
            let pose = motion::sample(home, member, now);
            let p = centre + pose.offset;
            if !visible(p) || blocked(p) {
                continue;
            }
            // Airborne flocks coast over a terrace rather than stepping by
            // one elevation level in sync with the field underneath them.
            let base = if matches!(
                family,
                Family::Mallards | Family::Kite | Family::Swifts | Family::Rooks
            ) {
                home.at.y
            } else {
                ground_height(map, p.x, p.y)
            };
            let transform = Transform::from_xyz(p.x, base + pose.height, p.y)
                .with_rotation(pose.orientation)
                .with_scale(Vec3::splat(pose.scale));
            let mesh = Mesh3d(state.models.get(&mut meshes, pose.species, pose.frame));
            if let Some((_, mut position, mut show, mut body, mut colour)) = pool.next() {
                position.set_if_neq(transform);
                show.set_if_neq(Visibility::Inherited);
                if body.0 != mesh.0 {
                    *body = mesh;
                }
                if colour.0 != *ink {
                    colour.0 = ink.clone();
                }
            } else {
                commands.spawn((Wild, transform, mesh, MeshMaterial3d(ink.clone())));
            }
            left -= 1;
        }
    }
    for (_, _, mut show, ..) in pool {
        show.set_if_neq(Visibility::Hidden);
    }
}
