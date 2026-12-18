//! Selection, hover and build-placement marks on the battlefield (TASK-242).
//!
//! The marks speak the HUD's viewfinder language: a thin warm-white ring under a selected unit, the four
//! corner marks of a viewfinder around a selected building, the same shapes at half strength for hover,
//! and the footprint grid of a building being placed (warm white when legal, red when not). An order
//! just given is acknowledged by a ring closing on its point, or a flash of its target's mark, and
//! anything hurt and in focus wears a thin health bar. A selected building of the player's that has a
//! rally point shows it: a dashed trail over the ground to a small flag, drawn over trees and roofs.
//! Render owns only `Marks`; `from_input` fills it from the input module's `InputPresentation`, and
//! `rallies_from_view` the rally points from the player's view.
//! `EMPIRE_MARKS_DEMO=1` instead marks the local town and its people, for look review without a mouse;
//! `EMPIRE_MARKS_DEMO=rally` selects its buildings too, to show their rally points.
mod arcade;
mod frontier;

use std::f32::consts::{FRAC_PI_2, TAU};

use bevy::ecs::entity::EntityHashMap;
use bevy::prelude::*;

use super::actors::ActorMark;
use super::battlefield::ground_height;
use super::battlefield::settlement::Plot;
use super::feedback::impact::Impact;
use empire_client_core::BattlefieldMap;
use empire_contracts::generated::DesktopCampStatePhase;

/// What to mark this frame. Selected ids ascend; placement sites are (tile, size, legal).
#[derive(Resource, Default)]
pub struct Marks {
    pub selected: Vec<u32>,
    /// When each selected id joined the selection (app seconds), so its mark can settle into place.
    pub selected_at: std::collections::BTreeMap<u32, f32>,
    pub hovered: Option<u32>,
    pub placement: Vec<(IVec2, IVec2, bool)>,
    /// Orders just given, acknowledged on the ground: (point, target, hostile, app seconds given).
    pub pings: Vec<(Vec2, Option<u32>, bool, f32)>,
    /// Rally points of selected buildings: (building centre, its radius, the point), in tiles.
    pub rallies: Vec<(Vec2, f32, Vec2)>,
    /// Look review only: show every focused actor hurt by a different amount.
    pub demo_hurt: bool,
}

