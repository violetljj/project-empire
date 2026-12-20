//! The estate's reach on the ground (TASK-249 segment 4, CIVS §4.1).
//!
//! Ground dashes show reach. A gold lozenge denotes a credited field, an
//! empty one already receives a bonus elsewhere. Reverse lookup follows
//! the actual nearest manor, not every overlapping circle.
use std::f32::consts::TAU;

use bevy::prelude::*;
use empire_client_core::{BattlefieldMap, HostRuntime, InputPresentation, InputPresentationReady};

use super::battlefield::ground_height;
use super::marks::Marks;
mod ledger;
use crate::survey::{Estate, Notes};
use empire_contracts::generated::ResourceType;
use ledger::{Focus, Ledger, Plot, Role, focus, role, usable};

const GOLD: Color = Color::srgb(1., 0.866, 0.43);
const SLATE: Color = Color::srgb(0.15, 0.13, 0.095);
const SILVER: Color = Color::srgb(0.77, 0.91, 1.);
const LIFT: f32 = 0.07;

#[derive(Default, Reflect, GizmoConfigGroup)]
struct EstateGizmos;

#[derive(Default, Reflect, GizmoConfigGroup)]
struct FieldGizmos;

pub struct EstatesPlugin;

impl Plugin for EstatesPlugin {
    fn build(&self, app: &mut App) {
        if super::scene() == super::Scene::Battlefield {
            app.init_gizmo_group::<EstateGizmos>()
                .init_gizmo_group::<FieldGizmos>()
                .add_systems(Startup, configure)
                .add_systems(Update, draw_estates.after(InputPresentationReady));
        }
    }
}

fn configure(mut store: ResMut<GizmoConfigStore>) {
    let (config, _) = store.config_mut::<EstateGizmos>();
    config.line.width = 1.8;
    config.depth_bias = -0.0015;
    // Only these small stamps and the one selected link clear the crop.
    let (config, _) = store.config_mut::<FieldGizmos>();
    config.line.width = 2.;
    config.depth_bias = -0.72;
}

fn draw_estates(
    runtime: Option<Res<HostRuntime>>,
    field: Option<Res<BattlefieldMap>>,
    (presentation, marks): (Option<Res<InputPresentation>>, Option<Res<Marks>>),
    time: Res<Time>,
    mut ledger: Local<Ledger>,
    mut notes: ResMut<Notes>,
    (mut gizmos, mut badges): (Gizmos<EstateGizmos>, Gizmos<FieldGizmos>),
) {
    let (Some(runtime), Some(field)) = (runtime, field) else {
        return;
    };
    if field.is_changed() || runtime.is_added() {
        *ledger = Ledger::default();
    }
    let input = presentation.as_deref();
    let selected = input
        .map(InputPresentation::selected_ids)
        .or_else(|| marks.as_ref().map(|m| m.selected.as_slice()))
        .unwrap_or_default();
    let pending = input.and_then(InputPresentation::placement_def_id);
    if pending.is_none() && selected.is_empty() {
        return;
    }
    let sample = runtime.sample_view();
    let rule = sample
        .current
        .local_civilization
        .as_ref()
        .and_then(|civ| civ.mechanics.as_ref()?.estate.as_ref());
    let sites = input
        .map(InputPresentation::placement_sites)
        .unwrap_or_default();
    let (Some(estate), Some(mode)) = (rule, focus(rule, pending, sites, selected)) else {
        return;
    };
    let Some(view) = sample.current.player_view.as_ref() else {
        return;
    };
    let own = &view.own_entities;
    // Ordinary unit selections need at most a binary search per selected ID,
    // never a sweep of the map. No last-seen sites or allies can grant credit.
    if mode == Focus::Selection
        && !selected.iter().any(|id| {
            own.binary_search_by_key(id, |e| e.id)
                .is_ok_and(|i| role(estate, &own[i].def_id).is_some())
        })
    {
        return;
    }
    ledger.survey(
        (view.tick, view.player_id),
        estate.radius_tiles,
        own.iter().filter_map(|e| {
            if !usable(e.owner_id, view.player_id, e.hp, e.is_complete) {
                return None;
            }
            Some((
                role(estate, &e.def_id)?,
                Plot {
                    id: e.id,
                    at: IVec2::new(e.x, e.y),
                },
            ))
        }),
    );
    ledger.project(Some(mode), selected);
    if let Focus::Preview(role, _) = mode {
        let new = ledger.bright.len();
        let covered = ledger.overlap.len();
        let bonus = estate.gather_bonus_bps;
        let gold = estate.tithe.as_ref().filter(|t| {
            t.source_resource == ResourceType::Food && t.target_resource == ResourceType::Gold
        });
        notes.estate = match role {
            Role::Farm => Some(Estate::Field(ledger.link.map(|_| bonus))),
            Role::Manor => Some(Estate::Manor {
                new,
                covered,
                bonus,
                converts: gold
                    .filter(|t| {
                        t.collector_def_id == estate.manor_def_id || ledger.tithe_link.is_some()
                    })
                    .map(|t| t.share_bps),
            }),
            Role::Collector => gold.map(|t| Estate::Chapter {
                new,
                covered,
                converts: t.share_bps,
            }),
        };
    }
    let tiles = |p: IVec2| p.as_vec2() / 1000.;
    let radius = estate.radius_tiles as f32;
    let alpha = 0.84 + 0.10 * (time.elapsed_secs() * 1.6).sin();
    for &at in &ledger.rings {
        ring(
            &mut gizmos,
            &field,
            tiles(at),
            radius,
            GOLD.with_alpha(alpha),
        );
    }
    for (lane, colour) in [(ledger.link, GOLD), (ledger.tithe_link, SILVER)] {
        let Some((a, b)) = lane else { continue };
        let (a, b) = (tiles(a), tiles(b));
        let point = |t| on_ground(&field, a.lerp(b, t));
        for i in 1..9 {
            badges.line(
                point(i as f32 * 0.1),
                point((i as f32 + 0.64) * 0.1),
                colour,
            );
        }
        let halo = Isometry3d::new(
            point(1.),
            Quat::from_rotation_x(std::f32::consts::FRAC_PI_2),
        );
        badges.circle(halo, 0.33, SLATE).resolution(18);
        badges.circle(halo, 0.27, colour).resolution(18);
    }
    for &at in &ledger.bright {
        diamond(&mut badges, &field, tiles(at), true);
    }
    for &at in &ledger.overlap {
        diamond(&mut badges, &field, tiles(at), false);
    }
}

