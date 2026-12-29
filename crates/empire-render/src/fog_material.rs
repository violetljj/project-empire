//! Fog of war on scenery. Every standard material that appears under the battlefield (glTF buildings,
//! trees, rocks, props, team-colour slots, water) is swapped for the same material wrapped in a fog
//! extension, so scenery at the edge of vision darkens with the ground beneath it. One fogged material
//! per source material, so instancing is unchanged. VAT units keep their own material: the host only
//! publishes enemy units in view, and the player's own units are always in view.
use std::collections::HashMap;

use bevy::asset::embedded_asset;
use bevy::gltf::GltfMaterialName;
use bevy::mesh::{MeshVertexBufferLayoutRef, UvChannel};
use bevy::pbr::{ExtendedMaterial, MaterialExtension, MaterialExtensionKey, MaterialExtensionPipeline, MeshPipelineKey};
use bevy::prelude::*;
use bevy::render::render_resource::{AsBindGroup, CompareFunction, RenderPipelineDescriptor, ShaderType, SpecializedMeshPipelineError};
use bevy::shader::{Shader, ShaderRef};

use super::canopy::{foliage::Sprigs, habit::Habit, soil};
use super::fog::FogImage;
use super::wind::Sway;
use empire_client_core::BattlefieldMap;

// Only the opaque Kit uses vertex alpha for inlays (see finish.wesl).
const JOINERY: f32 = -0.0625;
// Combined rock/quartz/metal primitives own their PBR maps. Do not apply
// the separate colour calibrations of the older, multi-slot mines.
const OUTCROP: f32 = -0.3125;
/// FogParams.map.z tag for cloth transmission in fog_scene.wesl.
pub(crate) const SILK: f32 = 0.25;

pub type FoggedMaterial = ExtendedMaterial<StandardMaterial, FogExtension>;
pub type SiteMaterial = ExtendedMaterial<StandardMaterial, FogExtension<true>>;

#[derive(Clone, Copy, Debug, ShaderType, Reflect)]
pub struct FogParams {
    /// xy: map size in tiles. z: water 1, streets -1, SILK for standards,
    /// JOINERY for batched fittings, OUTCROP for mixed veins, -0.375 for
    /// legacy ore, -0.125 Ford, -0.25 atlas, -0.5 cliffs, 0 ordinary scenery.
    pub map: Vec4,
    /// A building under construction (`feedback.rs`): x the world height it has reached, y 1 to cut
    /// everything above it, z its base height. Intact leaf cards use -Y; an aperture
    /// overwrites all four channels and has w < 0. Other scenery has zero.
    pub cut: Vec4,
}

#[derive(Asset, AsBindGroup, Reflect, Debug, Clone)]
#[bind_group_data(FogKey)]
pub struct FogExtension<const SITE: bool = false> {
    #[uniform(120)]
    pub params: FogParams,
    #[texture(121)]
    #[sampler(122)]
    pub fog: Handle<Image>,
}

/// Only the intact, single-texture leaf cards get the narrower fragment pipeline.
#[derive(Clone, Copy, Debug, Hash, PartialEq, Eq)]
pub struct FogKey {
    leaf: bool,
}

impl<const SITE: bool> From<&FogExtension<SITE>> for FogKey {
    fn from(ext: &FogExtension<SITE>) -> Self {
        Self { leaf: !SITE && ext.params.cut == Vec4::NEG_Y }
    }
}

fn single_leaf_texture(base: &StandardMaterial) -> bool {
    !base.unlit && !base.double_sided && matches!(base.alpha_mode, AlphaMode::Mask(_))
        && base.base_color_texture.is_some() && base.base_color_channel == UvChannel::Uv0
        && (base.emissive_texture.is_none()
            || (base.emissive_texture == base.base_color_texture && base.emissive_channel == UvChannel::Uv0))
        && base.normal_map_texture.is_none() && base.depth_map.is_none()
        && base.occlusion_texture.is_none() && base.metallic_roughness_texture.is_none()
}

pub(super) const LEAF_DEPTH: Handle<Shader> = bevy::asset::uuid_handle!("0c313216-76cd-4cf5-a462-34f3b92594fc");

