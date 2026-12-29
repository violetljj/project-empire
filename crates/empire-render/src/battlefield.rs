//! The real battlefield (TASK-218 M1): ground, water and camera built from the host's `BattlefieldMap`.
//!
//! The height grid becomes a mesh at half-tile resolution, so plateaus stay flat and cliffs are short
//! steep banks; the shader turns steep faces into rock. Surface types become a splat texture (one texel
//! per tile, linearly filtered and noise-jittered in the shader, so tile edges never show). Water is a
//! flat sheet per water tile at the surface level the browser client used. Everything standing on the
//! ground (buildings, woods, resources, units) comes from the live view in `actors.rs`.
use bevy::asset::RenderAssetUsages;
use bevy::image::{ImageAddressMode, ImageFilterMode, ImageSampler, ImageSamplerDescriptor};
use bevy::mesh::{Indices, PrimitiveTopology};
use bevy::prelude::*;
use bevy::render::render_resource::{TextureDimension, TextureFormat};
use empire_contracts::map::{MapDocument, TerrainType};

use super::fog_material::{FogExtension, FogParams, FoggedMaterial};
use super::look::CAMERA_OFFSET;
use super::terrain::{TerrainKit, TerrainMaterial};
use empire_client_core::BattlefieldMap;

mod bridges;
mod framing;
mod dressing;
mod ecotones;
mod landforms;
mod relief;
pub(crate) mod settlement;
mod shore;
pub(crate) use shore::mirror::Berth;
mod terrain_props;

pub use bridges::deck_height;
pub(crate) use bridges::{deck_fall, deck_lane};

/// Height of one elevation level, in tiles (same as the browser client).
pub const ELEVATION_STEP: f32 = 0.75;
/// Water surface above its tile's elevation level.
const WATER_SURFACE: f32 = 0.29;

#[derive(Component)]
struct BattlefieldSurface;

pub struct BattlefieldPlugin;

impl Plugin for BattlefieldPlugin {
    fn build(&self, app: &mut App) {
        if super::scene() == super::Scene::Battlefield {
            app.init_resource::<settlement::Fronts>()
                .add_systems(Update, build_battlefield.run_if(resource_exists_and_changed::<BattlefieldMap>))
                .add_systems(Update, ecotones::spawn.after(build_battlefield).run_if(resource_exists_and_changed::<BattlefieldMap>))
                .add_systems(PostUpdate, ecotones::mow.after(bevy::asset::AssetEventSystems))
                .add_systems(Update, terrain_props::weather)
                .add_systems(PostUpdate, shore::mirror::update)
                .add_systems(Update, ecotones::pasture::grow.after(settlement::refresh))
                // Retire displaced props before SpawnScene and the PostUpdate wind/fog
                // swaps can queue material writes to a child that is being despawned.
                .add_systems(
                    Update,
                    settlement::refresh
                        .after(build_battlefield)
                        .after(super::feedback::raise_buildings),
                )
                .add_systems(
                    Update,
                    settlement::draw_guides
                        .after(empire_client_core::InputPresentationReady)
                        .after(settlement::refresh),
                );
        }
    }
}

fn is_water(t: TerrainType) -> bool {
    matches!(t, TerrainType::ShallowWater | TerrainType::DeepWater)
}

/// The water sheet's height at a point, if that point's tile is water.
pub fn water_surface(map: &MapDocument, x: f32, z: f32) -> Option<f32> {
    let (w, h) = (map.width, map.height);
    let (tx, tz) = (x.floor() as i32, z.floor() as i32);
    if tx < 0 || tz < 0 || tx >= w || tz >= h {
        return None;
    }
    let tile = (tz * w + tx) as usize;
    map.terrain.get(tile).copied().filter(|&t| is_water(t))?;
    Some(map.elevation.get(tile).copied().unwrap_or(0) as f32 * ELEVATION_STEP + WATER_SURFACE)
}

