//! House tiers (TASK-249 part 1): a house shows the level the resident city gives it.
//!
//! Tier 1 is the cottage or small ger, tier 2 the neighbourhood's trades and homes,
//! tier 3 the two-storey house or the great ger with its horse-tail standard. The tier comes
//! from the host's city view, which covers the local seat's own houses; anyone else's house, and a
//! house the city has not ranked, keeps the tier-2 model. A missing tier model falls back to tier 2.
use bevy::prelude::*;
use bevy::world_serialization::WorldAssetRoot;
use empire_client_core::HostRuntime;
use empire_contracts::generated::AgeId;
use std::collections::BTreeMap;

use super::actors::{v2_exists, ActorMark};
use super::feedback::BuildingModel;
use super::lab::Team;

mod borough;
mod rhythm;
pub(super) use rhythm::residential_lot;
pub(super) use borough::neighbour;

/// What a house actor currently shows: its owner's architecture, the tier, and the model path.
#[derive(Component)]
pub(super) struct HouseLook {
    pub style: String,
    pub tier: Option<i32>,
    pub lot: u32,
    pub path: String,
}

impl HouseLook {
    /// Door centre along the model's +X axis, in milli-tiles. Western lots use
    /// arc_door jambs (croft: door boards) after ford_lots.shop_plinth has
    /// reserved the stall on the right and aegis_keel.streams has centred it.
    pub(super) fn door_milli(&self) -> i16 {
        match self.path.strip_prefix("patina/assets/models/lot-") {
            Some("potter.glb" | "thatcher.glb") => -389,
            Some("grower.glb") => -518,
            Some("weaver.glb") => -502,
            Some("inn.glb") => -223,
            Some("baker.glb") => 98,
            Some("malt.glb") => 93,
            Some("flax.glb") => 105,
            Some("oriel.glb") => -488,
            Some("vintner.glb") => -535,
            _ => borough::door_milli(self),
        }
    }

    /// Scale the house child, not the plot: the scaffold measures the actual
    /// roof and the chimney attachment uses this same local-to-world rise.
    pub(super) fn height_scale(&self) -> f32 {
        if !self.path.starts_with("patina/assets/models/lot-") {
            return borough::height_scale(self);
        }
        let course = (self.lot / 4) as f32;
        let base = match self.tier {
            Some(1) if self.path.ends_with("lot-oriel.glb") => 0.86,
            Some(1) if self.path.ends_with("lot-vintner.glb") => 0.89,
            Some(1) => 0.94,
            Some(3) if self.lot.is_multiple_of(4) => 0.98, // lower cross gable
            Some(3) if self.lot % 4 == 1 => 1.05, // paired inn gables
            Some(3) => 1.02,
            _ => 0.96,
        };
        base + 0.02 * course
    }
}

/// A four-bay street has one tall double gable, a lower planted terrace
/// and two intermediate roof lines. Offset the next street asymmetrically:
/// x + z alone would give an entire diagonal street the very same roof.
pub(super) fn house_address(x: i32, z: i32) -> u32 {
    let cross = z.div_euclid(2000).rem_euclid(4) as usize;
    let bay = (x.div_euclid(2000) + [0, 2, 3, 1][cross]).rem_euclid(4) as u32;
    // Use the whole address to vary the rise even on a regular 2x2 grid.
    let mix = (x as u32).wrapping_mul(0x9e37_79b9) ^ (z as u32).wrapping_mul(0x85eb_ca6b);
    let course = (mix ^ (mix >> 16)) % 5;
    bay + 4 * course
}

const STORES: [&str; 5] = ["granary", "sheaf", "linen", "herbal", "tally"];

pub(crate) fn store_kind(lot: u32) -> &'static str {
    STORES[lot as usize % STORES.len()]
}

// Traders belong to an address, not the order the user clicked Build.
pub(super) fn address(x: i32, z: i32) -> u32 {
    // A legal gap moves one or two bays, never a full period in either
    // direction. Stagger parallel rows without reshuffling existing roofs.
    let homes = (x.div_euclid(2000) + z.div_euclid(2000)).rem_euclid(12);
    let period = STORES.len() as i32;
    let shops = (x.div_euclid(3000) + 2*z.div_euclid(3000) + 3).rem_euclid(period);
    (homes * period + shops) as u32
}

pub(super) fn has_ward() -> bool {
    v2_exists("patina/assets/models/lot-baker.glb")
}

fn lot_model(name: &str) -> Option<String> {
    let path = format!("patina/assets/models/lot-{name}.glb");
    v2_exists(&path).then_some(path)
}

