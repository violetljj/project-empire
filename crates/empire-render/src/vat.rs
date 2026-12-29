//! Vertex animation textures for units (TASK-218 decision: skinned animation costs ~25 µs of CPU per unit,
//! far too much for RTS armies). A unit is a static mesh per glTF primitive plus `VatMaterial`, which
//! samples the baked pose in the vertex shader. Meshes and materials are shared, so Bevy draws a whole
//! army instanced; per unit only the transform and `MeshTag` (clip, team, phase) differ.
//!
//! Single-mesh kinds (one `MAT_VAT_ATLAS` primitive) draw a whole unit as one mesh: `COLOR_0.r` marks the
//! former `MAT_TEAM_COLOR` triangles, which take the team colour from the material's table.
//!
//! Bakes come from TASK-228 (`packages/assets-gen/vat/results/<unit>/`), copied to `assets/vat/<unit>/`.
use bevy::asset::{embedded_asset, RenderAssetUsages};
use bevy::camera::primitives::Aabb;
use bevy::gltf::{Gltf, GltfMaterial, GltfMesh};
use bevy::image::{ImageLoaderSettings, ImageSampler};
use bevy::mesh::{MeshVertexAttribute, MeshVertexBufferLayoutRef, VertexAttributeValues};
use bevy::pbr::{ExtendedMaterial, MaterialExtension, MaterialExtensionKey, MaterialExtensionPipeline};
use bevy::prelude::*;
use bevy::render::render_resource::{AsBindGroup, RenderPipelineDescriptor, ShaderType, SpecializedMeshPipelineError, VertexFormat};
use bevy::shader::{ShaderRef, load_shader_library};

mod live;
mod battery;
pub(crate) use battery::{Battery, Hull};
mod canvas;
mod carving;
mod clock;
mod sockets;
mod contour;
mod grasp;
pub(crate) mod formation;
mod freight;
pub(crate) use freight::RunningGear;
mod packed;
mod oxen;
pub(crate) mod pages;
pub use packed::{PackedBake, PackedLayout};
mod playback;
mod response;
mod saddle;
mod score;
pub(crate) use score::Nock;
mod sculpt;
mod reveal;
pub(crate) use reveal::MatchSilhouettes;
pub(crate) mod stride;
pub(crate) use response::{PoseClock, Response};
pub use clock::{retag, vat_tag};
pub(crate) use clock::Footfalls;
pub(crate) use playback::Playback;

pub type VatMaterial = ExtendedMaterial<StandardMaterial, VatExtension>;

/// Index of this vertex in the bake: the primitive's `vertexOffset` plus its local index.
pub const ATTRIBUTE_VAT_ID: MeshVertexAttribute = MeshVertexAttribute::new("Vertex_VatId", 0x5641_5401, VertexFormat::Uint32);

const VAT_SHADER: &str = "embedded://empire_render/vat.wesl";
const VAT_PREPASS_SHADER: &str = "embedded://empire_render/vat_prepass.wesl";
const RIM_SHADER: &str = "embedded://empire_render/rim.wesl";
const MAX_CLIPS: usize = 8;
const MAX_TEAMS: usize = 8;
const ATLAS_MATERIAL: &str = "MAT_VAT_ATLAS";

#[derive(Clone, Copy, Debug, Default, ShaderType, Reflect)]
pub struct VatParams {
    pub position_min: Vec3,
    pub width: u32,
    pub position_span: Vec3,
    pub total_frames: u32,
    pub fps: f32,
    pub clip_count: u32,
    /// Rest-pose waist height for the human rig. Zero disables secondary motion.
    pub waist: f32,
    pub idle_clip: u32,
    /// Linear homespun dye and signed resting stance. Zero on non-villagers.
    pub dress: Vec4,
    /// x first frame, y frame count, z seconds, w 0 for a one-shot or 1 + cadence range.
    pub clips: [Vec4; MAX_CLIPS],
    /// Linear team colours, picked by the tag's team bits where `COLOR_0.r` marks a team triangle.
    pub teams: [Vec4; MAX_TEAMS],
    /// x holds the pose; y is its position or the running clock's phase shift.
    pub playback: Vec2,
    /// Waterline rig: half length and midships freeboard in bind space. Zero off boats.
    pub hull: Vec2,
    /// Belt or saddle reference point and VAT index.
    pub belt: Vec4,
    pub gait: u32,
    /// Non-looping attack clip for this grip. Absent on mounted, ranged,
    /// unarmed and unrecognised rigs. Both fit in the final uniform row.
    pub cut: u32,
    pub thrust: u32,
    /// One motion family per clip, four bits each. See clock::configure_motion.
    pub actions: u32,
    /// Baked weave and sky response. 1/2: spear/bow, 3/4: sword/axe, 5: mounted.
    pub guard_atlas: u32,
    /// Difference between the mounted walk and canter contact clocks.
    pub canter_lag: f32,
    /// Direct bakes address one column shared by the complete pose and normal.
    pub paired: u32,
    /// Wind on a ship or caravan. Negative keeps the fabric finish at rest.
    pub wind: f32,
}