/// How long an order's acknowledgement lasts.
const PING: f32 = 0.55;
/// How long a new selection's mark takes to close in from wide, like the order ping's lens.
const SETTLE: f32 = 0.16;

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
            .add_systems(Update, (draw_marks, draw_bars.after(super::feedback::sink_corpses), draw_unpacking))
            .add_systems(Update, rallies_from_view.before(draw_marks));
        if std::env::var("EMPIRE_MARKS_DEMO").is_ok_and(|v| v == "1" || v == "rally") {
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

/// Gold of the HUD's progress rules, and the faint track it closes over.
const CAMP_GOLD: Color = Color::srgb(0.894, 0.729, 0.439);
const CAMP_TRACK: Color = Color::srgba(0.953, 0.937, 0.902, 0.28);

/// A camp coming off its wagon (TASK-249): a thin ring on the ground round the halted cart closes, from
/// the far side clockwise, as the sim counts the unpacking up, so the cart reads as busy rather than stuck.
fn draw_unpacking(
    runtime: Option<Res<empire_client_core::HostRuntime>>,
    field: Option<Res<BattlefieldMap>>,
    actors: Query<(&ActorMark, &GlobalTransform)>,
    mut gizmos: Gizmos<MarkGizmos>,
) {
    const STEPS: usize = 48;
    let (Some(runtime), Some(field)) = (runtime, field) else { return };
    let sample = runtime.sample_view();
    let camps = &sample.current.camps;
    if !camps.values().any(|camp| camp.phase == DesktopCampStatePhase::Unpacking) {
        return;
    }
    for (mark, at) in &actors {
        let Some(camp) = camps.get(&mark.id).filter(|camp| camp.phase == DesktopCampStatePhase::Unpacking) else { continue };
        // Clear of the cart and its ox: the wagon's footprint is far smaller than its model.
        let (centre, radius) = (at.translation(), (mark.radius + 0.45).max(1.6));
        let point = |t: f32| {
            let angle = -FRAC_PI_2 + t * TAU;
            on_ground(&field, centre.x + radius * angle.cos(), centre.z + radius * angle.sin())
        };
        let done = camp.permille.clamp(0, 1000) as f32 / 1000.0;
        // Gold up to the progress, the faint track only beyond it: overlapping strips would fight.
        let lit = ((done * STEPS as f32).ceil() as usize).max(1);
        gizmos.linestrip((0..=lit).map(|i| point((i as f32 / STEPS as f32).min(done))), CAMP_GOLD);
        gizmos.linestrip((lit..=STEPS).map(|i| point((i as f32 / STEPS as f32).max(done))), CAMP_TRACK);
    }
}

/// How long a bar stays up after a hit, and how long it then takes to fade.
const HURT_SHOW: f32 = 3.0;
const HURT_FADE: f32 = 1.0;

/// A thin health bar over anything hurt that is selected, hovered or was just hit. Full health shows
/// nothing; the bar turns amber below half and red below a quarter.
fn draw_bars(
    marks: Res<Marks>,
    time: Res<Time>,
    runtime: Option<Res<empire_client_core::HostRuntime>>,
    actors: Query<(Entity, &ActorMark, &Transform)>,
    camera: Query<&GlobalTransform, With<Camera3d>>,
    (mut bars, mut contacts): (Gizmos<BarGizmos>, Gizmos<MarkGizmos>),
    mut wounds: Local<EntityHashMap<Impact>>,
) {
    let Ok(view) = camera.single() else { return };
    let right = view.right().as_vec3();
    let now = time.elapsed_secs();
    let sample = runtime.as_ref().map(|rt| rt.sample_view());
    wounds.retain(|id, _| actors.contains(*id));
    for (id, mark, transform) in &actors {
        if !mark.unit && !mark.building {
            continue;
        }
        // A remembered building can keep its actor. Never carry the health echo through
        // fog or present a change during its absence as a fresh strike on re-entry.
        if mark.building
            && sample.as_ref().is_some_and(|s| s.current.remembered.binary_search_by_key(&mark.id, |r| r.id).is_ok())
        {
            wounds.remove(&id);
            continue;
        }
        let hit = wounds.entry(id).or_insert_with(|| Impact::initial(mark.hp));
        let at = transform.translation + Vec3::Y * (mark.height * 0.52).min(0.78);
        hit.observe(mark.hp, mark.hurt_at, at);
        if mark.unit && !mark.building {
            hit.glints(mark.id, now, |a, b, c, d| contacts.line_gradient(a, b, c, d));
        }
        let focused = marks.selected.binary_search(&mark.id).is_ok() || marks.hovered == Some(mark.id);
        let hp = if marks.demo_hurt && focused { 150 + (mark.id * 211) as i32 % 800 } else { mark.hp };
        if hp >= 1000 || hp <= 0 {
            continue;
        }
        let since = now - hit.last;
        let strength = if focused { 1.0 } else { 1.0 - ((since - HURT_SHOW) / HURT_FADE).clamp(0.0, 1.0) };
        if strength <= 0.0 {
            continue;
        }
        let length = if mark.building { (mark.radius * 1.2).clamp(0.7, 2.4) } else { 0.5 };
        let centre = transform.translation + Vec3::Y * (mark.height + 0.2);
        let (a, b) = (centre - right * length / 2.0, centre + right * length / 2.0);
        let health = hp as f32 / 1000.0;
        let fill = if health < 0.25 {
            ILLEGAL
        } else if health < 0.5 {
            Color::srgb(0.93, 0.70, 0.36)
        } else {
            WARM
        };
        // At full depth bias the track and fill land on the same depth even
        // with a camera offset. Use adjoining spans so the fill cannot blink out.
        let edge = a.lerp(b, health);
        let tail = (hit.tail(now) / 1000.).min(1.);
        let echo = if !marks.demo_hurt && tail - health > 0.006 { tail } else { health };
        let end = a.lerp(b, echo);
        bars.line(a, edge, fill.with_alpha(strength));
        if echo > health {
            bars.line(edge, end, Color::srgba(0.98, 0.47, 0.21, 0.94 * strength));
        }
        if echo < 1. {
            bars.line(end, b, Color::srgba(0.06, 0.05, 0.045, 0.6 * strength));
        }
    }
}

fn on_ground(map: &BattlefieldMap, x: f32, z: f32) -> Vec3 {
    Vec3::new(x, ground_height(&map.document, x, z) + LIFT, z)
}

/// The actor has the quarter turn; the plot is already in model coordinates.
fn world_half(half: Vec2, at: &GlobalTransform) -> Vec2 {
    if at.affine().matrix3.z_axis.x.abs() > 0.5 { half.yx() } else { half }
}

/// The four corner marks of a viewfinder around the actual foundation.
fn corners(gizmos: &mut Gizmos<MarkGizmos>, map: &BattlefieldMap, centre: Vec3, half: Vec2, colour: Color) {
    let arm = (half.min_element() * 0.38).clamp(0.25, 0.9);
    for (sx, sz) in [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)] {
        let corner = centre.xz() + Vec2::new(sx, sz) * half;
        let along_x = Vec2::new(corner.x - sx * arm, corner.y);
        let along_z = Vec2::new(corner.x, corner.y - sz * arm);
        let c = on_ground(map, corner.x, corner.y);
        gizmos.line(c, on_ground(map, along_x.x, along_x.y), colour);
        gizmos.line(c, on_ground(map, along_z.x, along_z.y), colour);
    }
}

