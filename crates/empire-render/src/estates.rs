//! The estate's reach on the ground (TASK-249 segment 4, CIVS §4.1).
//!
//! A selected manor shows how far its estate reaches: a gold ring on the ground at the content's radius,
//! and a small gold diamond on every building of the seat inside it that the estate improves (the farms).
//! Farms outside the ring get nothing, so the player sees at once where the next field should go. The
//! radius, the manor and its beneficiaries come from the civilisation's `Estate` mechanic; a civilisation
//! without one draws nothing.
use std::f32::consts::{FRAC_PI_4, TAU};

use bevy::prelude::*;
use empire_client_core::{BattlefieldMap, HostRuntime};

use super::battlefield::ground_height;
use super::marks::Marks;

const GOLD: Color = Color::srgb(0.902, 0.745, 0.443);
const LIFT: f32 = 0.07;

#[derive(Default, Reflect, GizmoConfigGroup)]
struct EstateGizmos;

pub struct EstatesPlugin;

impl Plugin for EstatesPlugin {
    fn build(&self, app: &mut App) {
        if super::scene() == super::Scene::Battlefield {
            app.init_gizmo_group::<EstateGizmos>().add_systems(Startup, configure).add_systems(Update, draw_estates);
        }
    }
}

fn configure(mut store: ResMut<GizmoConfigStore>) {
    let (config, _) = store.config_mut::<EstateGizmos>();
    config.line.width = 1.8;
    config.depth_bias = -0.0015;
}

fn draw_estates(
    runtime: Option<Res<HostRuntime>>,
    field: Option<Res<BattlefieldMap>>,
    marks: Option<Res<Marks>>,
    time: Res<Time>,
    mut gizmos: Gizmos<EstateGizmos>,
) {
    let (Some(runtime), Some(field), Some(marks)) = (runtime, field, marks) else { return };
    if marks.selected.is_empty() {
        return;
    }
    let sample = runtime.sample_view();
    let Some(estate) = sample.current.local_civilization.as_ref().and_then(|civ| civ.mechanics.as_ref()).and_then(|m| m.estate.as_ref()) else {
        return;
    };
    let Some(view) = sample.current.player_view.as_ref() else { return };
    let tiles = |x: i32, y: i32| Vec2::new(x as f32, y as f32) / 1000.0;
    let radius = estate.radius_tiles as f32;
    // A slow breath, so the reach reads as an influence rather than a wall.
    let alpha = 0.55 + 0.12 * (time.elapsed_secs() * 1.6).sin();
    for manor in view.own_entities.iter().filter(|e| e.def_id == estate.manor_def_id && marks.selected.binary_search(&e.id).is_ok()) {
        let centre = tiles(manor.x, manor.y);
        ring(&mut gizmos, &field, centre, radius, GOLD.with_alpha(alpha));
        for farm in view.own_entities.iter().filter(|e| estate.beneficiary_def_ids.contains(&e.def_id) && e.hp > 0) {
            let at = tiles(farm.x, farm.y);
            if at.distance(centre) <= radius {
                diamond(&mut gizmos, &field, at, GOLD.with_alpha(alpha + 0.2));
            }
        }
    }
}

fn on_ground(map: &BattlefieldMap, p: Vec2) -> Vec3 {
    Vec3::new(p.x, ground_height(&map.document, p.x, p.y) + LIFT, p.y)
}

/// A ring that follows the ground, broken into short dashes so it reads as a reach, not a wall.
fn ring(gizmos: &mut Gizmos<EstateGizmos>, map: &BattlefieldMap, centre: Vec2, radius: f32, colour: Color) {
    let steps = 96;
    for i in (0..steps).step_by(2) {
        let a = i as f32 / steps as f32 * TAU;
        let b = (i as f32 + 1.4) / steps as f32 * TAU;
        let p = |t: f32| centre + Vec2::new(t.cos(), t.sin()) * radius;
        gizmos.line(on_ground(map, p(a)), on_ground(map, p(b)), colour);
    }
}

fn diamond(gizmos: &mut Gizmos<EstateGizmos>, map: &BattlefieldMap, at: Vec2, colour: Color) {
    let points: Vec<Vec3> = (0..=4).map(|k| at + Vec2::from_angle(k as f32 * 2.0 * FRAC_PI_4) * 0.35).map(|p| on_ground(map, p)).collect();
    gizmos.linestrip(points, colour);
}