#[derive(Asset, AsBindGroup, Reflect, Debug, Clone)]
#[bind_group_data(VatPass)]
pub struct VatExtension {
    #[uniform(100)]
    pub params: VatParams,
    #[texture(101, sample_type = "float", filterable = false)]
    pub positions: Handle<Image>,
    #[texture(102, sample_type = "float", filterable = false)]
    pub normals: Handle<Image>,
    #[uniform(103)]
    pub stride: stride::Stride,
    #[storage(104, read_only)]
    pub reactions: Handle<bevy::render::storage::ShaderBuffer>,
    #[storage(105, read_only)]
    pub joints: Handle<bevy::render::storage::ShaderBuffer>,
    /// CPU only; the visible duel controls the existing lean matrix.
    pub(crate) tip_set: f32,
    // A FieldWorker uses the complete bake too, without a guard material.
    direct: bool,
    mounted: bool,
    behind: bool,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub struct VatPass {
    behind: bool,
    mounted: bool,
    direct: bool,
}

impl From<&VatExtension> for VatPass {
    fn from(ext: &VatExtension) -> Self {
        Self { behind: ext.behind, direct: ext.direct, mounted: ext.mounted }
    }
}

// Bevy shares our prepass shader between cameras and lights. Only a
// directional shadow uses unclipped orthographic depth with no G-buffer.
fn shadow_depth(key: bevy::pbr::MeshPipelineKey) -> bool {
    use bevy::pbr::MeshPipelineKey as Key;
    key.contains(Key::DEPTH_PREPASS | Key::UNCLIPPED_DEPTH_ORTHO)
        && !key.intersects(Key::NORMAL_PREPASS | Key::DEFERRED_PREPASS | Key::MOTION_VECTOR_PREPASS)
}

#[test]
fn shadow_pose_excludes_camera_and_motion_passes() {
    use bevy::pbr::MeshPipelineKey as Key;
    let light = Key::DEPTH_PREPASS | Key::VIEW_PROJECTION_ORTHOGRAPHIC | Key::UNCLIPPED_DEPTH_ORTHO;
    assert!(shadow_depth(light));
    assert!(!shadow_depth(light - Key::UNCLIPPED_DEPTH_ORTHO));
    for extra in [Key::NORMAL_PREPASS, Key::DEFERRED_PREPASS, Key::MOTION_VECTOR_PREPASS] {
        assert!(!shadow_depth(light | extra));
    }
}

impl MaterialExtension for VatExtension {
    fn vertex_shader() -> ShaderRef {
        VAT_SHADER.into()
    }
    fn prepass_vertex_shader() -> ShaderRef {
        VAT_PREPASS_SHADER.into()
    }
    fn fragment_shader() -> ShaderRef {
        RIM_SHADER.into()
    }
    fn specialize(
        _pipeline: &MaterialExtensionPipeline,
        descriptor: &mut RenderPipelineDescriptor,
        layout: &MeshVertexBufferLayoutRef,
        key: MaterialExtensionKey<Self>,
    ) -> Result<(), SpecializedMeshPipelineError> {
        let mut attributes = vec![
            Mesh::ATTRIBUTE_POSITION.at_shader_location(0),
            Mesh::ATTRIBUTE_NORMAL.at_shader_location(1),
            Mesh::ATTRIBUTE_UV_0.at_shader_location(2),
            ATTRIBUTE_VAT_ID.at_shader_location(8),
            stride::MASK.at_shader_location(9),
        ];
        for (attribute, location) in [(Mesh::ATTRIBUTE_UV_1, 3), (Mesh::ATTRIBUTE_TANGENT, 4), (Mesh::ATTRIBUTE_COLOR, 5)] {
            if layout.0.contains(attribute) {
                attributes.push(attribute.at_shader_location(location));
            }
        }
        // Rigid attachments need their local offset even in depth variants
        // which omit the colour varying.
        if layout.0.contains(Mesh::ATTRIBUTE_COLOR) {
            descriptor.vertex.shader_defs.push("EMPIRE_CARVING".into());
        }
        if layout.0.contains(sculpt::FORM) {
            descriptor.vertex.shader_defs.push("EMPIRE_FORM".into());
            attributes.push(sculpt::FORM.at_shader_location(10));
        }
        let vertex_layout = layout.0.get_layout(&attributes)?;
        descriptor.vertex.buffers = vec![vertex_layout];
        // Direct bakes store the entire tool, hand and drape
        // motion. Do not compile the old procedural stride and socket rig
        // into every colour, depth and shadow variant for these figures.
        if key.bind_group_data.direct {
            descriptor.vertex.shader_defs.push("EMPIRE_DIRECT".into());
            if key.bind_group_data.mounted && !layout.0.contains(sculpt::FORM) {
                descriptor.vertex.shader_defs.push("EMPIRE_MOUNT".into());
            }
            if shadow_depth(key.mesh_key) && std::env::var("EMPIRE_SHADOW_POSE").as_deref() != Ok("off") {
                descriptor.vertex.shader_defs.push("EMPIRE_SHADOW".into());
            }
        }
        if key.bind_group_data.behind {
            reveal::specialize(descriptor);
        }
        Ok(())
    }
}

/// One baked unit kind: what the shader needs, plus clip names for gameplay code.
pub struct VatBake {
    pub params: VatParams,
    pub clip_names: Vec<String>,
    pub(crate) back: Option<sockets::Back>,
    pub(crate) battery: Option<battery::Battery>,
    pub(crate) hull: Option<Box<battery::Hull>>,
    // Presentation only. The visual family is shared across all cultural skins.
    strike: u32,
    guide: Option<&'static score::Guide>,
    /// The civil staff and standard share their contacts, not the monk's gait.
    civil_step: bool,
    /// (glTF primitive index, vertex offset in the bake)
    pub primitives: Vec<(usize, u32)>,
    pub bounds: (Vec3, Vec3),
}

impl VatBake {
    /// Reads `vat.json` as written by `packages/assets-gen/blender/vat_bake.py`.
    pub fn read(json: &str) -> Result<Self, String> {
        let v: serde_json::Value = serde_json::from_str(json).map_err(|e| e.to_string())?;
        let vec3 = |a: &serde_json::Value| -> Result<Vec3, String> {
            let f = |i: usize| a.get(i).and_then(serde_json::Value::as_f64).map(|x| x as f32).ok_or("bad vec3");
            Ok(Vec3::new(f(0)?, f(1)?, f(2)?))
        };
        let min = vec3(&v["bounds"]["min"])?;
        let max = vec3(&v["bounds"]["max"])?;
        let num = |x: &serde_json::Value| x.as_f64().ok_or_else(|| format!("missing number: {x}"));
        let mut clips = [Vec4::ZERO; MAX_CLIPS];
        let mut clip_names = Vec::new();
        for (slot, clip) in v["clips"].as_array().ok_or("no clips")?.iter().take(MAX_CLIPS).enumerate() {
            clips[slot] = Vec4::new(
                num(&clip["firstFrame"])? as f32,
                num(&clip["frameCount"])? as f32,
                num(&clip["durationSeconds"])? as f32,
                if clip["loopByDefault"].as_bool().unwrap_or(false) { 1.0 } else { 0.0 },
            );
            clip_names.push(clip["name"].as_str().unwrap_or_default().to_owned());
        }
        let primitives = v["primitives"].as_array().ok_or("no primitives")?.iter()
            .map(|p| Ok((num(&p["primitive"])? as usize, num(&p["vertexOffset"])? as u32)))
            .collect::<Result<Vec<_>, String>>()?;
        Ok(Self {
            guide: score::guide(v["assetId"].as_str().unwrap_or_default()),
            params: VatParams {
                position_min: min,
                position_span: max - min,
                width: num(&v["atlas"]["width"])? as u32,
                total_frames: num(&v["frames"])? as u32,
                fps: num(&v["fps"])? as f32,
                clip_count: clip_names.len() as u32,
                waist: 0.0,
                idle_clip: 0,
                dress: Vec4::ZERO,
                clips,
                teams: [Vec4::ZERO; MAX_TEAMS],
                playback: Vec2::ZERO,
                hull: Vec2::ZERO,
                belt: Vec4::ZERO,
                gait: u32::MAX,
                cut: u32::MAX,
                thrust: u32::MAX,
                actions: 0,
                guard_atlas: 0,
                canter_lag: saddle::canter_lag(v["assetId"].as_str().unwrap_or_default()),
                paired: 0,
                wind: 0.,
            },
            civil_step: matches!(v["assetId"].as_str(),
                Some("v2_ward_official_east_asia" | "v2_hospitaller_standard_east_asia")),
            strike: clock::strike_style(v["assetId"].as_str().unwrap_or_default()),
            back: sockets::Back::read(&v, &clip_names, &clips)?,
            battery: None,
            hull: None,
            clip_names,
            primitives,
            bounds: (min, max),
        })
    }