type Exchanges<'w, 's> = Query<'w, 's, (&'static Plot, &'static GlobalTransform), With<super::actors::FittedExchange>>;

fn draw_marks(
    marks: Res<Marks>,
    field: Option<Res<BattlefieldMap>>,
    time: Res<Time>,
    actors: Query<(&ActorMark, &GlobalTransform, Option<&Plot>)>,
    (camera, exchanges): (Query<&GlobalTransform, With<Camera3d>>, Exchanges),
    (mut gizmos, mut placement): (Gizmos<MarkGizmos>, Gizmos<PlacementGizmos>),
    (runtime, input, mut frontier): frontier::Preview,
) {
    let Some(field) = field else { return };
    if marks.selected.is_empty() && marks.hovered.is_none() && marks.placement.is_empty() && marks.pings.is_empty() {
        return;
    }
    if let (Some(host), Some(input)) = (runtime.as_deref(), input.as_deref()) {
        frontier.draw(&mut gizmos, &field, host, input);
    }
    let now = time.elapsed_secs();
    if let Ok(view) = camera.single() {
        for &(from, radius, point) in &marks.rallies {
            rally(&mut placement, &field, from, radius, point, view.right().as_vec3(), now);
        }
    }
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
    for (mark, transform, plot) in &actors {
        let extent = |pad: f32| {
            let half = plot.filter(|p| p.court()).map_or(Vec2::splat(mark.radius), |p| world_half(p.half, transform));
            half + Vec2::splat(pad)
        };
        let selected = marks.selected.binary_search(&mark.id).is_ok();
        let hovered = marks.hovered == Some(mark.id) && !selected;
        // The target of an order just given flashes its own mark.
        let flash = marks.pings.iter().filter(|p| p.1 == Some(mark.id)).map(|p| (p.2, 1.0 - ((now - p.3) / PING).clamp(0.0, 1.0))).next();
        if let Some((hostile, strength)) = flash.filter(|f| f.1 > 0.0) {
            let colour = if hostile { ILLEGAL } else { WARM }.with_alpha(strength);
            let at = transform.translation();
            if mark.building {
                corners(&mut gizmos, &field, at, extent(0.15 + 0.3 * strength), colour);
            } else {
                let ring = Isometry3d::new(on_ground(&field, at.x, at.z), Quat::from_rotation_x(FRAC_PI_2));
                placement.circle(ring, (mark.radius * 1.15).max(0.32) + 0.25 * strength, colour).resolution(32);
            }
        }
        if !selected && !hovered {
            continue;
        }
        // A mark just selected closes in from a little wider and brightens as it lands.
        let fresh = marks.selected_at.get(&mark.id).filter(|_| selected).map_or(1.0, |&at| ((now - at) / SETTLE).clamp(0.0, 1.0));
        let open = (1.0 - fresh).powi(3);
        let colour = if selected { WARM.with_alpha(1.0 - 0.5 * open) } else { WARM.with_alpha(0.45) };
        let at = transform.translation();
        if mark.building {
            corners(&mut gizmos, &field, at, extent(0.15 + 0.4 * open), colour);
        } else {
            let radius = (mark.radius * 1.15).max(0.32) * (1.0 + 0.35 * open);
            let centre = on_ground(&field, at.x, at.z);
            let feet = Isometry3d::new(centre, Quat::from_rotation_x(FRAC_PI_2));
            // Keep a selected traveller locatable beneath a roof, but never
            // advertise unselected units or project a hover through a wall.
            if selected && mark.unit && exchanges.iter().any(|(market, site)| {
                market.through() && (at.xz() - site.translation().xz()).abs().cmple(world_half(market.half, site)).all()
            }) {
                placement.circle(feet, radius, colour).resolution(32);
            } else {
                gizmos.circle(feet, radius, colour).resolution(32);
            }
        }
    }
    arcade::footprints(&mut placement, &field, &marks.placement, runtime.as_deref(), input.as_deref());
}