/// Ground height of one tile: its level, with river beds sunk below the water sheet.
fn tile_height(map: &MapDocument, tile: usize) -> f32 {
    let level = map.elevation.get(tile).copied().unwrap_or(0) as f32 * ELEVATION_STEP;
    match map.terrain.get(tile) {
        Some(TerrainType::ShallowWater) => level + shore::bed(map, tile, false),
        Some(TerrainType::DeepWater) => level + shore::bed(map, tile, true),
        Some(TerrainType::Rock) | None => level,
        _ => {
            let (x, z) = (tile as i32 % map.width, tile as i32 / map.width);
            empire_host::input::graded_elevation(map.elevation[tile], |dx, dz| {
                let (u, v) = (x + dx, z + dz);
                if !(0..map.width).contains(&u) || !(0..map.height).contains(&v) {
                    return None;
                }
                let i = (v * map.width + u) as usize;
                (!is_water(map.terrain[i]) && map.terrain[i] != TerrainType::Rock).then(|| map.elevation[i])
            }) * ELEVATION_STEP
        }
    }
}

/// Surface of the actual half-tile triangles, for planted feet, roads and marks.
pub fn ground_height(map: &MapDocument, x: f32, z: f32) -> f32 {
    let (w, h) = (map.width as usize, map.height as usize);
    let fx = (x - 0.5).clamp(0.0, (w - 1) as f32);
    let fz = (z - 0.5).clamp(0.0, (h - 1) as f32);
    let (x0, z0) = (fx.floor() as usize, fz.floor() as usize);
    let (x1, z1) = ((x0 + 1).min(w - 1), (z0 + 1).min(h - 1));
    let (tx, tz) = (fx - x0 as f32, fz - z0 as f32);
    let taps = [z0 * w + x0, z0 * w + x1, z1 * w + x0, z1 * w + x1];
    face_height(relief::heights(map, taps), tx, tz)
}

// The grid vertices lie exactly on the bilinear patch through these four
// tile centres. The two faces inside each half-step cell do not: subtract
// its mixed term measured from the nearest NW or SE corner. This is the
// same face as ground_mesh, without a second set of height-filter taps.
fn face_height([a, b, c, d]: [f32; 4], x: f32, z: f32) -> f32 {
    let top = a + (b - a) * x;
    let bottom = c + (d - c) * x;
    let patch = top + (bottom - top) * z;
    let (u, v) = ((2. * x).fract(), (2. * z).fract());
    let area = (u * v).min((1. - u) * (1. - v));
    patch - area * 0.25 * ((a - b) + (d - c))
}

#[test]
fn every_quarter_and_both_sides_of_the_diagonal_match_the_actual_ground_mesh() {
    // Independent barycentric oracle on the 3x3 vertex lattice. Include a
    // saddle and a submerged corner where a bilinear sole would visibly float.
    for heights in [[1., 0., 0., 1.], [0.75, 1.5, 0.75, -0.19], [1.; 4]] {
        let [a, b, c, d] = heights;
        let rows = [
            [a, (a + b) / 2., b],
            [(a + c) / 2., (a + b + c + d) / 4., (b + d) / 2.],
            [c, (c + d) / 2., d],
        ];
        for u in 0..=28 {
            for v in 0..=28 {
                let (x, z) = (u as f32 / 28., v as f32 / 28.);
                let (i, j) = ((u / 14).min(1), (v / 14).min(1));
                let (s, t) = (x * 2. - i as f32, z * 2. - j as f32);
                let expected = if s + t <= 1. {
                    rows[j][i] * (1. - s - t) + rows[j][i + 1] * s + rows[j + 1][i] * t
                } else {
                    rows[j + 1][i + 1] * (s + t - 1.) + rows[j][i + 1] * (1. - t) + rows[j + 1][i] * (1. - s)
                };
                assert!((face_height(heights, x, z) - expected).abs() < 1e-5);
            }
        }
    }
}