    pub fn clip(&self, name: &str) -> u32 {
        self.find(name).unwrap_or(0)
    }

    /// The clip's index, if this kind has it.
    pub fn find(&self, name: &str) -> Option<u32> {
        self.clip_names.iter().position(|n| n == name).map(|i| i as u32)
    }
}

pub struct VatPlugin;

impl Plugin for VatPlugin {
    fn build(&self, app: &mut App) {
        load_shader_library!(app, "vat/body.wesl");
        load_shader_library!(app, "vat/joints.wesl");
        load_shader_library!(app, "vat/pennon.wesl");
        load_shader_library!(app, "vat/canvas.wesl");
        load_shader_library!(app, "vat/oxen.wesl");
        load_shader_library!(app, "vat/pose.wesl");
        load_shader_library!(app, "vat/carvel.wesl");
        load_shader_library!(app, "vat/sailcloth.wesl");
        embedded_asset!(app, "vat.wesl");
        embedded_asset!(app, "vat_prepass.wesl");
        embedded_asset!(app, "rim.wesl");
        // Keep the per-frame clock in Bevy globals. A material edit re-specializes
        // every mesh using it, so only pause/resume edges change the clock mapping.
        app.add_plugins(MaterialPlugin::<VatMaterial>::default())
            .init_asset::<PackedBake>()
            .init_resource::<Playback>()
            .add_systems(Startup, (response::setup, live::setup))
            .add_systems(PostUpdate, (playback::synchronize, response::publish));
        if crate::scene() == crate::Scene::Battlefield {
            app.init_resource::<formation::Formation>();
            app.add_systems(
                PostUpdate,
                live::update
                    .in_set(MatchSilhouettes)
                    .after(TransformSystems::Propagate)
                    .before(response::publish),
            );
            reveal::install(app);
        }
    }
}


pub fn bake_texture_settings(s: &mut ImageLoaderSettings) {
    s.is_srgb = false;
    s.expand_grayscale = false;
    s.sampler = ImageSampler::nearest();
    // Readiness checks need the image handle, not a second copy of every frame of every pose.
    s.asset_usage = RenderAssetUsages::RENDER_WORLD;
}

/// The portable packer may compress either layer independently. Never require a
/// particular format from an authored bake, a source checkout or an older install.
pub(crate) fn bake_texture_paths(unit: &str) -> [String; 2] {
    let root = super::lab::asset_root();
    ["positions", "normals"].map(|layer| {
        let packed = format!("vat/{unit}/{layer}.evat");
        if root.join(&packed).is_file() { packed } else { format!("vat/{unit}/{layer}.png") }
    })
}

/// Load the two bake textures as raw 16-bit unorm data: no sRGB, no grayscale expansion, nearest.
pub fn load_bake_textures(assets: &AssetServer, unit: &str) -> (Handle<Image>, Handle<Image>) {
    let [positions, normals] = bake_texture_paths(unit);
    (
        assets.load_builder().with_settings(bake_texture_settings).load(positions),
        assets.load_builder().with_settings(bake_texture_settings).load(normals),
    )
}

#[test]
fn bake_textures_keep_raw_sampling_without_retaining_cpu_frames() {
    let mut settings = ImageLoaderSettings::default();
    bake_texture_settings(&mut settings);
    assert_eq!(settings.asset_usage, RenderAssetUsages::RENDER_WORLD);
    assert!(!settings.is_srgb && !settings.expand_grayscale);
    assert_eq!(settings.sampler, ImageSampler::nearest());
}

/// Copy only the inputs consumed by the VAT shader. The bake already includes skinning and shape
/// keys: cloning a fish's morph targets would ask Bevy for a morph bind group without MorphWeights.
pub fn vat_mesh(source: &Mesh, vertex_offset: u32, team_mask: bool) -> Option<Mesh> {
    let count = source.count_vertices() as u32;
    // Only the derived mesh is render-only. Spawns use the bake's all-pose AABB, not its vertices.
    let mut mesh = Mesh::new(source.primitive_topology(), RenderAssetUsages::RENDER_WORLD);
    for attribute in [Mesh::ATTRIBUTE_POSITION, Mesh::ATTRIBUTE_NORMAL, Mesh::ATTRIBUTE_UV_0] {
        mesh.insert_attribute(attribute, source.attribute(attribute)?.clone());
    }
    // The atlas places baked contact shading on its own UV page. Keep the
    // authored tangent frame too; pose.wesl transports it with the VAT normal.
    for attribute in [Mesh::ATTRIBUTE_UV_1, Mesh::ATTRIBUTE_TANGENT] {
        if let Some(values) = source.attribute(attribute) {
            mesh.insert_attribute(attribute, values.clone());
        }
    }
    if team_mask {
        mesh.insert_attribute(Mesh::ATTRIBUTE_COLOR, source.attribute(Mesh::ATTRIBUTE_COLOR)?.clone());
    }
    if let Some(indices) = source.indices() {
        mesh.insert_indices(indices.clone());
    }
    mesh.insert_attribute(ATTRIBUTE_VAT_ID, VertexAttributeValues::Uint32((0..count).map(|i| vertex_offset + i).collect()));
    mesh.insert_attribute(stride::MASK, VertexAttributeValues::Uint8x4(vec![[0; 4]; count as usize]));
    Some(mesh)
}

#[test]
fn baked_shape_keys_do_not_require_a_morph_bind_group() {
    use bevy::mesh::{Indices, PrimitiveTopology, morph::MorphAttributes};

    let source = Mesh::new(PrimitiveTopology::TriangleList, RenderAssetUsages::default())
        .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, vec![[0., 0., 0.], [1., 0., 0.], [0., 1., 0.]])
        .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, vec![[0., 0., 1.]; 3])
        .with_inserted_attribute(Mesh::ATTRIBUTE_UV_0, vec![[0., 0.], [1., 0.], [0., 1.]])
        .with_inserted_attribute(Mesh::ATTRIBUTE_UV_1, vec![[0.5, 0.75]; 3])
        .with_inserted_attribute(Mesh::ATTRIBUTE_TANGENT, vec![[1., 0., 0., -1.]; 3])
        .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, vec![[1.0; 4]; 3])
        .with_inserted_indices(Indices::U16(vec![0, 1, 2]))
        .with_morph_targets(vec![MorphAttributes::default(); 3]);
    let vat = vat_mesh(&source, 7, false).expect("valid VAT primitive");
    assert_eq!(vat.asset_usage, RenderAssetUsages::RENDER_WORLD);
    assert!(!vat.has_morph_targets());
    assert_eq!(vat.indices(), source.indices());
    assert_eq!(vat.attribute(Mesh::ATTRIBUTE_UV_1), source.attribute(Mesh::ATTRIBUTE_UV_1));
    assert_eq!(vat.attribute(Mesh::ATTRIBUTE_TANGENT), source.attribute(Mesh::ATTRIBUTE_TANGENT));
    assert_eq!(vat.attribute(ATTRIBUTE_VAT_ID), Some(&VertexAttributeValues::Uint32(vec![7, 8, 9])));
    assert!(!vat.contains_attribute(Mesh::ATTRIBUTE_COLOR));
    let team = vat_mesh(&source, 7, true).expect("valid masked primitive");
    assert_eq!(team.attribute(Mesh::ATTRIBUTE_COLOR), source.attribute(Mesh::ATTRIBUTE_COLOR));
}

