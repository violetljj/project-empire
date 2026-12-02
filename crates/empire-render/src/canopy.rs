//! Forest shadows. Inside a closed stand a tree's shadow falls only on the neighbouring crowns, where it
//! cannot be told from their own shading, yet every crown costs an alpha-tested draw in each shadow
//! cascade. Only trees on a forest edge cast shadows; a felled tree opens the edge for its neighbours.
//! `EMPIRE_TREE_SHADOWS=all` restores every caster for comparison.
//!
//! Inside a stand the crowns are also drawn solid. Cut-out leaves cost a texture fetch and a discard in
//! the depth prepass and the main pass, and defeat early depth rejection for every layer of foliage;
//! under a closed canopy no one sees through a crown. The gaps between leaves are filled with the
//! leaves' own colour in deep shade, so a crown reads as foliage with depth rather than as cards.
use std::collections::{BTreeMap, BTreeSet};

use bevy::asset::RenderAssetUsages;
use bevy::light::NotShadowCaster;
use bevy::prelude::*;
use bevy::render::render_resource::{Extent3d, TextureDimension};
use empire_client_core::BattlefieldMap;

use super::fog_material::FoggedMaterial;

/// How dark the filled gaps between leaves are, against the leaves' mean colour.
const GAP_SHADE: f32 = 0.7;

#[derive(Resource, Default)]
pub(crate) struct Canopy {
    tiles: BTreeMap<(i32, i32), u32>,
    standing: BTreeMap<u32, (i32, i32)>,
    interior: BTreeSet<u32>,
}

/// On an actor root: its tree stands inside a closed stand and casts no shadow.
#[derive(Component)]
pub(crate) struct CanopyInterior;

fn tile(position: &[i32; 3]) -> (i32, i32) {
    (position[0].div_euclid(1000), position[1].div_euclid(1000))
}

fn neighbours((x, y): (i32, i32)) -> impl Iterator<Item = (i32, i32)> {
    (-1..=1).flat_map(move |dy| (-1..=1).map(move |dx| (x + dx, y + dy))).filter(move |&t| t != (x, y))
}

impl Canopy {
    fn from_map(field: &BattlefieldMap) -> Self {
        let mut canopy = Self::default();
        if std::env::var("EMPIRE_TREE_SHADOWS").is_ok_and(|v| v == "all") {
            return canopy;
        }
        for &i in &field.forest_entities {
            let e = &field.initial_entities[i];
            canopy.tiles.insert(tile(&e.position), e.id);
            canopy.standing.insert(e.id, tile(&e.position));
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

/// Solid versions of cut-out foliage materials, by the cut-out material they replace.
#[derive(Resource, Default)]
pub(crate) struct SolidCrowns(BTreeMap<AssetId<FoggedMaterial>, Handle<FoggedMaterial>>);

/// On a solid crown mesh: the cut-out material to restore when its tree stands on an edge again.
#[derive(Component)]
pub(crate) struct CutOutCrown(Handle<FoggedMaterial>);

pub(crate) fn rebuild(mut commands: Commands, field: Res<BattlefieldMap>) {
    commands.insert_resource(SolidCrowns::default());
    let canopy = Canopy::from_map(&field);
    info!(target: "empire_client::render::canopy", "canopy: {} of {} trees cast no shadow", canopy.interior.len(), canopy.tiles.len());
    commands.insert_resource(canopy);
}

/// glTF meshes arrive a few frames after their scene root, and get their fogged material in the frame
/// they spawn, so interior meshes are marked, and their foliage made solid, the frame after.
pub(crate) fn shade_interior(
    mut commands: Commands,
    added: Query<(Entity, Option<&MeshMaterial3d<FoggedMaterial>>), Added<Mesh3d>>,
    parents: Query<&ChildOf>,
    interior: Query<(), With<CanopyInterior>>,
    mut solid: Option<ResMut<SolidCrowns>>,
    mut fogged: ResMut<Assets<FoggedMaterial>>,
    mut images: ResMut<Assets<Image>>,
) {
    for (mesh, material) in &added {
        if !parents.iter_ancestors(mesh).any(|a| interior.contains(a)) {
            continue;
        }
        commands.entity(mesh).insert(NotShadowCaster);
        let (Some(material), Some(solid)) = (material, solid.as_deref_mut()) else { continue };
        let solid_handle = match solid.0.get(&material.id()) {
            Some(handle) => Some(handle.clone()),
            None => solid_crown(material.id(), &mut fogged, &mut images).inspect(|handle| {
                solid.0.insert(material.id(), handle.clone());
            }),
        };
        if let Some(handle) = solid_handle {
            commands.entity(mesh).insert((CutOutCrown(material.0.clone()), MeshMaterial3d(handle)));
        }
    }
}

/// The solid copy of a cut-out foliage material: opaque, its gaps filled with the leaves in shade.
fn solid_crown(id: AssetId<FoggedMaterial>, fogged: &mut Assets<FoggedMaterial>, images: &mut Assets<Image>) -> Option<Handle<FoggedMaterial>> {
    let cut_out = fogged.get(id)?;
    if !matches!(cut_out.base.alpha_mode, AlphaMode::Mask(_)) {
        return None;
    }
    let leaves = images.get(cut_out.base.base_color_texture.as_ref()?.id())?;
    let (w, h) = (leaves.width() as usize, leaves.height() as usize);
    let (base, _) = leaves.data.as_ref()?.get(..w * h * 4)?.as_chunks::<4>();
    let (mut sum, mut count) = ([0u64; 3], 0u64);
    for px in base.iter().filter(|px| px[3] >= 128) {
        for c in 0..3 {
            sum[c] += u64::from(px[c]);
        }
        count += 1;
    }
    let shade = sum.map(|s| (s as f32 / count.max(1) as f32 * GAP_SHADE) as u8);
    let filled: Vec<u8> = base
        .iter()
        .flat_map(|px| if px[3] >= 128 { [px[0], px[1], px[2], 255] } else { [shade[0], shade[1], shade[2], 255] })
        .collect();
    let mut image = Image::new(
        Extent3d { width: w as u32, height: h as u32, depth_or_array_layers: 1 },
        TextureDimension::D2,
        filled.clone(),
        leaves.texture_descriptor.format,
        RenderAssetUsages::RENDER_WORLD,
    );
    let (chain, levels) = super::mips::mip_chain(filled, w, h);
    image.data = Some(chain);
    image.texture_descriptor.mip_level_count = levels;
    image.sampler = leaves.sampler.clone();
    let mut material = cut_out.clone();
    material.base.alpha_mode = AlphaMode::Opaque;
    material.base.base_color_texture = Some(images.add(image));
    Some(fogged.add(material))
}

/// An edge opened: the tree under `root` casts its shadow again and shows its cut-out leaves.
pub(crate) fn open_edge(commands: &mut Commands, root: Entity, children: &Query<&Children>, crowns: &Query<&CutOutCrown>) {
    commands.entity(root).remove::<CanopyInterior>();
    for child in children.iter_descendants(root) {
        commands.entity(child).remove::<NotShadowCaster>();
        if let Ok(crown) = crowns.get(child) {
            commands.entity(child).remove::<CutOutCrown>().insert(MeshMaterial3d(crown.0.clone()));
        }
    }
}