pub(super) fn public_lot(style: Option<&str>, role: &str, lot: u32) -> Option<String> {
    // The independent scales belong to the neutral post, not the local player.
    if style.is_none() && role == "neutral_market" {
        return lot_model(role);
    }
    if style != Some("west_europe") {
        return None;
    }
    match role {
        "granary" => {
            let base = lot_model(role)?;
            lot_model(store_kind(lot)).or(Some(base))
        }
        // Both trading halls share a footprint and the same awning anchors.
        // An address keeps its own identity when neighbouring lots change.
        "market" if lot % 2 == 1 => lot_model("weigh").or_else(|| lot_model(role)),
        "farm" => lot_model(["farm", "barley", "glean"][lot as usize % 3]).or_else(|| lot_model(role)),
        "market" | "mill" | "blacksmith" | "stable" | "archery_range"
        | "siege_workshop" | "chapter_house" | "estate_manor" | "aegis_hospital" | "mining_camp"
        | "lumber_camp" | "jousting_arena" => lot_model(role),
        _ => None,
    }
}

fn residence(tier: Option<i32>, lot: u32) -> &'static str {
    // Each column is one household's progression. Every upgrade changes
    // silhouette and increases the ridge height at that address.
    let bay = lot as usize % 4;
    // Some trades appear first as a squat family shop; at other addresses
    // they only move in once trade supports a loft. Never repeat a tier.
    let early = matches!(lot / 4, 1 | 4);
    match tier {
        Some(1) if bay == 3 && early => "oriel",
        Some(1) if bay == 2 && !early => "vintner",
        Some(1) => ["thatcher", "malt", "potter", "flax"][bay],
        Some(3) => ["grower", "inn", "baker", "weaver"][bay],
        _ if bay == 3 && !early => "oriel",
        _ if bay == 2 && early => "vintner",
        _ => ["malt", "weaver", "grower", "baker"][bay],
    }
}

#[test]
fn upgrades_change_the_house_at_every_address() {
    for lot in 0..20 {
        let middle = residence(Some(2), lot);
        assert_ne!(middle, residence(Some(1), lot));
        assert_ne!(middle, residence(Some(3), lot));
    }
}

#[test]
fn a_new_district_has_different_workshops_before_the_first_upgrade() {
    let homes = |tier| (0..20).map(|lot| residence(Some(tier), lot))
        .collect::<std::collections::BTreeSet<_>>();
    assert_eq!(homes(1).len(), 6);
    assert_eq!(homes(2).len(), 6);
}

#[test]
fn touching_cottages_and_linked_stores_do_not_clone_their_neighbour() {
    for tile in 0..24 {
        let x = tile * 1000;
        let a = house_address(x, x);
        for step in 2..=5 {
            for (u, v) in [(x + step*1000, x), (x, x + step*1000)] {
                let b = house_address(u, v);
                for tier in [Some(1), Some(2), Some(3)] {
                    assert_ne!(residence(tier, a), residence(tier, b));
                }
                if step >= 3 {
                    assert_ne!(store_kind(address(x, x)), store_kind(address(u, v)));
                }
            }
        }
    }
}

/// An address retains its trade across rebuilds. Legacy sets keep their old selector.
pub(super) fn model(style: &str, tier: Option<i32>, id: u32, lot: u32) -> Option<String> {
    if style == "west_europe" && has_ward() && let Some(path) = lot_model(residence(tier, lot)) {
        return Some(path);
    }
    let path = |name: String| format!("models/v2/v2_{name}.glb");
    let base = path(format!("house_{style}"));
    // A partial install must still try the original household at this tier.
    if let Some(extra) = borough::alternate(style, tier, lot).filter(|p| v2_exists(p)) {
        return Some(extra);
    }
    let tiered = match tier {
        Some(1) => Some(path(format!("house_{style}_tier1"))),
        Some(3) => Some(path(format!("house_{style}_tier3"))),
        _ => match borough::middle(style, id, lot) {
            0 => None,
            k => Some(path(format!("house_{style}_v{}", k + 1))),
        },
    };
    tiered.filter(|p| v2_exists(p)).or_else(|| v2_exists(&base).then_some(base))
}

/// Swap a house's model when its tier changes. The new model is measured again for its marks.
pub(super) fn retier(
    mut commands: Commands,
    runtime: Option<Res<HostRuntime>>,
    assets: Res<AssetServer>,
    mut houses: Query<(Entity, &ActorMark, &mut HouseLook, &mut BuildingModel)>,
    teams: Query<&Team>,
) {
    let Some(runtime) = runtime else { return };
    let sample = runtime.sample_view();
    let city = &sample.current.city_entities;
    for (root, mark, mut look, mut building) in &mut houses {
        let tier = city.get(&mark.id).and_then(|c| c.house_tier);
        if tier == look.tier {
            continue;
        }
        look.tier = tier;
        let Some(path) = model(&look.style, tier, mark.id, look.lot) else { continue };
        if path == look.path {
            continue;
        }
        look.path = path;
        replace(&mut commands, &assets, &teams, root, &mut building, &look.path, look.height_scale());
        info!(target: "empire_client::render::houses", "houses: {} now tier {:?}", mark.id, tier);
    }
}

