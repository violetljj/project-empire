//! Live actors (TASK-242): every entity the host's world view publishes, drawn with the v2 assets.
//!
//! Each frame the previous and current views are interpolated by the host's alpha. Units are VAT
//! instances playing the clip for their simulation activity; buildings, trees and resource points are
//! glTF scenes placed once. Construction, carried loads and the fallen are shown by `feedback.rs`.
//! Buildings and resources out of sight stay as last seen (the host's `remembered` list) and the fog
//! dims them; anything in neither list is removed, except units that died, which lie a while.
use std::collections::{BTreeMap, btree_map::Entry};

use bevy::gltf::{Gltf, GltfMaterial};
use bevy::prelude::*;
use bevy::world_serialization::WorldAssetRoot;

use super::afloat::{self, Hull};
use super::traffic::{self, BundleMotion, Cart};
use super::battlefield::ground_height;
use super::battlefield::settlement::Plot;
use super::canopy::{self, Canopy, CanopyInterior};
use super::houses::{self, HouseLook};
use super::state_models;
use super::placeholder::{self, PlaceholderKit};
use super::feedback::{self, BuildingModel, Construction, Corpse, FeedbackKit};
use super::lab::{asset_root, Team, TEAM_COLOURS};
use super::vat::{self, VatBake, VatMaterial, VatUnitKind};
use empire_host::runner::{ActorLook, EntityView, RememberedView};
use empire_client_core::BattlefieldMap;
use empire_contracts::generated::{DesktopCampStatePhase, DesktopEntityActivity, RegimentState};

mod colours;
mod poses;
pub(crate) use poses::UnitPoses;
mod wardrobe;
mod epoch;
mod ford;
mod identity;
pub(crate) const ARCADE: &str = "models/v2/v2_market_west_europe_arcade.glb";

/// Marks only a resolved 3D shop with built-in stalls; missing models retain
/// their original fallback. An old patina arcade has different sockets.
#[derive(Component)]
pub(crate) struct FittedExchange;

mod remembered;
use remembered::{Built, Court};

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
                    (reset_map_actors.run_if(crate::regiments::map_or_load_changed),
                     canopy::rebuild.run_if(crate::regiments::map_or_load_changed), load_unit_kinds, sync_actors, traffic::travel, traffic::road_dust, afloat::float_hulls, afloat::draw_wakes, canopy::shade_interior, houses::retier, houses::advance_halls, state_models::restate, feedback::measure_buildings, feedback::raise_buildings, feedback::sink_corpses).chain(),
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

