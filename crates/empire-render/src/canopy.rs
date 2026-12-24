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
use bevy::mesh::{AttributeQuantization, VertexAttributeValues};
use bevy::prelude::*;
use bevy::world_serialization::WorldAssetRoot;
use empire_client_core::BattlefieldMap;

pub(crate) mod foliage;
pub(crate) mod soil;
mod sprays;
mod stand;
pub(crate) mod habit;

/// A/B reference: keep the imported tangent data and the full scenery shader.
pub(crate) fn generic_foliage() -> bool {
    std::env::var("EMPIRE_GENERIC_FOLIAGE").as_deref() == Ok("1")
}

/// Only generic broadleaf stands mix oak and birch. Keep their existing
/// silhouette as a fallback on installations without the regional pack.
pub(crate) fn tree_model(key: &str, id: u32, exists: impl Fn(&str) -> bool) -> Option<String> {
    let broadleaf = if id.is_multiple_of(4) { "birch_tree" } else { "oak_tree" };
    let pose = ["", "_v2", "_v3"][(id % 3) as usize];
    let pick = |species| {
        let path = format!("models/v2/v2_{species}{pose}.glb");
        exists(&path).then_some(path)
    };
    match key {
        "pine_tree" => pick(key),
        "oak_tree" => pick(broadleaf),
        "palm_tree" | "sakura_tree" | "bamboo_grove" => pick(key).or_else(|| pick(broadleaf)),
        _ => None,
    }
}

/// A cutout is a spray of leaves, not a flat surface. Shade it as part of a
/// crown: turning an individual card over must not turn a sunlit branch black.
pub(crate) enum Crown {
    Oak,
    Birch,
    Pine,
    Palm,
    Bamboo,
    Sakura,
}

impl Crown {
    pub(crate) fn from_slot(name: &str) -> Option<Self> {
        match name {
            "Oak alpha-cut foliage" => Some(Self::Oak),
            "Birch alpha-cut foliage" => Some(Self::Birch),
            "Pine alpha-cut foliage" => Some(Self::Pine),
            "Palm alpha-cut foliage" => Some(Self::Palm),
            "Bamboo alpha-cut foliage" => Some(Self::Bamboo),
            "Sakura alpha-cut foliage" => Some(Self::Sakura),
            _ => None,
        }
    }

