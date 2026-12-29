//! Selection, hover and build-placement marks on the battlefield (TASK-242).
//!
//! The marks speak the HUD's viewfinder language: a fine seat-coloured ring under a selected unit, the four
//! corner marks of a viewfinder around a selected building, the same shapes at half strength for hover,
//! and the footprint grid of a building being placed (warm white when legal, red when not). An order
//! just given is acknowledged by a ring closing on its point, or a flash of its target's mark, and
//! anything hurt and in focus wears a thin health bar. A selected building of the player's that has a
//! rally point keeps a pennant. Only a newly issued rally order briefly draws a line to it.
//! `from_input` reads `InputPresentation`. Seat tints and flags share one player-view sample.
//! `EMPIRE_MARKS_DEMO=1` instead marks the local town and its people, for look review without a mouse;
//! `EMPIRE_MARKS_DEMO=rally` selects its buildings too, to show their rally points.
mod arcade;
mod beacon;
pub(crate) mod colours;
mod contact;
mod dispatch;
mod relation;
pub(crate) use relation::Relation;
mod frontier;
mod sightline;
mod orders;
mod triage;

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
    /// Screen time, not simulation ticks: an acknowledgement fades even while paused.
    rally_cue: Option<(Vec2, f32)>,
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
pub(crate) struct PlacementGizmos;

/// Health bars float over everything, like the placement footprint.
#[derive(Default, Reflect, GizmoConfigGroup)]
struct BarGizmos;

pub struct MarksPlugin;

