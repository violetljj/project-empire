//! Regiments on the battlefield (TASK-249 segment 2, GDD §0.5).
//!
//! A regiment reads as one body, in the same viewfinder language as the other marks:
//! - **Colours**: one field standard on the back of a living, visible bearer, carried in the town breeze.
//! - **Frame**: a selected regiment wears four corner brackets around its members, turned to its facing,
//!   with a small notch on the front edge. Hover shows the same at half strength, red for the enemy.
//! - **Counters made visible** (every visible regiment, own or enemy):
//!   - braced spearmen grow a hedge of short pike ticks along their front;
//!   - a charging regiment pushes chevrons ahead of it;
//!   - a charge stopped on braced pikes bursts red at the front, and its front stays dashed red while blocked.
//! - **Formation preview**: while the player drags a formation line, the line, its facing arrow and the
//!   ground spot of every selected unit are drawn, laid out by the simulation's own drawn-line plan
//!   (`nav::formation::plan_drawn_line_spaced`; regiment spacing and mixed ranks may shift a slot a little).
use std::collections::HashMap;
use std::f32::consts::FRAC_PI_2;

use bevy::camera::primitives::Frustum;
use bevy::prelude::*;
use empire_client_core::{BattlefieldMap, HostRuntime, InputPresentation, InputPresentationReady};
use empire_contracts::generated::{DiplomaticStance, RegimentArchetype, RegimentState, RegimentView, SIM_TPS};

use super::actors::ActorMark;
use super::battlefield::ground_height;
use super::marks::Marks;

mod hoofbeats;
mod projectiles;
mod standards;

const WARM: Color = Color::srgb(0.953, 0.937, 0.902);
const ENEMY: Color = Color::srgb(0.90, 0.33, 0.25);
/// Marks float just above the ground so they never sink into it.
const LIFT: f32 = 0.06;
/// Space between the outermost members and the frame, in tiles.
const PAD: f32 = 0.45;
/// How long the burst of a blocked charge lasts.
const BURST: f32 = 1.2;

#[derive(Default, Reflect, GizmoConfigGroup)]
struct RegimentGizmos;

/// The formation preview draws over trees and roofs, like the building footprint.
#[derive(Default, Reflect, GizmoConfigGroup)]
struct PreviewGizmos;

// A bearer keeps the standard even if the centre shifts; hand it on only when he leaves sight.
struct Cue {
    state: RegimentState,
    stopped_at: Option<f32>,
    bearer: u32,
    present: bool,
}

#[derive(Resource, Default)]
struct Cues {
    companies: HashMap<i32, Cue>,
    standards: HashMap<i32, standards::Order>,
    trails: hoofbeats::Trails,
}

pub struct RegimentsPlugin;

impl Plugin for RegimentsPlugin {
    fn build(&self, app: &mut App) {
        if super::scene() != super::Scene::Battlefield {
            return;
        }
        app.init_resource::<Cues>()
            .init_gizmo_group::<RegimentGizmos>()
            .init_gizmo_group::<PreviewGizmos>()
            .add_systems(Startup, configure)
            .add_systems(Update, (draw_regiments, draw_preview).after(InputPresentationReady).after(super::feedback::sink_corpses))
            .add_systems(Update, (standards::carry, hoofbeats::draw).after(draw_regiments));
    }
}

fn configure(mut store: ResMut<GizmoConfigStore>) {
    let (config, _) = store.config_mut::<RegimentGizmos>();
    config.line.width = 2.0;
    config.depth_bias = -0.0015;
    let (config, _) = store.config_mut::<PreviewGizmos>();
    config.line.width = 2.0;
    config.depth_bias = -1.0;
}

fn on_ground(map: &BattlefieldMap, p: Vec2) -> Vec3 {
    Vec3::new(p.x, ground_height(&map.document, p.x, p.y) + LIFT, p.y)
}

/// The simulation's facing (milli-degrees, 0 along +x, turning toward +z) as a ground direction.
fn facing_dir(milli_deg: i32) -> Vec2 {
    let a = (milli_deg as f32 / 1000.0).to_radians();
    Vec2::new(a.cos(), a.sin())
}

