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
use bevy::mesh::{MeshTag, MeshVertexAttribute, MeshVertexBufferLayoutRef, VertexAttributeValues};
use bevy::pbr::{ExtendedMaterial, MaterialExtension, MaterialExtensionKey, MaterialExtensionPipeline};
use bevy::prelude::*;
use bevy::render::render_resource::{AsBindGroup, RenderPipelineDescriptor, ShaderType, SpecializedMeshPipelineError, VertexFormat};
use bevy::shader::ShaderRef;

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
    /// x first frame, y frame count, z duration in seconds, w 1 when looping.
    pub clips: [Vec4; MAX_CLIPS],
    /// Linear team colours, picked by the tag's team bits where `COLOR_0.r` marks a team triangle.
    pub teams: [Vec4; MAX_TEAMS],
}

#[derive(Asset, AsBindGroup, Reflect, Debug, Clone)]
pub struct VatExtension {
    #[uniform(100)]
    pub params: VatParams,
    #[texture(101, sample_type = "float", filterable = false)]
    pub positions: Handle<Image>,
    #[texture(102, sample_type = "float", filterable = false)]
    pub normals: Handle<Image>,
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
        _key: MaterialExtensionKey<Self>,
    ) -> Result<(), SpecializedMeshPipelineError> {
        let mut attributes = vec![
            Mesh::ATTRIBUTE_POSITION.at_shader_location(0),
            Mesh::ATTRIBUTE_NORMAL.at_shader_location(1),
            Mesh::ATTRIBUTE_UV_0.at_shader_location(2),
            ATTRIBUTE_VAT_ID.at_shader_location(8),
        ];
        // Only single-mesh kinds keep `COLOR_0` (the team mask); Bevy then defines `VERTEX_COLORS`.
        if layout.0.contains(Mesh::ATTRIBUTE_COLOR) {
            attributes.push(Mesh::ATTRIBUTE_COLOR.at_shader_location(5));
        }
        let vertex_layout = layout.0.get_layout(&attributes)?;
        descriptor.vertex.buffers = vec![vertex_layout];
        Ok(())
    }
}

/// One baked unit kind: what the shader needs, plus clip names for gameplay code.
pub struct VatBake {
    pub params: VatParams,
    pub clip_names: Vec<String>,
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
            params: VatParams {
                position_min: min,
                position_span: max - min,
                width: num(&v["atlas"]["width"])? as u32,
                total_frames: num(&v["frames"])? as u32,
                fps: num(&v["fps"])? as f32,
                clip_count: clip_names.len() as u32,
                clips,
                teams: [Vec4::ZERO; MAX_TEAMS],
            },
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

/// Start times are kept in steps of this many seconds (18 bits of steps cover the hour-long clock wrap).
const START_STEP: f32 = 0.02;

/// Clip index in bits 0-2, team in bits 3-5, the previous clip in bits 6-8 and the phase it was left at in
/// bits 9-13 (32ths of its length), and above bit 14 the clip's start time in 20 ms steps of
/// `Time::elapsed_secs_wrapped` (the clock the shader's `globals.time` runs on). For its first
/// 0.2 s (`FADE` in the shaders) a clip blends in from the previous clip held at that phase; a tag whose previous clip is
/// its own clip has nothing to blend from. One-shots play from their start; loops start at a phase drawn
/// from the start step, so units set walking together do not stride in step.
pub fn vat_tag(clip: u32, team: usize, start_seconds: f32) -> MeshTag {
    pack(clip, team as u32, clip, 0, start_seconds)
}

fn pack(clip: u32, team: u32, previous: u32, phase: u32, start_seconds: f32) -> MeshTag {
    let steps = (start_seconds.max(0.0) / START_STEP) as u32;
    MeshTag::new((clip & 7) | ((team % MAX_TEAMS as u32) << 3) | ((previous & 7) << 6) | ((phase & 31) << 9) | (steps << 14))
}

/// The same unit's tag with a new clip and start, keeping its team and blending from where the old clip
/// was at `now` (wrapped app seconds).
pub fn retag(tag: &MeshTag, bake: &VatBake, clip: u32, start_seconds: f32, now: f32, wrap: f32) -> MeshTag {
    let old = tag.value & 7;
    let phase = (bake.phase(tag, now, wrap) * 31.0).round() as u32;
    pack(clip, (tag.value >> 3) & 7, old, phase, start_seconds)
}

/// The shader's per-start loop phase, 0..1: the start step hashed.
fn loop_offset(steps: u32) -> f32 {
    let x = steps.wrapping_mul(0x9e37_79b9);
    ((x ^ (x >> 16)) & 0xffff) as f32 / 65536.0
}

impl VatBake {
    /// (duration in seconds, loops) of a clip index.
    pub fn clip_timing(&self, clip: u32) -> (f32, bool) {
        let c = self.params.clips[(clip as usize).min(self.params.clips.len() - 1)];
        (c.z, c.w > 0.5)
    }