/// PBR settings from the glTF material. The metallic-roughness and occlusion maps must come along:
/// glTF's metallic factor is usually 1.0 and the map scales it down, so dropping the map turns the
/// whole unit into polished metal.
pub fn standard_from_gltf(m: &GltfMaterial) -> StandardMaterial {
    StandardMaterial {
        base_color: m.base_color,
        base_color_channel: m.base_color_channel.clone(),
        base_color_texture: m.base_color_texture.clone(),
        perceptual_roughness: m.perceptual_roughness,
        metallic: m.metallic,
        metallic_roughness_channel: m.metallic_roughness_channel.clone(),
        metallic_roughness_texture: m.metallic_roughness_texture.clone(),
        normal_map_channel: m.normal_map_channel.clone(),
        normal_map_texture: m.normal_map_texture.clone(),
        occlusion_channel: m.occlusion_channel.clone(),
        occlusion_texture: m.occlusion_texture.clone(),
        reflectance: m.reflectance,
        emissive: m.emissive,
        emissive_texture: m.emissive_texture.clone(),
        alpha_mode: m.alpha_mode,
        double_sided: m.double_sided,
        cull_mode: m.cull_mode,
        ..default()
    }
}

/// The bounds of every baked pose, for culling (the rest pose in the mesh would cull walking units).
pub fn bake_aabb(bake: &VatBake) -> Aabb {
    Aabb::from_min_max(bake.bounds.0, bake.bounds.1)
}