    pub(crate) fn finish(&self, mesh: &mut Mesh, material: &mut StandardMaterial) -> Vec<Mesh> {
        let simple = material.normal_map_texture.is_none() && material.depth_map.is_none() && !generic_foliage();
        let sprays = sprays::shape(self, mesh, simple);
        let Some(VertexAttributeValues::Float32x3(points)) = mesh.attribute(Mesh::ATTRIBUTE_POSITION) else {
            warn!(target: "empire_client::render::canopy", "cannot shade crown: expected float3 positions");
            return Vec::new();
        };
        // The same profile applies to an edge tree and its reduced inner-forest
        // mesh. Keep cutout holes between sprays, in the depth and shadow passes too.
        material.cull_mode = None;
        material.double_sided = false;
        material.alpha_mode = AlphaMode::Mask(0.47);
        material.perceptual_roughness = 0.93;
        material.reflectance = 0.22;
        let (low, high) = points.iter().fold((f32::MAX, f32::MIN), |(lo, hi), p| (lo.min(p[1]), hi.max(p[1])));
        let (shade, tips, spread) = match self {
            Self::Oak => (Vec3::new(0.47, 0.54, 0.94), Vec3::new(1.06, 0.93, 1.24), 0.34),
            Self::Birch => (Vec3::new(0.48, 0.53, 0.93), Vec3::new(1.29, 0.99, 1.04), 0.42),
            // Needles have a much brighter source scan; reserve the warmest
            // yellow-green for deciduous crowns rather than a whole stand of pines.
            Self::Pine => (Vec3::new(0.31, 0.45, 0.61), Vec3::new(0.74, 0.88, 1.02), 0.53),
            Self::Palm => (Vec3::new(0.39, 0.51, 0.56), Vec3::new(1.14, 1.10, 0.94), 0.49),
            Self::Bamboo => (Vec3::new(0.39, 0.52, 0.63), Vec3::new(1.17, 1.08, 0.91), 0.31),
            // A dark rose core separates adjoining sprays in a mass of blossom.
            Self::Sakura => (Vec3::new(0.37, 0.22, 0.36), Vec3::new(1.03, 0.94, 0.96), 0.46),
        };
        let mut normals = Vec::with_capacity(points.len());
        let mut colours = Vec::with_capacity(points.len());
        for &[x, y, z] in points {
            // Broad, asymmetric lobes rather than unrelated highlights on each
            // leaf. Object-space coordinates keep the pattern fixed under pan.
            let height = (y - low) / (high - low).max(0.01);
            let a = (x * 3.7 + y * 2.2 + z * 1.6).sin();
            let b = (z * 4.3 - y * 1.1 + x * 1.7).sin();
            // Turn lower boughs away from the zenith. With an upward-only
            // normal even the underside of a pine caught full midday sun.
            let spread = spread * (1.52 - 0.39 * height);
            let normal = Vec3::new(x * spread + a * 0.14, 0.45 + height * 0.56, z * spread + b * 0.14);
            let sun = (height + (a + b) * 0.109).clamp(0.0, 1.0);
            let pigment = shade.lerp(tips, sun);
            let light = Vec3::new(0.58, 0.74, 0.97).lerp(Vec3::new(1.06, 0.982, 0.77), sun);
            normals.push(normal.normalize().to_array());
            colours.push((pigment * light).extend(1.0).to_array());
        }
        if let Some(profile) = sprays {
            profile.light(points, &mut normals, &mut colours);
        }
        mesh.insert_attribute(Mesh::ATTRIBUTE_NORMAL, normals);
        mesh.insert_attribute(Mesh::ATTRIBUTE_COLOR, colours);
        // The leaf normals come from the crown, not tangent space. Keep the glTF
        // tangent frame if a future species actually uses a normal or height map.
        let mut forms = Vec::new();
        if simple {
            mesh.remove_attribute(Mesh::ATTRIBUTE_TANGENT);
            forms = habit::make(self, mesh);
            if mesh.contains_attribute(Mesh::ATTRIBUTE_UV_0)
                && !mesh.contains_attribute(Mesh::ATTRIBUTE_UV_1)
                && !mesh.contains_attribute(Mesh::ATTRIBUTE_JOINT_INDEX)
                && !mesh.has_morph_targets()
                && std::env::var("EMPIRE_FOREST_PACKING").as_deref() != Ok("0")
            {
                pack_crown(mesh);
                for variant in &mut forms { pack_crown(variant); }
            }
        }
        forms
    }
}

/// Keep positions, alpha coverage and texture coordinates identical in the main, depth and shadow
/// passes. Bevy decodes octahedral normals in both vertex paths. Half-float colour preserves the
/// highlights above 1.0 and the exact 1.0 alpha, taking a static crown from 48 to 32 bytes per vertex.
fn pack_crown(mesh: &mut Mesh) {
    mesh.compress_normals().expect("crown shading just wrote float3 normals");
    mesh.quantize_colors(AttributeQuantization::Float16).expect("crown shading just wrote float4 colours");
}

#[derive(Resource, Default)]
pub(crate) struct Canopy {
    tiles: BTreeMap<(i32, i32), u32>,
    standing: BTreeMap<u32, Tree>,
    interior: BTreeSet<u32>,
}

