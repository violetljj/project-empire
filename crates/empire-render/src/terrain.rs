//! Terrain: the ground as a blend of scanned CC0 layers (TASK-237 library) in world space.
//! On the battlefield the layer weights come from the map's surface types (`battlefield.rs` fills the
//! splat texture); review scenes keep a flat plane with procedural masks. The winter battlefield uses the same relief and fog under the snow.
use bevy::asset::{embedded_asset, AssetEvent};
use bevy::image::{ImageAddressMode, ImageFilterMode, ImageLoaderSettings, ImageSampler, ImageSamplerDescriptor};
use bevy::pbr::{ExtendedMaterial, MaterialExtension};
use bevy::prelude::*;
use bevy::render::render_resource::{AsBindGroup, ShaderType};
use bevy::shader::ShaderRef;

use super::look::{CurrentPreset, Preset};

pub type TerrainMaterial = ExtendedMaterial<StandardMaterial, TerrainExtension>;

/// Layers in shader order with their real-world repeat (tiles per texture), from `catalogue.json`.
const LAYERS: [(&str, f32); 4] = [
    ("terrain_grass", 2.51),
    ("terrain_dirt_road", 2.17),
    ("terrain_forest_floor", 2.14),
    ("terrain_gravel", 2.46),
];

#[derive(Clone, Copy, Debug, ShaderType, Reflect)]
pub struct TerrainParams {
    pub repeat: Vec4,
    /// x environment saturation, y macro variation, z road half-width (tiles), w snow cover.
    pub look: Vec4,
    /// x, y map size in tiles; z 1 when the splat comes from a map, 0 for procedural masks; w 1 when fog applies.
    pub map: Vec4,
    /// RGB tints living ground only; w is the orthographic camera's focus distance in tiles.
    pub landscape: Vec4,
}

#[derive(Asset, AsBindGroup, Reflect, Debug, Clone)]
pub struct TerrainExtension {
    #[uniform(100)]
    pub params: TerrainParams,
    #[texture(102)]
    #[sampler(101)]
    pub grass_c: Handle<Image>,
    #[texture(103)]
    pub grass_n: Handle<Image>,
    #[texture(104)]
    pub grass_orm: Handle<Image>,
    #[texture(105)]
    pub dirt_c: Handle<Image>,
    #[texture(106)]
    pub dirt_n: Handle<Image>,
    #[texture(107)]
    pub dirt_orm: Handle<Image>,
    #[texture(108)]
    pub forest_c: Handle<Image>,
    #[texture(109)]
    pub forest_n: Handle<Image>,
    #[texture(110)]
    pub forest_orm: Handle<Image>,
    #[texture(111)]
    pub gravel_c: Handle<Image>,
    #[texture(112)]
    pub gravel_n: Handle<Image>,
    #[texture(113)]
    pub gravel_orm: Handle<Image>,
    /// One texel per tile: R meadow / worn earth, G forest floor, B rock, A damp soil / sand / bed.
    #[texture(114)]
    #[sampler(115)]
    pub splat: Handle<Image>,
    /// One texel per tile: 0 unexplored, ~0.5 explored, 1 in view, eased over time (`fog.rs`).
    #[texture(116)]
    #[sampler(117)]
    pub fog: Handle<Image>,
    /// Occupied plots and lanes, painted from the host-filtered settlement.
    #[texture(118)]
    pub streets: Handle<Image>,
}

/// The shared ground material; `battlefield.rs` points its splat at the map.
#[derive(Resource)]
pub struct TerrainKit {
    pub material: Handle<TerrainMaterial>,
}

impl MaterialExtension for TerrainExtension {
    fn fragment_shader() -> ShaderRef {
        "embedded://empire_render/terrain.wesl".into()
    }
}

/// Images this plugin loaded, so only they get a generated mip chain.
#[derive(Resource, Default)]
struct TerrainImages(Vec<AssetId<Image>>);

pub struct TerrainPlugin;

impl Plugin for TerrainPlugin {
    fn build(&self, app: &mut App) {
        embedded_asset!(app, "terrain.wesl");
        app.add_plugins(MaterialPlugin::<TerrainMaterial>::default())
            .init_resource::<TerrainImages>()
            .add_systems(Startup, spawn_ground)
            .add_systems(Update, build_mips);
    }
}

fn repeat_sampler() -> ImageSampler {
    ImageSampler::Descriptor(ImageSamplerDescriptor {
        address_mode_u: ImageAddressMode::Repeat,
        address_mode_v: ImageAddressMode::Repeat,
        mag_filter: ImageFilterMode::Linear,
        min_filter: ImageFilterMode::Linear,
        mipmap_filter: ImageFilterMode::Linear,
        anisotropy_clamp: 16,
        ..default()
    })
}

