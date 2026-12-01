//! Selection, hover and build-placement marks on the battlefield (TASK-242).
//!
//! The marks speak the HUD's viewfinder language: a thin warm-white ring under a selected unit, the four
//! corner marks of a viewfinder around a selected building, the same shapes at half strength for hover,
//! and the footprint grid of a building being placed (warm white when legal, red when not). An order
//! just given is acknowledged by a ring closing on its point, or a flash of its target's mark, and
//! anything hurt and in focus wears a thin health bar.
//! Render owns only `Marks`; `from_input` fills it from the input module's `InputPresentation`.
//! `EMPIRE_MARKS_DEMO=1` instead marks the local town and its people, for look review without a mouse.
use std::f32::consts::FRAC_PI_2;

use bevy::prelude::*;

use super::actors::ActorMark;
use super::battlefield::ground_height;
use empire_client_core::BattlefieldMap;

/// What to mark this frame. Selected ids ascend; placement sites are (tile, size, legal).
#[derive(Resource, Default)]
pub struct Marks {
    pub selected: Vec<u32>,
    pub hovered: Option<u32>,
    pub placement: Vec<(IVec2, IVec2, bool)>,
    /// Orders just given, acknowledged on the ground: (point, target, hostile, app seconds given).
    pub pings: Vec<(Vec2, Option<u32>, bool, f32)>,
    /// Look review only: show every focused actor hurt by a different amount.
    pub demo_hurt: bool,
}

/// How long an order's acknowledgement lasts.
const PING: f32 = 0.55;

#[derive(Default, Reflect, GizmoConfigGroup)]
struct MarkGizmos;

/// The placement footprint draws over trees and roofs: the player must see it while choosing a site.
#[derive(Default, Reflect, GizmoConfigGroup)]
struct PlacementGizmos;

/// Health bars float over everything, like the placement footprint.
#[derive(Default, Reflect, GizmoConfigGroup)]
struct BarGizmos;

pub struct MarksPlugin;

impl Plugin for MarksPlugin {
    fn build(&self, app: &mut App) {
        if super::scene() != super::Scene::Battlefield {
            return;
        }
        app.init_resource::<Marks>()
            .init_gizmo_group::<MarkGizmos>()
            .init_gizmo_group::<PlacementGizmos>()
            .init_gizmo_group::<BarGizmos>()
            .add_systems(Startup, configure)
            .add_systems(Update, (draw_marks, draw_bars));
        if std::env::var("EMPIRE_MARKS_DEMO").is_ok_and(|v| v == "1") {
            app.add_systems(Update, demo_marks.before(draw_marks));
        } else {
            app.add_systems(Update, from_input.after(empire_client_core::InputPresentationReady).before(draw_marks));
        }
    }
}

const WARM: Color = Color::srgb(0.953, 0.937, 0.902);
const ILLEGAL: Color = Color::srgb(0.90, 0.33, 0.25);
/// Marks float just above the ground so they never sink into it.
const LIFT: f32 = 0.06;

fn configure(mut store: ResMut<GizmoConfigStore>) {
    let (config, _) = store.config_mut::<MarkGizmos>();
    config.line.width = 2.0;
    // A hair toward the camera: terrain never cuts the marks, buildings and trees still cover them.
    config.depth_bias = -0.0015;
    let (config, _) = store.config_mut::<PlacementGizmos>();
    config.line.width = 2.0;
    config.depth_bias = -1.0;
    let (config, _) = store.config_mut::<BarGizmos>();
    config.line.width = 3.0;
    config.depth_bias = -1.0;
}

/// How long a bar stays up after a hit, and how long it then takes to fade.
const HURT_SHOW: f32 = 3.0;
const HURT_FADE: f32 = 1.0;