/// Only an opaque, unanimated crown with the identical depth + alpha test
/// in both passes qualifies. A shadow view, an aperture, a skinned mesh or
/// a camera with no depth prepass must use the stock pipeline.
fn reuse_coverage(key: MeshPipelineKey, layout: &MeshVertexBufferLayoutRef) -> bool {
    key.contains(MeshPipelineKey::DEPTH_PREPASS)
        && !key.intersects(
            MeshPipelineKey::UNCLIPPED_DEPTH_ORTHO | MeshPipelineKey::MOTION_VECTOR_PREPASS
                | MeshPipelineKey::DEFERRED_PREPASS | MeshPipelineKey::VISIBILITY_RANGE_DITHER
                | MeshPipelineKey::MORPH_TARGETS,
        )
        && key.msaa_samples() == 1
        && layout.0.contains(Mesh::ATTRIBUTE_NORMAL)
        && !layout.0.contains(Mesh::ATTRIBUTE_TANGENT)
        && !layout.0.contains(Mesh::ATTRIBUTE_UV_1)
        && !layout.0.contains(Mesh::ATTRIBUTE_JOINT_INDEX)
        && std::env::var("EMPIRE_LEAF_DEPTH").as_deref() != Ok("relaxed")
}

impl<const SITE: bool> MaterialExtension for FogExtension<SITE> {
    // The ordinary prepass knows nothing of the moving cut plane. If it writes the entire
    // roof into depth, discarded fragments leave a black silhouette over the yard.
    fn enable_prepass() -> bool { !SITE }
    fn enable_shadows() -> bool { !SITE }

    fn specialize(
        _pipeline: &MaterialExtensionPipeline,
        descriptor: &mut RenderPipelineDescriptor,
        layout: &MeshVertexBufferLayoutRef,
        key: MaterialExtensionKey<Self>,
    ) -> Result<(), SpecializedMeshPipelineError> {
        if !SITE && layout.0.contains(crate::harvest::BLADE) {
            return crate::harvest::specialize(descriptor, layout);
        }
        if key.bind_group_data.leaf
            && key.mesh_key.contains(MeshPipelineKey::MAY_DISCARD)
            && layout.0.contains(Mesh::ATTRIBUTE_UV_0) && layout.0.contains(Mesh::ATTRIBUTE_COLOR)
            && let Some(fragment) = &mut descriptor.fragment
            && !fragment.shader_defs.contains(&"BINDLESS".into())
        {
            let prepass = descriptor.vertex.shader_defs.contains(&"PREPASS_PIPELINE".into());
            if !prepass {
                fragment.shader_defs.push("EMPIRE_LEAVES".into());
            }
            if reuse_coverage(key.mesh_key, layout) {
                descriptor.vertex.shader = LEAF_DEPTH;
                if prepass && !key.mesh_key.contains(MeshPipelineKey::NORMAL_PREPASS) {
                    // The camera only needs depth. Give the canopy's private
                    // bake its normal input, not a full-screen normal target.
                    let attributes = [
                        Mesh::ATTRIBUTE_POSITION.at_shader_location(0),
                        Mesh::ATTRIBUTE_UV_0.at_shader_location(1),
                        Mesh::ATTRIBUTE_NORMAL.at_shader_location(3),
                        Mesh::ATTRIBUTE_COLOR.at_shader_location(7),
                    ];
                    descriptor.vertex.buffers = vec![layout.0.get_layout(&attributes)?];
                    descriptor.vertex.shader_defs.push("NORMAL_PREPASS_OR_DEFERRED_PREPASS".into());
                    descriptor.vertex.shader_defs.push("VERTEX_NORMALS".into());
                    if layout.0.get_attribute_compression().contains(
                        bevy::mesh::MeshAttributeCompressionFlags::COMPRESS_NORMAL,
                    ) {
                        descriptor.vertex.shader_defs.push("VERTEX_NORMALS_COMPRESSED".into());
                    }
                }
                // The prepass has resolved all layers of cutout foliage. Reject
                // holes as well as hidden layers *before* the PBR fragment stage.
                // Keep the shader alpha cutoff for coplanar fragments.
                if !prepass && let Some(depth) = &mut descriptor.depth_stencil {
                    depth.depth_compare = Some(CompareFunction::Equal);
                    depth.depth_write_enabled = Some(false);
                }
            }
        }
        Ok(())
    }

    fn fragment_shader() -> ShaderRef {
        "embedded://empire_render/fog_scene.wesl".into()
    }
}

pub struct FogMaterialPlugin;