    /// How far through its clip (0..1) a tagged unit is at `now`, as the shader plays it.
    fn phase(&self, tag: &MeshTag, now: f32, wrap: f32) -> f32 {
        let (duration, looping) = self.clip_timing(tag.value & 7);
        let duration = duration.max(0.0001);
        let steps = tag.value >> 14;
        let mut elapsed = now - steps as f32 * START_STEP;
        if elapsed < -1.0 {
            elapsed += wrap;
        }
        let seconds = if looping { (elapsed + loop_offset(steps) * duration).rem_euclid(duration) } else { elapsed.clamp(0.0, duration) };
        seconds / duration
    }
}

pub struct VatPlugin;

impl Plugin for VatPlugin {
    fn build(&self, app: &mut App) {
        embedded_asset!(app, "vat.wesl");
        embedded_asset!(app, "vat_prepass.wesl");
        embedded_asset!(app, "rim.wesl");
        // Animation time is read from Bevy's globals in the shaders. Never write it into the material:
        // a modified material re-specializes every mesh using it (~5 us per unit per frame at 2000 units).
        app.add_plugins(MaterialPlugin::<VatMaterial>::default());
    }
}


/// Load the two bake textures as raw 16-bit unorm data: no sRGB, no grayscale expansion, nearest.
pub fn load_bake_textures(assets: &AssetServer, unit: &str) -> (Handle<Image>, Handle<Image>) {
    let raw = |s: &mut ImageLoaderSettings| {
        s.is_srgb = false;
        s.expand_grayscale = false;
        s.sampler = ImageSampler::nearest();
    };
    (
        assets.load_builder().with_settings(raw).load(format!("vat/{unit}/positions.png")),
        assets.load_builder().with_settings(raw).load(format!("vat/{unit}/normals.png")),
    )
}

/// Copy only the inputs consumed by the VAT shader. The bake already includes skinning and shape
/// keys: cloning a fish's morph targets would ask Bevy for a morph bind group without MorphWeights.
pub fn vat_mesh(source: &Mesh, vertex_offset: u32, team_mask: bool) -> Option<Mesh> {
    let count = source.count_vertices() as u32;
    let usage = RenderAssetUsages::RENDER_WORLD | RenderAssetUsages::MAIN_WORLD;
    let mut mesh = Mesh::new(source.primitive_topology(), usage);
    for attribute in [Mesh::ATTRIBUTE_POSITION, Mesh::ATTRIBUTE_NORMAL, Mesh::ATTRIBUTE_UV_0] {
        mesh.insert_attribute(attribute, source.attribute(attribute)?.clone());
    }
    if team_mask {
        mesh.insert_attribute(Mesh::ATTRIBUTE_COLOR, source.attribute(Mesh::ATTRIBUTE_COLOR)?.clone());
    }
    if let Some(indices) = source.indices() {
        mesh.insert_indices(indices.clone());
    }
    mesh.insert_attribute(ATTRIBUTE_VAT_ID, VertexAttributeValues::Uint32((0..count).map(|i| vertex_offset + i).collect()));
    Some(mesh)
}

#[test]
fn baked_shape_keys_do_not_require_a_morph_bind_group() {
    use bevy::mesh::{Indices, PrimitiveTopology, morph::MorphAttributes};

    let source = Mesh::new(PrimitiveTopology::TriangleList, RenderAssetUsages::default())
        .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, vec![[0., 0., 0.], [1., 0., 0.], [0., 1., 0.]])
        .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, vec![[0., 0., 1.]; 3])
        .with_inserted_attribute(Mesh::ATTRIBUTE_UV_0, vec![[0., 0.], [1., 0.], [0., 1.]])
        .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, vec![[1.0; 4]; 3])
        .with_inserted_indices(Indices::U16(vec![0, 1, 2]))
        .with_morph_targets(vec![MorphAttributes::default(); 3]);
    let vat = vat_mesh(&source, 7, false).expect("valid VAT primitive");
    assert!(!vat.has_morph_targets());
    assert_eq!(vat.indices(), source.indices());
    assert_eq!(vat.attribute(ATTRIBUTE_VAT_ID), Some(&VertexAttributeValues::Uint32(vec![7, 8, 9])));
    assert!(!vat.contains_attribute(Mesh::ATTRIBUTE_COLOR));
    let team = vat_mesh(&source, 7, true).expect("valid masked primitive");
    assert_eq!(team.attribute(Mesh::ATTRIBUTE_COLOR), source.attribute(Mesh::ATTRIBUTE_COLOR));
}