// A bounded wardrobe shared by an entire village, not a material per person.
// Linen, clay, sage, bark, weld and grey-green. The signed weight also gives
// each silhouette a habitual pose, independent of its current animation phase.
const HOMESPUN: [Vec4; 6] = [
    Vec4::new(0.330, 0.245, 0.153, -0.78),
    Vec4::new(0.202, 0.061, 0.033, 0.44),
    Vec4::new(0.100, 0.144, 0.070, 0.95),
    Vec4::new(0.099, 0.069, 0.047, -0.30),
    Vec4::new(0.226, 0.134, 0.048, -1.00),
    Vec4::new(0.075, 0.126, 0.112, 0.18),
];

#[derive(Clone)]
pub enum VatSurface {
    Team,
    Fixed(Handle<VatMaterial>),
    Homespun([Handle<VatMaterial>; HOMESPUN.len()]),
}

/// Everything needed to spawn one kind of VAT unit, built once its assets are loaded.
pub struct VatUnitKind {
    pub bake: VatBake,
    pub(crate) style: stride::Style,
    pub(crate) saddle_speed: Option<saddle::Cadence>,
    /// Visual scale about the feet, shared by every pose, carried load and shadow.
    pub figure_scale: f32,
    fit: Option<live::Fit>,
    running_gear: Vec<RunningGear>,
    pub parts: Vec<(Handle<Mesh>, VatSurface)>,
    pub team: Vec<Handle<VatMaterial>>,
}