/// A regiment's oriented box: centre, forward and right directions, and half extents (right, forward).
struct Body {
    centre: Vec2,
    forward: Vec2,
    right: Vec2,
    half: Vec2,
}

impl Body {
    fn around(points: &[(Vec2, f32)], forward: Vec2, pad: f32) -> Option<Self> {
        let right = Vec2::new(-forward.y, forward.x);
        let (mut lo, mut hi) = (Vec2::splat(f32::MAX), Vec2::splat(f32::MIN));
        for &(p, radius) in points {
            let local = Vec2::new(p.dot(right), p.dot(forward));
            lo = lo.min(local - radius);
            hi = hi.max(local + radius);
        }
        if points.is_empty() {
            return None;
        }
        let (lo, hi) = (lo - pad, hi + pad);
        let mid = (lo + hi) * 0.5;
        Some(Self { centre: right * mid.x + forward * mid.y, forward, right, half: (hi - lo) * 0.5 })
    }

    /// A point in the box's frame: x along `right`, y along `forward`, both in units of the half extents.
    fn at(&self, x: f32, y: f32) -> Vec2 {
        self.centre + self.right * (x * self.half.x) + self.forward * (y * self.half.y)
    }

    fn front(&self) -> (Vec2, Vec2) {
        (self.at(-1.0, 1.0), self.at(1.0, 1.0))
    }
}

fn segment(gizmos: &mut Gizmos<RegimentGizmos>, map: &BattlefieldMap, a: Vec2, b: Vec2, colour: Color) {
    // Follow the ground in short steps so a long front never sinks into a slope.
    let steps = (a.distance(b) / 0.5).ceil().max(1.0) as usize;
    gizmos.linestrip((0..=steps).map(|i| on_ground(map, a.lerp(b, i as f32 / steps as f32))), colour);
}

fn brackets(gizmos: &mut Gizmos<RegimentGizmos>, map: &BattlefieldMap, body: &Body, colour: Color, notch: bool) {
    let arm = |len: f32, half: f32| (len / half).min(0.45);
    let (ax, ay) = (arm(0.7, body.half.x), arm(0.7, body.half.y));
    for (sx, sy) in [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)] {
        let corner = body.at(sx, sy);
        segment(gizmos, map, corner, body.at(sx * (1.0 - ax), sy), colour);
        segment(gizmos, map, corner, body.at(sx, sy * (1.0 - ay)), colour);
    }
    // The notch: a small chevron out of the front edge, so the facing reads at a glance. A braced
    // regiment's pike teeth already say which way it faces.
    if !notch {
        return;
    }
    let tip = body.at(0.0, 1.0) + body.forward * 0.35;
    segment(gizmos, map, body.at(-0.12_f32.min(0.4 / body.half.x), 1.0), tip, colour);
    segment(gizmos, map, tip, body.at(0.12_f32.min(0.4 / body.half.x), 1.0), colour);
}

/// A broken shield rim at each visible front-rank position. Leave gaps where
/// ranks are missing, rather than drawing a solid barrier across empty ground.
fn hedge(gizmos: &mut Gizmos<RegimentGizmos>, map: &BattlefieldMap, body: &Body, points: &[(Vec2, f32)], colour: Color) {
    for &(p, radius) in points {
        let behind = body.half.y - PAD - (p - body.centre).dot(body.forward) - radius;
        if behind > 0.5 {
            continue;
        }
        let base = p + body.forward * (radius + 0.14);
        let wing = body.right * radius.clamp(0.19, 0.32);
        let tip = base + body.forward * 0.16;
        gizmos.linestrip(
            [base - wing, tip - wing * 0.3, tip + wing * 0.3, base + wing].map(|v| on_ground(map, v)),
            colour,
        );
    }
}

/// Charging: two chevrons running ahead of the front.
fn chevrons(gizmos: &mut Gizmos<RegimentGizmos>, map: &BattlefieldMap, body: &Body, colour: Color, now: f32) {
    let width = body.half.x.min(0.59);
    for k in 0..2 {
        let t = (now * 1.6 + k as f32 * 0.5).fract();
        let ahead = body.at(0.0, 1.0) + body.forward * (0.22 + t * 0.95);
        let fade = colour.with_alpha(colour.alpha() * (1.0 - t * t));
        let back = ahead - body.forward * 0.32;
        segment(gizmos, map, back - body.right * width, ahead, fade);
        segment(gizmos, map, ahead, back + body.right * width, fade);
    }
}