/// Half-tile grid: odd indices are tile centres (that tile's height), even ones are tile edges and
/// corners (the mean of the tiles they touch).
fn ground_mesh(map: &MapDocument) -> Mesh {
    let (w, h) = (map.width as usize, map.height as usize);
    let (cols, rows) = (2 * w + 1, 2 * h + 1);
    let touching = |i: usize, n: usize| -> [Option<usize>; 2] {
        if i % 2 == 1 { [Some(i / 2), None] } else { [(i / 2).checked_sub(1), (i / 2 < n).then_some(i / 2)] }
    };
    let mut heights = vec![0.0f32; cols * rows];
    for j in 0..rows {
        for i in 0..cols {
            let (mut sum, mut count) = (0.0, 0.0);
            for tz in touching(j, h).into_iter().flatten() {
                for tx in touching(i, w).into_iter().flatten() {
                    sum += relief::heights(map, [tz * w + tx])[0];
                    count += 1.0;
                }
            }
            heights[j * cols + i] = sum / count;
        }
    }
    let at = |i: isize, j: isize| heights[(j.clamp(0, rows as isize - 1) as usize) * cols + i.clamp(0, cols as isize - 1) as usize];
    let mut positions = Vec::with_capacity(cols * rows);
    let mut normals = Vec::with_capacity(cols * rows);
    let mut uvs = Vec::with_capacity(cols * rows);
    for j in 0..rows {
        for i in 0..cols {
            let (x, z) = (i as f32 * 0.5, j as f32 * 0.5);
            positions.push([x, heights[j * cols + i], z]);
            let (ii, jj) = (i as isize, j as isize);
            // A Sobel tangent frame rounds the lighting across diagonal staircase corners
            // without flattening a pass or changing a single occupied plot's elevation.
            let dx_at = |j| at(ii + 1, j) - at(ii - 1, j);
            let dz_at = |i| at(i, jj + 1) - at(i, jj - 1);
            let dx = 0.5 * dx_at(jj) + 0.25 * (dx_at(jj - 1) + dx_at(jj + 1));
            let dz = 0.5 * dz_at(ii) + 0.25 * (dz_at(ii - 1) + dz_at(ii + 1));
            normals.push(Vec3::new(-dx, 1.0, -dz).normalize().to_array());
            uvs.push([x / w as f32, z / h as f32]);
        }
    }
    let mut indices = Vec::with_capacity((cols - 1) * (rows - 1) * 6);
    for j in 0..rows - 1 {
        for i in 0..cols - 1 {
            let a = (j * cols + i) as u32;
            let (b, c, d) = (a + 1, a + cols as u32, a + cols as u32 + 1);
            indices.extend_from_slice(&[a, c, b, b, c, d]);
        }
    }
    Mesh::new(PrimitiveTopology::TriangleList, RenderAssetUsages::RENDER_WORLD)
        .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, positions)
        .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, normals)
        .with_inserted_attribute(Mesh::ATTRIBUTE_UV_0, uvs)
        .with_inserted_indices(Indices::U32(indices))
}

/// Cover, hydrology, tracks. Author the first sheet at tile centres:
/// R meadow / worn earth, G forest floor, B rock, A damp soil / sand / bed.
fn splat_image(field: &BattlefieldMap) -> Image {
    let map = &field.document;
    let (w, h) = (map.width as usize, map.height as usize);
    let mut data = vec![0u8; w * h * 4];
    for (tile, &surface) in map.terrain.iter().enumerate() {
        let texel = &mut data[tile * 4..tile * 4 + 4];
        match surface {
            TerrainType::Dirt => texel[0] = 255,
            TerrainType::Rock => texel[2] = 255,
            TerrainType::Sand => texel[3] = 135,
            TerrainType::ShallowWater => texel[3] = 211,
            TerrainType::DeepWater => texel[3] = 255,
            TerrainType::Meadow => texel[0] = 32,
            TerrainType::Grass | TerrainType::Snow => {}
        }
    }
    // Uneven fans of flood silt. A broad secondary margin carries dark, wet turf,
    // not a uniformly pale stroke around each tile. Roads and rock retain their material.
    for area in &field.water_areas {
        for &tile in &area.cells {
            let (x, z) = ((tile % w) as i32, (tile / w) as i32);
            let fan = (x as f32 * 0.67 + z as f32 * 0.82 + (map.seed as u32 % 997) as f32).sin();
            for dz in -2..=2 {
                for dx in -2..=2 {
                    let (tx, tz) = (x + dx, z + dz);
                    if (0..map.width).contains(&tx) && (0..map.height).contains(&tz) {
                        let n = tz as usize * w + tx as usize;
                        if !matches!(map.terrain[n], TerrainType::Grass | TerrainType::Meadow) {
                            continue;
                        }
                        let spread = match dx * dx + dz * dz {
                            1 => 114.0 + 25.0 * fan,
                            2 => 81.0 + 23.0 * fan,
                            4 => 46.0 + 21.0 * fan,
                            5 => 27.0 + 15.0 * fan,
                            _ => continue,
                        };
                        let a = &mut data[n * 4 + 3];
                        *a = (*a).max(spread as u8);
                    }
                }
            }
        }
    }
    // A feather of moss beyond the dark needle bed, including diagonal canopy edges.
    for &index in &field.forest_entities {
        let [x, y, _] = field.initial_entities[index].position;
        let (tx, ty) = ((x / 1000) as isize, (y / 1000) as isize);
        for (dx, dy, add) in [
            (0, 0, 160u8), (1, 0, 54), (-1, 0, 54), (0, 1, 54), (0, -1, 54),
            (1, 1, 29), (1, -1, 29), (-1, 1, 29), (-1, -1, 29),
            (2, 0, 13), (-2, 0, 13), (0, 2, 13), (0, -2, 13),
        ] {
            let (px, py) = (tx + dx, ty + dy);
            if px >= 0 && py >= 0 && (px as usize) < w && (py as usize) < h {
                let g = &mut data[(py as usize * w + px as usize) * 4 + 1];
                *g = g.saturating_add(add);
            }
        }
    }
    let (size, data) = landforms::engrave(map, &data);
    let mut image = Image::new(
        size,
        TextureDimension::D2,
        data,
        TextureFormat::Rgba8Unorm,
        RenderAssetUsages::RENDER_WORLD,
    );
    image.sampler = ImageSampler::Descriptor(ImageSamplerDescriptor {
        address_mode_u: ImageAddressMode::ClampToEdge,
        address_mode_v: ImageAddressMode::ClampToEdge,
        mag_filter: ImageFilterMode::Linear,
        min_filter: ImageFilterMode::Linear,
        ..default()
    });
    image
}

