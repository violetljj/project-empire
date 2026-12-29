//! Live actors (TASK-242): every entity the host's world view publishes, drawn with the v2 assets.
//!
//! Each frame the previous and current views are interpolated by the host's alpha. Units are VAT
//! instances playing the clip for their simulation activity; buildings, trees and resource points are
//! glTF scenes placed once. Construction, carried loads and the fallen are shown by `feedback.rs`.
//! Buildings and resources out of sight stay as last seen (the host's `remembered` list) and the fog
//! dims them; anything in neither list is removed, except units that died, which lie a while.
use std::collections::BTreeMap;
use std::iter::Peekable;
use std::sync::Arc;

use bevy::ecs::system::SystemParam;
use bevy::prelude::*;
use bevy::world_serialization::WorldAssetRoot;

use super::afloat;
use super::traffic::{self, BundleMotion};
use super::battlefield::ground_height;
use super::battlefield::settlement::Plot;
use super::canopy::{self, Canopy, CanopyInterior};
use super::houses;
use super::state_models;
use super::placeholder::{self, PlaceholderKit};
use super::feedback::{self, Construction, FeedbackKit};
use super::lab::{asset_root, Team, TEAM_COLOURS};
use super::vat::{self, VatBake, VatUnitKind};
use empire_host::runner::{ActorLook, EntityView, RememberedView};
use empire_client_core::BattlefieldMap;
use empire_contracts::generated::{DesktopCampStatePhase, DesktopEntityActivity, RegimentState};

mod colours;
mod epoch;
mod ford;
mod identity;
mod library;
mod models;
mod motion;
mod poses;
mod remembered;
mod scenery;
mod spawn;
mod update;
mod wardrobe;

use library::{KindState, UnitLibrary, actors_kind, load_unit_kinds, unit_look};
use models::{Look, Looks, look_key};
pub(crate) use poses::UnitPoses;
use remembered::Built;

pub(crate) const ARCADE: &str = "models/v2/v2_market_west_europe_arcade.glb";

/// Marks only a resolved 3D shop with built-in stalls; missing models retain
/// their original fallback. An old patina arcade has different sockets.
#[derive(Component)]
pub(crate) struct FittedExchange;

pub struct ActorsPlugin;

impl Plugin for ActorsPlugin {
    fn build(&self, app: &mut App) {
        if super::scene() == super::Scene::Battlefield {
            ford::install(app);
            app.add_systems(Update, afloat::rock_lighters);
            app.add_message::<ResourceChange>()
                .init_resource::<Actors>()
                .init_resource::<UnitLibrary>()
                .add_systems(Startup, (feedback::make_kit, placeholder::make_kit, afloat::make_kit))
                .add_systems(
                    Update,
                    (
                        reset_map_actors.run_if(crate::regiments::map_or_load_changed),
                        canopy::rebuild.run_if(crate::regiments::map_or_load_changed),
                        load_unit_kinds,
                        sync_actors,
                        traffic::travel,
                        traffic::road_dust,
                        afloat::float_hulls,
                        afloat::draw_wakes,
                        canopy::shade_interior,
                        houses::retier,
                        houses::advance_halls,
                        state_models::restate,
                        feedback::measure_buildings,
                        feedback::raise_buildings,
                        feedback::sink_corpses,
                    )
                        .chain(),
                );
        }
    }
}

// Simulation IDs start again at one when the host replaces a match. Scene hierarchies include
// buildings, their scaffolds, and corpses that already left the live actor index.
fn reset_map_actors(mut commands: Commands, mut actors: ResMut<Actors>, roots: Query<Entity, With<Actor>>) {
    for entity in &roots {
        commands.entity(entity).despawn();
    }
    *actors = Actors { reclaim: true, ..default() };
}

struct Instance {
    root: Entity,
    /// The model and owner used at spawn, plus any pending first-sighting check.
    built: Built,
    colours: Option<&'static str>,
    /// Set only after observing a non-unit without a construction component.
    settled_hp: Option<i32>,
}

#[derive(Resource, Default)]
struct Actors {
    reclaim: bool,
    by_id: BTreeMap<u32, Instance>,
    epoch: epoch::Epoch,
    // The host shares the same slice until a remembered actor changes.
    // Keep only the smaller live roster to reconcile it against on stable frames.
    last_memory: Option<Arc<[RememberedView]>>,
    pending_memory: Vec<usize>,
    live_roster: Vec<u32>,
    looks: Looks,
    missing: std::collections::BTreeSet<String>,
    first_seen: std::collections::BTreeSet<String>,
    /// Footprint radius per model, learned from live entities, for remembered ones (which carry none).
    radius: BTreeMap<u32, i32>,
}

