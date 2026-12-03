//! Fog of war on scenery. Every standard material that appears under the battlefield (glTF buildings,
//! trees, rocks, props, team-colour slots, water) is swapped for the same material wrapped in a fog
//! extension, so scenery at the edge of vision darkens with the ground beneath it. One fogged material
//! per source material, so instancing is unchanged. VAT units keep their own material: the host only
//! publishes enemy units in view, and the player's own units are always in view.
use std::collections::HashMap;

use bevy::asset::embedded_asset;
use bevy::pbr::{ExtendedMaterial, MaterialExtension};
use bevy::prelude::*;
use bevy::render::render_resource::{AsBindGroup, ShaderType};
use bevy::shader::ShaderRef;

use super::fog::FogImage;
use super::wind::Sway;
use empire_client_core::BattlefieldMap;

pub type FoggedMaterial = ExtendedMaterial<StandardMaterial, FogExtension>;

#[derive(Clone, Copy, Debug, ShaderType, Reflect)]
pub struct FogParams {
    /// x, y map size in tiles.
    pub map: Vec4,
    /// A building under construction (`feedback.rs`): x the world height it has reached, y 1 to cut
    /// everything above it, z its base height. Zero for all other scenery.
    pub cut: Vec4,
}

#[derive(Asset, AsBindGroup, Reflect, Debug, Clone)]
pub struct FogExtension {
    #[uniform(120)]
    pub params: FogParams,
    #[texture(121)]
    #[sampler(122)]
    pub fog: Handle<Image>,
}

impl MaterialExtension for FogExtension {
    fn fragment_shader() -> ShaderRef {
        "embedded://empire_render/fog_scene.wesl".into()
    }
}

pub struct FogMaterialPlugin;

impl Plugin for FogMaterialPlugin {
    fn build(&self, app: &mut App) {
        embedded_asset!(app, "fog_scene.wesl");
        app.add_plugins(MaterialPlugin::<FoggedMaterial>::default());
        if super::scene() == super::Scene::Battlefield {
            app.add_systems(PostUpdate, fog_scenery);
        }
    }
}

/// Runs after scene spawning and the team-colour swap. A material still loading is retried next frame.
fn fog_scenery(
    mut commands: Commands,
    fog: Option<Res<FogImage>>,
    field: Option<Res<BattlefieldMap>>,
    // Every standard material not yet swapped; swapped entities leave the query, so this stays small.
    // Swaying props take their own swap (wind.rs).
    unswapped: Query<(Entity, &MeshMaterial3d<StandardMaterial>), Without<Sway>>,
    standard: Res<Assets<StandardMaterial>>,
    mut fogged: ResMut<Assets<FoggedMaterial>>,
    mut cache: Local<HashMap<AssetId<StandardMaterial>, Handle<FoggedMaterial>>>,
) {
    let (Some(fog), Some(field)) = (fog, field) else { return };
    if fog.is_changed() {
        cache.clear();
    }
    let map = Vec4::new(field.document.width as f32, field.document.height as f32, 0.0, 0.0);
    for (entity, material) in &unswapped {
        let id = material.id();
        let handle = match cache.get(&id) {
            Some(handle) => handle.clone(),
            None => {
                let Some(base) = standard.get(id) else { continue };
                let handle = fogged.add(FoggedMaterial {
                    base: base.clone(),
                    extension: FogExtension { params: FogParams { map, cut: Vec4::ZERO }, fog: fog.0.clone() },
                });
                cache.insert(id, handle.clone());
                handle
            }
        };
        commands.entity(entity).remove::<MeshMaterial3d<StandardMaterial>>().insert(MeshMaterial3d(handle));
    }
}