impl Plugin for MarksPlugin {
    fn build(&self, app: &mut App) {
        if super::scene() != super::Scene::Battlefield {
            return;
        }
        super::survey::install(app);
        colours::install(app);
        sightline::install(app);
        app.init_resource::<Marks>()
            .init_resource::<empire_client_core::presentation::MapLocator>()
            .add_systems(Update, beacon::draw.after(empire_client_core::InputPresentationReady))
            .init_gizmo_group::<MarkGizmos>()
            .init_gizmo_group::<contact::Footmarks>()
            .init_gizmo_group::<PlacementGizmos>()
            .init_gizmo_group::<BarGizmos>()
            .add_systems(Startup, configure)
            .add_systems(Update, (draw_marks, dispatch::draw.after(draw_marks),
                draw_bars.after(super::feedback::sink_corpses).after(draw_marks), draw_unpacking));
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
    let (config, _) = store.config_mut::<contact::Footmarks>();
    config.line.width = 1.85;
    config.depth_bias = -0.0015;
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
    reports: Res<crate::regiments::BattleReports>,
    field: Option<Res<BattlefieldMap>>,
    actors: Query<(&ActorMark, &GlobalTransform)>,
    mut gizmos: Gizmos<MarkGizmos>,
) {
    const STEPS: usize = 48;
    let (Some(sample), Some(field)) = (reports.sample.as_ref(), field) else { return };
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

/// Resolve contact for every visible wound. Only then choose the few
/// health bars with room to breathe over the action.
fn draw_bars(
    (marks, time): (Res<Marks>, Res<Time>),
    reports: Res<crate::regiments::BattleReports>,
    (settings, reduced): (Option<Res<empire_client_core::PlayerSettings>>, Res<crate::ReducedEffects>),
    actors: Query<(Entity, &ActorMark, &Transform)>,
    camera: Query<(&GlobalTransform, &Camera, &Projection), With<Camera3d>>,
    (mut bars, mut contacts): (Gizmos<BarGizmos>, Gizmos<MarkGizmos>),
    (mut wounds, mut layout): (Local<EntityHashMap<Impact>>, Local<triage::Layout>),
) {
    let Ok(lens) = camera.single() else { return };
    let cap = relation::Cap::new(lens, settings.is_some_and(|s| s.high_contrast));
    let view = lens.0;
    let right = view.right().as_vec3();
    let now = time.elapsed_secs();
    let sample = &reports.sample;
    layout.begin(lens);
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
        let at = transform.translation + Vec3::Y * (mark.height * 0.67).min(1.06);
        hit.observe(mark.hp, mark.hurt_at, at);
        if mark.unit && !mark.building && !reduced.0 {
            hit.glints(mark.id, now, view, |a, b, c, d| {
                // A moving unit can leave a fleck behind on a newly fogged
                // tile. Clip both ends against the player's current sight.
                if sample.as_ref().and_then(|s| s.current.player_view.as_deref()).is_some_and(|v| {
                    let visible = |p: Vec3| v.is_visible(p.x.floor() as i32, p.z.floor() as i32);
                    visible(a) && visible(b)
                }) {
                    contacts.line_gradient(a, b, c, d);
                }
            });
        }
        let selected = marks.selected.binary_search(&mark.id).is_ok();
        let hover = marks.hovered == Some(mark.id);
        let focused = selected || hover;
        let hp = if marks.demo_hurt && focused { 150 + (mark.id * 211) as i32 % 800 } else { mark.hp };
        if hp >= 1000 || hp <= 0 {
            continue;
        }
        let since = now - hit.last;
        let strength = triage::opacity(hp, since, focused, mark.building);
        if strength <= 0.0 {
            continue;
        }
        let length = if mark.building { (mark.radius * 1.2).clamp(0.7, 2.4) } else { 0.5 };
        let centre = transform.translation + Vec3::Y * (mark.height + 0.2);
        let Ok(screen) = lens.1.world_to_viewport(view, centre) else { continue };
        let pin = hover || (selected && (marks.selected.len() <= 4 || mark.building));
        layout.offer(triage::Bar {
            id: mark.id, centre, length, screen, hp, strength, pin, hover, selected,
            tail: hit.tail(now), building: mark.building,
        });
    }
    for bar in layout.choose() {
        let triage::Bar { id, centre, hp, length, strength, .. } = *bar;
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
        let tail = (bar.tail / 1000.).min(1.);
        let echo = if !marks.demo_hurt && tail - health > 0.006 { tail } else { health };
        let end = a.lerp(b, echo);
        if let Some(sample) = sample.as_ref() {
            let scene = sample.current.as_ref();
            if let Ok(idx) = scene.entities.binary_search_by_key(&id, |e| e.id) {
                Relation::of(scene, scene.entities[idx].owner_id).cap(&mut bars, a, cap, strength);
            }
        }
        bars.line(a, edge, fill.with_alpha(strength));
        if echo > health {
            bars.line(edge, end, Color::srgba(0.98, 0.47, 0.21, 0.94 * strength));
        }
        if echo < 1. {
            bars.line(end, b, Color::srgba(0.06, 0.05, 0.045, 0.6 * strength));
        }
    }
}

pub(crate) fn on_ground(map: &BattlefieldMap, x: f32, z: f32) -> Vec3 {
    let y = super::battlefield::deck_height(&map.document, x, z)
        .unwrap_or_else(|| ground_height(&map.document, x, z));
    Vec3::new(x, y + LIFT, z)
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
        let at = |x: f32, z: f32| on_ground(map, corner.x - sx * arm * x, corner.y - sz * arm * z);
        let faint = colour.with_alpha(0.);
        gizmos.line_gradient(at(1.32, 0.), at(0.75, 0.), faint, colour);
        gizmos.linestrip([at(0.75, 0.), at(0.19, 0.), at(0., 0.19), at(0., 0.75)], colour);
        gizmos.line_gradient(at(0., 0.75), at(0., 1.32), colour, faint);
    }
}

