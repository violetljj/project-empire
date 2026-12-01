//! Selection, hover and build-placement marks on the battlefield (TASK-242).
//!
//! The marks speak the HUD's viewfinder language: a thin warm-white ring under a selected unit, the four
//! corner marks of a viewfinder around a selected building, the same shapes at half strength for hover,
//! and the footprint grid of a building being placed (warm white when legal, red when not).
//! Render owns only `Marks`; `from_input` fills it from the input module's `InputPresentation`.
//! `EMPIRE_MARKS_DEMO=1` instead marks the local town and its people, for look review without a mouse.
use std::f32::consts::FRAC_PI_2;

use bevy::prelude::*;

use super::actors::ActorMark;
use super::battlefield::ground_height;
use crate::host::BattlefieldMap;

/// What to mark this frame. Selected ids ascend; placement sites are (tile, size, legal).
#[derive(Resource, Default)]
pub struct Marks {
    pub selected: Vec<u32>,
    pub hovered: Option<u32>,
    pub placement: Vec<(IVec2, IVec2, bool)>,
}

#[derive(Default, Reflect, GizmoConfigGroup)]
struct MarkGizmos;

/// The placement footprint draws over trees and roofs: the player must see it while choosing a site.
#[derive(Default, Reflect, GizmoConfigGroup)]
struct PlacementGizmos;

pub struct MarksPlugin;

impl Plugin for MarksPlugin {
    fn build(&self, app: &mut App) {
        if super::scene() != super::Scene::Battlefield {
            return;
        }
        app.init_resource::<Marks>()
            .init_gizmo_group::<MarkGizmos>()
            .init_gizmo_group::<PlacementGizmos>()
            .add_systems(Startup, configure)
            .add_systems(Update, draw_marks);
        if std::env::var("EMPIRE_MARKS_DEMO").is_ok_and(|v| v == "1") {
            app.add_systems(Update, demo_marks.before(draw_marks));
        } else {
            app.add_systems(Update, from_input.after(crate::input::InputPresentationReady).before(draw_marks));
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
    actors: Query<(&ActorMark, &GlobalTransform)>,
    mut gizmos: Gizmos<MarkGizmos>,
    mut placement: Gizmos<PlacementGizmos>,
) {
    let Some(field) = field else { return };
    if marks.selected.is_empty() && marks.hovered.is_none() && marks.placement.is_empty() {
        return;
    }
    for (mark, transform) in &actors {
        let selected = marks.selected.binary_search(&mark.id).is_ok();
        let hovered = marks.hovered == Some(mark.id) && !selected;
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

/// Selection, hover and placement from the input module, copied only when it changed.
fn from_input(presentation: Option<Res<crate::input::InputPresentation>>, mut marks: ResMut<Marks>) {
    let Some(input) = presentation else { return };
    if !input.is_changed() {
        return;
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
fn demo_marks(field: Option<Res<BattlefieldMap>>, actors: Query<&ActorMark>, mut marks: ResMut<Marks>) {
    let Some(field) = field else { return };
    let Some(start) = field.document.player_starts.first() else { return };
    let mut selected: Vec<u32> = actors.iter().filter(|m| m.unit).map(|m| m.id).collect();
    selected.sort_unstable();
    marks.selected = selected;
    marks.hovered = actors.iter().filter(|m| m.building).map(|m| m.id).min();
    let base = IVec2::new(start.tile_x, start.tile_y);
    marks.placement = vec![(base + IVec2::new(4, 3), IVec2::new(2, 2), true), (base + IVec2::new(-6, 3), IVec2::new(2, 2), false)];
}