/// A thin health bar over anything hurt that is selected, hovered or was just hit. Full health shows
/// nothing; the bar turns amber below half and red below a quarter.
fn draw_bars(
    marks: Res<Marks>,
    time: Res<Time>,
    actors: Query<(&ActorMark, &GlobalTransform)>,
    camera: Query<&GlobalTransform, With<Camera3d>>,
    mut bars: Gizmos<BarGizmos>,
) {
    let Ok(view) = camera.single() else { return };
    let (right, toward) = (view.right().as_vec3(), view.back().as_vec3());
    let now = time.elapsed_secs();
    for (mark, transform) in &actors {
        let focused = marks.selected.binary_search(&mark.id).is_ok() || marks.hovered == Some(mark.id);
        let hp = if marks.demo_hurt && focused { 150 + (mark.id * 211) as i32 % 800 } else { mark.hp };
        if hp >= 1000 || hp <= 0 {
            continue;
        }
        let since = now - mark.hurt_at;
        let strength = if focused { 1.0 } else { 1.0 - ((since - HURT_SHOW) / HURT_FADE).clamp(0.0, 1.0) };
        if strength <= 0.0 {
            continue;
        }
        let length = if mark.building { (mark.radius * 1.2).clamp(0.7, 2.4) } else { 0.5 };
        let centre = transform.translation() + Vec3::Y * (mark.height + 0.2);
        let (a, b) = (centre - right * length / 2.0, centre + right * length / 2.0);
        let health = hp as f32 / 1000.0;
        let fill = if health < 0.25 {
            ILLEGAL
        } else if health < 0.5 {
            Color::srgb(0.93, 0.70, 0.36)
        } else {
            WARM
        };
        bars.line(a, b, Color::srgba(0.06, 0.05, 0.045, 0.6 * strength));
        // A hair toward the camera so the fill never fights the track.
        let lift = toward * 0.01;
        bars.line(a + lift, a.lerp(b, health) + lift, fill.with_alpha(strength));
    }
}

fn on_ground(map: &BattlefieldMap, x: f32, z: f32) -> Vec3 {
    Vec3::new(x, ground_height(&map.document, x, z) + LIFT, z)
}

/// The four corner marks of a viewfinder around a square footprint.
fn corners(gizmos: &mut Gizmos<MarkGizmos>, map: &BattlefieldMap, centre: Vec3, half: f32, colour: Color) {
    let arm = (half * 0.38).clamp(0.25, 0.9);
    for (sx, sz) in [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)] {
        let corner = Vec2::new(centre.x + sx * half, centre.z + sz * half);
        let along_x = Vec2::new(corner.x - sx * arm, corner.y);
        let along_z = Vec2::new(corner.x, corner.y - sz * arm);
        let c = on_ground(map, corner.x, corner.y);
        gizmos.line(c, on_ground(map, along_x.x, along_x.y), colour);
        gizmos.line(c, on_ground(map, along_z.x, along_z.y), colour);
    }
}

fn draw_marks(
    marks: Res<Marks>,
    field: Option<Res<BattlefieldMap>>,
    time: Res<Time>,
    actors: Query<(&ActorMark, &GlobalTransform)>,
    mut gizmos: Gizmos<MarkGizmos>,
    mut placement: Gizmos<PlacementGizmos>,
) {
    let Some(field) = field else { return };
    if marks.selected.is_empty() && marks.hovered.is_none() && marks.placement.is_empty() && marks.pings.is_empty() {
        return;
    }
    let now = time.elapsed_secs();
    // An order focuses like a lens: a ring closes on the point and fades (red for an attack).
    for &(point, target, hostile, given) in &marks.pings {
        let t = ((now - given) / PING).clamp(0.0, 1.0);
        let ease = 1.0 - (1.0 - t) * (1.0 - t);
        let colour = if hostile { ILLEGAL } else { WARM }.with_alpha(1.0 - t * t);
        if target.is_none() {
            let centre = on_ground(&field, point.x, point.y);
            let ring = Isometry3d::new(centre, Quat::from_rotation_x(FRAC_PI_2));
            placement.circle(ring, 0.75 - 0.45 * ease, colour).resolution(32);
            placement.circle(ring, 0.12, colour.with_alpha((1.0 - t) * 0.8)).resolution(12);
        }
    }
    for (mark, transform) in &actors {
        let selected = marks.selected.binary_search(&mark.id).is_ok();
        let hovered = marks.hovered == Some(mark.id) && !selected;
        // The target of an order just given flashes its own mark.
        let flash = marks.pings.iter().filter(|p| p.1 == Some(mark.id)).map(|p| (p.2, 1.0 - ((now - p.3) / PING).clamp(0.0, 1.0))).next();
        if let Some((hostile, strength)) = flash.filter(|f| f.1 > 0.0) {
            let colour = if hostile { ILLEGAL } else { WARM }.with_alpha(strength);
            let at = transform.translation();
            if mark.building {
                corners(&mut gizmos, &field, at, mark.radius + 0.15 + 0.3 * strength, colour);
            } else {
                let ring = Isometry3d::new(on_ground(&field, at.x, at.z), Quat::from_rotation_x(FRAC_PI_2));
                placement.circle(ring, (mark.radius * 1.15).max(0.32) + 0.25 * strength, colour).resolution(32);
            }
        }
        if !selected && !hovered {
            continue;
        }
        let colour = if selected { WARM } else { WARM.with_alpha(0.45) };
        let at = transform.translation();
        if mark.building {
            corners(&mut gizmos, &field, at, mark.radius + 0.15, colour);
        } else {
            let radius = (mark.radius * 1.15).max(0.32);
            let centre = on_ground(&field, at.x, at.z);
            gizmos.circle(Isometry3d::new(centre, Quat::from_rotation_x(FRAC_PI_2)), radius, colour).resolution(32);
        }
    }
    for &(tile, size, legal) in &marks.placement {
        let colour = if legal { WARM.with_alpha(0.85) } else { ILLEGAL };
        let (x0, z0) = (tile.x as f32, tile.y as f32);
        let (x1, z1) = (x0 + size.x as f32, z0 + size.y as f32);
        // Outline, then the inner cell lines faintly, so the footprint reads as tiles.
        for (a, b) in [((x0, z0), (x1, z0)), ((x1, z0), (x1, z1)), ((x1, z1), (x0, z1)), ((x0, z1), (x0, z0))] {
            edge(&mut placement, &field, a, b, colour);
        }
        let faint = colour.with_alpha(0.3);
        for i in 1..size.x {
            edge(&mut placement, &field, (x0 + i as f32, z0), (x0 + i as f32, z1), faint);
        }
        for j in 1..size.y {
            edge(&mut placement, &field, (x0, z0 + j as f32), (x1, z0 + j as f32), faint);
        }
    }
}