/// A stopped charge: a red burst at the middle of the front, and the front itself dashed red.
fn blocked(gizmos: &mut Gizmos<RegimentGizmos>, map: &BattlefieldMap, body: &Body, since: Option<f32>, now: f32) {
    let (a, b) = body.front();
    let dashes = ((a.distance(b) / 0.3) as usize).max(2);
    for i in (0..dashes).step_by(2) {
        segment(gizmos, map, a.lerp(b, i as f32 / dashes as f32), a.lerp(b, (i + 1) as f32 / dashes as f32), ENEMY);
    }
    let Some(t) = since.map(|s| (now - s) / BURST).filter(|t| (0.0..1.0).contains(t)) else { return };
    let centre = body.at(0.0, 1.0) + body.forward * 0.2;
    let colour = ENEMY.with_alpha(1.0 - t * t);
    for ray in 0..8 {
        let dir = Vec2::from_angle(ray as f32 * FRAC_PI_2 * 0.5 + 0.2);
        let (inner, outer) = (0.15 + t * 0.5, if ray % 2 == 0 { 0.55 } else { 0.35 } + t * 0.6);
        segment(gizmos, map, centre + dir * inner, centre + dir * outer, colour);
    }
}

/// Reuse storage across frames: dense fighting used to allocate two vectors per regiment per frame.
#[derive(Default)]
struct Ranks {
    live: HashMap<u32, (Transform, f32)>,
    points: Vec<(Vec2, f32)>,
}

impl Ranks {
    /// Intersect the current seat's visible roster with loaded, living actors. Retain
    /// the bearer across formation changes, but never estimate a hidden unit's position.
    fn form(&mut self, members: &[i32], old: Option<u32>, centre: Vec2) -> Option<(u32, Transform)> {
        self.points.clear();
        let mut nearest = f32::INFINITY;
        let mut chosen = None;
        for &member in members {
            let id = member as u32;
            let Some(&(at, radius)) = self.live.get(&id) else { continue };
            let pos = at.translation.xz();
            self.points.push((pos, radius));
            let distance = if old == Some(id) { -1. } else { pos.distance_squared(centre) };
            if distance < nearest {
                nearest = distance;
                chosen = Some((id, at));
            }
        }
        chosen
    }
}

