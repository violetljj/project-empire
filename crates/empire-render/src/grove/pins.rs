//! Reject a cache hit whenever an old member changed or a new one could
//! qualify. Changed<> also catches insertions, not removals. In particular
//! an axe and a sapling in the same frame must not cancel one another.
use super::{FoggedMaterial, Forest};
use bevy::diagnostic::FrameCount;
use bevy::ecs::system::SystemParam;
use bevy::prelude::*;
use bevy::render::sync_world::MainEntity;

type Skin = MeshMaterial3d<FoggedMaterial>;
type Edits = (
    With<GlobalTransform>,
    With<Mesh3d>,
    Or<(Changed<GlobalTransform>, Changed<Mesh3d>, Changed<Skin>)>,
);

#[derive(SystemParam)]
pub(super) struct Changes<'w, 's> {
    edited: Query<'w, 's, (Entity, &'static Skin), Edits>,
    lost_pose: RemovedComponents<'w, 's, GlobalTransform>,
    lost_mesh: RemovedComponents<'w, 's, Mesh3d>,
    lost_skin: RemovedComponents<'w, 's, Skin>,
    frame: Res<'w, FrameCount>,
    previous: Local<'s, Option<u32>>,
}

impl Changes<'_, '_> {
    /// After a gap, even an unchanged tuple may have missed a texture
    /// update. Rebuild the dependency table AND advance its revision.
    pub(super) fn gap(&mut self) -> bool {
        let now = self.frame.0;
        self.previous.replace(now) != Some(now.wrapping_sub(1))
    }

    pub(super) fn moved(&mut self, forest: &Forest, materials: &Assets<FoggedMaterial>) -> bool {
        let mut dirty = self.edited.iter().any(|(id, handle)| {
            forest.static_ids.contains(&MainEntity::from(id))
                || materials.get(handle.id()).is_some_and(|material| {
                    let params = &material.extension.params;
                    params.cut == Vec4::NEG_Y || params.map.z == crate::canopy::soil::BARK
                })
        });
        for id in self
            .lost_pose
            .read()
            .chain(self.lost_mesh.read())
            .chain(self.lost_skin.read())
        {
            dirty |= forest.static_ids.contains(&MainEntity::from(id));
        }
        dirty
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::fog_material::{FogExtension, FogParams};
    use bevy::ecs::system::SystemState;
    #[test]
    fn ignore_moving_props_but_notice_new_replaced_and_removed_trees() {
        let mut w = World::new();
        w.init_resource::<FrameCount>();
        let mut forest = Forest::default();
        let mut assets = Assets::default();
        let mut make = |cut| {
            MeshMaterial3d(assets.add(FoggedMaterial {
                base: StandardMaterial::default(),
                extension: FogExtension {
                    params: FogParams {
                        map: Vec4::ZERO,
                        cut,
                    },
                    fog: Handle::default(),
                },
            }))
        };
        let tree = make(Vec4::NEG_Y);
        let cart = make(Vec4::ZERO);
        let mut state = SystemState::<Changes>::new(&mut w);
        let id = w
            .spawn((Mesh3d::default(), GlobalTransform::IDENTITY, cart.clone()))
            .id();
        let mut first = state.get_mut(&mut w).expect("FrameCount installed");
        assert!(first.gap());
        assert!(!first.moved(&forest, &assets));
        w.resource_mut::<FrameCount>().0 += 1;
        w.entity_mut(id).insert(tree.clone());
        let mut trees = state.get_mut(&mut w).expect("FrameCount installed");
        assert!(!trees.gap() && trees.moved(&forest, &assets));
        forest.static_ids.insert(id.into());
        assert!(
            !state
                .get_mut(&mut w)
                .expect("FrameCount installed")
                .moved(&forest, &assets)
        );
        w.entity_mut(id).insert(cart);
        assert!(
            state
                .get_mut(&mut w)
                .expect("FrameCount installed")
                .moved(&forest, &assets)
        );
        w.entity_mut(id).despawn();
        w.spawn((Mesh3d::default(), GlobalTransform::IDENTITY, tree));
        assert!(
            state
                .get_mut(&mut w)
                .expect("FrameCount installed")
                .moved(&forest, &assets)
        );
        w.resource_mut::<FrameCount>().0 += 2;
        assert!(state.get_mut(&mut w).expect("FrameCount installed").gap());
    }
}
