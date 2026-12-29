//! Unit VAT cache. Queue each cast once and promote it only after the
//! source glTF, textures, meshes, materials and formation LODs are ready.
use super::{
    Actors, EntityView, Look, Looks, TEAM_COLOURS, VatBake, VatUnitKind, asset_root, look_key,
    v2_exists, vat,
};
use crate::vat::VatMaterial;
use bevy::gltf::{Gltf, GltfMaterial};
use bevy::prelude::*;
use std::collections::BTreeMap;

pub(super) enum KindState {
    Loading {
        gltf: Handle<Gltf>,
        textures: vat::pages::Atlas,
        bake: VatBake,
    },
    Ready(VatUnitKind),
    Failed,
}

#[derive(Resource, Default)]
pub(super) struct UnitLibrary(
    pub(super) BTreeMap<String, KindState>,
    pub(super) BTreeMap<String, [String; 2]>,
);

impl UnitLibrary {
    // Keep definition, selection and simulation identity independent of the casting.
    pub(super) fn cast<'a>(&'a self, name: &'a str, id: u32) -> &'a str {
        self.1
            .get(name)
            .map_or(name, |pair| &pair[(id & 1) as usize])
    }
}

/// A VAT unit look, its bake queued for loading the first time the kind is seen.
pub(super) fn unit_look(
    name: String,
    grazer: bool,
    library: &mut UnitLibrary,
    assets: &AssetServer,
) -> Look {
    let pair = [format!("{name}_man"), format!("{name}_woman")];
    if pair.iter().all(|n| {
        v2_exists(&format!("vat/{n}/vat.json")) && v2_exists(&format!("models/v2/{n}.glb"))
    }) {
        for member in &pair {
            queue_unit(member, library, assets);
        }
        if pair
            .iter()
            .all(|n| !matches!(library.0.get(n), Some(KindState::Failed)))
        {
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
pub(super) fn load_unit_kinds(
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
        let KindState::Loading {
            gltf: handle,
            textures,
            bake,
        } = state
        else {
            continue;
        };
        if upload.assets.load_state(handle.id()).is_failed()
            || textures.failed(&upload.assets, name)
        {
            // Reconsider the alias once. Do not queue the broken bake every frame.
            *state = KindState::Failed;
            actors.looks.retain(|_, look| {
                !matches!(look, Look::Unit(unit, _) if unit == name
                || casts.get(unit).is_some_and(|pair| pair.contains(name)))
            });
            casts.retain(|_, pair| !pair.contains(name));
            continue;
        }
        let Some(gltf) = gltfs.get(&*handle) else {
            continue;
        };
        let Some(pair) = textures.prepare(name, bake, gltf, &meshes, &mut upload) else {
            continue;
        };
        let KindState::Loading {
            gltf: handle,
            textures,
            bake,
        } = std::mem::replace(state, KindState::Failed)
        else {
            continue;
        };
        *state = match vat::build_unit_kind(
            bake,
            gltf,
            &skins,
            &upload.primitives,
            &gltf_materials,
            &mut meshes,
            &mut materials,
            pair,
            &TEAM_COLOURS,
        ) {
            Ok(mut kind) => {
                textures.rekey(&kind, &mut meshes);
                kind.hitch(gltf, &upload.primitives, &mut meshes);
                formation.register(name, &kind, gltf, &upload.primitives, &meshes);
                vat::formation::localize_near(&kind, &mut meshes);
                if std::env::var_os("EMPIRE_VAT_TIMINGS").is_some() {
                    info!(
                        "EMPIRE_VAT_DRAWABLE name={name} paired={}",
                        kind.bake.params.paired
                    );
                }
                KindState::Ready(kind)
            }
            // Meshes or materials inside the glTF still loading: try again next frame.
            Err(bake) => KindState::Loading {
                gltf: handle,
                textures,
                bake: *bake,
            },
        };
    }
}

/// The VAT kind behind an entity, if it is a loaded unit, and whether it grazes.
pub(super) fn actors_kind<'a>(
    actors: &Actors,
    library: &'a UnitLibrary,
    e: &EntityView,
) -> Option<(&'a KindState, bool)> {
    library.kind(&actors.looks, e)
}

impl UnitLibrary {
    pub(super) fn kind(&self, looks: &Looks, e: &EntityView) -> Option<(&KindState, bool)> {
        match looks.get(&look_key(e))? {
            Look::Unit(name, grazer) => self
                .0
                .get(self.cast(name, e.id))
                .map(|kind| (kind, *grazer)),
            _ => None,
        }
    }
}