fn draw_regiments(
    runtime: Option<Res<HostRuntime>>,
    field: Option<Res<BattlefieldMap>>,
    marks: Res<Marks>,
    actors: Query<(&ActorMark, &Transform)>,
    mut cues: ResMut<Cues>,
    mut ranks: Local<Ranks>,
    (mut gizmos, cameras): (Gizmos<RegimentGizmos>, Query<&Frustum, With<Camera3d>>),
) {
    let Cues { companies, standards, trails } = &mut *cues;
    standards.clear();
    let (Some(runtime), Some(field)) = (runtime, field) else { companies.clear(); trails.clear(); return };
    let sample = runtime.sample_view();
    let view = &sample.current;
    let Some(player) = view.player_view.as_deref() else { companies.clear(); trails.clear(); return };
    // Archers and towers also fire in matches without regiment formations.
    if !view.projectiles.is_empty()
        && let Ok(frustum) = cameras.single()
    {
        projectiles::draw(&mut gizmos, &field, view, sample.alpha, frustum);
    }
    if field.is_changed() || player.regiments.is_empty() {
        companies.clear();
        trails.clear();
    }
    if player.regiments.is_empty() {
        return;
    }
    let now = (sample.previous.tick as f32).lerp(view.tick as f32, sample.alpha) / SIM_TPS as f32;
    ranks.live.clear();
    for (mark, transform) in &actors {
        if mark.unit && mark.hp > 0 {
            ranks.live.insert(mark.id, (*transform, mark.radius));
        }
    }
    for regiment in &player.regiments {
        let old = companies.get(&regiment.id).map(|c| c.bearer);
        let centre = Vec2::new(regiment.center.x as f32, regiment.center.y as f32) / 1000.;
        let Some((bearer, at)) = ranks.form(&regiment.members, old, centre) else { continue };
        let Ok(index) = view.entities.binary_search_by_key(&bearer, |e| e.id) else { continue };
        if matches!(regiment.archetype, RegimentArchetype::HeavyCavalry | RegimentArchetype::LightCavalry) {
            for &member in &regiment.members {
                if let Some((actor, _)) = ranks.live.get(&(member as u32)) {
                    trails.observe(member, actor.translation, now, regiment.state == RegimentState::Charging);
                }
            }
        }
        let owner = view.entities[index].owner_id;
        let cue = companies.entry(regiment.id).or_insert(Cue {
            state: regiment.state, stopped_at: None, bearer, present: true,
        });
        if regiment.state == RegimentState::ChargeBlocked && cue.state != RegimentState::ChargeBlocked {
            cue.stopped_at = Some(now);
        }
        cue.state = regiment.state;
        cue.bearer = bearer;
        cue.present = true;
        if let Some(seat) = field.seats.iter().find(|s| s.player_id == owner) {
            standards.insert(regiment.id, standards::order(regiment.archetype, seat.color_index, at));
        }

        // A foreign owner is not necessarily hostile. Match the two-way stance in the diplomacy window.
        let tint = if owner == player.player_id {
            WARM
        } else if player.other_players.iter().any(|seat| {
            seat.player_id == owner && (seat.our_stance == DiplomaticStance::Enemy || seat.their_stance == DiplomaticStance::Enemy)
        }) {
            ENEMY
        } else if player.allied_player_ids.contains(&owner) {
            Color::srgb(0.47, 0.83, 0.76)
        } else {
            Color::srgb(0.90, 0.78, 0.55)
        };
        draw_one(&mut gizmos, &field, regiment, &ranks.points, &marks, cue.stopped_at, now, tint);
    }
    companies.retain(|_, cue| std::mem::take(&mut cue.present));
    trails.finish_frame(now);
}

#[allow(clippy::too_many_arguments)] // the per-regiment half of draw_regiments
fn draw_one(
    gizmos: &mut Gizmos<RegimentGizmos>,
    field: &BattlefieldMap,
    regiment: &RegimentView,
    points: &[(Vec2, f32)],
    marks: &Marks,
    stopped_at: Option<f32>,
    now: f32,
    tint: Color,
) {
    let forward = facing_dir(regiment.facing);
    let Some(body) = Body::around(points, forward, PAD) else { return };
    let selected = regiment.members.iter().any(|&id| marks.selected.binary_search(&(id as u32)).is_ok());
    let hovered = marks.hovered.is_some_and(|id| regiment.members.contains(&(id as i32)));
    let notch = regiment.state != RegimentState::Braced;
    if selected {
        brackets(gizmos, field, &body, tint, notch);
    } else if hovered {
        brackets(gizmos, field, &body, tint.with_alpha(0.5), notch);
    }
    let strength = if selected || hovered { 0.9 } else { 0.6 };
    match regiment.state {
        RegimentState::Braced => hedge(gizmos, field, &body, points, tint.with_alpha(strength)),
        RegimentState::Charging => chevrons(gizmos, field, &body, tint.with_alpha(strength), now),
        RegimentState::ChargeBlocked => blocked(gizmos, field, &body, stopped_at, now),
        RegimentState::Engaged if selected => {
            let (a, b) = body.front();
            let pulse = 0.45 + 0.3 * (now * 3.0).sin().abs();
            segment(gizmos, field, a, b, tint.with_alpha(pulse));
        }
        _ => {}
    }
}

