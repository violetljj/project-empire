//! Civilisation mechanics on the battlefield (main agent, after TASK-272/273).
//!
//! The marks speak the same thin-line language as selection and the camp ring (`marks.rs`):
//! - a 霜狼 veteran wears its rank over its head, one to three gold chevrons, with a small lozenge
//!   over a named one; faint at rest, full when selected or hovered;
//! - a unit fresh off a longship stands in a sea-white ring that runs down with its landing rush;
//! - a 赤铁 foundry closes a gold ring as a batch smelts, holds it full when the arms are ready, and
//!   shows a broken red ring that breathes slowly while it waits for ore or charcoal; a rail depot with
//!   no track, no cart or a worked-out mine shows the same red ring;
//! - a captive under escort trails a hemp line over the ground to the temple it is being led to.
//!
//! Everything comes from the local seat's HUD payload (`mechanics`), so only the player's own
//! mechanics are marked.
use std::collections::BTreeMap;
use std::f32::consts::{FRAC_PI_2, TAU};

use bevy::prelude::*;
use empire_client_core::{BattlefieldMap, HostRuntime};
use empire_contracts::generated::{DesktopHudCaptiveStatus, DesktopHudFoundryStatus, DesktopHudRailStatus};

use super::actors::ActorMark;
use super::battlefield::ground_height;
use super::marks::Marks;

const GOLD: Color = Color::srgb(0.894, 0.729, 0.439);
/// The track a progress ring closes over: dark like the health bar's, so it reads on pale ground.
const TRACK: Color = Color::srgba(0.06, 0.05, 0.045, 0.45);
const STOPPED: Color = Color::srgb(0.90, 0.33, 0.25);
const SEA: Color = Color::srgb(0.72, 0.86, 0.90);
const HEMP: Color = Color::srgb(0.80, 0.66, 0.44);
const LIFT: f32 = 0.06;

#[derive(Default, Reflect, GizmoConfigGroup)]
struct MechanicGizmos;

/// A building's state ring floats over everything, like the placement footprint: workshop models
/// stand past their footprint and would otherwise swallow it.
#[derive(Default, Reflect, GizmoConfigGroup)]
struct StatusGizmos;

pub struct MechanicMarksPlugin;

impl Plugin for MechanicMarksPlugin {
    fn build(&self, app: &mut App) {
        if super::scene() != super::Scene::Battlefield {
            return;
        }
        app.init_gizmo_group::<MechanicGizmos>().init_gizmo_group::<StatusGizmos>().add_systems(Startup, configure).add_systems(Update, draw);
    }
}

fn configure(mut store: ResMut<GizmoConfigStore>) {
    let (config, _) = store.config_mut::<MechanicGizmos>();
    config.line.width = 2.0;
    // Like the selection marks: terrain never cuts them, buildings and trees still cover them.
    config.depth_bias = -0.0015;
    let (config, _) = store.config_mut::<StatusGizmos>();
    config.line.width = 2.0;
    config.depth_bias = -1.0;
}

/// A ring round a building clears the yard its model stands in, past the simulation footprint.
fn around(spot: &Spot) -> f32 {
    (spot.radius * 1.5 + 0.6).max(1.8)
}

/// Where an actor stands, its footprint radius and its model height, in tiles.
struct Spot {
    at: Vec3,
    radius: f32,
    height: f32,
}

