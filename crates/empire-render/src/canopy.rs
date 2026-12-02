//! Forest shadows. Inside a closed stand a tree's shadow falls only on the neighbouring crowns, where it
//! cannot be told from their own shading, yet every crown costs an alpha-tested draw in each shadow
//! cascade. Only trees on a forest edge cast shadows; a felled tree opens the edge for its neighbours.
//! `EMPIRE_TREE_SHADOWS=all` restores every caster for comparison.
//!
//! Inside a stand a tree also stands as its card-reduced `_lod1` model: a quarter of the triangles,
//! cut from the full tree's own cards so its silhouette and leaf texture hold at play distance. The
//! leaves stay cut out; filling them solid saved a few more frames but showed the larger cards as
//! folded paper.
use std::collections::{BTreeMap, BTreeSet};

use bevy::light::NotShadowCaster;
use bevy::prelude::*;
use bevy::world_serialization::WorldAssetRoot;
use empire_client_core::BattlefieldMap;

#[derive(Resource, Default)]
pub(crate) struct Canopy {
    tiles: BTreeMap<(i32, i32), u32>,
    standing: BTreeMap<u32, (i32, i32)>,
    interior: BTreeSet<u32>,
}

/// On an actor root: its tree stands inside a closed stand and casts no shadow. `model` is the child that
/// holds the interior model; `full` and `scale` restore the full tree when the stand opens.
#[derive(Component)]
pub(crate) struct CanopyInterior {
    pub model: Entity,
    pub full: String,
    pub scale: f32,
}

/// The interior model for a tree's full model path.
pub(crate) fn interior_model(full: &str) -> String {
    full.strip_suffix(".glb").map_or_else(|| full.to_owned(), |stem| format!("{stem}_lod1.glb"))
}

fn tile(position: &[i32; 3]) -> (i32, i32) {
    (position[0].div_euclid(1000), position[1].div_euclid(1000))
}

fn neighbours((x, y): (i32, i32)) -> impl Iterator<Item = (i32, i32)> {
    (-1..=1).flat_map(move |dy| (-1..=1).map(move |dx| (x + dx, y + dy))).filter(move |&t| t != (x, y))
}

impl Canopy {
    fn from_map(field: &BattlefieldMap) -> Self {
        if std::env::var("EMPIRE_TREE_SHADOWS").is_ok_and(|v| v == "all") {
            return Self::default();
        }
        Self::from_trees(field.forest_entities.iter().map(|&i| {
            let e = &field.initial_entities[i];
            (tile(&e.position), e.id)
        }))
    }

    fn from_trees(trees: impl Iterator<Item = ((i32, i32), u32)>) -> Self {
        let mut canopy = Self::default();
        for (at, id) in trees {
            canopy.tiles.insert(at, id);
            canopy.standing.insert(id, at);
        }
        canopy.interior = canopy
            .tiles
            .iter()
            .filter(|(at, _)| neighbours(**at).all(|n| canopy.tiles.contains_key(&n)))
            .map(|(_, &id)| id)
            .collect();
        canopy
    }

    pub(crate) fn is_interior(&self, id: u32) -> bool {
        self.interior.contains(&id)
    }

    /// A tree left the world: the interior trees around it now stand on an edge.
    pub(crate) fn fell(&mut self, id: u32) -> Vec<u32> {
        let Some(at) = self.standing.remove(&id) else { return vec![] };
        self.tiles.remove(&at);
        self.interior.remove(&id);
        neighbours(at)
            .filter_map(|n| self.tiles.get(&n).copied())
            .filter(|tree| self.interior.remove(tree))
            .collect()
    }
}

pub(crate) fn rebuild(mut commands: Commands, field: Res<BattlefieldMap>) {
    let canopy = Canopy::from_map(&field);
    info!(target: "empire_client::render::canopy", "canopy: {} of {} trees cast no shadow", canopy.interior.len(), canopy.tiles.len());
    commands.insert_resource(canopy);
}

/// glTF meshes arrive a few frames after their scene root, so interior meshes are marked as they spawn.
pub(crate) fn shade_interior(
    mut commands: Commands,
    added: Query<Entity, Added<Mesh3d>>,
    parents: Query<&ChildOf>,
    interior: Query<(), With<CanopyInterior>>,
) {
    for mesh in &added {
        if parents.iter_ancestors(mesh).any(|a| interior.contains(a)) {
            commands.entity(mesh).insert(NotShadowCaster);
        }
    }
}

/// An edge opened: the tree under `root` stands again as its full model, casting its shadow and showing
/// its cut-out leaves.
pub(crate) fn open_edge(commands: &mut Commands, assets: &AssetServer, root: Entity, interior: &CanopyInterior) {
    commands.entity(interior.model).despawn();
    let full = assets.load(GltfAssetLabel::Scene(0).from_asset(interior.full.clone()));
    let model = commands.spawn((WorldAssetRoot(full), Transform::from_scale(Vec3::splat(interior.scale)))).id();
    commands.entity(root).remove::<CanopyInterior>().add_child(model);
    debug!(target: "empire_client::render::canopy", "canopy: an edge opened, {} stands in full", interior.full);
}

#[cfg(test)]
mod tests {
    use bevy::ecs::system::RunSystemOnce;
    use bevy::world_serialization::WorldSerializationPlugin;

    use super::*;

    /// A five-by-five stand, ids row by row.
    fn stand() -> Canopy {
        Canopy::from_trees((0..5).flat_map(|y| (0..5).map(move |x| ((x, y), (y * 5 + x) as u32))))
    }

    #[test]
    fn only_trees_ringed_by_trees_are_interior() {
        let canopy = stand();
        let interior: Vec<u32> = canopy.interior.iter().copied().collect();
        assert_eq!(interior, [6, 7, 8, 11, 12, 13, 16, 17, 18]);
    }

    #[test]
    fn felling_an_edge_tree_opens_the_interior_behind_it() {
        let mut canopy = stand();
        // (0, 1) touches the interior trees at (1, 1) and (1, 2).
        assert_eq!(canopy.fell(5), [6, 11]);
        assert!(!canopy.is_interior(6) && !canopy.is_interior(11) && canopy.is_interior(12));
        assert!(canopy.fell(5).is_empty(), "a tree falls once");
    }

    #[test]
    fn an_opened_edge_stands_as_the_full_tree() {
        let mut app = App::new();
        app.add_plugins((MinimalPlugins, AssetPlugin::default(), WorldSerializationPlugin));
        let world = app.world_mut();
        let lod = world.spawn(Transform::default()).id();
        let root = world.spawn(Transform::default()).add_child(lod).id();
        world.entity_mut(root).insert(CanopyInterior { model: lod, full: "models/v2/v2_pine_tree.glb".into(), scale: 1.1 });
        world
            .run_system_once(|mut commands: Commands, assets: Res<AssetServer>, trees: Query<(Entity, &CanopyInterior)>| {
                for (root, interior) in &trees {
                    open_edge(&mut commands, &assets, root, interior);
                }
            })
            .expect("open the edge");
        let world = app.world();
        assert!(world.get::<CanopyInterior>(root).is_none());
        assert!(world.get_entity(lod).is_err(), "the reduced model is gone");
        let children = world.get::<Children>(root).expect("a model child");
        let [model] = children[..] else { panic!("one model under the tree, found {}", children.len()) };
        assert!(world.get::<WorldAssetRoot>(model).is_some());
        assert_eq!(world.get::<Transform>(model).map(|t| t.scale), Some(Vec3::splat(1.1)));
    }
}