/// A straight edge laid over the ground in short steps, so it follows slopes instead of cutting through them.
fn edge(gizmos: &mut Gizmos<PlacementGizmos>, map: &BattlefieldMap, a: (f32, f32), b: (f32, f32), colour: Color) {
    let steps = ((b.0 - a.0).abs() + (b.1 - a.1).abs()).ceil().max(1.0) as usize * 2;
    let points = (0..=steps).map(|i| {
        let t = i as f32 / steps as f32;
        on_ground(map, a.0 + (b.0 - a.0) * t, a.1 + (b.1 - a.1) * t)
    });
    gizmos.linestrip(points, colour);
}

/// Selection, hover, placement and new orders from the input module, copied only when it changed.
fn from_input(
    field: Option<Res<BattlefieldMap>>,
    presentation: Option<Res<empire_client_core::InputPresentation>>,
    time: Res<Time>,
    mut marks: ResMut<Marks>,
    mut last_order: Local<Option<u32>>,
) {
    let now = time.elapsed_secs();
    if field.is_some_and(|map| map.is_changed()) {
        *last_order = None;
        marks.pings.clear();
    }
    marks.pings.retain(|ping| now - ping.3 < PING);
    let Some(input) = presentation else { return };
    if !input.is_changed() {
        return;
    }
    for echo in input.order_echoes() {
        if last_order.is_some_and(|seen| echo.seq <= seen) {
            continue;
        }
        *last_order = Some(echo.seq);
        let hostile = echo.kind == empire_client_core::OrderEchoKind::Attack;
        marks.pings.push((echo.point, echo.target, hostile, now));
    }
    marks.selected.clear();
    marks.selected.extend_from_slice(input.selected_ids());
    marks.hovered = input.hovered_id();
    marks.placement.clear();
    marks.placement.extend(input.placement_sites().iter().map(|preview| {
        let (tile, size) = (preview.site.tile, preview.site.size);
        (IVec2::new(tile.x, tile.y), IVec2::new(size.x, size.y), preview.issue.is_none())
    }));
}

/// Look review: select the first seat's units, hover its town centre, preview a legal and a blocked house.
fn demo_marks(field: Option<Res<BattlefieldMap>>, time: Res<Time>, actors: Query<&ActorMark>, mut marks: ResMut<Marks>) {
    let Some(field) = field else { return };
    let Some(start) = field.document.player_starts.first() else { return };
    let mut selected: Vec<u32> = actors.iter().filter(|m| m.unit).map(|m| m.id).collect();
    selected.sort_unstable();
    marks.selected = selected;
    marks.hovered = actors.iter().filter(|m| m.building).map(|m| m.id).min();
    marks.demo_hurt = true;
    let base = IVec2::new(start.tile_x, start.tile_y);
    marks.placement = vec![(base + IVec2::new(4, 3), IVec2::new(2, 2), true), (base + IVec2::new(-6, 3), IVec2::new(2, 2), false)];
    // Orders held mid-acknowledgement so a still shows them: a move, an attack on open ground, and the
    // hovered building flashing as a target.
    let now = time.elapsed_secs();
    let ground = Vec2::new(start.tile_x as f32 + 0.5, start.tile_y as f32 - 3.5);
    let hovered = marks.hovered;
    marks.pings = vec![
        (ground, None, false, now - PING * 0.3),
        (ground + Vec2::new(-2.5, 1.0), None, true, now - PING * 0.3),
        (ground, hovered, false, now - PING * 0.3),
    ];
}
