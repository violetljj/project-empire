//! Regiments on the battlefield (TASK-249 segment 2, GDD §0.5).
//!
//! A regiment reads as one body, in the same viewfinder language as the other marks:
//! - **Colours**: one field standard on the back of a living, visible bearer, carried in the town breeze.
//! - **Frame**: a singly selected regiment wears four corner brackets around its members, turned to its facing,
//!   with a small notch on the front edge. Hover shows the same at half strength, red for the enemy.
//! - **Line and colours**: broken rims follow visible ranks. The simulation, not a
//!   local casualty estimate, commands the flag to waver, withdraw or fall low.
//! - **Contact**: a stopped charge throws steel and soil at the reported contact,
//!   never at an estimated midpoint. A lost sight line kills the echo.
//! - **Formation preview**: while the player drags a formation line, the line, its facing arrow and the
//!   ground spot of every selected unit are drawn, laid out by the simulation's own drawn-line plan
//!   (`nav::formation::plan_drawn_line_spaced`; regiment spacing and mixed ranks may shift a slot a little).
use std::collections::HashMap;


use bevy::camera::primitives::{Frustum, Sphere};
use bevy::prelude::*;
use empire_client_core::{BattlefieldMap, HostRuntime, InputPresentationReady};
use empire_contracts::generated::{RegimentArchetype, RegimentState, RegimentView, SIM_TPS};
use empire_host::{runner::WorldView, runtime::TickEvents};

use super::actors::ActorMark;
use super::battlefield::{deck_height, ground_height};
use super::marks::Marks;
use super::marks::Relation;

mod breach;
pub(crate) mod brocade;
mod equipment;
mod fronts;
mod hoofbeats;
mod impacts;
mod kinetics;
mod preview;
mod projectiles;
mod rally;
mod standards;
mod underpass;

const WARM: Color = Color::srgb(0.953, 0.937, 0.902);
const ENEMY: Color = Color::srgb(0.90, 0.33, 0.25);
/// Marks float just above the ground so they never sink into it.
const LIFT: f32 = 0.06;
/// Space between the outermost members and the frame, in tiles.
const PAD: f32 = 0.45;

#[derive(Default, Reflect, GizmoConfigGroup)]
struct RegimentGizmos;

/// The formation preview draws over trees and roofs, like the building footprint.
#[derive(Default, Reflect, GizmoConfigGroup)]
struct PreviewGizmos;

// A bearer keeps the standard even if the centre shifts; hand it on only when he leaves sight.
struct Cue {
    signal: standards::Signal,
    trail: Option<Vec2>,
    bearer: u32,
    present: bool,
}

#[derive(Resource, Default)]
pub(super) struct Cues {
    companies: HashMap<i32, Cue>,
    standards: HashMap<i32, standards::Order>,
    contacts: Vec<(Vec3, f32)>,
    trails: hoofbeats::Trails,
    muzzles: projectiles::Muzzles,
    impacts: impacts::Impacts,
    breaches: breach::Breaches,
    last: Option<(i32, bool, u32)>,
}

/// The host mailbox is a queue, not a broadcast. Drain once, before Update,
/// preserving *all* reports for other readers in this presentation frame.
#[derive(Resource, Default)]
pub(crate) struct BattleReports {
    pub batches: Vec<TickEvents>,
    // Pin exactly one public pair through Update/PostUpdate. Poses, the
    // visibility mask, ruins and arrow trails must use the same load branch.
    pub sample: Option<empire_host::view::ViewSample>,
    generation: Option<u64>,
    pub reloaded: bool,
}

impl BattleReports {
    fn begin(&mut self, generation: Option<u64>) {
        self.batches.clear();
        self.reloaded = self.generation.is_some() && self.generation != generation;
        self.generation = generation;
    }
}

/// Successful reloads replace the actors even if the map, tick, player
/// and entity IDs are identical. Do not recycle an earlier combat pose.
pub(crate) fn map_or_load_changed(
    field: Option<Res<empire_client_core::BattlefieldMap>>,
    reports: Res<BattleReports>,
) -> bool {
    reports.reloaded || field.is_some_and(|f| f.is_changed())
}

