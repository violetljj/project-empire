//! Terrain: the ground as a blend of scanned CC0 layers (TASK-237 library) in world space.
//! On the battlefield the layer weights come from the map's surface types (`battlefield.rs` fills the
//! splat texture); review scenes keep a flat plane with procedural masks. The winter battlefield uses the same relief and fog under the snow.
use bevy::asset::{embedded_asset, AssetEvent, RenderAssetUsages};
use bevy::image::{
    CompressedImageFormatSupport, CompressedImageFormats, ImageAddressMode, ImageFilterMode,
    ImageLoaderSettings, ImageSampler, ImageSamplerDescriptor,
};
use bevy::pbr::{ExtendedMaterial, MaterialExtension};
use bevy::prelude::*;
use bevy::render::render_resource::{AsBindGroup, Extent3d, ShaderType, TextureDimension, TextureFormat};
use bevy::shader::{ShaderRef, load_shader_library};

use super::look::{CurrentPreset, Preset};

pub type TerrainMaterial = ExtendedMaterial<StandardMaterial, TerrainExtension>;

/// One quartet is resident per battlefield. Repeat lengths come from
/// catalogue.json. Keep the matching delivery list in desktop-package.
type Layers = [(&'static str, f32); 4];
const TEMPERATE: Layers = [
    ("terrain_grass", 2.51),
    ("terrain_dirt_road", 2.17),
    ("terrain_forest_floor", 2.14),
    ("terrain_gravel", 2.46),
];

fn palette(template: &str) -> (f32, Layers) {
    let [turf, track, litter, gravel] = TEMPERATE;
    let steppe = ("terrain_steppe_turf", 2.0);
    let dry = ("terrain_dry_track", 2.07);
    match template {
        "blackwood_pass" => (1., [turf, track, ("terrain_frost_litter", 3.15), ("terrain_north_rock", 2.4212)]),
        "twin_river_crossings" => (2., [turf, track, litter, ("terrain_tropical_gravel", 1.3)]),
        "golden_basin_highlands" => (3., [steppe, dry, litter, ("terrain_dry_rock", 2.38)]),
        "grass_sea" => (4., [steppe, dry, litter, gravel]),
        "longwater_demesne" => (5., TEMPERATE),
        _ => (0., TEMPERATE),
    }
}

#[derive(Clone, Copy, Debug, Default, ShaderType, Reflect)]
pub struct TerrainParams {
    pub repeat: Vec4,
    /// x environment saturation, y macro variation, z road half-width (tiles), w snow cover.
    pub look: Vec4,
    /// x, y map size; z 1 for a map splat; w 0 studio / 1 battlefield / 2 harvest (both with fog).
    pub map: Vec4,
    /// XY map phase, Z province, W camera focus distance in tiles.
    pub landscape: Vec4,
}

#[derive(Asset, AsBindGroup, Reflect, Debug, Clone, Default)]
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
    /// Base cover, distance to natural features and a surveyed carriageway.
    #[texture(114, dimension = "2d_array")]
    #[sampler(115)]
    pub splat: Handle<Image>,
    /// One texel per tile: 0 unexplored, ~0.5 explored, 1 in view, eased over time (`fog.rs`).
    #[texture(116)]
    #[sampler(117)]
    pub fog: Handle<Image>,
    /// Occupied plots and lanes, painted from the host-filtered settlement.
    #[texture(118)]
    pub streets: Handle<Image>,
    /// Integer lattice shared by the six slow fields; no CPU copy after upload.
    #[texture(119)]
    pub lattice: Handle<Image>,
}

/// The shared ground material; `battlefield.rs` points its splat at the map.
#[derive(Resource)]
pub struct TerrainKit {
    pub material: Handle<TerrainMaterial>,
    bc: bool,
}

impl MaterialExtension for TerrainExtension {
    fn fragment_shader() -> ShaderRef {
        "embedded://empire_render/terrain.wesl".into()
    }
}

/// Only the uncompressed fallback maps need a CPU mip chain.
#[derive(Resource)]
struct TerrainImages(Vec<AssetId<Image>>);

pub struct TerrainPlugin;

impl Plugin for TerrainPlugin {
    fn build(&self, app: &mut App) {
        load_shader_library!(app, "terrain/landforms.wesl");
        embedded_asset!(app, "terrain.wesl");
        app.add_plugins(MaterialPlugin::<TerrainMaterial>::default())
            .add_systems(Startup, spawn_ground)
            .add_systems(Update, build_mips.run_if(resource_exists::<TerrainImages>));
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

/// Mirror terrain.wesl::hash at the original signed grid points, not a repeating
/// tile of prefiltered fBm. One R8 texel per corner, fetched in groups of four.
fn noise_lattice() -> Image {
    const SIDE: u32 = 1024;
    const BIAS: u32 = 128;
    let mut data = Vec::with_capacity((SIDE * SIDE) as usize);
    for y in 0..SIDE {
        let row = y.wrapping_sub(BIAS).wrapping_mul(0x85eb_ca6b);
        for x in 0..SIDE {
            let mut h = x.wrapping_sub(BIAS).wrapping_mul(0x9e37_79b9) ^ row;
            h = (h ^ (h >> 16)).wrapping_mul(0x7feb_352d);
            h = (h ^ (h >> 15)).wrapping_mul(0x846c_a68b);
            let value = (h ^ (h >> 16)) as f32 * (1.0 / 4_294_967_296.0);
            data.push((value * 255.).round() as u8);
        }
    }
    Image::new(
        Extent3d { width: SIDE, height: SIDE, depth_or_array_layers: 1 },
        TextureDimension::D2,
        data,
        TextureFormat::R8Unorm,
        RenderAssetUsages::RENDER_WORLD,
    )
}

impl TerrainKit {
    pub(super) fn dress(
        &self,
        commands: &mut Commands,
        assets: &AssetServer,
        ext: &mut TerrainExtension,
        template: &str,
    ) {
        let (province, layers) = palette(template);
        let bc = self.bc;
        let root = super::lab::asset_root();
        let mut pngs = Vec::new();
        let mut load = |layer: &str, map: &str, srgb: bool| -> Handle<Image> {
            let stem = format!("materials/{layer}/{map}");
            let ktx = format!("{stem}.ktx2");
            let compressed = bc && root.join(&ktx).is_file();
            let handle: Handle<Image> = assets.load_builder()
                .with_settings(move |s: &mut ImageLoaderSettings| {
                    s.is_srgb = srgb;
                    s.sampler = repeat_sampler();
                    // These immutable BC7 layers already contain all mip levels.
                    // Unlike the splat and street masks, they are never read back.
                    if compressed {
                        s.asset_usage = RenderAssetUsages::RENDER_WORLD;
                    }
                })
                .load(if compressed { ktx } else { format!("{stem}.png") });
            if !compressed {
                pngs.push(handle.id());
            }
            handle
        };
        ext.params.repeat = Vec4::from_array(layers.map(|(_, repeat)| repeat));
        ext.params.landscape.z = province;
        [ext.grass_c, ext.grass_n, ext.grass_orm,
         ext.dirt_c, ext.dirt_n, ext.dirt_orm,
         ext.forest_c, ext.forest_n, ext.forest_orm,
         ext.gravel_c, ext.gravel_n, ext.gravel_orm] = std::array::from_fn::<_, 12, _>(|i| {
            let channel = ["basecolor", "normal", "orm"][i % 3];
            load(layers[i / 3].0, channel, i % 3 == 0)
        });
        info!(target: "empire_client::render::terrain",
            "ground: {template} {} BC7, {} PNG, {:?}", 12 - pngs.len(), pngs.len(), layers.map(|l| l.0));
        commands.insert_resource(TerrainImages(pngs));
    }
}

fn spawn_ground(
    mut commands: Commands,
    preset: Res<CurrentPreset>,
    assets: Res<AssetServer>,
    formats: Option<Res<CompressedImageFormatSupport>>,
    mut meshes: ResMut<Assets<Mesh>>,
    mut images: ResMut<Assets<Image>>,
    mut materials: ResMut<Assets<TerrainMaterial>>,
) {
    if preset.0 == Preset::WinterNight && super::scene() != super::Scene::Battlefield {
        return;
    }
    let bc = formats.is_some_and(|f| f.0.contains(CompressedImageFormats::BC));
    // Exercise the real PNG path on a BC-capable QA machine. Nothing on
    // disk is removed, and this override does not exist in release builds.
    #[cfg(debug_assertions)]
    let bc = bc && std::env::var("EMPIRE_TEST_GROUND_PNG").as_deref() != Ok("1");
    // Do not request every terrain set (or even the temperate one) while
    // the battlefield is still assembling. Studio planes get a dummy array.
    let blank = Image::new(
        Extent3d { width: 1, height: 1, depth_or_array_layers: 5 },
        TextureDimension::D2,
        vec![0; 20],
        TextureFormat::Rgba8Unorm,
        RenderAssetUsages::RENDER_WORLD,
    );
    let extension = TerrainExtension {
        params: TerrainParams {
            look: Vec4::new(1.0, 0.30, 1.9, f32::from(preset.0 == Preset::WinterNight)),
            ..default()
        },
        splat: images.add(blank),
        fog: images.add(Image::default()),
        streets: images.add(Image::default()),
        lattice: images.add(noise_lattice()),
        ..default()
    };
    let mut surface = TerrainMaterial {
        base: StandardMaterial { reflectance: 0.26, ..default() },
        extension,
    };
    let mut kit = TerrainKit { material: Handle::default(), bc };
    if super::scene() != super::Scene::Battlefield {
        kit.dress(&mut commands, &assets, &mut surface.extension, "studio");
    }
    kit.material = materials.add(surface);
    if super::scene() != super::Scene::Battlefield {
        commands.spawn((Mesh3d(meshes.add(Plane3d::default().mesh().size(240.0, 240.0))), MeshMaterial3d(kit.material.clone())));
    }
    commands.insert_resource(kit);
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
            // Once mipmapped, fallback material maps are as immutable as
            // the native compressed set. Do not keep twelve CPU copies.
            image.asset_usage = RenderAssetUsages::RENDER_WORLD;
        }
    }
}

/// Appends a 2×2 box-filtered mip chain to a 4-byte-per-pixel image (Rgba8 / Rgba8 sRGB).
pub fn add_mip_chain(image: &mut Image) {
    if image.texture_descriptor.mip_level_count > 1 || image.texture_descriptor.format.block_copy_size(None) != Some(4) {
        return;
    }
    let (mut w, mut h) = (image.width() as usize, image.height() as usize);
    let Some(chain) = image.data.as_mut() else { return };
    if w == 0 || h == 0 || chain.len() != w * h * 4 {
        return;
    }
    // Reserve once and read each preceding level in place. Cloning the
    // base image twice was expensive precisely on adapters without BC.
    let mut extra = 0;
    let (mut x, mut y) = (w, h);
    while x > 1 || y > 1 {
        (x, y) = ((x / 2).max(1), (y / 2).max(1));
        extra += x * y * 4;
    }
    chain.reserve_exact(extra);
    let mut start = 0;
    let mut levels = 1;
    while w > 1 || h > 1 {
        let (nw, nh) = ((w / 2).max(1), (h / 2).max(1));
        let end = chain.len();
        chain.resize(end + nw * nh * 4, 0);
        let (completed, next) = chain.split_at_mut(end);
        let level = &completed[start..];
        start = end;
        for y in 0..nh {
            for x in 0..nw {
                for c in 0..4 {
                    let px = |xx: usize, yy: usize| level[((yy.min(h - 1)) * w + xx.min(w - 1)) * 4 + c] as u32;
                    let sum = px(2 * x, 2 * y) + px(2 * x + 1, 2 * y) + px(2 * x, 2 * y + 1) + px(2 * x + 1, 2 * y + 1);
                    next[(y * nw + x) * 4 + c] = ((sum + 2) / 4) as u8;
                }
            }
        }
        (w, h) = (nw, nh);
        levels += 1;
    }
    image.texture_descriptor.mip_level_count = levels;
}

#[test]
fn fallback_preserves_rgba_and_mips_very_narrow_textures_once() {
    let mut image = Image::new(
        Extent3d { width: 1, height: 4, depth_or_array_layers: 1 },
        TextureDimension::D2,
        vec![4, 8, 12, 4, 8, 12, 16, 4, 16, 32, 48, 3, 32, 48, 64, 3],
        TextureFormat::Rgba8UnormSrgb,
        RenderAssetUsages::default(),
    );
    add_mip_chain(&mut image);
    add_mip_chain(&mut image);
    assert_eq!(image.texture_descriptor.mip_level_count, 3);
    assert_eq!(&image.data.as_ref().unwrap()[16..], &[6, 10, 14, 4, 24, 40, 56, 3, 15, 25, 35, 4]);
}