/// A building or resource remembered in fog, as a still entity at its last observed state.
fn remembered_entity(r: &RememberedView, radius: &BTreeMap<u32, i32>) -> EntityView {
    EntityView {
        id: r.id,
        owner_id: r.owner_id,
        model_index: r.model_index,
        x: (r.x * 1000.0).round() as i32,
        y: (r.z * 1000.0).round() as i32,
        radius_milli: match r.look {
            ActorLook::Court { site: [x, z], .. } => i32::from(x.max(z)) * 500,
            _ => radius.get(&r.model_index).copied().unwrap_or(1000),
        },
        facing_milli_deg: (r.facing_deg * 1000.0).round() as i32,
        build_permille: r.build_permille,
        look: r.look,
        ..EntityView::default()
    }
}

/// What the actor's clip follows: a kneeling captive kneels (its bake's idle) whatever its escort does.
fn activity_of(e: &EntityView) -> DesktopEntityActivity {
    match e.look {
        ActorLook::Captive { kneeling: true, .. } => DesktopEntityActivity::Idle,
        _ => e.activity,
    }
}

/// Static resource appeared or disappeared in the viewer's world. No per-unit traffic.
#[derive(Message)]
pub(crate) struct ResourceChange(pub Vec2, pub f32);

/// What the selection and hover marks need to know about an actor (`marks.rs`).
#[derive(Component)]
pub(super) struct ActorMark {
    pub id: u32,
    /// Footprint radius in tiles.
    pub radius: f32,
    pub building: bool,
    pub unit: bool,
    /// Model height in tiles, for the health bar above it.
    pub height: f32,
    /// Health in permille, and when it last dropped (app seconds).
    pub hp: i32,
    pub hurt_at: f32,
    pub issued: bool,
}

impl ActorMark {
    fn new(e: &EntityView, building: bool, unit: bool, height: f32) -> Self {
        let radius = e.radius_milli as f32 / 1000.0;
        Self { id: e.id, radius, building, unit, height, hp: e.hp_permille, hurt_at: f32::NEG_INFINITY, issued: false }
    }
}

/// A spawned actor; for units, the clip its VAT parts play and when it started (wrapped app seconds),
/// whether it was last seen dying, and the load it carries.
#[derive(Component, Default)]
pub(super) struct Actor {
    unit: bool,
    clip: u32,
    start: f32,
    dying: bool,
    load: Option<(traffic::Cargo, Entity)>,
    /// Its regiment's charge was stopped last frame, and until when (app seconds) the recoil plays.
    blocked: bool,
    recoil_until: f32,
    /// A looping clip waiting to settle, and since when (app seconds).
    pending: Option<(u32, f32)>,
    feet: vat::Footfalls,
    momentum: motion::Momentum,
    release: motion::Release,
    ride: motion::Ride,
    footing: motion::Footing,
}

impl Actor {
    fn scenery() -> Self {
        Self::default()
    }
}

/// How quickly a unit turns to its simulation facing (per second, exponential): most of a half turn in a
/// fifth of a second, rather than a snap.
const TURN_RATE: f32 = 11.0;

/// Stable 0..1 hash of an entity id, for variants, scale, rotation and animation phase.
fn hash01(id: u32, salt: u32) -> f32 {
    let mut x = id.wrapping_mul(0x9e37_79b9) ^ salt.wrapping_mul(0x85eb_ca6b);
    x ^= x >> 15;
    x = x.wrapping_mul(0x2c1b_3c6d);
    x ^= x >> 12;
    (x % 10_000) as f32 / 10_000.0
}