/// PBR settings from the glTF material. The metallic-roughness and occlusion maps must come along:
/// glTF's metallic factor is usually 1.0 and the map scales it down, so dropping the map turns the
/// whole unit into polished metal. Normal maps are left out until VAT tangents are baked.
pub fn standard_from_gltf(m: &GltfMaterial) -> StandardMaterial {
    StandardMaterial {
        base_color: m.base_color,
        base_color_channel: m.base_color_channel.clone(),
        base_color_texture: m.base_color_texture.clone(),
        perceptual_roughness: m.perceptual_roughness,
        metallic: m.metallic,
        metallic_roughness_channel: m.metallic_roughness_channel.clone(),
        metallic_roughness_texture: m.metallic_roughness_texture.clone(),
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

/// Everything needed to spawn one kind of VAT unit, built once its assets are loaded.
pub struct VatUnitKind {
    pub bake: VatBake,
    /// Visual scale about the feet, shared by every pose, carried load and shadow.
    pub figure_scale: f32,
    /// (mesh, its own material; `None` for a `MAT_TEAM_COLOR` part, which takes the team's material)
    pub parts: Vec<(Handle<Mesh>, Option<Handle<VatMaterial>>)>,
    pub team: Vec<Handle<VatMaterial>>,
}

/// Build a unit kind from a loaded glTF and its bake. Returns `None` until every asset is ready.
#[allow(clippy::too_many_arguments)] // one call site; each argument is a distinct asset store
pub fn build_unit_kind(
    bake: VatBake,
    gltf: &Gltf,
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
    let mut params = bake.params;
    for (slot, colour) in params.teams.iter_mut().zip(team_colours) {
        *slot = colour.to_linear().to_vec4();
    }
    let extension = VatExtension { params, positions: textures.0, normals: textures.1 };
    // Every part keeps its own material (body, heraldry decal, equipment); parts sharing one share it.
    let mut own: Vec<(AssetId<GltfMaterial>, Handle<VatMaterial>)> = Vec::new();
    let mut parts = Vec::new();
    for &(index, offset) in &bake.primitives {
        let Some(primitive) = mesh.primitives.get(index) else { return Err(Box::new(bake)) };
        let Some(source) = meshes.get(&primitive.mesh) else { return Err(Box::new(bake)) };
        let id = primitive.material.as_ref().map(|h| h.id());
        let team_mask = atlas.is_some() && id == atlas && source.attribute(Mesh::ATTRIBUTE_COLOR).is_some();
        let Some(vat) = vat_mesh(source, offset, team_mask) else { return Err(Box::new(bake)) };
        let material = match id {
            Some(id) if Some(id) == team_slot => None,
            Some(id) => match own.iter().find(|(seen, _)| *seen == id) {
                Some((_, handle)) => Some(handle.clone()),
                None => {
                    let Some(source) = gltf_materials.get(id) else { return Err(Box::new(bake)) };
                    let handle = materials.add(VatMaterial { base: standard_from_gltf(source), extension: extension.clone() });
                    own.push((id, handle.clone()));
                    Some(handle)
                }
            },
            None => Some(materials.add(VatMaterial { base: StandardMaterial::default(), extension: extension.clone() })),
        };
        parts.push((meshes.add(vat), material));
    }
    let team = team_colours.iter().map(|&colour| materials.add(VatMaterial {
        base: StandardMaterial { base_color: colour, perceptual_roughness: 0.75, ..default() },
        extension: extension.clone(),
    })).collect();
    // The shared human rig identifies people, including mounted figures. Its own footprint
    // stays at the origin. Keep ships, equipment and wildlife at the authored scale.
    let figure_scale = if !gltf.named_nodes.contains_key("Hand.L") {
        1.0
    } else if gltf.named_nodes.contains_key("HorseHead") || gltf.named_nodes.contains_key("CamelHead") {
        1.12
    } else {
        1.22
    };
    Ok(VatUnitKind { bake, figure_scale, parts, team })
}

/// Spawn one unit: a root with the transform, and one child per mesh part sharing the root's tag.
pub fn spawn_unit(commands: &mut Commands, kind: &VatUnitKind, mut transform: Transform, team: usize, clip: &str, phase: f32) -> Entity {
    transform.scale *= kind.figure_scale;
    let tag = vat_tag(kind.bake.clip(clip), team, phase);
    let aabb = bake_aabb(&kind.bake);
    commands.spawn((transform, Visibility::default())).with_children(|unit| {
        // `EMPIRE_LAB_VAT_PARTS=team` draws only the small team-colour part: a stand-in for a low-poly unit.
        let team_only = std::env::var("EMPIRE_LAB_VAT_PARTS").is_ok_and(|v| v == "team");
        for (mesh, own) in &kind.parts {
            if team_only && own.is_some() {
                continue;
            }
            let material = own.clone().unwrap_or_else(|| kind.team[team % kind.team.len()].clone());
            unit.spawn((Mesh3d(mesh.clone()), MeshMaterial3d(material), tag.clone(), aabb));
        }
    }).id()
}