#[allow(clippy::too_many_arguments)] // one pass over the seat's mechanics touches each of these once
fn draw(
    runtime: Option<Res<HostRuntime>>,
    field: Option<Res<BattlefieldMap>>,
    marks: Option<Res<Marks>>,
    time: Res<Time>,
    // A standing tree (including remembered forest) is never a veteran, workshop,
    // depot, captive or temple. Omit the whole archetype before building the lookup.
    actors: Query<(&ActorMark, &GlobalTransform), Without<super::canopy::soil::Root>>,
    camera: Query<&GlobalTransform, With<Camera3d>>,
    mut gizmos: Gizmos<MechanicGizmos>,
    mut status: Gizmos<StatusGizmos>,
) {
    let (Some(runtime), Some(field)) = (runtime, field) else { return };
    let sample = runtime.sample_view();
    let current = &sample.current;
    let Some(m) = current.mechanics.as_ref() else { return };
    let rules = current.local_civilization.as_ref().and_then(|c| c.mechanics.as_ref());
    let spots: BTreeMap<u32, Spot> = actors
        .iter()
        .map(|(mark, t)| (mark.id, Spot { at: t.translation(), radius: mark.radius, height: mark.height }))
        .collect();
    let now = time.elapsed_secs();
    let focused = |id: u32| marks.as_ref().is_some_and(|k| k.selected.binary_search(&id).is_ok() || k.hovered == Some(id));
    let ground = |x: f32, z: f32| Vec3::new(x, ground_height(&field.document, x, z) + LIFT, z);
    // Rings start on the side facing the camera, so a ring just begun is not behind its building.
    let front = camera.single().map_or(-FRAC_PI_2, |view| {
        let toward = view.back().as_vec3();
        toward.z.atan2(toward.x)
    });
    let arc = |centre: Vec3, radius: f32, from: f32, to: f32| -> Vec<Vec3> {
        let steps = ((to - from) * 56.0).ceil().max(2.0) as usize;
        let point = |t: f32| {
            let angle = front + t * TAU;
            ground(centre.x + radius * angle.cos(), centre.z + radius * angle.sin())
        };
        (0..=steps).map(|i| point(from + (to - from) * i as f32 / steps as f32)).collect()
    };
    let ring = |gizmos: &mut Gizmos<MechanicGizmos>, centre: Vec3, radius: f32, from: f32, to: f32, colour: Color| {
        gizmos.linestrip(arc(centre, radius, from, to), colour);
    };
    let state = |status: &mut Gizmos<StatusGizmos>, centre: Vec3, radius: f32, from: f32, to: f32, colour: Color| {
        status.linestrip(arc(centre, radius, from, to), colour);
    };

    // Veterans: chevrons over the head, facing the camera.
    if let (Some(veterans), Ok(view)) = (m.veterans.as_ref(), camera.single()) {
        let (right, up) = (view.right().as_vec3(), view.up().as_vec3());
        for vet in veterans.iter().filter(|v| v.rank > 0) {
            let Some(spot) = spots.get(&vet.entity_id) else { continue };
            let colour = GOLD.with_alpha(if focused(vet.entity_id) { 1.0 } else { 0.6 });
            let base = spot.at + Vec3::Y * (spot.height + 0.42);
            for i in 0..vet.rank.min(3) {
                let tip = base + up * (0.075 * i as f32);
                gizmos.line(tip - right * 0.1 + up * 0.055, tip, colour);
                gizmos.line(tip, tip + right * 0.1 + up * 0.055, colour);
            }
            if vet.name.is_some() {
                let c = base + up * (0.075 * vet.rank.min(3) as f32 + 0.09);
                let (h, v) = (right * 0.04, up * 0.05);
                gizmos.linestrip([c - v, c + h, c + v, c - h, c - v], colour);
            }
        }
    }

    // Landing rush: the ring runs down from full as the rush wears off.
    let landing = rules.and_then(|r| r.landing_buff.as_ref()).map(|b| b.duration_ticks.max(1));
    for (buff, duration) in m.landing_buffs.iter().flatten().filter_map(|b| landing.map(|d| (b, d))) {
        let Some(spot) = spots.get(&buff.entity_id) else { continue };
        let left = (buff.remaining_ticks as f32 / duration as f32).clamp(0.0, 1.0);
        ring(&mut gizmos, spot.at, spot.radius + 0.28, 0.0, left, SEA.with_alpha(0.85));
    }

    // Foundries and rail depots.
    let breathe = 0.55 + 0.35 * (now * TAU / 2.4).sin();
    let stopped = |status: &mut Gizmos<StatusGizmos>, spot: &Spot| {
        // Four arcs with gaps at the corners: a broken ring, not a selection.
        for k in 0..4 {
            let q = k as f32 / 4.0;
            state(status, spot.at, around(spot), q + 0.03, q + 0.22, STOPPED.with_alpha(breathe));
        }
    };
    if let Some(chain) = m.chain.as_ref() {
        let batch = rules.and_then(|r| r.chain.as_ref()).map_or(1, |c| c.batch_ticks.max(1));
        for foundry in &chain.foundries {
            let Some(spot) = spots.get(&foundry.entity_id) else { continue };
            let radius = around(spot);
            match foundry.status {
                DesktopHudFoundryStatus::WaitingOre | DesktopHudFoundryStatus::WaitingCharcoal => stopped(&mut status, spot),
                DesktopHudFoundryStatus::Ready => state(&mut status, spot.at, radius, 0.0, 1.0, GOLD),
                DesktopHudFoundryStatus::Smelting => {
                    let done = (foundry.progress_ticks as f32 / batch as f32).clamp(0.02, 1.0);
                    state(&mut status, spot.at, radius, 0.0, done, GOLD);
                    state(&mut status, spot.at, radius, done, 1.0, TRACK);
                }
            }
        }
    }
    for rail in m.rails.iter().flatten() {
        let idle = matches!(rail.status, DesktopHudRailStatus::NoTrack | DesktopHudRailStatus::NoCart | DesktopHudRailStatus::Depleted);
        if let Some(spot) = spots.get(&rail.building_id).filter(|_| idle) {
            stopped(&mut status, spot);
        }
    }

    // Captives under escort: a hemp line over the ground to the temple.
    for captive in m.captives.iter().flatten().filter(|c| matches!(c.status, DesktopHudCaptiveStatus::Escorting)) {
        let Some(from) = spots.get(&captive.entity_id) else { continue };
        ring(&mut gizmos, from.at, from.radius + 0.12, 0.0, 1.0, HEMP.with_alpha(0.9));
        let Some(to) = captive.target_entity_id.and_then(|id| spots.get(&id)) else { continue };
        let (a, b) = (from.at.xz(), to.at.xz());
        let length = a.distance(b);
        let (start, end) = (from.radius + 0.3, length - to.radius - 0.4);
        let dir = (b - a) / length.max(0.001);
        // Dashes drift toward the temple, a slow march.
        let (dash, gap) = (0.26, 0.2);
        let mut at = start + (now * 0.6).rem_euclid(dash + gap) - (dash + gap);
        while at < end {
            let (s, e) = (at.max(start), (at + dash).min(end));
            if e > s {
                let (p, q) = (a + dir * s, a + dir * e);
                gizmos.line(ground(p.x, p.y), ground(q.x, q.y), HEMP.with_alpha(0.75));
            }
            at += dash + gap;
        }
    }
}
