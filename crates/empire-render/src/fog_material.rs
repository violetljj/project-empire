//! Fog of war on scenery. Every standard material that appears under the battlefield (glTF buildings,
//! trees, rocks, props, team-colour slots, water) is swapped for the same material wrapped in a fog
//! extension, so scenery at the edge of vision darkens with the ground beneath it. One fogged material
//! per source material, so instancing is unchanged. VAT units keep their own material: the host only
//! publishes enemy units in view, and the player's own units are always in view.
use std::collections::HashMap;

use bevy::asset::embedded_asset;
use bevy::gltf::GltfMaterialName;
use bevy::pbr::{ExtendedMaterial, MaterialExtension};
use bevy::prelude::*;
use bevy::render::render_resource::{AsBindGroup, ShaderType};
use bevy::shader::ShaderRef;

use super::fog::FogImage;
use super::wind::Sway;
use empire_client_core::BattlefieldMap;

pub type FoggedMaterial = ExtendedMaterial<StandardMaterial, FogExtension>;
pub type SiteMaterial = ExtendedMaterial<StandardMaterial, FogExtension<true>>;

#[derive(Clone, Copy, Debug, ShaderType, Reflect)]
pub struct FogParams {
    /// x, y map size in tiles; z identifies the water surface.
    pub map: Vec4,
    /// A building under construction (`feedback.rs`): x the world height it has reached, y 1 to cut
    /// everything above it, z its base height. Zero for all other scenery.
    pub cut: Vec4,
}

#[derive(Asset, AsBindGroup, Reflect, Debug, Clone)]
pub struct FogExtension<const SITE: bool = false> {
    #[uniform(120)]
    pub params: FogParams,
    #[texture(121)]
    #[sampler(122)]
    pub fog: Handle<Image>,
}

impl<const SITE: bool> MaterialExtension for FogExtension<SITE> {
    // The ordinary prepass knows nothing of the moving cut plane. If it writes the entire
    // roof into depth, discarded fragments leave a black silhouette over the yard.
    fn enable_prepass() -> bool { !SITE }
    fn enable_shadows() -> bool { !SITE }

    fn fragment_shader() -> ShaderRef {
        "embedded://empire_render/fog_scene.wesl".into()
    }
}

pub struct FogMaterialPlugin;

impl Plugin for FogMaterialPlugin {
    fn build(&self, app: &mut App) {
        embedded_asset!(app, "fog_scene.wesl");
        app.add_plugins((MaterialPlugin::<FoggedMaterial>::default(), MaterialPlugin::<SiteMaterial>::default()));
        if super::scene() == super::Scene::Battlefield {
            app.add_systems(PostUpdate, fog_scenery::<false>);
        }
    }
}

type Scenery<'a> = (Entity, &'a MeshMaterial3d<StandardMaterial>, Option<(&'a GltfMaterialName, &'a Mesh3d)>);

/// Runs after scene spawning and the team-colour swap. A material still loading is retried next frame.
pub(crate) fn fog_scenery<const STUDIO: bool>(
    mut commands: Commands,
    fog: Option<Res<FogImage>>,
    field: Option<Res<BattlefieldMap>>,
    // Every standard material not yet swapped; swapped entities leave the query, so this stays small.
    // Swaying props take their own swap (wind.rs).
    unswapped: Query<Scenery, Without<Sway>>,
    (standard, mut meshes): (Res<Assets<StandardMaterial>>, ResMut<Assets<Mesh>>),
    mut fogged: ResMut<Assets<FoggedMaterial>>,
    mut cache: Local<HashMap<AssetId<StandardMaterial>, Handle<FoggedMaterial>>>,
) {
    let Some(fog) = fog else { return };
    if fog.is_changed() {
        cache.clear();
    }
    let map = if STUDIO {
        // The review plate straddles the world origin. Its white texel removes
        // fog but not the physical board edge, even when a host map is present.
        Vec4::new(1.0, 1.0, 0.0, -1.0)
    } else {
        let Some(field) = field else { return };
        Vec4::new(field.document.width as f32, field.document.height as f32, 0.0, 0.0)
    };
    for (entity, material, primitive) in &unswapped {
        let id = material.id();
        let handle = match cache.get(&id) {
            Some(handle) => handle.clone(),
            None => {
                let Some(mut base) = standard.get(id).cloned() else { continue };
                // Each crown GLB has a single leaf primitive and its own material. Derive
                // the volume shading once here, not once per tree or once per frame.
                if let Some((slot, mesh)) = primitive
                    && let Some(crown) = super::canopy::Crown::from_slot(&slot.0)
                {
                    let Some(mut mesh) = meshes.get_mut(mesh.id()) else { continue };
                    crown.finish(&mut mesh, &mut base);
                }
                let handle = fogged.add(FoggedMaterial {
                    base,
                    extension: FogExtension { params: FogParams { map, cut: Vec4::ZERO }, fog: fog.0.clone() },
                });
                cache.insert(id, handle.clone());
                handle
            }
        };
        commands.entity(entity).remove::<MeshMaterial3d<StandardMaterial>>().insert(MeshMaterial3d(handle));
    }
}