fn spawn_ground(
    mut commands: Commands,
    preset: Res<CurrentPreset>,
    assets: Res<AssetServer>,
    mut tracked: ResMut<TerrainImages>,
    mut meshes: ResMut<Assets<Mesh>>,
    mut images: ResMut<Assets<Image>>,
    mut materials: ResMut<Assets<TerrainMaterial>>,
) {
    if preset.0 == Preset::WinterNight && super::scene() != super::Scene::Battlefield {
        return;
    }
    let mut load = |layer: &str, map: &str, srgb: bool| -> Handle<Image> {
        let handle: Handle<Image> = assets.load_builder()
            .with_settings(move |s: &mut ImageLoaderSettings| {
                s.is_srgb = srgb;
                s.sampler = repeat_sampler();
            })
            .load(format!("materials/{layer}/{map}.png"));
        tracked.0.push(handle.id());
        handle
    };
    let mut maps = LAYERS.iter().flat_map(|(layer, _)| {
        [load(layer, "basecolor", true), load(layer, "normal", false), load(layer, "orm", false)]
    }).collect::<Vec<_>>().into_iter();
    let mut next = || maps.next().expect("three maps per layer");
    let extension = TerrainExtension {
        params: TerrainParams {
            repeat: Vec4::new(LAYERS[0].1, LAYERS[1].1, LAYERS[2].1, LAYERS[3].1),
            look: Vec4::new(1.0, 0.30, 1.9, f32::from(preset.0 == Preset::WinterNight)),
            map: Vec4::ZERO,
            landscape: Vec4::ONE,
        },
        grass_c: next(), grass_n: next(), grass_orm: next(),
        dirt_c: next(), dirt_n: next(), dirt_orm: next(),
        forest_c: next(), forest_n: next(), forest_orm: next(),
        gravel_c: next(), gravel_n: next(), gravel_orm: next(),
        splat: images.add(Image::default()),
        fog: images.add(Image::default()),
        streets: images.add(Image::default()),
    };
    let material = materials.add(TerrainMaterial { base: StandardMaterial::default(), extension });
    if super::scene() != super::Scene::Battlefield {
        commands.spawn((Mesh3d(meshes.add(Plane3d::default().mesh().size(240.0, 240.0))), MeshMaterial3d(material.clone())));
    }
    commands.insert_resource(TerrainKit { material });
}

/// PNGs arrive without mips; distant ground would shimmer. Build a box-filtered chain once per image.
fn build_mips(mut events: MessageReader<AssetEvent<Image>>, tracked: Res<TerrainImages>, mut images: ResMut<Assets<Image>>) {
    for event in events.read() {
        let AssetEvent::LoadedWithDependencies { id } = event else { continue };
        if !tracked.0.contains(id) {
            continue;
        }
        if let Some(mut image) = images.get_mut(*id) {
            add_mip_chain(&mut image);
        }
    }
}

/// Appends a 2×2 box-filtered mip chain to a 4-byte-per-pixel image (Rgba8 / Rgba8 sRGB).
pub fn add_mip_chain(image: &mut Image) {
    if image.texture_descriptor.mip_level_count > 1 || image.texture_descriptor.format.block_copy_size(None) != Some(4) {
        return;
    }
    let Some(base) = image.data.as_ref() else { return };
    let (mut w, mut h) = (image.width() as usize, image.height() as usize);
    let mut chain = base.clone();
    let mut level = base.clone();
    let mut levels = 1;
    while w > 1 || h > 1 {
        let (nw, nh) = ((w / 2).max(1), (h / 2).max(1));
        let mut next = vec![0u8; nw * nh * 4];
        for y in 0..nh {
            for x in 0..nw {
                for c in 0..4 {
                    let px = |xx: usize, yy: usize| level[((yy.min(h - 1)) * w + xx.min(w - 1)) * 4 + c] as u32;
                    let sum = px(2 * x, 2 * y) + px(2 * x + 1, 2 * y) + px(2 * x, 2 * y + 1) + px(2 * x + 1, 2 * y + 1);
                    next[(y * nw + x) * 4 + c] = ((sum + 2) / 4) as u8;
                }
            }
        }
        chain.extend_from_slice(&next);
        level = next;
        (w, h) = (nw, nh);
        levels += 1;
    }
    image.data = Some(chain);
    image.texture_descriptor.mip_level_count = levels;
}
