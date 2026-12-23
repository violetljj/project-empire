//! Wind sway on reeds, tall grass and shrubs (TASK-258). A prop marked `Sway` gets the same fogged material
//! as other scenery plus a vertex stage that bends it by its `TEXCOORD_1.u` weight (wind.wesl). One wind
//! material per source material, so instancing is unchanged; time comes from Bevy's globals, so the
//! material never changes after it is made.
use std::collections::HashMap;

use bevy::asset::embedded_asset;
use bevy::pbr::{ExtendedMaterial, MaterialExtension};
use bevy::prelude::*;
use bevy::render::render_resource::AsBindGroup;
use bevy::shader::{ShaderRef, load_shader_library};

use super::canopy::soil;
use super::fog::FogImage;
use super::fog_material::FogParams;
use empire_client_core::BattlefieldMap;

pub type WindMaterial = ExtendedMaterial<StandardMaterial, WindExtension>;

/// Vegetation vertex pass: UV1 wind weights on grass, a packed slope on tree stems.
#[derive(Component)]
pub(crate) struct Sway;

/// The fog extension's bindings (the fragment stage is fog_scene.wesl), with the wind vertex stages.
#[derive(Asset, AsBindGroup, Reflect, Debug, Clone)]
pub struct WindExtension {
    #[uniform(120)]
    pub params: FogParams,
    #[texture(121)]
    #[sampler(122)]
    pub fog: Handle<Image>,
}

impl MaterialExtension for WindExtension {
    fn vertex_shader() -> ShaderRef {
        "embedded://empire_render/wind.wesl".into()
    }
    fn prepass_vertex_shader() -> ShaderRef {
        "embedded://empire_render/wind_prepass.wesl".into()
    }
    fn fragment_shader() -> ShaderRef {
        "embedded://empire_render/fog_scene.wesl".into()
    }
}

pub struct WindPlugin;

impl Plugin for WindPlugin {
    fn build(&self, app: &mut App) {
        load_shader_library!(app, "canopy/roots.wesl");
        embedded_asset!(app, "wind.wesl");
        embedded_asset!(app, "wind_prepass.wesl");
        app.add_plugins(MaterialPlugin::<WindMaterial>::default());
        if super::scene() == super::Scene::Battlefield {
            app.add_systems(PostUpdate, (
                soil::impressions,
                soil::settle.before(super::fog_material::fog_scenery::<false>).before(sway_props),
                sway_props,
            ));
        }
    }
}

type Vegetation<'a> = (Entity, &'a MeshMaterial3d<StandardMaterial>, Has<soil::Trunk>);

/// Swaps a swaying prop's glTF material for its wind material once the base has loaded.
fn sway_props(
    mut commands: Commands,
    fog: Option<Res<FogImage>>,
    field: Option<Res<BattlefieldMap>>,
    pending: Query<Vegetation, With<Sway>>,
    standard: Res<Assets<StandardMaterial>>,
    mut wind: ResMut<Assets<WindMaterial>>,
    mut cache: Local<HashMap<AssetId<StandardMaterial>, Handle<WindMaterial>>>,
) {
    let (Some(fog), Some(field)) = (fog, field) else { return };
    if fog.is_changed() {
        cache.clear();
    }
    let map = Vec4::new(field.document.width as f32, field.document.height as f32, 0.0, 0.0);
    for (entity, material, trunk) in &pending {
        let id = material.id();
        let handle = match cache.get(&id) {
            Some(handle) => handle.clone(),
            None => {
                let Some(base) = standard.get(id) else { continue };
                let map = if trunk { map.with_z(soil::BARK) } else { map };
                let handle = wind.add(WindMaterial {
                    base: base.clone(),
                    extension: WindExtension { params: FogParams { map, cut: Vec4::ZERO }, fog: fog.0.clone() },
                });
                cache.insert(id, handle.clone());
                handle
            }
        };
        commands.entity(entity).remove::<MeshMaterial3d<StandardMaterial>>().insert(MeshMaterial3d(handle));
    }
}
