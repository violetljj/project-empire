//! Queue the masked building pipeline with the opening town, before a pan to
//! the first vineyard. Otherwise the depth prepass can beat the more expensive
//! colour shader by several seconds, leaving a solid black silhouette.
use crate::fog_material::FoggedMaterial;
use bevy::camera::visibility::NoFrustumCulling;
use bevy::gltf::GltfMaterialName;
use bevy::light::NotShadowCaster;
use bevy::prelude::*;

#[derive(Default)]
pub(super) enum Warmup {
    #[default]
    Waiting,
    Queued(Entity, u8),
    Finished,
}

type Atlas<'a> = (&'a GltfMaterialName, &'a Mesh3d, &'a MeshMaterial3d<FoggedMaterial>);

pub(super) fn prepare(
    mut commands: Commands,
    mut state: Local<Warmup>,
    buildings: Query<Atlas, Added<MeshMaterial3d<FoggedMaterial>>>,
    mut materials: ResMut<Assets<FoggedMaterial>>,
) {
    match *state {
        Warmup::Finished => return,
        Warmup::Queued(entity, frames) => {
            // Only submission needs a live instance. The pipeline cache owns
            // compilation afterwards, even on a slow driver.
            if frames == 0 {
                commands.entity(entity).try_despawn();
                *state = Warmup::Finished;
            } else {
                *state = Warmup::Queued(entity, frames - 1);
            }
            return;
        }
        Warmup::Waiting => {}
    }
    for (name, mesh, material) in &buildings {
        if name.0 != super::ATLAS_MATERIAL {
            continue;
        }
        let Some(source) = materials.get(material.id()) else { continue };
        if source.base.emissive_texture.is_some() || source.base.normal_map_texture.is_none() {
            continue;
        }
        // Share the actual vertex layout, textures and fog bindings. Queue
        // outside the clip volume, without a shadow or any game components.
        let mut sample = source.clone();
        sample.base.alpha_mode = AlphaMode::Mask(0.5);
        debug!("preparing masked atlas pipeline with {:?}", mesh.id());
        let entity = commands
            .spawn((
                mesh.clone(),
                MeshMaterial3d(materials.add(sample)),
                Transform::from_xyz(0., -100_000., 0.),
                NoFrustumCulling,
                NotShadowCaster,
            ))
            .id();
        *state = Warmup::Queued(entity, 8);
        break;
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::fog_material::{FogExtension, FogParams};

    #[test]
    fn one_masked_submission_leaves_the_original_material_and_no_extra_draw() {
        let mut app = App::new();
        app.init_resource::<Assets<FoggedMaterial>>().add_systems(Update, prepare);
        let handle = app.world_mut().resource_mut::<Assets<FoggedMaterial>>().add(FoggedMaterial {
            base: StandardMaterial { normal_map_texture: Some(default()), ..default() },
            extension: FogExtension { params: FogParams { map: Vec4::ONE, cut: Vec4::ZERO }, fog: default() },
        });
        for _ in 0..3 {
            app.world_mut().spawn((
                GltfMaterialName(super::super::ATLAS_MATERIAL.into()),
                Mesh3d::default(),
                MeshMaterial3d(handle.clone()),
            ));
        }
        app.update();
        let mut extra = app.world_mut().query_filtered::<&MeshMaterial3d<FoggedMaterial>, With<NoFrustumCulling>>();
        let probe = extra.single(app.world()).expect("one warmup");
        let materials = app.world().resource::<Assets<FoggedMaterial>>();
        assert_eq!(materials.get(&handle).unwrap().base.alpha_mode, AlphaMode::Opaque);
        assert_eq!(materials.get(probe.id()).unwrap().base.alpha_mode, AlphaMode::Mask(0.5));
        for _ in 0..12 {
            app.update();
        }
        assert_eq!(extra.iter(app.world()).count(), 0);
    }
}