impl Plugin for FogMaterialPlugin {
    fn build(&self, app: &mut App) {
        embedded_asset!(app, "fog_scene.wesl");
        app.world_mut().resource_mut::<Assets<Shader>>().insert(
            LEAF_DEPTH.id(),
            Shader::from_wesl(include_str!("leaf_depth.wesl"), "embedded://empire_render/leaf_depth.wesl"),
        ).expect("UUID shader handles are not generational");
        app.add_plugins((MaterialPlugin::<FoggedMaterial>::default(), MaterialPlugin::<SiteMaterial>::default()));
        if super::scene() == super::Scene::Battlefield {
            app.add_systems(PostUpdate, fog_scenery::<false>);
        }
    }
}

type ModelAssets<'w> = (
    Res<'w, Assets<StandardMaterial>>, ResMut<'w, Assets<Mesh>>, ResMut<'w, Assets<Image>>,
    Option<Res<'w, crate::architecture::Joinery>>,
);
type Scenery<'a> = (Entity, &'a MeshMaterial3d<StandardMaterial>, Option<(&'a GltfMaterialName, &'a Mesh3d)>, Has<soil::Trunk>, Option<&'a Habit>);

#[derive(Default)]
pub(crate) struct SceneryCache {
    leaves: Sprigs,
    forms: HashMap<AssetId<Mesh>, Vec<Handle<Mesh>>>,
    materials: HashMap<AssetId<StandardMaterial>, Handle<FoggedMaterial>>,
}