/// Which v2 model an entity uses, worked out once per (definition, owner).
#[derive(Clone)]
enum Look {
    /// A VAT unit: the bake and model name, e.g. `v2_spearman_west_europe`, and whether it is a grazing
    /// animal (a neutral bake such as `v2_sheep`, whose gather clip is grazing).
    Unit(String, bool),
    /// A static glTF scene (the model itself varies per entity id, see `scene_model`).
    Scene(String),
    /// A building with no v2 model yet: a massing model in its owner's manner (`placeholder.rs`).
    Placeholder,
    /// No v2 model yet (logged once).
    Missing,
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
    last_memory: Option<std::sync::Arc<[RememberedView]>>,
    pending_memory: Vec<usize>,
    live_roster: Vec<u32>,
    looks: BTreeMap<(u32, i32), Look>,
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

/// Looks are cached per definition and owner. A captive (TASK-278) is a kind of its own whatever it was
/// before, the bound figure of `v2_captive`, dyed for the seat it was taken from; the changed key also
/// rebuilds a soldier that has just been taken.
const CAPTIVE: u32 = u32::MAX;

fn look_key(e: &EntityView) -> (u32, i32) {
    match e.look {
        ActorLook::Captive { former_owner, .. } => (CAPTIVE, former_owner),
        _ => (e.model_index, e.owner_id),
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

mod motion;
use motion::{clip_start, unit_clip};

/// How quickly a unit turns to its simulation facing (per second, exponential): most of a half turn in a
/// fifth of a second, rather than a snap.
const TURN_RATE: f32 = 11.0;
enum KindState {
    Loading { gltf: Handle<Gltf>, textures: vat::pages::Atlas, bake: VatBake },
    Ready(VatUnitKind),
    Failed,
}

#[derive(Resource, Default)]
struct UnitLibrary(BTreeMap<String, KindState>, BTreeMap<String, [String; 2]>);

impl UnitLibrary {
    // Keep definition, selection and simulation identity independent of the casting.
    fn cast<'a>(&'a self, name: &'a str, id: u32) -> &'a str {
        self.1.get(name).map_or(name, |pair| &pair[(id & 1) as usize])
    }
}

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

/// The unit model for a definition: its own v2 model if there is one, otherwise the closest role in
/// the owner's set (cavalry, archer, spear, infantry), so every civ's roster shows something sensible.
fn unit_model(key: &str, style: &str) -> Option<String> {
    let own = format!("v2_{key}_{style}");
    if v2_exists(&format!("vat/{own}/vat.json")) {
        return Some(own);
    }
    // A captured organ gun keeps its original carriage even in an army
    // with no local bake. Never attach its gunners to a sword infantryman.
    if key == "organ_gun" && v2_exists("vat/v2_organ_gun_ironforge_guild/vat.json") {
        return Some("v2_organ_gun_ironforge_guild".to_owned());
    }
    let cavalry = if style == "steppe_nomad" { "steppe_mangudai" } else { "knight" };
    let role = if key.contains("villager") {
        "villager"
    } else if ["cavalry", "knight", "horse", "paladin", "mangudai", "hussar", "camel", "cataphract", "dragoon"].iter().any(|k| key.contains(k)) {
        cavalry
    } else if ["archer", "bow", "crossbow", "skirmisher", "javelin"].iter().any(|k| key.contains(k)) {
        "archer"
    } else if ["spear", "pike", "halberd"].iter().any(|k| key.contains(k)) {
        "spearman"
    } else {
        "shield_swordsman"
    };
    [style, "west_europe"]
        .iter()
        .map(|s| format!("v2_{role}_{s}"))
        .chain(std::iter::once(format!("v2_{cavalry}_{}", if cavalry == "knight" { "west_europe" } else { "steppe_nomad" })))
        .find(|name| v2_exists(&format!("vat/{name}/vat.json")))
}

/// Units shown by a static model that rides along with them instead of a bake.
/// Carts roll as static models carried along by their unit: the trade cart's visual key also dresses the
/// steppe's packed camp (the content gives `steppe_camp_wagon` the `trade_cart` key).
const ROLLING: [&str; 2] = ["trade_cart", "steppe_camp_wagon"];

/// Trees follow the map's species; buildings use their owner's architecture.
fn scene_model(key: &str, id: u32, style: Option<&str>) -> Option<(String, f32)> {
    if let Some(path) = canopy::tree_model(key, id, v2_exists) {
        return Some((path, 0.85 + hash01(id, 2) * 0.35));
    }
    let (name, scale) = match key {
        "gold_mine" | "stone_mine" | "berry_bush" => (key.to_owned(), 1.0),
        "rich_gold_mine" | "rich_stone_mine" => {
            let path = format!("models/v2/v2_{key}.glb");
            if v2_exists(&path) {
                return Some((path, 1.45));
            }
            (key.trim_start_matches("rich_").to_owned(), 1.45)
        }
        // A packed steppe camp rolls as its civilisation's ox cart (CIVS §4.2: the packed state must read at
        // a glance); a set without one borrows the plain cart.
        key if ROLLING.contains(&key) => {
            let own = style.map(|style| format!("ox_cart_{style}")).filter(|name| v2_exists(&format!("models/v2/v2_{name}.glb")));
            (own.unwrap_or_else(|| "cart".to_owned()), 1.0)
        }
        _ => match style {
            Some(style) if key == "town_center" => (format!("town_center_{style}_dark"), 1.0),
            Some(style) => (format!("{key}_{style}"), 1.0),
            None => (key.to_owned(), 1.0),
        },
    };
    let path = format!("models/v2/v2_{name}.glb");
    if v2_exists(&path) {
        return Some((path, scale));
    }
    // Map objectives and wildlife without a v2 model yet (sacred sites, relics, fish, lions) borrow the
    // browser client's nature set rather than vanish (audit §五 P0-3; TASK-285 brings v2 models).
    let nature = format!("models/nature/{key}.glb");
    v2_exists(&nature).then_some((nature, 1.0))
}

/// Seat look-up: architecture style and team colour index for an owner.
fn seat(field: &BattlefieldMap, owner: i32) -> Option<(Option<&str>, usize)> {
    field.seats.iter().find(|s| s.player_id == owner).map(|s| {
        (s.architecture_style.as_deref(), s.color_index.max(0) as usize % TEAM_COLOURS.len())
    })
}

/// The visual key of a definition: the content's key when the opening used it, else the id itself.
fn visual_key<'a>(field: &'a BattlefieldMap, def_id: &'a str) -> &'a str {
    use std::sync::{Arc, Mutex, Weak};
    use empire_contracts::map::MapDocument;
    struct Index { map: Weak<MapDocument>, definitions: BTreeMap<String, usize> }
    static INDEX: Mutex<Index> = Mutex::new(Index { map: Weak::new(), definitions: BTreeMap::new() });
    let mut index = INDEX.lock().expect("actor visual index");
    let map = Arc::downgrade(&field.document);
    if !index.map.ptr_eq(&map) {
        index.map = map;
        index.definitions.clear();
        for (i, entity) in field.initial_entities.iter().enumerate() {
            index.definitions.entry(entity.def_id.clone()).or_insert(i);
        }
    }
    index.definitions.get(def_id).map_or(def_id, |&i| field.initial_entities[i].visual_asset_key.as_str())
}

/// The key a definition's model is found by: its own id when the owner's set has a model made for it
/// (the 玄曜 official and ward buildings, the 新月 well), else the content's visual key. The opening
/// carries that key for its own entities; for anything built or trained later it comes from the seat's
/// resolved definitions (`content`), so a theme garrison stands as barracks rather than a placeholder.
fn model_key<'a>(field: &'a BattlefieldMap, def_id: &'a str, style: Option<&str>, content: Option<&'a str>) -> &'a str {
    let own = style.is_some_and(|s| v2_exists(&format!("models/v2/v2_{def_id}_{s}.glb")) || v2_exists(&format!("vat/v2_{def_id}_{s}/vat.json")));
    if own {
        return def_id;
    }
    match visual_key(field, def_id) {
        key if key != def_id => key,
        _ => content.filter(|key| !key.is_empty()).unwrap_or(def_id),
    }
}

fn decide_look(field: &BattlefieldMap, def_id: &str, content: Option<&str>, owner: i32, id: u32, library: &mut UnitLibrary, assets: &AssetServer) -> Look {
    let owner_seat = seat(field, owner);
    let style = owner_seat.and_then(|(style, _)| style);
    let key = model_key(field, def_id, style, content);
    // Order matters: a unit's own animation bake first (a v2 unit also ships a static glTF, which would
    // freeze it as scenery), then a static model, then a borrowed unit of the closest role.
    let baked = |name: &String| v2_exists(&format!("vat/{name}/vat.json"));
    let own_bake = style.map(|s| format!("v2_{key}_{s}")).filter(baked);
    // Animals belong to no civilisation: their bake has no style suffix.
    let neutral = Some(format!("v2_{key}")).filter(baked);
    let grazer = own_bake.is_none() && neutral.is_some();
    let name = match own_bake.or(neutral) {
        Some(name) => name,
        None if scene_model(key, id, style).is_some() => return Look::Scene(key.to_owned()),
        None if placeholder::definition(def_id).is_some_and(|d| d.building) => return Look::Placeholder,
        None => {
            let Some(style) = style else { return Look::Missing };
            let Some(name) = unit_model(key, style) else { return Look::Missing };
            name
        }
    };
    unit_look(name, grazer, library, assets)
}

/// A VAT unit look, its bake queued for loading the first time the kind is seen.
fn unit_look(name: String, grazer: bool, library: &mut UnitLibrary, assets: &AssetServer) -> Look {
    let pair = [format!("{name}_man"), format!("{name}_woman")];
    if pair.iter().all(|n| v2_exists(&format!("vat/{n}/vat.json")) && v2_exists(&format!("models/v2/{n}.glb"))) {
        for member in &pair {
            queue_unit(member, library, assets);
        }
        if pair.iter().all(|n| !matches!(library.0.get(n), Some(KindState::Failed))) {
            library.1.insert(name.clone(), pair);
            return Look::Unit(name, grazer);
        }
    }
    queue_unit(&name, library, assets);
    Look::Unit(name, grazer)
}

fn queue_unit(name: &str, library: &mut UnitLibrary, assets: &AssetServer) {
    library.0.entry(name.to_owned()).or_insert_with(|| {
        if std::env::var_os("EMPIRE_VAT_TIMINGS").is_some() {
            info!("EMPIRE_VAT_QUEUE name={name}");
        }
        let bake = std::fs::read_to_string(asset_root().join(format!("vat/{name}/vat.json")))
            .map_err(|e| e.to_string())
            .and_then(|json| VatBake::read(&json));
        match bake {
            Ok(bake) => KindState::Loading {
                // Source primitives feed the VAT builder and its authored LODs.
                // Only those derived meshes are ever submitted for drawing.
                gltf: assets.load_builder().with_settings(|s: &mut bevy::gltf::GltfLoaderSettings| {
                    s.load_meshes = bevy::asset::RenderAssetUsages::MAIN_WORLD;
                }).load(format!("models/v2/{name}.glb")),
                textures: vat::pages::Atlas::request(assets, name),
                bake,
            },
            Err(error) => {
                error!(target: "empire_client::render::actors", "actors: {name} VAT bake unavailable: {error}");
                KindState::Failed
            }
        }
    });
}

/// Finish any unit kind whose glTF and bake textures have arrived.
#[allow(clippy::too_many_arguments)] // each argument is a distinct asset store the VAT kind needs
fn load_unit_kinds(
    mut library: ResMut<UnitLibrary>,
    mut formation: ResMut<vat::formation::Formation>,
    mut upload: vat::pages::Upload,
    mut actors: ResMut<Actors>,
    gltfs: Res<Assets<Gltf>>,
    skins: Res<Assets<bevy::gltf::GltfSkin>>,
    gltf_materials: Res<Assets<GltfMaterial>>,
    mut meshes: ResMut<Assets<Mesh>>,
    mut materials: ResMut<Assets<VatMaterial>>,
) {
    let UnitLibrary(kinds, casts) = &mut *library;
    for (name, state) in kinds {
        let KindState::Loading { gltf: handle, textures, bake } = state else { continue };
        if upload.assets.load_state(handle.id()).is_failed() || textures.failed(&upload.assets, name) {
            // Reconsider the alias once. Do not queue the broken bake every frame.
            *state = KindState::Failed;
            actors.looks.retain(|_, look| !matches!(look, Look::Unit(unit, _) if unit == name
                || casts.get(unit).is_some_and(|pair| pair.contains(name))));
            casts.retain(|_, pair| !pair.contains(name));
            continue;
        }
        let Some(gltf) = gltfs.get(&*handle) else { continue };
        let Some(pair) = textures.prepare(name, bake, gltf, &meshes, &mut upload) else { continue };
        let KindState::Loading { gltf: handle, textures, bake } = std::mem::replace(state, KindState::Failed) else { continue };
        *state = match vat::build_unit_kind(bake, gltf, &skins, &upload.primitives, &gltf_materials, &mut meshes, &mut materials, pair, &TEAM_COLOURS) {
            Ok(mut kind) => {
                textures.rekey(&kind, &mut meshes);
                kind.hitch(gltf, &upload.primitives, &mut meshes);
                formation.register(name, &kind, gltf, &upload.primitives, &meshes);
                vat::formation::localize_near(&kind, &mut meshes);
                if std::env::var_os("EMPIRE_VAT_TIMINGS").is_some() {
                    info!("EMPIRE_VAT_DRAWABLE name={name} paired={}", kind.bake.params.paired);
                }
                KindState::Ready(kind)
            }
            // Meshes or materials inside the glTF still loading: try again next frame.
            Err(bake) => KindState::Loading { gltf: handle, textures, bake: *bake },
        };
    }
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

/// Both the index and host views are sorted by unique ID. Each caller
/// requests an increasing subsequence (possibly skipping most of the rows).
fn sorted_lookup<T>(rows: impl Iterator<Item = T>, id: impl Fn(&T) -> u32) -> impl FnMut(u32) -> Option<T> {
    let mut rows = rows.peekable();
    move |wanted| {
        while rows.next_if(|row| id(row) < wanted).is_some() {}
        rows.next_if(|row| id(row) == wanted)
    }
}

/// What the per-frame sync reads and writes on each spawned actor.
type Spawned = (
    &'static mut Actor,
    &'static mut ActorMark,
    &'static mut Transform,
    Option<&'static Children>,
    Option<&'static mut Construction>,
);

#[allow(clippy::too_many_arguments)] // the per-frame sync touches each of these once
fn sync_actors(
    mut commands: Commands,
    (reports, cues): (Res<crate::regiments::BattleReports>, Res<crate::regiments::Cues>),
    field: Option<Res<BattlefieldMap>>,
    assets: Res<AssetServer>,
    kit: Option<Res<FeedbackKit>>,
    mut actors: ResMut<Actors>,
    mut library: ResMut<UnitLibrary>,
    mut spawned: Query<Spawned>,
    mut tags: Query<&mut vat::PoseClock>,
    mut bundles: Query<&mut Transform, (With<BundleMotion>, Without<Actor>)>,
    time: Res<Time>,
    mut playback: ResMut<vat::Playback>,
    mut canopy: Option<ResMut<Canopy>>,
    interiors: Query<&CanopyInterior>,
    placeholders: Option<Res<PlaceholderKit>>,
    mut changes: MessageWriter<ResourceChange>,
) {
    let (Some(sample), Some(field), Some(kit)) = (reports.sample.as_ref(), field, kit) else { return };
    let (previous, current) = (&sample.previous, &sample.current);
    let next_clock = playback.next(time.elapsed(), time.wrap_period(), current.speed, current.paused);
    playback.set_if_neq(next_clock);
    let action = playback.elapsed(time.elapsed());
    let clock = action.as_secs_f64().rem_euclid(time.wrap_period().as_secs_f64()) as f32;
    let now_s = action.as_secs_f32();
    let models = &current.model_ids;
    let context = empire_host::input::BattlefieldContext::default();
    let frame = empire_host::input::frame::Frame::new(current, &context);
    let actors = &mut *actors;
    let published = actors.epoch.begin(previous, current);

    // Buildings and resources out of sight stand as last seen (`remembered`), frozen. Actors in neither
    // list are removed (both lists are sorted by id); the fallen stay a while.
    let stable = actors.last_memory.as_ref()
        .is_some_and(|last| std::sync::Arc::ptr_eq(last, &current.remembered));
    let gone = if published { actors.refresh_roster(current, stable) } else { Vec::new() };
    for id in gone {
        for tree in canopy.as_mut().map_or_else(Vec::new, |c| c.fell(id)) {
            if let Some(&Instance { root, .. }) = actors.by_id.get(&tree)
                && let Ok(interior) = interiors.get(root)
            {
                canopy::open_edge(&mut commands, &assets, root, interior);
            }
        }
        let Some(Instance { root: entity, .. }) = actors.by_id.remove(&id) else { continue };
        match spawned.get_mut(entity) {
            Ok((mut actor, _, pose, ..)) if actor.dying => {
                if let Some((_, load)) = actor.load.take() {
                    commands.entity(load).despawn();
                }
                commands.entity(entity).remove::<ActorMark>().insert(Corpse::new(id, now_s, pose.translation.y));
            }
            // Keep the last dressed mesh only until ruin::gather has sampled it this frame.
            Ok((_, mark, ..)) if mark.building && current.building_losses.iter().any(|loss| loss.id == id) => {
                commands.entity(entity).insert(crate::ruin::StruckDown);
            }
            Ok((_, mark, pose, ..)) if !mark.building && !mark.unit => {
                changes.write(ResourceChange(pose.translation.xz(), mark.radius));
                commands.entity(entity).despawn();
            }
            _ => commands.entity(entity).despawn(),
        }
    }

    // A camp being packed comes down the way a building goes up, top course first under its scaffold
    // (TASK-249): its site progress runs backwards while the sim counts the packing up.
    let site_progress = |e: &EntityView| match current.camps.get(&e.id) {
        Some(camp) if camp.phase == DesktopCampStatePhase::Packing => Some(1000 - camp.permille.clamp(0, 999)),
        _ => e.build_permille,
    };
    actors.refresh_pending_memory(current, stable);
    // Only moving roots and newly spawned units need a previous pose. The
    // remembered tail can start at a lower ID and must never use this cursor.
    let mut before = sorted_lookup(previous.entities.iter(), |p| p.id);
    let mut interpolate = |epoch: &mut epoch::Epoch, e: &EntityView, memory: bool, at: Option<Vec3>| {
        let position = || at.unwrap_or_else(|| world_position(&field, e));
        if memory { return position(); }
        epoch.position(e.id, sample.alpha, || {
            let now = position();
            let from = before(e.id).map(|p| {
                if (p.x, p.y) == (e.x, e.y) { now } else { world_position(&field, p) }
            });
            (from, now)
        })
    };
    let live = actors.epoch.count(current);
    let motion = motion::Frame::new(&time, clock, now_s, previous, current, sample.alpha).reports(&reports);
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
            && !reports.reloaded && !field.is_changed() && !memory
        {
            colours::ready(actors.looks.get(&look_key(e)), &mut library, &assets)
        } else {
            None
        };
        let existing = match actors.by_id.entry(e.id) {
            Entry::Occupied(mut slot) => {
                let changing = slot.get().colours != colours && e.activity != DesktopEntityActivity::Death;
                let built = &mut slot.get_mut().built;
                if !memory && (changing || built.refit_on_reveal(e.look) || built.stale(look_key(e), || frame.entity(e).def_id)) {
                    commands.entity(slot.remove().root).despawn();
                    None
                } else {
                    Some(slot.into_mut())
                }
            }
            Entry::Vacant(_) => None,
        };
        // Check the first reveal and packing before letting scenery sleep.
        // Everything else (including a pending spawn) is retried every frame.
        if existing.as_ref().is_some_and(|i| i.settled_hp == Some(e.hp_permille))
            && site_progress(e).is_none_or(|p| p >= 1000)
        {
            continue;
        }
        if !memory {
            actors.epoch.revisit(row);
        }
        if let Some(instance) = existing {
            let entity = instance.root;
            let Ok((mut actor, mut mark, mut transform, children, construction)) = spawned.get_mut(entity) else { continue };
            if e.hp_permille != mark.hp {
                if e.hp_permille < mark.hp {
                    // First work replaces provisional foundation HP with
                    // the fraction actually built. No combat took place.
                    let foundation = construction.as_ref().is_some_and(|s| s.permille == 0)
                        && e.build_permille.is_some();
                    mark.hurt_at = if foundation { f32::NEG_INFINITY } else { time.elapsed_secs() };
                }
                mark.hp = e.hp_permille;
            }
            if !actor.unit {
                let progress = site_progress(e);
                instance.settled_hp = (construction.is_none() && progress.is_none_or(|p| p >= 1000))
                    .then_some(e.hp_permille);
                match (construction, progress) {
                    (Some(mut site), progress) => site.permille = progress.unwrap_or(1000),
                    (None, Some(progress)) if progress < 1000 => {
                        commands.entity(entity).insert(Construction::new(progress));
                    }
                    _ => {}
                }
                continue;
            }
            let mut translation = interpolate(&mut actors.epoch, e, memory, None);
            if let Some(tick) = e.death_tick {
                let age = current.tick.saturating_sub(tick) as f32 + sample.alpha;
                translation = crate::battlefield::deck_fall(&field.document, translation, age);
            }
            let kind = match instance.colours {
                Some(name) => library.0.get(name).map(|kind| (kind, false)),
                None => actors_kind(actors, &library, e),
            };
            let rig = kind.and_then(|(k, _)| match k {
                // A warship has a rudder but no walk clip. It still needs
                // its firing bank (not the bow) to follow the bearing.
                KindState::Ready(k) if k.bake.battery.is_some()
                    || k.bake.gait() != u32::MAX || k.bake.params.waist > 0.5 => Some(k),
                _ => None,
            });
            let distance = actor.place(&motion, &mut transform, translation, e, rig);
            actor.dying = e.activity == DesktopEntityActivity::Death;
            let cargo = traffic::Cargo::visible(e, rig.is_some_and(|k| k.bake.back.is_some()));
            if actor.load.map(|(kind, _)| kind) != cargo {
                debug!(target: "empire_client::render::freight", "worker={} cargo={:?} fill={} activity={:?}",
                    e.id, e.carrying, e.load_percent, e.activity);
                actor.load = match (actor.load.take(), cargo) {
                    (Some((_, child)), Some(next)) => {
                        // Keep the same socket and transform through every tier.
                        commands.entity(child).insert(Mesh3d(kit.loads.mesh(next)));
                        Some((next, child))
                    }
                    (Some((_, child)), None) => {
                        commands.entity(child).despawn();
                        None
                    }
                    (None, next) => next.map(|kind| (kind, feedback::spawn_load(&mut commands, &kit, entity, kind))),
                };
            }
            let Some((KindState::Ready(kind), grazer)) = kind else { continue };
            let state = e.regiment_id.and_then(|id| actors.epoch.regiments.get(&id).copied());
            let mut parts = motion::Parts { children, tags: &mut tags };
            if let Some(rig) = rig {
                actor.footing.fit(&field.document, &transform, rig.bake.params.waist > 0.5, field.is_changed());
            }
            actor.animate(&motion, e, kind, grazer, state, distance, &mut parts);
            if let Some((load, bundle)) = actor.load
                && let Ok(mut pose) = bundles.get_mut(bundle)
                && let Some(pose_clock) = children.into_iter().flatten().find_map(|&child| tags.get(child).ok())
            {
                let phase = kind.bake.phase(&pose_clock.tag, clock, time.wrap_period().as_secs_f32());
                let activity = if e.activity == DesktopEntityActivity::Move && actor.clip == kind.bake.params.idle_clip {
                    DesktopEntityActivity::Idle
                } else { e.activity };
                if let Some(back) = &kind.bake.back {
                    *pose = back.follow(&kind.bake, pose_clock, phase, clock, time.wrap_period().as_secs_f32());
                } else {
                    traffic::balance(&mut pose, load.resource, activity, phase, motion.dt, pose_clock.response);
                }
            }
            continue;
        }
        let Some(def_id) = models.get(e.model_index as usize) else { continue };
        let content = current.player_view.as_deref().and_then(|view| view.resolved_defs.get(def_id.as_str())).map(|def| def.visual_asset_key.as_str());
        let key = look_key(e);
        let look = actors.looks.get(&key).cloned().unwrap_or_else(|| {
            let look = if key.0 == CAPTIVE {
                unit_look("v2_captive".to_owned(), false, &mut library, &assets)
            } else {
                let style = seat(&field, e.owner_id).and_then(|s| s.0);
                identity::dedicated(&frame, e, observed.map(|id| id.as_ref()), def_id, style, &mut library, &assets)
                    .unwrap_or_else(|| decide_look(&field, def_id, content, e.owner_id, e.id, &mut library, &assets))
            };
            actors.looks.insert(key, look.clone());
            look
        });
        let look = colours.map_or(look, |name| Look::Unit(name.to_owned(), false));
        let team = seat(&field, key.1).map(|(_, colour)| colour);
        let mut built = Built::new(key);
        if memory {
            built.remember_court(e.look);
        }
        // A leased street is not the solid shop behind the shared model key.
        // Select it per placement, even if this installation lacks a compact shop.
        let street = e.look.passage();
        let gallery = street.then(|| identity::crossing(seat(&field, e.owner_id).and_then(|s| s.0))).flatten();
        let look = if !street {
            look
        } else if gallery.is_some() {
            Look::Scene(def_id.clone())
        } else {
            Look::Placeholder
        };
        let entity = match look {
            Look::Scene(scene_key) => {
                // Per-id variety for nature; buildings follow their simulation facing.
                let style = seat(&field, e.owner_id).and_then(|s| s.0);
                let key = scene_key.as_str();
                let Some((path, scale)) = gallery.map(|p| (p, 1.0)).or_else(|| scene_model(key, e.id, style)) else { continue };
                // model_ids holds visual fallbacks, not definition IDs. Only
                // resolve aliases on spawn, from the same fog-filtered view
                // that the selection panel uses. A manor must not level as a
                // house, nor a hospice borrow a generic monastery courtyard.
                let role = if team.is_some() && matches!(key, "house" | "monastery" | "farm" | "mill") {
                    built.role(observed, || frame.entity(e).def_id)
                } else {
                    key
                };
                let specialty = super::architecture::Specialty::for_alias(role, key);
                let (path, scale) = match specialty {
                    Some(form) => form.base(path),
                    None => (path, scale),
                };
                // Only real houses follow the city's residential tier.
                let house = style.filter(|_| key == "house" && specialty.is_none()).map(|style| (style, current.city_entities.get(&e.id).and_then(|c| c.house_tier)));
                let hall = style.filter(|_| key == "town_center").map(|style| {
                    houses::TownHall::new(style, e.owner_id, current.player_view.as_deref()
                        .map(|v| (v.player_id, v.age, &v.chosen_age_branches)))
                });
                let lot = if let Some((style, _)) = house {
                    houses::residential_lot(style, field.document.seed, e.x, e.y)
                } else {
                    houses::address(e.x, e.y)
                };
                let path = if street {
                    path
                } else {
                    hall.as_ref().map(|h| h.path.clone())
                        .or_else(|| house.and_then(|(style, tier)| houses::model(style, tier, e.id, lot)))
                        .or_else(|| (role == "market" && style == Some("west_europe") && matches!(lot % 5, 1 | 3 | 4)
                            && v2_exists(ARCADE)).then(|| ARCADE.to_owned()))
                        .or_else(|| identity::work_yard(role, style, e.x, e.y))
                        .or_else(|| houses::public_lot(style, role, lot)).unwrap_or(path)
                };
                let fitted_exchange = if street {
                    style.is_some_and(|s| path.strip_prefix("models/v2/v2_market_")
                        .and_then(|p| p.strip_suffix("_through.glb")) == Some(s))
                } else {
                    role == "market" && (path == ARCADE
                        || (style != Some("west_europe") && path.starts_with("models/v2/v2_market_")))
                };
                let yaw = if team.is_some() || placeholder::definition(def_id).is_some_and(|d| d.building) {
                    facing(e)
                } else {
                    Quat::from_rotation_y(hash01(e.id, 3) * std::f32::consts::TAU)
                };
                let rolling = ROLLING.contains(&key);
                let building = team.is_some() && !rolling;
                let court = Court::from_look(e.look, yaw);
                let half = court.as_ref().map_or(e.radius_milli as f32 / 1000., |c| c.half.max_element());
                // Inside a closed stand a tree stands as its card-reduced model, when it has one.
                let interior = canopy.as_ref().is_some_and(|c| c.is_interior(e.id));
                let scale = scale * canopy.as_ref().map_or(1., |c| c.growth(e.id));
                let lod = interior.then(|| canopy::interior_model(&path)).filter(|lod| v2_exists(lod));
                // The model is a child, so a building can rise out of the ground under fixed marks.
                let shown = lod.unwrap_or_else(|| path.clone());
                let house = house.map(|(style, tier)| HouseLook { style: style.to_owned(), lot, tier, path: shown.clone() });
                let now = world_position(&field, e);
                let deposit = if building || rolling {
                    None
                } else {
                    crate::battlefield::settlement::Outcrop::model(key, scale)
                };
                let (yaw, rise) = match &deposit {
                    Some(bed) => bed.bedding(now.xz()),
                    None => (yaw, house.as_ref().map_or(1., HouseLook::height_scale)),
                };
                // A temple's stage or a cold foundry (`state_models.rs`).
                let state = house.is_none().then(|| state_models::look(key, style.filter(|_| building), &path)).flatten();
                let size = Vec3::new(scale, scale * rise, scale) * court.as_ref().map_or(Vec3::ONE, |c| c.scale);
                let model = commands
                    .spawn((WorldAssetRoot(assets.load(GltfAssetLabel::Scene(0).from_asset(shown))), Transform::from_scale(size)))
                    .id();
                if let Some(form) = specialty {
                    commands.entity(model).insert(form);
                }
                if let Some(team) = team {
                    commands.entity(model).insert(Team(team));
                }
                let mut root = commands.spawn((
                    Transform::from_translation(now).with_rotation(yaw)
                        .with_scale(canopy.as_ref().map_or(Vec3::ONE, |c| c.aspect(e.id))),
                    Visibility::default(),
                    Actor { unit: rolling, ..Actor::scenery() },
                    ActorMark::new(e, building, rolling, feedback::estimated_height(half)),
                ));
                root.add_child(model);
                if let Some(foot) = canopy::soil::Root::planted(&path, scale, now, &field.document) {
                    root.insert(foot);
                }
                if rolling {
                    root.insert(Cart::new(interpolate(&mut actors.epoch, e, memory, Some(now)), e.id));
                }
                if interior {
                    root.insert(CanopyInterior { model, full: path, scale });
                }
                if let Some(hall) = hall {
                    root.insert(hall);
                } else if let Some(house) = house {
                    root.insert(house);
                } else if let Some(state) = state {
                    root.insert(state);
                }
                if building {
                    root.insert(BuildingModel { model, half, height: None });
                    if fitted_exchange {
                        root.insert(FittedExchange);
                    }
                    let mut plot = Plot::new(role, e.owner_id, e.id, half);
                    plot.ward = style == Some("west_europe") && houses::has_ward()
                        && (def_id != "granary" || v2_exists("patina/assets/models/lot-granary.glb"));
                    plot.fit_street(style, fitted_exchange || street);
                    if let Some(court) = court {
                        plot.half = court.half;
                        plot.passage = street;
                    }
                    // Newly built square lots have no rotate command. Keep authored
                    // frontages (including zero yaw) and don't direct unseen homes.
                    // Rebuilding on a cleared plot creates a new id, even at
                    // identical coordinates. The old authored yaw is gone.
                    plot.auto_front = !memory && ((plot.ward && role == "granary") || (plot.street() && role == "house"))
                        && e.facing_milli_deg == 0
                        && !field.is_map_placement(e.id);
                    root.insert(plot);
                    if let Some(progress) = site_progress(e).filter(|&p| p < 1000) {
                        root.insert(Construction::new(progress));
                    }
                } else if !rolling {
                    if let Some(bed) = deposit {
                        root.insert(bed);
                    }
                    changes.write(ResourceChange(now.xz(), half));
                }
                root.id()
            }
            Look::Unit(name, grazer) => {
                let name = library.cast(&name, e.id);
                let Some(KindState::Ready(kind)) = library.0.get(name) else { continue }; // spawns once loaded
                let clip_name = unit_clip(e, grazer, &kind.bake);
                let clip = kind.bake.clip(clip_name);
                let start = clip_start(kind.bake.clip_timing(clip).1, e.id, clock);
                let at = interpolate(&mut actors.epoch, e, memory, None);
                let unit = vat::spawn_actor(&mut commands, kind, Transform::from_translation(at).with_rotation(facing(e)), team.unwrap_or(0), clip_name, start, e.id);
                if actors.first_seen.insert(name.to_owned()) {
                    // For review shots: where to point the camera to find each kind.
                    info!(target: "empire_client::render::actors", "actors: first {name} at {:.1}, {:.1}", at.x, at.z);
                }
                let load = traffic::Cargo::visible(e, kind.bake.back.is_some()).map(|load| (load, feedback::spawn_load(&mut commands, &kit, unit, load)));
                let actor = Actor { unit: true, clip, start, dying: e.activity == DesktopEntityActivity::Death, load,
                    feet: vat::Footfalls::start(e.id), ..Actor::scenery() };
                let mut mark = ActorMark::new(e, false, true, kind.bake.bounds.1.y * kind.figure_scale);
                mark.issued = colours.is_some();
                commands.entity(unit).insert((actor, mark));
                if name.starts_with("v2_trade_cart_") || name.starts_with("v2_horse_ore_cart_") {
                    commands.entity(unit).insert(Cart::new(at, e.id));
                }
                // Only a ship rides the swell and leaves a wake; soldiers wading a ford stay upright.
                let ship = current.player_view.as_deref().and_then(|view| view.resolved_defs.get(def_id.as_str()))
                    .is_some_and(|def| def.tags.iter().any(|tag| tag == "ship"));
                if ship {
                    let (low, high) = kind.bake.bounds;
                    commands.entity(unit).insert(Hull { half_length: (high.z - low.z) / 2.0, half_beam: (high.x - low.x) / 2.0 });
                }
                unit
            }
            Look::Placeholder => {
                let (Some(kit), Some(def)) = (placeholders.as_deref(), placeholder::definition(def_id)) else { continue };
                let yaw = facing(e);
                let court = Court::from_look(e.look, yaw);
                let fitted = court.as_ref().map(|c| placeholder::Definition {
                    tiles: (2. * c.half.x, 2. * c.half.y),
                    building: def.building,
                    tags: def.tags.clone(),
                });
                let def = fitted.as_ref().unwrap_or(def);
                let style = seat(&field, e.owner_id).and_then(|s| s.0);
                let landmark = super::landmarks::spawn(&mut commands, &assets, def_id, style, team);
                let model = if street {
                    placeholder::open_hall(&mut commands, kit, team)
                } else {
                    landmark.unwrap_or_else(|| placeholder::spawn(&mut commands, kit, def, style, team))
                };
                let half = def.tiles.0.max(def.tiles.1) / 2.0;
                let mut plot = Plot::new(def_id, e.owner_id, e.id, half);
                if let Some(court) = court {
                    plot.half = court.half;
                    plot.passage = street;
                }
                if landmark.is_none() && actors.first_seen.insert(def_id.clone()) {
                    info!(target: "empire_client::render::actors", "actors: placeholder for {def_id} ({style:?})");
                }
                let mut root = commands.spawn((
                    Transform::from_translation(world_position(&field, e)).with_rotation(yaw),
                    Visibility::default(),
                    Actor::scenery(),
                    ActorMark::new(e, true, false, feedback::estimated_height(half)),
                    BuildingModel { model, half, height: None },
                    plot,
                ));
                root.add_child(model);
                if let Some(progress) = site_progress(e).filter(|&p| p < 1000) {
                    root.insert(Construction::new(progress));
                }
                root.id()
            }
            Look::Missing => {
                if actors.missing.insert(def_id.clone()) {
                    info!(target: "empire_client::render::actors", "actors: no v2 model yet for {def_id}");
                }
                continue;
            }
        };
        actors.by_id.insert(e.id, Instance { root: entity, built, colours, settled_hp: None });
    }
    actors.epoch.finish();
    if std::mem::take(&mut actors.reclaim) {
        commands.run_system_cached(wardrobe::retire);
    }
}

/// The VAT kind behind an entity, if it is a loaded unit, and whether it grazes.
fn actors_kind<'a>(actors: &Actors, library: &'a UnitLibrary, e: &EntityView) -> Option<(&'a KindState, bool)> {
    match actors.looks.get(&look_key(e))? {
        Look::Unit(name, grazer) => library.0.get(library.cast(name, e.id)).map(|kind| (kind, *grazer)),
        _ => None,
    }
}