fn draw_marks(
    marks: Res<Marks>,
    field: Option<Res<BattlefieldMap>>,
    time: Res<Time>,
    actors: Query<(&ActorMark, &GlobalTransform, Option<&Plot>)>,
    ((camera, mut rallies, mut exits), mut flags): (contact::RallyView, ResMut<colours::Requests>),
    (mut gizmos, mut placement, mut feet): (Gizmos<MarkGizmos>, Gizmos<PlacementGizmos>, Gizmos<contact::Footmarks>),
    (reports, input, mut frontier): frontier::Preview,
) {
    let Some(field) = field else { return };
    if marks.selected.is_empty() && marks.hovered.is_none() && marks.placement.is_empty() && marks.pings.is_empty() {
        return;
    }
    let scene = reports.sample.as_ref().map(|s| &s.current);
    if let (Some(scene), Some(input)) = (scene, input.as_deref()) {
        frontier.draw(&mut gizmos, &field, scene, input);
    }
    let now = time.elapsed_secs();
    let sample = &reports.sample;
    rallies.clear();
    let camera = camera.single().ok();
    let rim = contact::Rim::new(camera);
    for &(point, target, hostile, given) in &marks.pings {
        if target.is_none() {
            let t = ((now - given) / PING).clamp(0.0, 1.0);
            orders::acknowledge(&mut placement, &field, point, hostile, t, rim);
        }
    }
    for (mark, transform, plot) in &actors {
        if mark.unit && mark.hp <= 0 {
            // A command echo must not put a selection back on a fallen man.
            continue;
        }
        let extent = |pad: f32| {
            let half = plot.filter(|p| p.court()).map_or(Vec2::splat(mark.radius), |p| world_half(p.half, transform));
            half + Vec2::splat(pad)
        };
        let selected = marks.selected.binary_search(&mark.id).is_ok();
        let hovered = marks.hovered == Some(mark.id) && !selected;
        // The target of an order just given flashes its own mark.
        let flash = marks.pings.iter().rev().filter(|p| p.1 == Some(mark.id)).map(|p| (p.2, 1.0 - ((now - p.3) / PING).clamp(0.0, 1.0))).next();
        if let Some((hostile, strength)) = flash.filter(|f| f.1 > 0.0 && !selected) {
            let colour = if hostile { ILLEGAL } else { WARM }.with_alpha(strength);
            let at = transform.translation();
            if mark.building {
                corners(&mut gizmos, &field, at, extent(0.15 + 0.3 * strength), colour);
            } else {
                let ring = Isometry3d::new(on_ground(&field, at.x, at.z), Quat::from_rotation_x(FRAC_PI_2));
                placement.circle(ring, (mark.radius * 1.15).max(0.32) + 0.25 * strength, colour).resolution(32);
            }
            continue;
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
            if selected && let Some(view) = sample {
                contact::collect_flag(&view.current, mark.id, &mut rallies);
            }
        } else if selected && mark.unit {
            let entities = sample.as_ref().map(|v| v.current.entities.as_slice()).unwrap_or_default();
            let owner = entities.binary_search_by_key(&mark.id, |e| e.id).ok().map(|i| entities[i].owner_id);
            let tint = contact::tint(&field, owner, marks.selected.len(), open);
            let radius = (mark.radius * 1.32).max(0.36) * (1.0 + 0.18 * open);
            contact::ring(&mut feet, &mut placement, &field, at.xz(), radius, rim, tint);
        } else {
            let radius = (mark.radius * 1.15).max(0.32) * (1.0 + 0.35 * open);
            let centre = on_ground(&field, at.x, at.z);
            let ring = Isometry3d::new(centre, Quat::from_rotation_x(FRAC_PI_2));
            gizmos.circle(ring, radius, colour).resolution(24);
        }
    }
    if let Some(view) = sample.as_ref().filter(|_| !rallies.is_empty()) {
        for &contact::Rally { from, half, flag, .. } in rallies.iter() {
            let strength = contact::trail(marks.rally_cue, flag, now);
            if strength > 0.0 {
                contact::leader(&mut feet, &field, from, half.max_element(), flag, strength);
            }
            flags.plant(&field, flag, colours::Silk::Rally, 0.69);
            orders::socket(&mut placement, &field, flag, rim);
        }
        exits.draw(&mut placement, &field, &view.current, &rallies, rim);
    }
    arcade::footprints(&mut placement, &field, &marks.placement, scene.map(|s| s.as_ref()), input.as_deref(), rim);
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
    reports: Res<crate::regiments::BattleReports>,
) {
    let now = time.elapsed_secs();
    if reports.reloaded || field.is_some_and(|map| map.is_changed()) {
        // A new sheet can inherit input history. Do not replay the last
        // eight orders from the previous view as fresh movement.
        *last_order = presentation.as_ref().and_then(|p| p.order_echoes().last()).map(|e| e.seq);
        marks.pings.clear();
        marks.rally_cue = None;
        marks.selected_at.clear();
        marks.selected.clear();
        marks.hovered = None;
        marks.placement.clear();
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
        if echo.kind == empire_client_core::OrderEchoKind::Rally {
            marks.rally_cue = Some((echo.point, now));
            continue;
        }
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