pub(super) fn v2_exists(path: &str) -> bool {
    use std::collections::BTreeSet;
    use std::sync::OnceLock;
    static FILES: OnceLock<BTreeSet<String>> = OnceLock::new();
    FILES.get_or_init(|| {
        let root = asset_root();
        let mut files = BTreeSet::new();
        for entry in std::fs::read_dir(root.join("models/v2")).into_iter().flatten().flatten() {
            if entry.path().extension().is_some_and(|ext| ext == "glb") {
                files.insert(format!("models/v2/{}", entry.file_name().to_string_lossy()));
            }
        }
        for entry in std::fs::read_dir(root.join("models/nature")).into_iter().flatten().flatten() {
            if entry.path().extension().is_some_and(|ext| ext == "glb") {
                files.insert(format!("models/nature/{}", entry.file_name().to_string_lossy()));
            }
        }
        // Optional modular pack. The exhibition loads its own set directly;
        // live matches still run without it, including a same-map A/B check.
        if std::env::var("EMPIRE_WARDS").as_deref() != Ok("0") {
            for entry in std::fs::read_dir(root.join("patina/assets/models")).into_iter().flatten().flatten() {
                if entry.path().extension().is_some_and(|ext| ext == "glb") || entry.file_name() == "botany.png" {
                    files.insert(format!("patina/assets/models/{}", entry.file_name().to_string_lossy()));
                }
            }
        }
        for entry in std::fs::read_dir(root.join("vat")).into_iter().flatten().flatten() {
            if entry.path().join("vat.json").is_file() {
                files.insert(format!("vat/{}/vat.json", entry.file_name().to_string_lossy()));
            }
        }
        files
    }).contains(path)
}

fn world_position(field: &BattlefieldMap, e: &EntityView) -> Vec3 {
    let (x, z) = (e.x as f32 / 1000.0, e.y as f32 / 1000.0);
    // On a crossing a unit walks the deck, not the riverbed under it.
    if let Some(y) = crate::battlefield::deck_height(&field.document, x, z) {
        let at = Vec2::new(x, z);
        let p = crate::battlefield::deck_lane(&field.document, at, at, e.radius_milli as f32 / 1000.);
        return Vec3::new(p.x, y, p.y);
    }
    Vec3::new(x, ground_height(&field.document, x, z), z)
}

/// Simulation facing (0° along +x, turning towards +y) as a yaw for models that face +Z.
fn facing(e: &EntityView) -> Quat {
    Quat::from_rotation_y(std::f32::consts::FRAC_PI_2 - (e.facing_milli_deg as f32 / 1000.0).to_radians())
}

fn take_sorted<T>(
    rows: &mut Peekable<impl Iterator<Item = T>>,
    wanted: u32,
    id: impl Fn(&T) -> u32,
) -> Option<T> {
    while rows.next_if(|row| id(row) < wanted).is_some() {}
    rows.next_if(|row| id(row) == wanted)
}

/// Both the index and host views are sorted by unique ID. Each caller
/// requests an increasing subsequence (possibly skipping most of the rows).
fn sorted_lookup<T>(rows: impl Iterator<Item = T>, id: impl Fn(&T) -> u32) -> impl FnMut(u32) -> Option<T> {
    let mut rows = rows.peekable();
    move |wanted| take_sorted(&mut rows, wanted, &id)
}

/// What the per-frame sync reads and writes on each spawned actor.
type Spawned = (
    &'static mut Actor,
    &'static mut ActorMark,
    &'static mut Transform,
    Option<&'static Children>,
    Option<&'static mut Construction>,
);

// The command queue and query borrows stay in a single Bevy system. A
// despawn, refit and spawn in the same pass keep their original ordering.
#[derive(SystemParam)]
struct ActorWorld<'w, 's> {
    commands: Commands<'w, 's>,
    assets: Res<'w, AssetServer>,
    library: ResMut<'w, UnitLibrary>,
    spawned: Query<'w, 's, Spawned>,
    tags: Query<'w, 's, &'static mut vat::PoseClock>,
    bundles: Query<'w, 's, &'static mut Transform, (With<BundleMotion>, Without<Actor>)>,
    canopy: Option<ResMut<'w, Canopy>>,
    interiors: Query<'w, 's, &'static CanopyInterior>,
    placeholders: Option<Res<'w, PlaceholderKit>>,
    changes: MessageWriter<'w, ResourceChange>,
}

// A memory row carries its observed definition; it never borrows the
// matching entity from a newer view or advances the live-pose cursor.
#[derive(Clone, Copy)]
struct Subject<'a> {
    e: &'a EntityView,
    observed: Option<&'a Arc<str>>,
    colours: Option<&'static str>,
}

struct ActorFrame<'a> {
    field: &'a BattlefieldMap,
    map_changed: bool,
    kit: &'a FeedbackKit,
    time: &'a Time,
    clock: f32,
    alpha: f32,
    host: empire_host::input::frame::Frame<'a>,
    motion: motion::Frame<'a>,
    before: Peekable<std::slice::Iter<'a, EntityView>>,
}