/// Ground spots of a drawn formation line, as the simulation lays them out: one row along the line, more
/// rows behind it at the same pitch, each row spread evenly between the line's ends.
fn drawn_line_slots(start: Vec2, end: Vec2, count: usize, radius: f32) -> Vec<Vec2> {
    let delta = end - start;
    let length = delta.length();
    if count == 0 || length < 1e-3 {
        return Vec::new();
    }
    let behind = -Vec2::new(-delta.y, delta.x) / length;
    let pitch = 1.0_f32.max(2.0 * radius + 0.3);
    let columns = 1 + (length / pitch) as usize;
    let rows = count.div_ceil(columns);
    let mut slots = Vec::with_capacity(count);
    for row in 0..rows {
        let len = (row + 1) * count / rows - row * count / rows;
        for i in 0..len {
            let along = if len == 1 { 0.5 } else { i as f32 / (len - 1) as f32 };
            slots.push(start + delta * along + behind * (pitch * row as f32));
        }
    }
    slots
}

fn draw_preview(
    presentation: Option<Res<InputPresentation>>,
    field: Option<Res<BattlefieldMap>>,
    actors: Query<&ActorMark>,
    mut gizmos: Gizmos<PreviewGizmos>,
) {
    let (Some(input), Some(field)) = (presentation, field) else { return };
    let Some((start, end)) = input.formation_line() else { return };
    let selected = input.selected_ids();
    let (mut count, mut radius) = (0, 0.0_f32);
    for mark in &actors {
        if mark.unit && selected.binary_search(&mark.id).is_ok() {
            count += 1;
            radius = radius.max(mark.radius);
        }
    }
    let colour = WARM.with_alpha(0.85);
    let steps = (start.distance(end) / 0.5).ceil().max(1.0) as usize;
    gizmos.linestrip((0..=steps).map(|i| on_ground(&field, start.lerp(end, i as f32 / steps as f32))), colour);
    // The facing arrow from the middle of the line.
    let delta = end - start;
    let forward = Vec2::new(-delta.y, delta.x).normalize_or_zero();
    let mid = (start + end) * 0.5;
    let tip = mid + forward * 1.1;
    let side = Vec2::new(-forward.y, forward.x) * 0.3;
    for from in [mid, tip - forward * 0.35 + side, tip - forward * 0.35 - side] {
        gizmos.line(on_ground(&field, from), on_ground(&field, tip), colour);
    }
    let spot = Quat::from_rotation_x(FRAC_PI_2);
    for slot in drawn_line_slots(start, end, count, radius) {
        gizmos.circle(Isometry3d::new(on_ground(&field, slot), spot), radius.max(0.22), WARM.with_alpha(0.6)).resolution(12);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn bearer_only_changes_when_missing_and_cannot_expose_a_hidden_rank() {
        let mut ranks = Ranks::default();
        ranks.live.insert(1, (Transform::from_xyz(3., 0., 2.), 0.2));
        ranks.live.insert(2, (Transform::IDENTITY, 0.2));
        let centre = Vec2::ZERO;
        assert_eq!(ranks.form(&[1, 2, 3], None, centre).unwrap().0, 2);
        assert_eq!(ranks.form(&[1, 2], Some(1), centre).unwrap().0, 1);
        assert_eq!(ranks.form(&[2, 3], Some(1), centre).unwrap().0, 2);
        assert_eq!(ranks.points, vec![(centre, 0.2)]);
        assert!(ranks.form(&[3], Some(2), centre).is_none());
        assert!(ranks.points.is_empty());
    }

    #[test]
    fn drawn_line_rows_sit_behind_the_facing() {
        // A line drawn along +x faces +z (the simulation's left normal of the drag), so rows step to -z.
        let slots = drawn_line_slots(Vec2::ZERO, Vec2::new(2.0, 0.0), 6, 0.3);
        assert_eq!(slots.len(), 6);
        assert_eq!(slots[0], Vec2::ZERO);
        assert_eq!(slots[2], Vec2::new(2.0, 0.0));
        assert!(slots[3..].iter().all(|s| (s.y + 1.0).abs() < 1e-5));
    }

    #[test]
    fn a_body_wraps_its_members_with_padding() {
        let body = Body::around(&[(Vec2::new(-1.0, 0.0), 0.3), (Vec2::new(1.0, 0.0), 0.3)], Vec2::Y, PAD).unwrap();
        assert!((body.half.x - (1.3 + PAD)).abs() < 1e-5);
        assert!((body.at(0.0, 1.0).y - (0.3 + PAD)).abs() < 1e-5);
    }
}