fn on_ground(map: &BattlefieldMap, p: Vec2) -> Vec3 {
    Vec3::new(p.x, ground_height(&map.document, p.x, p.y) + LIFT, p.y)
}

/// A ring that follows the ground, broken into short dashes so it reads as a reach, not a wall.
fn ring(
    gizmos: &mut Gizmos<EstateGizmos>,
    map: &BattlefieldMap,
    centre: Vec2,
    radius: f32,
    colour: Color,
) {
    let steps = 96;
    for i in (0..steps).step_by(2) {
        let a = i as f32 / steps as f32 * TAU;
        let b = (i as f32 + 1.4) / steps as f32 * TAU;
        let p = |t: f32| centre + Vec2::new(t.cos(), t.sin()) * radius;
        let rim = |angle: f32| centre + Vec2::new(angle.cos(), angle.sin()) * (radius + 0.055);
        gizmos.line(
            on_ground(map, rim(a)),
            on_ground(map, rim(b)),
            SLATE.with_alpha(0.72),
        );
        gizmos.line(on_ground(map, p(a)), on_ground(map, p(b)), colour);
    }
}

fn diamond(gizmos: &mut Gizmos<FieldGizmos>, map: &BattlefieldMap, at: Vec2, bright: bool) {
    // World X/Z diamonds project as thin rectangles in this view. Hold
    // the lozenge upright over the crop, with a contrasting centre mark.
    let center = on_ground(map, at) + Vec3::Y * 0.32;
    let x = (Vec3::X - Vec3::Z) * std::f32::consts::FRAC_1_SQRT_2;
    let y = Vec3::Y * 1.25;
    let stamp = |size: f32| [x, y, -x, -y, x].map(|p| center + p * size);
    if bright {
        for radius in [0.36, 0.26, 0.22, 0.18, 0.14, 0.10, 0.06] {
            gizmos.linestrip(stamp(radius), SLATE);
        }
        gizmos.linestrip(stamp(0.31), GOLD);
        // Line lists and strips are submitted separately. Keep the + in
        // the same strip batch and in front of the dark fill on both axes.
        let ink = center + Vec3::splat(0.08);
        for axis in [x, y] {
            gizmos.linestrip([ink - axis * 0.15, ink + axis * 0.15], GOLD);
        }
    } else {
        gizmos.linestrip(stamp(0.23), SLATE);
        gizmos.linestrip(stamp(0.19), Color::srgba(1., 0.97, 0.86, 0.91));
    }
}