impl ActorFrame<'_> {
    // A camp being packed comes down under its scaffold, top course first.
    fn site_progress(&self, e: &EntityView) -> Option<i32> {
        match self.host.view.camps.get(&e.id) {
            Some(camp) if camp.phase == DesktopCampStatePhase::Packing => Some(1000 - camp.permille.clamp(0, 999)),
            _ => e.build_permille,
        }
    }

    fn interpolate(&mut self, epoch: &mut epoch::Epoch, subject: Subject, at: Option<Vec3>) -> Vec3 {
        let e = subject.e;
        let field = self.field;
        let position = || at.unwrap_or_else(|| world_position(field, e));
        if subject.observed.is_some() { return position(); }
        epoch.position(e.id, self.alpha, || {
            let now = position();
            let from = take_sorted(&mut self.before, e.id, |p| p.id).map(|p| {
                if (p.x, p.y) == (e.x, e.y) { now } else { world_position(field, p) }
            });
            (from, now)
        })
    }
}

fn sync_actors(
    mut world: ActorWorld,
    (reports, cues): (Res<crate::regiments::BattleReports>, Res<crate::regiments::Cues>),
    field: Option<Res<BattlefieldMap>>,
    kit: Option<Res<FeedbackKit>>,
    mut actors: ResMut<Actors>,
    time: Res<Time>,
    mut playback: ResMut<vat::Playback>,
) {
    let (Some(sample), Some(field), Some(kit)) = (reports.sample.as_ref(), field, kit) else { return };
    let (previous, current) = (&sample.previous, &sample.current);
    let next_clock = playback.next(time.elapsed(), time.wrap_period(), current.speed, current.paused);
    playback.set_if_neq(next_clock);
    let action = playback.elapsed(time.elapsed());
    let clock = action.as_secs_f64().rem_euclid(time.wrap_period().as_secs_f64()) as f32;
    let now_s = action.as_secs_f32();
    let context = empire_host::input::BattlefieldContext::default();
    let mut frame = ActorFrame {
        field: &field,
        map_changed: field.is_changed(),
        kit: &kit,
        time: &time,
        clock,
        alpha: sample.alpha,
        host: empire_host::input::frame::Frame::new(current, &context),
        motion: motion::Frame::new(&time, clock, now_s, previous, current, sample.alpha).reports(&reports),
        before: previous.entities.iter().peekable(),
    };
    let actors = &mut *actors;
    let published = actors.epoch.begin(previous, current);

    // Buildings and resources out of sight stand as last seen (`remembered`), frozen. Actors in neither
    // list are removed (both lists are sorted by id); the fallen stay a while.
    let stable = actors.last_memory.as_ref()
        .is_some_and(|last| Arc::ptr_eq(last, &current.remembered));
    if published {
        let gone = actors.refresh_roster(current, stable);
        world.remove_gone(actors, current, now_s, gone);
    }
    actors.refresh_pending_memory(current, stable);

    let live = actors.epoch.count(current);
    for row in 0..live + actors.pending_memory.len() {
        let remembered;
        let (e, observed) = if row < live {
            (&current.entities[actors.epoch.index(row)], None)
        } else {
            // Keep the last observed definition, not just its shared visual key.
            let r = &current.remembered[actors.pending_memory[row - live]];
            remembered = remembered_entity(r, &actors.radius);
            (&remembered, Some(&r.def_id))
        };
        let memory = observed.is_some();
        let colours = if e.regiment_id.is_some_and(|id| cues.carries_colours(id, e.id))
            && !reports.reloaded && !frame.map_changed && !memory
        {
            colours::ready(actors.looks.get(&look_key(e)), &mut world.library, &world.assets)
        } else {
            None
        };
        let subject = Subject { e, observed, colours };
        let existing = world.existing(&mut actors.by_id, &frame, subject);
        // Check the first reveal and packing before letting scenery sleep.
        // Everything else (including a pending spawn) is retried every frame.
        if existing.as_ref().is_some_and(|i| i.settled_hp == Some(e.hp_permille))
            && frame.site_progress(e).is_none_or(|p| p >= 1000)
        {
            continue;
        }
        if !memory {
            actors.epoch.revisit(row);
        }
        if let Some(instance) = existing {
            world.update(&mut frame, subject, instance, &mut actors.epoch, &actors.looks);
        } else {
            world.spawn(&mut frame, subject, actors);
        }
    }
    actors.epoch.finish();
    if std::mem::take(&mut actors.reclaim) {
        world.commands.run_system_cached(wardrobe::retire);
    }
}