#[allow(clippy::too_many_arguments)] // one-off scene construction; each argument is a distinct store
fn build_battlefield(
    mut commands: Commands,
    preset: Res<super::look::CurrentPreset>,
    field: Res<BattlefieldMap>,
    runtime: Option<Res<empire_client_core::HostRuntime>>,
    kit: Res<TerrainKit>,
    mut meshes: ResMut<Assets<Mesh>>,
    mut images: ResMut<Assets<Image>>,
    mut terrain: ResMut<Assets<TerrainMaterial>>,
    mut standard: ResMut<Assets<StandardMaterial>>,
    mut fogged: ResMut<Assets<FoggedMaterial>>,
    assets: Res<AssetServer>,
    mut cameras: Query<(&mut Transform, &mut Projection), With<Camera3d>>,
    previous_surfaces: Query<Entity, With<BattlefieldSurface>>,
) {
    let map = &field.document;
    relief::prepare(map);
    let harvest = f32::from(preset.0 == super::look::Preset::Harvest);
    let fog = images.add(super::fog::fog_image(map.width as u32, map.height as u32));
    commands.insert_resource(super::fog::FogImage(fog.clone()));
    for entity in &previous_surfaces {
        commands.entity(entity).despawn();
    }
    dressing::spawn(&mut commands, &field, &assets, &mut meshes, &mut standard);
    terrain_props::spawn(&mut commands, &field, &assets, &mut meshes, &mut standard);
    bridges::spawn(&mut commands, &field, &assets);
    if let Some(mut material) = terrain.get_mut(&kit.material) {
        material.extension.splat = images.add(splat_image(&field));
        material.extension.streets = images.add(settlement::blank(map));
        material.extension.fog = fog.clone();
        material.extension.params.map = Vec4::new(map.width as f32, map.height as f32, 1.0, 1.0 + harvest);
        material.extension.params.landscape = Vec4::new(
            map.seed.rem_euclid(139) as f32,
            map.seed.rem_euclid(271) as f32,
            0.,
            CAMERA_OFFSET.length(),
        );
        kit.dress(&mut commands, &assets, &mut material.extension, &map.template_id);
    }
    commands.spawn((BattlefieldSurface, Mesh3d(meshes.add(ground_mesh(map))), MeshMaterial3d(kit.material.clone())));
    if let Some(water) = shore::mesh(map) {
        // Water has no construction cut. Carry the landscape key there,
        // leaving y and w zero so no building or foliage branch can fire.
        if preset.0 != super::look::Preset::WinterNight
            && let Some(fringe) = settlement::fringe(map)
        {
            commands.spawn((
                BattlefieldSurface,
                Mesh3d(meshes.add(fringe)),
                bevy::light::NotShadowCaster,
                MeshMaterial3d(fogged.add(FoggedMaterial {
                    base: StandardMaterial {
                        double_sided: true, cull_mode: None,
                        perceptual_roughness: 0.86, reflectance: 0.18, ..default()
                    },
                    extension: FogExtension {
                        params: FogParams { map: Vec4::new(map.width as f32, map.height as f32, -1., harvest), cut: Vec4::ZERO },
                        fog: fog.clone(),
                    },
                })),
            ));
        }
        let mirror = shore::mirror::Mirror::new(&field, &mut images);
        let province = terrain.get(&kit.material).map_or(0., |m| m.extension.params.landscape.z);
        commands.spawn((
            BattlefieldSurface,
            Mesh3d(meshes.add(water)),
            MeshMaterial3d(fogged.add(FoggedMaterial {
                base: StandardMaterial {
                    base_color_texture: Some(mirror.texture()),
                    perceptual_roughness: 0.39,
                    reflectance: 0.28,
                    alpha_mode: AlphaMode::Blend,
                    // One translucent sheet spans all channels. Without a sort bias
                    // a wake crossing the centre sorts *behind* 93% opaque water on
                    // the far half of the map, regardless of its height above it.
                    depth_bias: -Vec2::new(map.width as f32, map.height as f32).length(),
                    ..default()
                },
                extension: FogExtension {
                    params: FogParams { map: Vec4::new(map.width as f32, map.height as f32, 1.0, harvest), cut: Vec4::X * province },
                    fog,
                },
            })),
            mirror,
        ));
    }
    // Frame the local opening once, not whenever another house goes up.
    if std::env::var_os("EMPIRE_LAB_FOCUS").is_none() {
        let centre = Vec2::new(map.width as f32, map.height as f32) * 0.5;
        let seat = runtime.as_ref().and_then(|host| host.sample_view().current.player_view.as_ref().map(|p| p.player_id));
        let preferred = seat.and_then(|id| map.player_starts.iter().find(|s| s.player_index == id));
        let drill = framing::river_drill(&map.template_id, map.width, map.height, map.player_starts.is_empty());
        let focus = if let Some(start) = preferred.or_else(|| map.player_starts.first()) {
            let town = Vec2::new(start.tile_x as f32 + 0.5, start.tile_y as f32 + 0.5);
            town + (centre - town).clamp_length_max(3.0)
        } else if let Some((crossing, _)) = drill {
            crossing
        } else if map.template_id == "regiment_clash" {
            // The smaller showcase occupies the NW quarter, with no towns.
            Vec2::splat(10.5)
        } else {
            centre
        };
        let (x, z) = (focus.x, focus.y);
        let target = Vec3::new(x, ground_height(map, x, z), z);
        info!(target: "empire_client::render::battlefield", "battlefield: camera on {x:.1}, {z:.1}");
        let height = if std::env::var_os("EMPIRE_LAB_ZOOM").is_none() {
            preferred.map(|start| framing::height(&field, start.player_index, focus))
                .or_else(|| drill.map(|(_, height)| height))
        } else { None };
        for (mut transform, mut projection) in &mut cameras {
            *transform = Transform::from_translation(target + CAMERA_OFFSET).looking_at(target, Vec3::Y);
            if let Some(h) = height && let Projection::Orthographic(ortho) = &mut *projection {
                ortho.scaling_mode = bevy::camera::ScalingMode::FixedVertical { viewport_height: h };
                debug!(target: "empire_client::render::battlefield", "opening: camera height {h:.2}");
            }
        }
    }
    let mut surfaces = std::collections::BTreeMap::<String, usize>::new();
    for surface in &map.terrain {
        *surfaces.entry(format!("{surface:?}")).or_default() += 1;
    }
    info!(target: "empire_client::render::battlefield", "battlefield: surfaces {surfaces:?}");
    info!(target: "empire_client::render::battlefield",
        "battlefield: {}×{} tiles, {} water areas, {} cliff edges, {} trees, {} resource points",
        map.width, map.height, field.water_areas.len(), field.cliffs.len(), field.forest_entities.len(), field.resource_points.len()
    );
}

