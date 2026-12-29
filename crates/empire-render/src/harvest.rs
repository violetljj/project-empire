//! A farm already has a planted, dressed model. Its standing crop moves in
//! place; don't cover the authored furrows or the footpath with a second field.
use std::collections::HashMap;

use crate::actors::ActorMark;
use crate::battlefield::settlement::Plot;
use bevy::{
    gltf::GltfMaterialName,
    mesh::{MeshTag, MeshVertexAttribute, MeshVertexBufferLayoutRef, VertexFormat},
    prelude::*,
    render::render_resource::{RenderPipelineDescriptor, SpecializedMeshPipelineError},
    shader::Shader,
    world_serialization::{WorldAssetRoot, WorldInstanceReady},
};

mod baskets;
mod blades;
mod reach;
mod shift;
pub(crate) mod station;
mod workbench;

pub(crate) const BLADE: MeshVertexAttribute = MeshVertexAttribute::new(
    "Vertex_Blade",
    0x6372_6f70_5f78_7a01,
    VertexFormat::Unorm8x4,
);
const WIND: Handle<Shader> = bevy::asset::uuid_handle!("58be5823-cbdd-48eb-90c9-21418baef53d");

pub(crate) fn install(app: &mut App) {
    app.world_mut()
        .resource_mut::<Assets<Shader>>()
        .insert(
            WIND.id(),
            Shader::from_wesl(
                include_str!("harvest/wind.wesl"),
                "embedded://empire_render/harvest/wind.wesl",
            ),
        )
        .expect("UUID shader handles are not generational");
    app.init_resource::<shift::Shift>()
        .add_observer(plant)
        .add_systems(
            PostUpdate,
            (
                fit,
                (shift::tend, baskets::pack).chain(),
                workbench::place
                    .before(TransformSystems::Propagate)
                    .before(crate::fog_material::fog_scenery::<false>),
            )
                .before(bevy::asset::AssetEventSystems),
        );
}

// Retain all the standard (possibly compressed) attributes at the locations
// chosen for this pass. Fog, cutout, damage and the PBR fragment stay intact.
pub(crate) fn specialize(
    descriptor: &mut RenderPipelineDescriptor,
    layout: &MeshVertexBufferLayoutRef,
) -> Result<(), SpecializedMeshPipelineError> {
    let blade = layout.0.get_layout(&[BLADE.at_shader_location(8)])?;
    descriptor.vertex.buffers[0]
        .attributes
        .extend(blade.attributes);
    descriptor.vertex.shader = WIND;
    Ok(())
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
enum Crop {
    Ford,
    Grain,
    Rice,
    Vines,
    Maize,
    Garden,
    Millet,
    Legacy,
}

impl Crop {
    fn from_model(stem: &str) -> Option<Self> {
        Some(match stem {
            "lot-farm" | "lot-barley" | "lot-glean" => Self::Ford,
            "v2_farm_nordic_viking" | "v2_farm_ironforge_guild" => Self::Grain,
            "v2_farm_east_asia" => Self::Rice,
            "v2_farm_byzantine_med" => Self::Vines,
            "v2_farm_meso_sun" => Self::Maize,
            "v2_farm_desert_oasis" => Self::Garden,
            "v2_farm_steppe_nomad" => Self::Millet,
            "v2_farm_west_europe" => Self::Legacy,
            _ => return None,
        })
    }
}

#[derive(Component)]
struct Field {
    root: Entity,
    id: u32,
    crop: Crop,
}

fn plant(
    ready: On<WorldInstanceReady>,
    mut commands: Commands,
    models: Query<(&WorldAssetRoot, &ChildOf)>,
    lots: Query<(&Plot, &ActorMark)>,
    children: Query<&Children>,
    slots: Query<&GltfMaterialName, With<Mesh3d>>,
) {
    let Ok((model, parent)) = models.get(ready.entity) else {
        return;
    };
    let root = parent.parent();
    let Ok((plot, mark)) = lots.get(root) else {
        return;
    };
    // Camps and other specialty lots can borrow a farm mesh.
    if !plot.field() {
        return;
    }
    let Some(crop) = model
        .0
        .path()
        .and_then(|p| p.path().file_stem()?.to_str())
        .and_then(Crop::from_model)
    else {
        return;
    };
    let slot = if crop == Crop::Ford {
        "MAT_FORD_LEAVES"
    } else {
        "MAT_BUILDING_ATLAS"
    };
    for part in children.iter_descendants(ready.entity) {
        if slots.get(part).is_ok_and(|name| name.0 == slot) {
            commands.entity(part).insert((
                Field {
                    root,
                    id: mark.id,
                    crop,
                },
                MeshTag::new(0),
            ));
        }
    }
}

type Fresh = Or<(Added<Field>, Changed<Mesh3d>)>;

// Run after the ready observers: in particular, do not cache the atlas
// before its team colours are baked. Never modify a shared source mesh.
fn fit(
    mut fields: Query<(&Field, &mut Mesh3d), Fresh>,
    mut meshes: ResMut<Assets<Mesh>>,
    mut cache: Local<HashMap<AssetId<Mesh>, Handle<Mesh>>>,
    map: Option<Res<empire_client_core::BattlefieldMap>>,
    reports: Res<crate::regiments::BattleReports>,
) {
    if reports.reloaded || map.is_none_or(|m| m.is_changed()) {
        cache.clear();
    }
    for (field, mut part) in &mut fields {
        let source = part.id();
        if let Some(handle) = cache.get(&source) {
            part.0 = handle.clone();
            continue;
        }
        let Some(mesh) = meshes.get(source) else {
            continue;
        };
        if mesh.contains_attribute(BLADE) {
            continue;
        }
        let Some(weights) = blades::weights(field.crop, mesh) else {
            continue;
        };
        let mut mesh = mesh.clone();
        mesh.insert_attribute(BLADE, bevy::mesh::VertexAttributeValues::Unorm8x4(weights));
        let handle = meshes.add(mesh);
        cache.insert(source, handle.clone());
        part.0 = handle;
    }
}