struct Tree {
    at: (i32, i32),
    form: stand::Form,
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
        let mut canopy = Self::from_trees(field.forest_entities.iter().map(|&i| {
            let e = &field.initial_entities[i];
            (tile(&e.position), e.id)
        }));
        if std::env::var("EMPIRE_TREE_SHADOWS").is_ok_and(|v| v == "all") {
            canopy.interior.clear();
        }
        canopy
    }

    fn from_trees(trees: impl Iterator<Item = ((i32, i32), u32)>) -> Self {
        let tiles: BTreeMap<_, _> = trees.collect();
        let mut standing = BTreeMap::new();
        let mut interior = BTreeSet::new();
        for (&at, &id) in &tiles {
            let (x, y) = at;
            let mut adjacent = 0;
            let mut behind = 0;
            let mut rival = 0.0_f32;
            for n @ (i, j) in neighbours(at) {
                if tiles.contains_key(&n) {
                    adjacent += 1;
                    rival = rival.max(stand::rank(n));
                    if i <= x && j <= y {
                        behind += 1;
                    }
                }
            }
            if adjacent == 8 {
                interior.insert(id);
            }
            // The camera looks from +X,+Z. Put the young tier on the near
            // lip of a clearing, so the crowns don't bury the open ground
            // beyond it. Only the initial trees matter, not what the clearing
            // contains. Keep the same height through harvest and rediscovery.
            let sheltered = tiles.contains_key(&(x - 2, y - 2));
            let form = stand::Form::new(at, adjacent, behind, sheltered, rival);
            standing.insert(id, Tree { at, form });
        }
        Self { tiles, standing, interior }
    }

    pub(crate) fn growth(&self, id: u32) -> f32 {
        self.standing.get(&id).map_or(1., |tree| tree.form.girth)
    }

    /// The actor carries the aspect, not its replaceable LOD child.
    /// The latter and its soil impression keep the same mean girth.
    pub(crate) fn aspect(&self, id: u32) -> Vec3 {
        self.standing.get(&id).map_or(Vec3::ONE, |tree| tree.form.aspect())
    }

    pub(crate) fn is_interior(&self, id: u32) -> bool {
        self.interior.contains(&id)
    }

    /// A tree left the world: the interior trees around it now stand on an edge.
    pub(crate) fn fell(&mut self, id: u32) -> Vec<u32> {
        let Some(Tree { at, .. }) = self.standing.remove(&id) else { return vec![] };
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

    #[test]
    fn regional_timber_keeps_its_species_and_pose_at_both_levels() {
        for key in ["palm_tree", "bamboo_grove", "sakura_tree"] {
            // Multiples of four used to force a birch even on a palm island.
            for (id, pose) in [(12, ""), (4, "_v2"), (8, "_v3")] {
                let path = tree_model(key, id, |_| true).unwrap();
                assert_eq!(path, format!("models/v2/v2_{key}{pose}.glb"));
                assert_eq!(interior_model(&path), format!("models/v2/v2_{key}{pose}_lod1.glb"));
                assert_eq!(tree_model(key, id, |p| p.contains("birch")), tree_model("oak_tree", id, |_| true));
            }
        }
        assert_eq!(tree_model("oak_tree", 3, |_| true).as_deref(), Some("models/v2/v2_oak_tree.glb"));
        assert!(tree_model("berry_bush", 4, |_| true).is_none());
    }

    #[test]
    fn two_sides_of_a_leaf_share_light_without_filling_the_cutout() {
        use bevy::asset::RenderAssetUsages;
        use bevy::mesh::PrimitiveTopology;

        let mut mesh = Mesh::new(PrimitiveTopology::TriangleList, RenderAssetUsages::default())
            .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, vec![[0., 1., 0.], [0., 1., 0.], [0., 2., 0.]])
            .with_inserted_attribute(Mesh::ATTRIBUTE_TANGENT, vec![[1., 0., 0., 1.]; 3])
            .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, vec![Vec3::Y.to_array(), Vec3::NEG_Y.to_array(), Vec3::Y.to_array()]);
        let mut material = StandardMaterial { double_sided: true, ..default() };
        Crown::Oak.finish(&mut mesh, &mut material);
        let Some(VertexAttributeValues::Float32x3(normals)) = mesh.attribute(Mesh::ATTRIBUTE_NORMAL) else { panic!("missing normals") };
        assert_eq!(mesh.contains_attribute(Mesh::ATTRIBUTE_TANGENT), generic_foliage());
        assert_eq!(normals[0], normals[1]);
        assert!(normals.iter().all(|n| n[1] > 0.0 && Vec3::from_array(*n).is_normalized()));
        assert!(matches!(material.alpha_mode, AlphaMode::Mask(_)));
        assert!(!material.double_sided && material.cull_mode.is_none());
        assert!(Crown::from_slot("Berry alpha-cut foliage").is_none());
    }

    #[test]
    fn packed_leaf_keeps_depth_inputs_and_hdr_tips_in_both_layouts() {
        use bevy::mesh::{
            Indices, MeshAttributeCompressionFlags, MeshVertexBufferLayouts, PrimitiveTopology, VertexFormat, octahedral_decode_signed,
        };

        let normal = Vec3::new(0.37, 0.89, -0.26).normalize();
        let colour = [1.29, 0.93, 1.04, 1.0];
        let source = Mesh::new(PrimitiveTopology::TriangleList, default())
            .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, vec![[0., 1., 0.], [1., 1., 0.], [0., 2., 0.]])
            .with_inserted_attribute(Mesh::ATTRIBUTE_UV_0, vec![[0., 0.], [1., 0.], [0.33333334, 1.]])
            .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, vec![normal.to_array(); 3])
            .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, vec![colour; 3])
            .with_inserted_indices(Indices::U16(vec![0, 1, 2]));
        let mut mesh = source.clone();
        pack_crown(&mut mesh);
        assert_eq!(mesh.indices(), source.indices());
        for attribute in [Mesh::ATTRIBUTE_POSITION, Mesh::ATTRIBUTE_UV_0] {
            assert_eq!(mesh.attribute(attribute), source.attribute(attribute));
        }
        let layout = mesh.get_mesh_vertex_buffer_layout(&mut MeshVertexBufferLayouts::default());
        assert_eq!(layout.0.get_attribute_compression(), MeshAttributeCompressionFlags::COMPRESS_NORMAL);
        for (n, uv, c) in [(1, 2, 5), (3, 1, 7)] {
            let pass = layout.0.get_layout(&[
                Mesh::ATTRIBUTE_POSITION.at_shader_location(0),
                Mesh::ATTRIBUTE_NORMAL.at_shader_location(n),
                Mesh::ATTRIBUTE_UV_0.at_shader_location(uv),
                Mesh::ATTRIBUTE_COLOR.at_shader_location(c),
            ]).unwrap();
            assert_eq!(pass.array_stride, 32);
            assert_eq!(pass.attributes[1].format, VertexFormat::Snorm16x2);
            assert_eq!(pass.attributes[3].format, VertexFormat::Float16x4);
        }
        let Some(VertexAttributeValues::Snorm16x2(normals)) = mesh.attribute(Mesh::ATTRIBUTE_NORMAL) else { panic!("missing normal") };
        let oct = Vec2::from_array(normals[0].map(f32::from)) / f32::from(i16::MAX);
        assert!(octahedral_decode_signed(oct).distance(normal) < 0.0001);
        let Some(VertexAttributeValues::Float16x4(colours)) = mesh.attribute(Mesh::ATTRIBUTE_COLOR) else { panic!("missing colour") };
        let tip = colours[0].map(|v| v.to_f32());
        assert_eq!(tip[3], 1.);
        assert!(tip.into_iter().zip(colour).all(|(a, b)| (a - b).abs() < 0.0005));
    }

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
    fn clearings_show_through_the_fringe_without_resizing_survivors() {
        let mut grove = stand();
        let inside = grove.growth(6);
        assert!(grove.growth(0) < inside && inside < grove.growth(12));
        assert!(grove.is_interior(6));
        grove.fell(0);
        assert!(!grove.is_interior(6));
        assert_eq!(grove.growth(6), inside);
        let pair = Canopy::from_trees([((0, 0), 5), ((1, 0), 6)].into_iter());
        assert_eq!(pair.growth(6), 1.);
        assert_eq!(pair.growth(42), 1.);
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