fn read_reports(runtime: Option<Res<HostRuntime>>, mut reports: ResMut<BattleReports>) {
    let Some(runtime) = runtime else {
        reports.begin(None);
        return;
    };
    let (generation, sample) = runtime.sample_with_generation();
    reports.begin(Some(generation));
    reports.sample = Some(sample);
    runtime.drain_events(&mut reports.batches);
    // A load between the snapshot and the event drain may already have
    // switched queues. No stale event belongs to either rendered branch.
    if runtime.load_generation() != generation {
        reports.batches.clear();
    }
}

fn release_sample(mut reports: ResMut<BattleReports>) {
    // The producer recycles published WorldView buffers. Do not pin a
    // retired one through presentation waits or while the window sleeps.
    reports.sample = None;
}

#[test]
fn loading_the_same_tick_resets_once_not_on_every_frame() {
    let mut reports = BattleReports::default();
    for (generation, reset) in [(0, false), (0, false), (1, true), (1, false), (2, true)] {
        reports.begin(Some(generation));
        assert_eq!(reports.reloaded, reset);
    }
}

pub struct RegimentsPlugin;

impl Plugin for RegimentsPlugin {
    fn build(&self, app: &mut App) {
        if super::scene() != super::Scene::Battlefield {
            return;
        }
        bevy::shader::load_shader_library!(app, "regiments/flight.wesl");
        kinetics::install(app);
        app.init_resource::<Cues>()
            .init_resource::<BattleReports>()
            .add_systems(PreUpdate, read_reports)
            .add_systems(Last, release_sample)
            .init_gizmo_group::<RegimentGizmos>()
            .init_gizmo_group::<PreviewGizmos>()
            .add_systems(Startup, configure)
            .add_systems(Update, (draw_regiments, preview::draw).after(InputPresentationReady).after(super::feedback::sink_corpses))
            .add_systems(Update, (standards::carry, hoofbeats::draw, impacts::submit).after(draw_regiments));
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
    let floor = deck_height(&map.document, p.x, p.y)
        .unwrap_or_else(|| ground_height(&map.document, p.x, p.y));
    Vec3::new(p.x, floor + LIFT, p.y)
}

struct Frame<'a> {
    field: &'a BattlefieldMap,
    view: &'a WorldView,
    camera: &'a Frustum,
    eye: Vec3,
    right: Vec3,
    span: f32,
    now: f32,
    reduced: bool,
}

impl Frame<'_> {
    fn visible(&self, p: Vec2) -> bool {
        let tile = p.floor().as_ivec2();
        self.view.player_view.as_deref().is_some_and(|v| v.is_visible(tile.x, tile.y))
    }

    fn in_shot(&self, p: Vec3, radius: f32) -> bool {
        self.camera.intersects_sphere(&Sphere { center: p.into(), radius }, true)
    }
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

impl Cues {
    pub(super) fn carries_colours(&self, company: i32, id: u32) -> bool {
        self.companies.get(&company).is_some_and(|c| c.bearer == id)
    }

    fn forget(&mut self) {
        self.companies.clear();
        self.standards.clear();
        self.contacts.clear();
        self.trails.clear();
        self.muzzles = default();
        self.impacts.clear();
        self.breaches = default();
        self.last = None;
    }
}