/// Build a unit kind from a loaded glTF and its bake. Returns `None` until every asset is ready.
#[allow(clippy::too_many_arguments)] // one call site; each argument is a distinct asset store
pub fn build_unit_kind(
    mut bake: VatBake,
    gltf: &Gltf,
    skins: &Assets<bevy::gltf::GltfSkin>,
    gltf_meshes: &Assets<GltfMesh>,
    gltf_materials: &Assets<GltfMaterial>,
    meshes: &mut Assets<Mesh>,
    materials: &mut Assets<VatMaterial>,
    textures: (Handle<Image>, Handle<Image>),
    team_colours: &[Color],
) -> Result<VatUnitKind, Box<VatBake>> {
    let Some(mesh) = gltf.meshes.first().and_then(|h| gltf_meshes.get(h)) else { return Err(Box::new(bake)) };
    let team_slot = gltf.named_materials.get("MAT_TEAM_COLOR").map(|h| h.id());
    let atlas = gltf.named_materials.get(ATLAS_MATERIAL).map(|h| h.id());
    // Bind-pose pelvis heights of the three shared human rigs (before the
    // existing figure scale). Do not bend mounts, wildlife or machinery.
    let figure_scale = if !gltf.named_nodes.contains_key("Hand.L") {
        1.0
    } else if gltf.named_nodes.contains_key("HorseHead") {
        bake.configure_motion(0.62);
        1.12
    } else if gltf.named_nodes.contains_key("CamelHead") {
        bake.configure_motion(1.02);
        1.12
    } else {
        bake.configure_motion(0.34);
        1.22
    };
    let mut rig = None;
    let mut style = stride::Style::default();
    let mut elbows = Vec2::splat(-1.);
    let mut tip_set = 0.;
    if bake.params.waist > 0.
        && let Some(walk) = bake.find("walk")
        && let Some(skin) = gltf.skins.first()
        && let [(index, offset)] = bake.primitives.as_slice()
        && let Some(primitive) = mesh.primitives.get(*index)
    {
        let Some(skin) = skins.get(skin) else { return Err(Box::new(bake)) };
        let Some(source) = meshes.get(&primitive.mesh) else { return Err(Box::new(bake)) };
        if bake.params.waist > 0.5 {
            if let Some(rider) = saddle::Saddle::read(gltf, skin, source, *offset) {
                bake.params.belt = rider.anchor;
                rig = Some(rider.masks);
                let margin = Vec3::new(0.18, 0.16, 0.24);
                bake.bounds = (bake.bounds.0 - margin, bake.bounds.1 + margin);
            }
        } else if let Some(body) = stride::Rig::read(gltf, skin, source, *offset) {
            bake.params.gait = walk;
            bake.params.belt = body.anchor;
            if let Some(index) = bake.find("attack")
                && !bake.clip_timing(index).1
            {
                // The authored v2 companions carry short blades/axes in a
                // 0.23–0.31 m group, whereas lances span at least 0.75 m.
                if matches!(bake.strike, 1 | 14) && (0.17..0.38).contains(&body.grip) {
                    bake.params.cut = index;
                } else if bake.strike == 15 || (bake.strike == 1 && body.grip > 0.55) {
                    bake.params.thrust = index;
                    tip_set = body.tip_set;
                }
            }
            style = body.style.for_action(bake.strike);
            elbows = body.elbows;
            rig = Some(body.masks);
            // The new shoulder arc can carry long weapons past the baked bounds.
            let margin = Vec3::new(0.15, 0.12, 0.32);
            bake.bounds = (bake.bounds.0 - margin, bake.bounds.1 + margin);
        }
    }
    let direct_guard = gltf.named_meshes.contains_key("GuardLOD1");
    let saddle_speed = if direct_guard {
        saddle::Cadence::from_nodes(|name| gltf.named_nodes.contains_key(name))
    } else { None };
    let courser = saddle_speed.is_some();
    let direct_worker = gltf.skins.is_empty() && gltf.named_nodes.contains_key("FieldWorker");
    // Civic villagers have a back socket but no named GuardLOD1 mesh.
    let waterline = gltf.named_nodes.contains_key("Waterline rig") && gltf.named_nodes.contains_key("Hull");
    let convoy = gltf.named_nodes.contains_key("MerchantSign")
        || (gltf.named_nodes.contains_key("Cart") && gltf.named_nodes.contains_key("ForeLHoof"));
    if waterline || convoy || (gltf.skins.is_empty() && (direct_guard || direct_worker || bake.back.is_some())) {
        // Direct bakes still need the action codes and loop clocks;
        // zero waist keeps the procedural skeleton disabled.
        bake.configure_motion(if courser { 0.62 } else { 0. });
    }
    let mut params = bake.params;
    if direct_guard {
        params.guard_atlas = if courser { 5 }
            else if gltf.named_nodes.contains_key("Regent") { 1 }
            else if gltf.named_nodes.contains_key("Friar") { 7 }
            else if gltf.named_nodes.contains_key("Skirmisher") { 8 }
            else if gltf.named_nodes.contains_key("Arbalest") { 9 }
            else if gltf.named_nodes.contains_key("Pavise") { 6 }
            else if gltf.named_nodes.contains_key("Gunner") { 11 }
            else if gltf.named_nodes.contains_key("Petard") { 12 }
            else if gltf.named_nodes.contains_key("Order") { 13 }
            else if gltf.named_nodes.contains_key("Pioneer") { 14 }
            else if gltf.named_nodes.contains_key("Repeater") { 15 }
            else if gltf.named_nodes.contains_key("Warden") { 3 }
            else if gltf.named_nodes.contains_key("Levy") || gltf.named_nodes.contains_key("Civic") { 4 }
            else if gltf.named_nodes.contains_key("Official") { 7 }
            else if bake.find("brace").is_some() { 1 } else { 2 };
        bake.params.guard_atlas = params.guard_atlas;
        // Only the field pike has the two-handed catch. The HeraldPike
        // shares its clips and atlas but carries the colours upright.
        if gltf.named_nodes.contains_key("Spear")
            && bake.find("brace").is_some()
            && let Some(index) = bake.find("attack")
            && !bake.clip_timing(index).1
        {
            params.thrust = index;
            bake.params.thrust = index;
        }
    }
    // Directly baked guard LODs have no skeleton. Drive their walk by
    // distance on the CPU, but keep the GPU gait sentinel so it samples
    // the authored keys (including the weapon) rather than the IK rig.
    if direct_guard && !courser && let Some(walk) = bake.find("walk") {
        bake.params.gait = walk;
        // The staff has a spear-style automatic fitting, but the shorter
        // loop was authored for a faster road pace.
        let kit = if gltf.named_nodes.contains_key("Regent") { 10 } else { params.guard_atlas };
        let duration = bake.clip_timing(walk).0;
        style = stride::Style::guard(kit, duration);
        if bake.civil_step {
            // Form Frontier civil_motion: 4.08 model metres/s at half scale.
            style.travel = 2.04 * duration;
        }
    }
    if waterline {
        let half = (bake.bounds.1.z - bake.bounds.0.z) * 0.5;
        // On the six rigs the midships deck lies at 0.12–0.25 tiles
        // for animated half-lengths of 0.65–1.35 tiles.
        params.hull = Vec2::new(half, half * 0.185);
    }
    if waterline || convoy { params.wind = 1.; }
    for (slot, colour) in params.teams.iter_mut().zip(team_colours) {
        *slot = colour.to_linear().to_vec4();
    }
    // Plain bakes (e.g. grazing animals) have neither a fitted skeleton
    // nor socket vertices. Don't compile the procedural human rig for
    // each of their colour, shadow and camera-depth pipelines.
    let plain_bake = rig.is_none() && params.waist == 0.
        && params.gait == u32::MAX && params.cut == u32::MAX;
    let mut extension = VatExtension {
        params, positions: textures.0, normals: textures.1, joints: live::BUFFER,
        stride: stride::Stride::new(style, elbows), reactions: response::BUFFER, tip_set,
        direct: direct_guard || direct_worker || plain_bake, mounted: false, behind: false,
    };
    // Every part keeps its own material (body, heraldry decal, equipment); parts sharing one share it.
    // The eight civilian models have a named asset root, even where the mesh
    // was exported under the name of a prop. Do not infer a villager from colour.
    let villager = gltf.named_nodes.contains_key("Civic") || gltf.named_nodes.keys().any(|name| name.starts_with("v2_villager_"));
    let fit = match params.guard_atlas {
        1 => Some(live::Fit::Spear),
        2 => Some(live::Fit::Bow),
        3 | 6..=9 | 11..=15 => Some(live::Fit::Warden),
        4 => Some(live::Fit::Levy),
        5 => Some(live::Fit::Knight),
        _ if direct_worker => {
            if gltf.named_meshes.contains_key("Orchard") { Some(live::Fit::Orchard) }
            else if gltf.named_meshes.contains_key("Indigo") { Some(live::Fit::Indigo) }
            else { None }
        }
        _ => None,
    }.filter(|_| gltf.skins.is_empty() && bake.primitives.len() == 1);
    let mut own: Vec<(AssetId<GltfMaterial>, VatSurface)> = Vec::new();
    let mut parts = Vec::new();
    for &(index, offset) in &bake.primitives {
        let Some(primitive) = mesh.primitives.get(index) else { return Err(Box::new(bake)) };
        let Some(source) = meshes.get(&primitive.mesh) else { return Err(Box::new(bake)) };
        let id = primitive.material.as_ref().map(|h| h.id());
        let team_mask = atlas.is_some() && id == atlas && source.attribute(Mesh::ATTRIBUTE_COLOR).is_some();
        let Some(mut vat) = vat_mesh(source, offset, team_mask) else { return Err(Box::new(bake)) };
        if plain_bake && bake.primitives.len() == 1
            && let Some(skin) = gltf.skins.first().and_then(|h| skins.get(h))
        {
            if waterline {
                canvas::rig(gltf, skin, source, &mut vat);
                bake.battery = battery::Battery::measure(gltf, skin, source);
                bake.hull = battery::Hull::measure(gltf, skin, source).map(Box::new);
            } else if convoy {
                if gltf.named_nodes.contains_key("WheelL") && bake.find("walk") == Some(1)
                    && bake.clip_timing(1).0 > 3.
                {
                    oxen::fit(gltf, skin, source, &mut vat);
                }
                freight::fabric::stitch(source, &mut vat);
            }
        }
        if let Some(fit) = fit {
            fit.skin(&mut vat);
            // Only validated single-primitive saddle masks may omit the
            // pedestrian inverse-bind chains. New/foreign rigs fall back.
            if fit == live::Fit::Knight && params.waist > 0.5 && params.paired != 0
                && let Some(VertexAttributeValues::Uint8x4(masks)) = vat.attribute(stride::MASK)
                && masks.iter().all(|m| !matches!(m[0], 4..=6 | 10..=12))
            {
                extension.mounted = std::env::var("EMPIRE_LAB_GENERIC_MOUNT").as_deref() != Ok("1");
                if std::env::var_os("EMPIRE_VAT_TIMINGS").is_some() {
                    info!(target:"empire_client::render::diagnostics","EMPIRE_MOUNT_PIPELINE specialized={} vertices={}",extension.mounted,masks.len());
                }
            }
        }
        if let Some(masks) = rig.take() {
            if let Some(skin) = gltf.skins.first().and_then(|h| skins.get(h))
                && let Some(pads) = grasp::fit(source, gltf, skin, offset, &mut vat)
            {
                extension.stride.pads = pads;
                extension.stride.draw_hand = u32::from(bake.strike == 10 && params.waist < 0.5);
            }
            vat.insert_attribute(stride::MASK, VertexAttributeValues::Uint8x4(masks));
            if team_mask && let Some(skin) = gltf.skins.first().and_then(|h| skins.get(h)) {
                carving::fit(gltf, skin, source, offset, &mut vat);
                sculpt::fit(gltf, skin, source, offset, &mut vat);
            }
        }
        if team_mask && params.waist > 0. && !courser {
            contour::soften(&mut vat);
        }
        // Reuse animated vertices within a draw, including the camera normal
        // prepass. Blended surfaces must keep their authored order.
        if direct_guard && team_mask
            && id.and_then(|id| gltf_materials.get(id)).is_some_and(|m| m.alpha_mode == AlphaMode::Opaque)
            && std::env::var("EMPIRE_CAMERA_POSE").as_deref() != Ok("off")
        {
            let fans = extension.mounted && std::env::var("EMPIRE_LAB_RING_ORDER").as_deref() != Ok("1");
            formation::group_faces(&mut vat, fans);
        }
        if direct_guard && team_mask && gltf.skins.is_empty() {
            formation::pack_mask(&mut vat);
        }
        let material = match id {
            Some(id) if Some(id) == team_slot => VatSurface::Team,
            Some(id) => match own.iter().find(|(seen, _)| *seen == id) {
                Some((_, surface)) => surface.clone(),
                None => {
                    let Some(source) = gltf_materials.get(id) else { return Err(Box::new(bake)) };
                    let base = standard_from_gltf(source);
                    let surface = if villager {
                        VatSurface::Homespun(HOMESPUN.map(|dress| {
                            let mut extension = extension.clone();
                            extension.params.dress = dress;
                            materials.add(VatMaterial { base: base.clone(), extension })
                        }))
                    } else {
                        VatSurface::Fixed(materials.add(VatMaterial { base, extension: extension.clone() }))
                    };
                    own.push((id, surface.clone()));
                    surface
                }
            },
            None => VatSurface::Fixed(materials.add(VatMaterial { base: StandardMaterial::default(), extension: extension.clone() })),
        };
        parts.push((meshes.add(vat), material));
    }
    let team = team_colours.iter().map(|&colour| materials.add(VatMaterial {
        base: StandardMaterial { base_color: colour, perceptual_roughness: 0.75, ..default() },
        extension: extension.clone(),
    })).collect();
    Ok(VatUnitKind { bake, style, saddle_speed, figure_scale, fit, running_gear: Vec::new(), parts, team })
}