/// A rally point: a dashed trail over the ground from the building's edge, a small ring where the units
/// gather, and a pennant on a pole, turned to the camera so it always reads as a flag, stirring a little.
fn rally(gizmos: &mut Gizmos<PlacementGizmos>, map: &BattlefieldMap, from: Vec2, radius: f32, point: Vec2, right: Vec3, now: f32) {
    let trail = point - from;
    let length = trail.length();
    let start = radius + 0.5;
    if length > start + 0.4 {
        let dir = trail / length;
        let (dash, gap) = (0.32, 0.22);
        let mut at = start;
        while at < length - 0.3 {
            let end = (at + dash).min(length - 0.3);
            let (a, b) = (from + dir * at, from + dir * end);
            gizmos.line(on_ground(map, a.x, a.y), on_ground(map, b.x, b.y), WARM.with_alpha(0.5));
            at = end + gap;
        }
    }
    let base = on_ground(map, point.x, point.y);
    gizmos.circle(Isometry3d::new(base, Quat::from_rotation_x(FRAC_PI_2)), 0.22, WARM.with_alpha(0.8)).resolution(24);
    let top = base + Vec3::Y * 1.3;
    gizmos.line(base, top, WARM);
    // The pennant: from the pole's top down a third of a tile, out to a tip that rises and falls slowly.
    let drop = Vec3::Y * 0.38;
    let tip = top - drop * 0.5 + right * (0.6 + 0.03 * (now * 1.7).sin()) + Vec3::Y * 0.05 * (now * 2.3).sin();
    for i in 0..=6 {
        let t = i as f32 / 6.0;
        gizmos.line(top - drop * t, tip, WARM.with_alpha(if i == 0 || i == 6 { 1.0 } else { 0.7 }));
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
    let Marks { selected, selected_at, .. } = &mut *marks;
    selected_at.retain(|id, _| selected.binary_search(id).is_ok());
    for &id in selected.iter() {
        selected_at.entry(id).or_insert(now);
    }
    marks.hovered = input.hovered_id();
    marks.placement.clear();
    marks.placement.extend(input.placement_sites().iter().map(|preview| {
        let (tile, size) = (preview.site.tile, preview.site.size);
        (IVec2::new(tile.x, tile.y), IVec2::new(size.x, size.y), preview.issue.is_none())
    }));
}

/// Rally points of the selected buildings, from the local player's view (positions in milli-tiles).
fn rallies_from_view(runtime: Option<Res<empire_client_core::HostRuntime>>, mut marks: ResMut<Marks>) {
    let Some(runtime) = runtime else { return };
    let rallies = if marks.selected.is_empty() {
        Vec::new()
    } else {
        let sample = runtime.sample_view();
        let Some(view) = sample.current.player_view.as_ref() else { return };
        let tiles = |x: i32, y: i32| Vec2::new(x as f32, y as f32) / 1000.0;
        view.own_entities
            .iter()
            .filter(|e| marks.selected.binary_search(&e.id).is_ok())
            .filter_map(|e| {
                let point = e.rally_point.as_ref()?;
                let radius = e.footprint_tiles_x.unwrap_or(1).max(e.footprint_tiles_y.unwrap_or(1)) as f32 / 2.0;
                Some((tiles(e.x, e.y), radius, tiles(point.x, point.y)))
            })
            .collect()
    };
    if marks.rallies != rallies {
        marks.rallies = rallies;
    }
}

/// Look review: select the first seat's units, hover its town centre, preview a legal and a blocked house.
fn demo_marks(field: Option<Res<BattlefieldMap>>, time: Res<Time>, actors: Query<&ActorMark>, mut marks: ResMut<Marks>) {
    let Some(field) = field else { return };
    let Some(start) = field.document.player_starts.first() else { return };
    let mut selected: Vec<u32> = actors.iter().filter(|m| m.unit).map(|m| m.id).collect();
    marks.hovered = actors.iter().filter(|m| m.building).map(|m| m.id).min();
    // With `EMPIRE_MARKS_DEMO=rally` the buildings are selected too, to show their rally points.
    if std::env::var("EMPIRE_MARKS_DEMO").is_ok_and(|v| v == "rally") {
        selected.extend(actors.iter().filter(|m| m.building).map(|m| m.id));
        marks.hovered = None;
    }
    selected.sort_unstable();
    marks.selected = selected;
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

#[test]
fn selection_and_order_flash_follow_the_long_side() {
    let lot = Vec2::new(2., 1.5);
    for turn in 0..4 {
        let yaw = Quat::from_rotation_y(FRAC_PI_2 * turn as f32);
        let at = GlobalTransform::from(Transform::from_rotation(yaw));
        assert_eq!(world_half(lot, &at), if turn % 2 == 0 { lot } else { lot.yx() });
        assert_eq!(world_half(Vec2::splat(1.5), &at), Vec2::splat(1.5));
    }
}