/// Reuse storage across frames: dense fighting used to allocate two vectors per regiment per frame.
#[derive(Default)]
struct Ranks {
    live: HashMap<u32, (Transform, f32)>,
    issued: std::collections::HashSet<u32>,
    points: Vec<(Vec2, f32)>,
    streets: underpass::Streets,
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

type BattleLens<'w, 's> =
    Query<'w, 's, (&'static Frustum, &'static GlobalTransform, &'static Projection), With<Camera3d>>;

fn draw_regiments(
    (runtime, field): (Option<Res<HostRuntime>>, Option<Res<BattlefieldMap>>),
    (marks, reports, reduced): (Res<Marks>, Res<BattleReports>, Res<crate::ReducedEffects>),
    actors: Query<(&ActorMark, &Transform, Option<&super::battlefield::settlement::Plot>)>,
    (poses, fittings): (crate::actors::UnitPoses, equipment::Fittings),
    mut cues: ResMut<Cues>,
    mut ranks: Local<Ranks>,
    (mut gizmos, mut warnings, cameras): (
        Gizmos<RegimentGizmos>, Gizmos<PreviewGizmos>, BattleLens,
    ),
) {
    let (Some(runtime), Some(field), Ok((camera, pose, projection)), Some(sample)) =
        (runtime, field, cameras.single(), reports.sample.as_ref()) else {
        cues.forget();
        return;
    };
    let view = &sample.current;
    let Some(player) = view.player_view.as_deref() else {
        cues.forget();
        return;
    };
    let now = (sample.previous.tick as f32).lerp(view.tick as f32, sample.alpha) / SIM_TPS as f32;
    let height = match projection {
        Projection::Orthographic(lens) => lens.area.height(),
        _ => 16.,
    };
    let frame = Frame {
        field: &field, view, camera, now, reduced: reduced.0,
        eye: *pose.back(), right: *pose.right(), span: height,
    };
    let viewer = (player.player_id, view.observing, view.tick);
    let reset = reports.reloaded || field.is_changed() || runtime.is_added() || cues.last.is_none_or(|(seat, watching, tick)| {
        seat != viewer.0 || watching != viewer.1 || view.tick < tick || view.tick - tick > SIM_TPS
    });
    if reset {
        cues.forget();
    }
    let new_tick = cues.last.replace(viewer).is_some_and(|last| view.tick != last.2);
    let Cues { companies, standards, contacts, trails, muzzles, impacts, breaches, .. } = &mut *cues;
    standards.clear();
    // Arrows and the brief glints on blades share a depth-tested stream.
    // Archers and towers also fire in matches without regiment formations.
    muzzles.observe(view, &poses, &actors, &fittings);
    if !view.projectiles.is_empty() {
        projectiles::draw(impacts, &frame, sample.alpha, muzzles);
    }
    if !reset {
        let previous = new_tick.then_some(sample.previous.as_ref());
        impacts.advance(&frame, &reports.batches, previous, |unit| {
            let (root, bake) = poses.unit(unit)?;
            let (_, at, _) = actors.get(root).ok()?;
            Some((bake.hull.as_deref()?, fittings.deck(root, *at).0))
        });
        breaches.draw(&mut warnings, &frame, &reports.batches);
    }
    // Include free units as well as formed ranks. Contact shadows never
    // persist a frame after a death, sight change, or boarding a ship.
    contacts.clear();
    let formed = !player.regiments.is_empty();
    ranks.live.clear();
    ranks.issued.clear();
    ranks.streets.clear();
    for (mark, transform, plot) in &actors {
        if mark.unit && mark.hp > 0 {
            let at = transform.translation;
            if frame.in_shot(at, 0.56) && frame.visible(at.xz())
                && super::battlefield::water_surface(&field.document, at.x, at.z).is_none()
            {
                contacts.push((at, (mark.radius * 1.25).clamp(0.19, 0.48)));
            }
            if formed {
                if mark.issued { ranks.issued.insert(mark.id); }
                ranks.live.insert(mark.id, (*transform, mark.radius));
            }
        } else if formed && plot.is_some_and(|p| p.through()) {
            ranks.streets.mark(transform);
        }
    }
    if !formed {
        companies.clear();
        trails.clear();
        return;
    }
    let standard_scale = match projection {
        Projection::Orthographic(lens) => standards::scale(lens.area.height()),
        _ => 1.,
    };
    let mut priority = rally::Priority::default();
    for regiment in &player.regiments {
        let old = companies.get(&regiment.id).map(|c| c.bearer);
        let centre = Vec2::new(regiment.center.x as f32, regiment.center.y as f32) / 1000.;
        let Some((bearer, at)) = ranks.form(&regiment.members, old, centre) else { continue };
        let Ok(index) = view.entities.binary_search_by_key(&bearer, |e| e.id) else { continue };
        if matches!(regiment.archetype, RegimentArchetype::HeavyCavalry | RegimentArchetype::LightCavalry) {
            for &member in &regiment.members {
                if let Some((actor, _)) = ranks.live.get(&(member as u32))
                    && frame.in_shot(actor.translation, 2.2)
                {
                    trails.observe(member, actor.translation, now, regiment.state == RegimentState::Charging);
                }
            }
        }
        let owner = view.entities[index].owner_id;
        if owner == player.player_id && !view.observing && frame.in_shot(at.translation, 0.6)
            && let Some(&cue) = view.withdrawal.get(&regiment.id)
        {
            let selected = regiment.members.iter().any(|&id| marks.selected.binary_search(&(id as u32)).is_ok());
            priority.consider(regiment.id, at.translation.xz(), selected, cue);
        }
        let cue = companies.entry(regiment.id).or_insert_with(|| Cue {
            signal: standards::Signal::new(regiment.state, now),
            trail: None,
            bearer,
            present: true,
        });
        cue.bearer = bearer;
        cue.present = true;
        if let Some(seat) = field.seats.iter().find(|s| s.player_id == owner) {
            let forward = facing_dir(view.entities[index].facing_milli_deg);
            let raised = cue.signal.raise(regiment.state, forward, now, frame.reduced);
            let rotation = ranks.streets.lower(at.translation.xz(), forward, raised, &mut cue.trail);
            // Keep signalling so a missing kit can take over immediately,
            // but never grow a second pole through an authored bearer.
            if !ranks.issued.contains(&bearer) {
                let grip = poses.root(bearer).map(|root| fittings.read(root)).unwrap_or_default();
                let foot = grip.socket(regiment.archetype, at);
                let mut colour = standards::order(regiment.archetype, owner, seat.color_index, foot, rotation, standard_scale);
                cue.signal.follow(bearer, at.translation.xz(), now, frame.reduced, &mut colour);
                standards.insert(regiment.id, colour);
            }
        }

        let tint = match Relation::of(view, owner) {
            Relation::Own => WARM,
            Relation::Hostile => ENEMY,
            Relation::Allied => Color::srgb(0.47, 0.83, 0.76),
            Relation::Neutral => Color::srgb(0.90, 0.78, 0.55),
        };
        draw_one(&mut gizmos, &frame, regiment, &ranks, &marks, at, tint);
    }
    priority.draw(&mut warnings, &frame);
    companies.retain(|_, cue| std::mem::take(&mut cue.present));
    trails.finish_frame(now);
    trails.clip(&frame);
}

fn draw_one(
    gizmos: &mut Gizmos<RegimentGizmos>,
    frame: &Frame,
    regiment: &RegimentView,
    ranks: &Ranks,
    marks: &Marks,
    bearer: Transform,
    tint: Color,
) {
    let Some(body) = Body::around(&ranks.points, facing_dir(regiment.facing), PAD) else { return };
    let centre = Vec3::new(body.centre.x, bearer.translation.y, body.centre.y);
    if !frame.in_shot(centre, body.half.length() + 2.) {
        return;
    }
    let selected = regiment.members.iter().any(|&id| marks.selected.binary_search(&(id as u32)).is_ok());
    let hovered = marks.hovered.is_some_and(|id| regiment.members.contains(&(id as i32)));
    let notch = !matches!(regiment.state, RegimentState::Braced | RegimentState::Routing)
        && !frame.view.withdrawal.contains_key(&regiment.id);
    // Overlapping company boxes read like a dashed route through the town.
    // In a mass selection retain the bracket only on the inspected company.
    let one = selected && marks.selected.len() <= regiment.members.len()
        && marks.selected.iter().all(|&id| regiment.members.contains(&(id as i32)));
    if one || hovered {
        brackets(gizmos, frame.field, &body, tint.with_alpha(if one { 0.68 } else { 0.48 }), notch);
    }
    let strength = if selected || hovered { 0.92 } else { 0.67 };
    fronts::draw(gizmos, frame, regiment, ranks, &body, bearer, tint.with_alpha(strength));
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
        let slots = preview::drawn_line_slots(Vec2::ZERO, Vec2::new(2.0, 0.0), 6, 0.3);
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