/// Runs after scene spawning and the team-colour swap. A material still loading is retried next frame.
pub(crate) fn fog_scenery<const STUDIO: bool>(
    mut commands: Commands,
    fog: Option<Res<FogImage>>,
    field: Option<Res<BattlefieldMap>>,
    // Every standard material not yet swapped; swapped entities leave the query, so this stays small.
    // Swaying props take their own swap (wind.rs).
    unswapped: Query<Scenery, Without<Sway>>,
    (standard, mut meshes, mut images, joinery): ModelAssets,
    mut fogged: ResMut<Assets<FoggedMaterial>>,
    mut scenery: Local<SceneryCache>,
) {
    let Some(fog) = fog else { return };
    let SceneryCache { leaves, forms, materials: cache } = &mut *scenery;
    if fog.is_changed() {
        forms.clear();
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
    for (entity, material, primitive, trunk, habit) in &unswapped {
        let id = material.id();
        let handle = match cache.get(&id) {
            Some(handle) => handle.clone(),
            None => {
                let Some(mut base) = standard.get(id).cloned() else { continue };
                if let Some((slot, _)) = primitive {
                    weather(&slot.0, &mut base);
                }
                // Each crown GLB has a single leaf primitive and its own material. Derive
                // the volume shading once here, not once per tree or once per frame.
                let mut map = map;
                if let Some((slot, _)) = primitive {
                    map.z = if trunk { soil::BARK } else { surface_tag(&slot.0) };
                } else if joinery.as_deref().and_then(|j| j.material.as_ref()).map(Handle::id) == Some(id) {
                    map.z = JOINERY;
                }
                let mut cut = Vec4::ZERO;
                if let Some((slot, mesh)) = primitive
                    && let Some(crown) = super::canopy::Crown::from_slot(&slot.0)
                {
                    let source = mesh.id();
                    let Some(mut mesh) = meshes.get_mut(source) else { continue };
                    let variants = crown.finish(&mut mesh, &mut base);
                    if single_leaf_texture(&base) && !super::canopy::generic_foliage() {
                        leaves.dress(&crown, &mesh, &mut base, &mut images);
                        cut = Vec4::NEG_Y;
                    }
                    drop(mesh);
                    forms.insert(source, variants.into_iter().map(|m| meshes.add(m)).collect());
                }
                let handle = fogged.add(FoggedMaterial {
                    base,
                    extension: FogExtension { params: FogParams { map, cut }, fog: fog.0.clone() },
                });
                cache.insert(id, handle.clone());
                handle
            }
        };
        let mut part = commands.entity(entity);
        if let (Some(habit), Some((_, mesh))) = (habit, primitive)
            && let Some(variant) = forms.get(&mesh.id()).and_then(|variants| variants.get(habit.0))
        {
            part.insert(Mesh3d(variant.clone()));
        }
        if primitive.is_some_and(|(slot, _)| slot.0 == "MAT_FORD_MOORED") {
            part.insert(super::afloat::Moored);
        }
        part.remove::<MeshMaterial3d<StandardMaterial>>().insert(MeshMaterial3d(handle));
    }
}

// Stay clear of the road, water and flag tags and of the damage mask.
fn surface_tag(slot: &str) -> f32 {
    match slot {
        "MAT_FORD" => -0.125,
        "MAT_BUILDING_ATLAS" => -0.25,
        "Native gold in greywacke" | "Native gold in forked quartz"
        | "Royal marble cleft" | "Outcropping limestone beds" => OUTCROP,
        "Littoral limestone" | "Sun bleached limestone" | "Limestone bedding"
        | "Native gold - broken faces" | "Native gold ore"
        | "Milky quartz - weathered margins" => -0.375,
        _ => 0.,
    }
}

// Calibrate the actual glTF slots once, before instancing. Keep the
// authors' normal, occlusion and metallic maps; no per-object materials.
fn weather(slot: &str, base: &mut StandardMaterial) {
    let (tint, reflectance) = match slot {
        "MAT_FORD" | "MAT_FORD_MOORED" => (Vec3::ONE, 0.32),
        "MAT_BUILDING_ATLAS" => (Vec3::new(0.91, 0.914, 0.928), 0.36),
        "Littoral limestone" | "Sun bleached limestone" | "Limestone bedding" => {
            (Vec3::new(0.58, 0.60, 0.63), 0.29)
        }
        "Native gold - broken faces" | "Native gold ore" => {
            (Vec3::new(0.79, 0.68, 0.59), 0.37)
        }
        "Milky quartz - weathered margins" => (Vec3::new(0.72, 0.67, 0.62), 0.32),
        "Berry alpha-cut foliage" => (Vec3::new(0.87, 0.76, 0.77), 0.24),
        "Redcurrant bloom" => (Vec3::new(0.92, 0.68, 0.52), 0.34),
        _ => return,
    };
    let c = base.base_color.to_linear();
    base.base_color = Color::linear_rgba(c.red * tint.x, c.green * tint.y, c.blue * tint.z, c.alpha);
    base.reflectance = reflectance;
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn calibration_preserves_cutouts_and_never_retints_unrelated_slots() {
        assert_eq!(surface_tag("MAT_FORD"), -0.125);
        for slot in ["MAT_TEAM_COLOR", "MAT_FORD_LEAVES", "MAT_FORD_MOORED"] {
            assert_eq!(surface_tag(slot), 0.);
        }
        let initial = Color::linear_rgba(0.75, 0.5, 0.25, 0.68);
        let mut surface = StandardMaterial { base_color: initial, ..default() };
        weather("banner", &mut surface);
        assert_eq!(surface.base_color, initial);
        weather("Berry alpha-cut foliage", &mut surface);
        let tinted = surface.base_color.to_linear();
        assert_eq!(tinted.alpha, 0.68);
        assert!(tinted.green < 0.5 && tinted.green > 0.3);
    }

    #[test]
    fn only_single_texture_leaf_cards_can_share_the_emission_sample() {
        let mut images = Assets::<Image>::default();
        let leaf = images.add(Image::default());
        let mut base = StandardMaterial {
            base_color_texture: Some(leaf.clone()),
            alpha_mode: AlphaMode::Mask(0.47),
            ..default()
        };
        assert!(single_leaf_texture(&base));
        base.emissive_texture = Some(leaf);
        assert!(single_leaf_texture(&base));
        base.emissive_channel = UvChannel::Uv1;
        assert!(!single_leaf_texture(&base));
        base.emissive_channel = UvChannel::Uv0;
        base.emissive_texture = Some(images.add(Image::default()));
        assert!(!single_leaf_texture(&base));
        base.emissive_texture = None;
        base.normal_map_texture = Some(images.add(Image::default()));
        assert!(!single_leaf_texture(&base));
        base.normal_map_texture = None;
        base.alpha_mode = AlphaMode::Blend;
        assert!(!single_leaf_texture(&base));
    }

    #[test]
    fn sightline_and_site_materials_never_take_the_leaf_path() {
        let mut ext = FogExtension::<false> {
            params: FogParams { map: Vec4::ONE, cut: Vec4::NEG_Y },
            fog: Handle::default(),
        };
        assert!(FogKey::from(&ext).leaf);
        let site = FogExtension::<true> { params: ext.params, fog: Handle::default() };
        assert!(!FogKey::from(&site).leaf);
        for cut in [Vec4::ZERO, Vec4::new(0., -1., 0., -0.4), Vec4::new(3., 1., 1., 0.)] {
            ext.params.cut = cut;
            assert!(!FogKey::from(&ext).leaf);
        }
    }
}