fn replace(commands: &mut Commands, assets: &AssetServer, teams: &Query<&Team>, root: Entity, building: &mut BuildingModel, path: &str, rise: f32) {
    let team = teams.get(building.model).ok().map(|t| t.0);
    commands.entity(building.model).despawn();
    let fresh = commands.spawn((WorldAssetRoot(assets.load(GltfAssetLabel::Scene(0).from_asset(path.to_owned()))), Transform::from_scale(Vec3::new(1., rise, 1.)))).id();
    if let Some(team) = team {
        commands.entity(fresh).insert(Team(team));
    }
    commands.entity(root).add_child(fresh);
    building.model = fresh;
    building.height = None;
}

/// PlayerView only publishes the viewer's age. Never infer another seat's age from ours.
#[derive(Component)]
pub(super) struct TownHall {
    style: String,
    owner: i32,
    stage: Stage,
    pub path: String,
}

/// The desktop oath is sworn once, at the third stage, and retained at
/// the fourth. This is a visual choice only; the rules own the unlocks.
#[derive(Clone, Copy, PartialEq, Eq)]
struct Stage {
    age: AgeId,
    spur: bool,
}

type Seat<'a> = (i32, AgeId, &'a BTreeMap<String, String>);

impl Stage {
    fn observed(owner: i32, seat: Option<Seat>) -> Self {
        let Some((_, age, oaths)) = seat.filter(|(id, ..)| *id == owner) else {
            return Self { age: AgeId::Dark, spur: false };
        };
        Self { age, spur: oaths.get("castle").is_some_and(|id| id == "knightly_order") }
    }

    fn council(self) -> &'static str {
        match self.age {
            AgeId::Dark => "hall-hamlet",
            AgeId::Feudal => "hall-league",
            AgeId::Castle if self.spur => "hall-spur",
            AgeId::Castle => "hall-elm",
            AgeId::Imperial if self.spur => "hall-spur-royal",
            AgeId::Imperial => "hall-elm-royal",
        }
    }
}

fn hall_path(style: &str, stage: Stage) -> String {
    if style == "west_europe" && let Some(path) = lot_model(stage.council()) {
        return path;
    }
    let stem = format!("models/v2/v2_town_center_{style}");
    let ages: &[&str] = match stage.age {
        AgeId::Dark => &[],
        AgeId::Feudal => &["feudal"],
        AgeId::Castle | AgeId::Imperial => &["castle", "feudal"],
    };
    ages.iter().map(|suffix| format!("{stem}_{suffix}.glb"))
        .find(|path| v2_exists(path)).unwrap_or_else(|| format!("{stem}_dark.glb"))
}

impl TownHall {
    pub fn new(style: &str, owner: i32, seat: Option<Seat>) -> Self {
        let stage = Stage::observed(owner, seat);
        Self { style: style.to_owned(), owner, stage, path: hall_path(style, stage) }
    }
}

pub(super) fn advance_halls(
    mut commands: Commands,
    runtime: Option<Res<HostRuntime>>,
    assets: Res<AssetServer>,
    mut halls: Query<(Entity, &mut TownHall, &mut BuildingModel), Without<super::feedback::Construction>>,
    teams: Query<&Team>,
) {
    if halls.is_empty() { return; }
    let Some(runtime) = runtime else { return };
    let sample = runtime.sample_view();
    let Some(view) = sample.current.player_view.as_deref() else { return };
    let stage = Stage::observed(view.player_id, Some((view.player_id, view.age, &view.chosen_age_branches)));
    for (root, mut hall, mut building) in &mut halls {
        if hall.owner != view.player_id || hall.stage == stage { continue; }
        hall.stage = stage;
        let path = hall_path(&hall.style, stage);
        if path != hall.path {
            replace(&mut commands, &assets, &teams, root, &mut building, &path, 1.);
            hall.path = path;
        }
    }
}

#[test]
fn oaths_carry_to_the_crown_but_do_not_change_other_seats() {
    for (order, third, fourth) in [
        ("knightly_order", "hall-spur", "hall-spur-royal"),
        ("monastic_order", "hall-elm", "hall-elm-royal"),
    ] {
        let choices = BTreeMap::from([("castle".into(), order.into())]);
        let hall = |owner, age| Stage::observed(owner, Some((7, age, &choices))).council();
        assert_eq!(hall(7, AgeId::Feudal), "hall-league");
        assert_eq!(hall(7, AgeId::Castle), third);
        assert_eq!(hall(7, AgeId::Imperial), fourth);
        assert_eq!(hall(3, AgeId::Imperial), "hall-hamlet");
    }
}