/// Review scenes already supply a different start time per figure.
pub fn spawn_unit(commands: &mut Commands, kind: &VatUnitKind, transform: Transform, team: usize, clip: &str, phase: f32) -> Entity {
    spawn_actor(commands, kind, transform, team, clip, phase, phase.to_bits())
}

/// All parts share one clock and one choice of cloth. Changing clips only
/// replaces the tag, so a person's dye cannot jump with time or draw order.
pub fn spawn_actor(commands: &mut Commands, kind: &VatUnitKind, mut transform: Transform, team: usize, clip: &str, start: f32, id: u32) -> Entity {
    transform.scale *= kind.figure_scale;
    transform.scale.y *= contour::stature(id, kind.bake.params.waist);
    let tag = clock::spawn_tag(&kind.bake, kind.bake.clip(clip), team, start, id);
    let outfit = ((u64::from(id.wrapping_mul(0x9e37_79b9)) * HOMESPUN.len() as u64) >> 32) as usize;
    let aabb = bake_aabb(&kind.bake);
    commands.spawn((transform, Visibility::default())).with_children(|unit| {
        // `EMPIRE_LAB_VAT_PARTS=team` draws only the small team-colour part: a stand-in for a low-poly unit.
        let team_only = std::env::var("EMPIRE_LAB_VAT_PARTS").is_ok_and(|v| v == "team");
        for (i, (mesh, surface)) in kind.parts.iter().enumerate() {
            if team_only && !matches!(surface, VatSurface::Team) {
                continue;
            }
            let material = match surface {
                VatSurface::Team => &kind.team[team % kind.team.len()],
                VatSurface::Fixed(handle) => handle,
                VatSurface::Homespun(variants) => &variants[outfit],
            }.clone();
            let mut part = unit.spawn((Mesh3d(mesh.clone()), MeshMaterial3d(material), tag.clone(), PoseClock::issued(tag.clone(), id, &kind.bake), aabb));
            if let Some(&gear) = kind.running_gear.get(i) {
                part.insert(gear);
            }
            if let Some(fit) = kind.fit {
                part.insert(live::Subject::new(fit, kind));
            }
        }
    }).id()
}
