//! Definition and owner choose a cast once. Model variants and occupied
//! streets are placement decisions, not entries in the shared look cache.
use super::{
    ActorFrame, ActorWorld, BattlefieldMap, EntityView, Subject, TEAM_COLOURS, UnitLibrary, canopy,
    hash01, identity, placeholder, unit_look, v2_exists,
};
use bevy::prelude::AssetServer;
use empire_host::runner::ActorLook;
use std::collections::BTreeMap;

/// Which v2 model an entity uses, worked out once per (definition, owner).
#[derive(Clone)]
pub(super) enum Look {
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

pub(super) type Looks = BTreeMap<(u32, i32), Look>;

/// Looks are cached per definition and owner. A captive (TASK-278) is a kind of its own whatever it was
/// before, the bound figure of `v2_captive`, dyed for the seat it was taken from; the changed key also
/// rebuilds a soldier that has just been taken.
const CAPTIVE: u32 = u32::MAX;

pub(super) fn look_key(e: &EntityView) -> (u32, i32) {
    match e.look {
        ActorLook::Captive { former_owner, .. } => (CAPTIVE, former_owner),
        _ => (e.model_index, e.owner_id),
    }
}

impl ActorWorld<'_, '_> {
    pub(super) fn choose_look(
        &mut self,
        frame: &ActorFrame,
        subject: Subject,
        def_id: &str,
        looks: &mut Looks,
    ) -> Look {
        let Subject {
            e,
            observed,
            colours,
        } = subject;
        let field = frame.field;
        let current = frame.host.view;
        let content = current
            .player_view
            .as_deref()
            .and_then(|view| view.resolved_defs.get(def_id))
            .map(|def| def.visual_asset_key.as_str());
        let key = look_key(e);
        let look = looks.get(&key).cloned().unwrap_or_else(|| {
            let look = if key.0 == CAPTIVE {
                unit_look(
                    "v2_captive".to_owned(),
                    false,
                    &mut self.library,
                    &self.assets,
                )
            } else {
                let style = seat(field, e.owner_id).and_then(|s| s.0);
                identity::dedicated(
                    &frame.host,
                    e,
                    observed.map(|id| id.as_ref()),
                    def_id,
                    style,
                    &mut self.library,
                    &self.assets,
                )
                .unwrap_or_else(|| {
                    decide_look(
                        field,
                        def_id,
                        content,
                        e.owner_id,
                        e.id,
                        &mut self.library,
                        &self.assets,
                    )
                })
            };
            looks.insert(key, look.clone());
            look
        });
        colours.map_or(look, |name| Look::Unit(name.to_owned(), false))
    }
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
    let cavalry = if style == "steppe_nomad" {
        "steppe_mangudai"
    } else {
        "knight"
    };
    let role = if key.contains("villager") {
        "villager"
    } else if [
        "cavalry",
        "knight",
        "horse",
        "paladin",
        "mangudai",
        "hussar",
        "camel",
        "cataphract",
        "dragoon",
    ]
    .iter()
    .any(|k| key.contains(k))
    {
        cavalry
    } else if ["archer", "bow", "crossbow", "skirmisher", "javelin"]
        .iter()
        .any(|k| key.contains(k))
    {
        "archer"
    } else if ["spear", "pike", "halberd"].iter().any(|k| key.contains(k)) {
        "spearman"
    } else {
        "shield_swordsman"
    };
    [style, "west_europe"]
        .iter()
        .map(|s| format!("v2_{role}_{s}"))
        .chain(std::iter::once(format!(
            "v2_{cavalry}_{}",
            if cavalry == "knight" {
                "west_europe"
            } else {
                "steppe_nomad"
            }
        )))
        .find(|name| v2_exists(&format!("vat/{name}/vat.json")))
}

/// Units shown by a static model that rides along with them instead of a bake.
/// Carts roll as static models carried along by their unit: the trade cart's visual key also dresses the
/// steppe's packed camp (the content gives `steppe_camp_wagon` the `trade_cart` key).
pub(super) const ROLLING: [&str; 2] = ["trade_cart", "steppe_camp_wagon"];

/// Trees follow the map's species; buildings use their owner's architecture.
pub(super) fn scene_model(key: &str, id: u32, style: Option<&str>) -> Option<(String, f32)> {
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
            let own = style
                .map(|style| format!("ox_cart_{style}"))
                .filter(|name| v2_exists(&format!("models/v2/v2_{name}.glb")));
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
pub(super) fn seat(field: &BattlefieldMap, owner: i32) -> Option<(Option<&str>, usize)> {
    field.seats.iter().find(|s| s.player_id == owner).map(|s| {
        (
            s.architecture_style.as_deref(),
            s.color_index.max(0) as usize % TEAM_COLOURS.len(),
        )
    })
}

/// The visual key of a definition: the content's key when the opening used it, else the id itself.
fn visual_key<'a>(field: &'a BattlefieldMap, def_id: &'a str) -> &'a str {
    use empire_contracts::map::MapDocument;
    use std::sync::{Arc, Mutex, Weak};
    struct Index {
        map: Weak<MapDocument>,
        definitions: BTreeMap<String, usize>,
    }
    static INDEX: Mutex<Index> = Mutex::new(Index {
        map: Weak::new(),
        definitions: BTreeMap::new(),
    });
    let mut index = INDEX.lock().expect("actor visual index");
    let map = Arc::downgrade(&field.document);
    if !index.map.ptr_eq(&map) {
        index.map = map;
        index.definitions.clear();
        for (i, entity) in field.initial_entities.iter().enumerate() {
            index.definitions.entry(entity.def_id.clone()).or_insert(i);
        }
    }
    index.definitions.get(def_id).map_or(def_id, |&i| {
        field.initial_entities[i].visual_asset_key.as_str()
    })
}

/// The key a definition's model is found by: its own id when the owner's set has a model made for it
/// (the 玄曜 official and ward buildings, the 新月 well), else the content's visual key. The opening
/// carries that key for its own entities; for anything built or trained later it comes from the seat's
/// resolved definitions (`content`), so a theme garrison stands as barracks rather than a placeholder.
fn model_key<'a>(
    field: &'a BattlefieldMap,
    def_id: &'a str,
    style: Option<&str>,
    content: Option<&'a str>,
) -> &'a str {
    let own = style.is_some_and(|s| {
        v2_exists(&format!("models/v2/v2_{def_id}_{s}.glb"))
            || v2_exists(&format!("vat/v2_{def_id}_{s}/vat.json"))
    });
    if own {
        return def_id;
    }
    match visual_key(field, def_id) {
        key if key != def_id => key,
        _ => content.filter(|key| !key.is_empty()).unwrap_or(def_id),
    }
}

fn decide_look(
    field: &BattlefieldMap,
    def_id: &str,
    content: Option<&str>,
    owner: i32,
    id: u32,
    library: &mut UnitLibrary,
    assets: &AssetServer,
) -> Look {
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
        None if placeholder::definition(def_id).is_some_and(|d| d.building) => {
            return Look::Placeholder;
        }
        None => {
            let Some(style) = style else {
                return Look::Missing;
            };
            let Some(name) = unit_model(key, style) else {
                return Look::Missing;
            };
            name
        }
    };
    unit_look(name, grazer, library, assets)
}
