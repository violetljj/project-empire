//! A camera-local fringe of short grasses. Ground pigment remains in the
//! terrain shader. The culms retreat into it before the strategic view.
use super::{Stream, TerrainKit, TerrainMaterial};
use crate::{
    battlefield::{deck_height, ground_height},
    fog::FogImage,
    life::{StreetMaterial, cloth_material},
    look::{CAMERA_OFFSET, CurrentPreset, Preset},
};
use bevy::{
    asset::RenderAssetUsages,
    camera::ScalingMode,
    ecs::system::SystemParam,
    mesh::{AttributeQuantization, Indices, PrimitiveTopology},
    prelude::*,
};
use empire_client_core::{BattlefieldMap, GraphicsQuality};
use empire_contracts::map::{MapDocument, TerrainType};
use std::collections::BTreeMap;

const SIDE: i32 = 8;

#[derive(Default)]
pub(in crate::battlefield) struct Sward {
    blocks: BTreeMap<(i32, i32, bool), Block>,
    material: Option<Handle<StreetMaterial>>,
}
struct Block {
    mask: Vec<u8>,
    entity: Option<Entity>,
}

#[derive(SystemParam)]
pub(in crate::battlefield) struct Field<'w, 's> {
    field: Option<Res<'w, BattlefieldMap>>,
    kit: Option<Res<'w, TerrainKit>>,
    surfaces: Res<'w, Assets<TerrainMaterial>>,
    images: Res<'w, Assets<Image>>,
    events: MessageReader<'w, 's, AssetEvent<Image>>,
    fog: Option<Res<'w, FogImage>>,
    quality: Res<'w, GraphicsQuality>,
    look: Res<'w, CurrentPreset>,
}

impl Sward {
    fn clear(&mut self, commands: &mut Commands) {
        for e in std::mem::take(&mut self.blocks)
            .into_values()
            .filter_map(|b| b.entity)
        {
            commands.entity(e).try_despawn();
        }
        self.material = None;
    }
}

// Sample exactly the same street channels and thresholds as the tall
// herbaceous layer. Only dirty visible blocks are re-uploaded, and
// leaving the map evicts their handles. No per-stem entities or timers.
pub(in crate::battlefield) fn grow(
    mut commands: Commands,
    f: Field,
    camera: Query<(&Transform, &Projection), With<Camera3d>>,
    mut meshes: ResMut<Assets<Mesh>>,
    mut materials: ResMut<Assets<StreetMaterial>>,
    mut beds: Local<Sward>,
) {
    let Field {
        field,
        kit,
        surfaces,
        images,
        mut events,
        fog,
        quality,
        look,
    } = f;
    let (Some(field), Some(fog), Some(kit)) = (field, fog, kit) else {
        beds.clear(&mut commands);
        return;
    };
    let Ok((pose, Projection::Orthographic(lens))) = camera.single() else {
        return;
    };
    let ScalingMode::FixedVertical { viewport_height } = lens.scaling_mode else {
        return;
    };
    let height = viewport_height * lens.scale;
    if height >= 38. || look.0 == Preset::WinterNight || *quality == GraphicsQuality::Low {
        if !beds.blocks.is_empty() {
            beds.clear(&mut commands);
        }
        return;
    }
    let Some(surface) = surfaces.get(&kit.material) else {
        return;
    };
    let streets = &surface.extension.streets;
    let Some(image) = images.get(streets) else {
        return;
    };
    let Some(pixels) = image.data.as_deref() else {
        return;
    };
    let map = &field.document;
    let scale = image.width() as i32 / map.width;
    if scale == 0 || image.height() as i32 != map.height * scale {
        return;
    }
    if field.is_changed() || fog.is_changed() || quality.is_changed() {
        beds.clear(&mut commands);
    }
    let survey = events
        .read()
        .any(|e| e.is_added(streets.id()) || e.is_modified(streets.id()));
    events.clear();
    let handle = beds
        .material
        .get_or_insert_with(|| {
            // These are upward canopy normals on both sides of a translucent
            // blade. Flipping them on back faces produced rows of black pins.
            let mut grass = cloth_material(&field, &fog);
            grass.base.double_sided = false;
            materials.add(grass)
        })
        .clone();
    let centre = pose.translation + pose.forward().as_vec3() * CAMERA_OFFSET.length();
    let right = pose.right().xz();
    let along = right.perp();
    let skew = pose.forward().y.abs().max(0.10);
    // Include relief above the focus plane. Keep an extra block resident
    // beyond both edges to avoid churn on short reversing pans.
    let width = lens.area.width().max(height);
    let half = Vec2::new(width * 0.5, (height * 0.5 + 4.) / skew) + Vec2::splat(6.);
    let extent = right.abs() * half.x + along.abs() * half.y;
    let lo = ((centre.xz() - extent).max(Vec2::ZERO) / SIDE as f32)
        .floor()
        .as_ivec2();
    let hi = ((centre.xz() + extent).min(Vec2::new(map.width as f32, map.height as f32))
        / SIDE as f32)
        .ceil()
        .as_ivec2();
    let local = |key: (i32, i32, bool)| {
        let delta = (Vec2::new(key.0 as f32, key.1 as f32) + 0.5) * SIDE as f32 - centre.xz();
        Vec2::new(right.dot(delta), along.dot(delta)).abs()
    };
    let keep = if survey { half } else { half + SIDE as f32 };
    beds.blocks.retain(|&key, block| {
        if (!key.2 || height < 21.) && local(key).cmple(keep).all() {
            return true;
        }
        if let Some(e) = block.entity {
            commands.entity(e).try_despawn();
        }
        false
    });
    // Budget new ground on large camera jumps. Street edits still retire
    // displaced plants immediately, even on a simultaneous camera move.
    let mut budget = 5;
    for detail in [false, true] {
        if detail && (height >= 21. || *quality != GraphicsQuality::High) {
            break;
        }
        for z in lo.y..hi.y {
            for x in lo.x..hi.x {
                let key = (x, z, detail);
                if local(key).cmpgt(half).any() || (!survey && beds.blocks.contains_key(&key)) {
                    continue;
                }
                if budget == 0 && !beds.blocks.contains_key(&key) {
                    continue;
                }
                let start = IVec2::new(x, z) * SIDE;
                let end = (start + SIDE).min(IVec2::new(map.width, map.height));
                let count = ((end.x - start.x) * scale) as usize;
                let mut mask = Vec::with_capacity(count * ((end.y - start.y) * scale) as usize);
                for row in start.y * scale..end.y * scale {
                    let i = (row * image.width() as i32 + start.x * scale) as usize * 4;
                    let (row, _) = pixels[i..i + 4 * count].as_chunks::<4>();
                    mask.extend(row.iter().map(|p| {
                        if p[0] > 76 || p[1] > 40 || p[2] > 92 || p[3] > 12 {
                            2u8
                        } else {
                            u8::from(p[0] > 8 || p[2] > 6)
                        }
                    }));
                }
                if let Some(old) = beds.blocks.get(&key) {
                    if old.mask == mask {
                        continue;
                    }
                    if let Some(e) = old.entity {
                        commands.entity(e).try_despawn();
                    }
                }
                beds.blocks.remove(&key);
                if budget == 0 {
                    continue;
                }
                budget -= 1;
                let mesh = patch(map, start, end, scale, &mask, detail);
                let entity = mesh.map(|m| {
                    commands
                        .spawn((
                            Mesh3d(meshes.add(m)),
                            MeshMaterial3d(handle.clone()),
                            bevy::light::NotShadowCaster,
                        ))
                        .id()
                });
                beds.blocks.insert(key, Block { mask, entity });
            }
        }
    }
}

#[derive(Default)]
struct Blades {
    detail: bool,
    indices: Vec<u32>,
    positions: Vec<[f32; 3]>,
    normals: Vec<[f32; 3]>,
    colours: Vec<[f32; 4]>,
    offsets: Vec<[f32; 2]>,
    sway: Vec<[f32; 2]>,
}
impl Blades {
    // A bent leaf has two shared vertices at the knee. Keep its two
    // shoulders distinct, but interpolate light continuously through
    // the bend rather than lighting each wedge as a separate facet.
    fn strip<const N: usize>(
        &mut self,
        root: Vec3,
        points: [Vec3; N],
        tone: Vec3,
        shade: [f32; N],
    ) {
        let start = self.positions.len() as u32;
        let face = |i: usize| {
            (points[i + 1] - points[i])
                .cross(points[i + 2] - points[i])
                .normalize_or_zero()
        };
        let low = face(0);
        let high = if N == 5 { face(2) } else { low };
        let rgb = LinearRgba::from(Srgba::rgb(tone.x, tone.y, tone.z));
        for (i, (offset, k)) in points.into_iter().zip(shade).enumerate() {
            let blend = if i < 2 {
                0.
            } else if i == 4 {
                1.
            } else {
                0.61
            };
            let up = (Vec3::Y + low.lerp(high, blend) * 0.36).normalize();
            self.positions.push((root + offset).to_array());
            self.normals.push(up.to_array());
            self.colours
                .push([rgb.red * k, rgb.green * k, rgb.blue * k, 0.5]);
            self.offsets.push(offset.xz().to_array());
            self.sway
                .push([if self.detail { 6.5 } else { 4.5 }, offset.y]);
        }
        self.indices.extend([start, start + 1, start + 2]);
        if N >= 4 {
            self.indices.extend([start + 1, start + 3, start + 2]);
        }
        if N == 5 {
            self.indices.extend([start + 2, start + 3, start + 4]);
        }
    }

    fn finish(self) -> Option<Mesh> {
        if self.positions.is_empty() {
            return None;
        }
        let mut mesh = Mesh::new(
            PrimitiveTopology::TriangleList,
            RenderAssetUsages::RENDER_WORLD,
        )
        .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, self.positions)
        .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, self.normals)
        .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, self.colours)
        .with_inserted_attribute(Mesh::ATTRIBUTE_UV_0, self.offsets)
        .with_inserted_attribute(Mesh::ATTRIBUTE_UV_1, self.sway)
        .with_inserted_indices(Indices::U32(self.indices));
        // Keep the world-space roots exact. UVs are short local offsets;
        // half floats also preserve HDR petal tips and both wind tags.
        mesh.compress_indices();
        mesh.compress_normals().expect("fresh float3 blade normals");
        for attr in [
            Mesh::ATTRIBUTE_COLOR,
            Mesh::ATTRIBUTE_UV_0,
            Mesh::ATTRIBUTE_UV_1,
        ] {
            mesh.quantize_float32_attribute(attr, AttributeQuantization::Float16)
                .expect("fresh float2/float4 blade data");
        }
        Some(mesh)
    }
}

mod tuft;

fn patch(
    map: &MapDocument,
    start: IVec2,
    end: IVec2,
    scale: i32,
    mask: &[u8],
    detail: bool,
) -> Option<Mesh> {
    let mut plants = Blades {
        detail,
        ..default()
    };
    let width = (end.x - start.x) * scale;
    let sea = map.template_id == "grass_sea";
    let seed = map.seed as u32;
    for z in start.y..end.y {
        for x in start.x..end.x {
            let i = (z * map.width + x) as usize;
            let meadow = map.terrain[i] == TerrainType::Meadow;
            if !meadow && map.terrain[i] != TerrainType::Grass {
                continue;
            }
            // Independent tile streams: a demolished house restores the
            // exact same flowers; a new road cannot move the next patch.
            let mut rng = Stream((i as u32).wrapping_mul(0xb5297a4d) ^ seed);
            let u = x as f32 * 0.76 + (seed % 73) as f32;
            let v = z as f32 * 1.13;
            let phase =
                (u + 0.69 * v + (v * 0.36).sin() * 1.8).sin() + (1.22 * v - u * 0.66).sin() * 0.45;
            let rich_soil = meadow || phase + 0.61 * rng.unit() > 0.73;
            let seedling = (0.53 * u - 0.71 * v).sin() * 0.47 + 0.50;
            let bloom = if seedling < 0.19 {
                Vec3::new(0.57, 0.51, 0.98)
            } else if seedling < 0.47 {
                Vec3::new(0.99, 0.69, 0.13)
            } else {
                Vec3::new(0.99, 0.96, 0.83)
            };
            let grass = if sea {
                Vec3::new(0.416, 0.427, 0.245).lerp(Vec3::new(0.603, 0.55, 0.268), seedling)
            } else {
                Vec3::new(0.242, 0.348, 0.168)
            };
            let straw = Vec3::new(0.579, 0.488, 0.249);
            let origin = Vec2::new(x as f32, z as f32);
            let anchor = origin + Vec2::new(rng.range(0.17, 0.83), rng.range(0.17, 0.83));
            let stems = if rich_soil { 43 } else { 26 };
            let wild = rich_soil && rng.unit() < 0.49;
            for j in 0..stems {
                let mut r = Stream(rng.next() ^ 0xa7083ed5);
                if (j % 4 != 0) != detail {
                    continue;
                }
                let p = if !(4..11).contains(&j) {
                    origin + Vec2::new(r.unit(), r.unit())
                } else {
                    anchor + Vec2::new(r.range(-0.32, 0.32), r.range(-0.22, 0.22))
                };
                let cell = (p * scale as f32).floor().as_ivec2() - start * scale;
                if (p - origin).min_element() < 0.015 || (p - origin).max_element() >= 0.985 {
                    continue;
                }
                let soil = mask[(cell.y * width + cell.x) as usize];
                if soil == 2 || deck_height(map, p.x, p.y).is_some() {
                    continue;
                }
                let verge = soil == 1;
                let drift = ((p.x * 1.71 + p.y * 0.81 + (p.y * 1.3).cos()).sin()
                    + 0.67 * (p.y * 3.42 - p.x * 1.73).sin())
                    * 0.28
                    + 0.50;
                if !verge && !meadow && r.unit() > 0.5 + drift * 0.64 {
                    continue;
                }
                let h = if verge || j >= 4 {
                    r.range(0.112, 0.218) * (0.48 + drift * 1.03)
                } else {
                    r.range(0.047, 0.113)
                };
                let flower = wild && (4..8).contains(&j) && !sea;
                let tone = grass.lerp(
                    straw,
                    ((1. - drift) * 0.45 + r.unit() * if rich_soil { 0.13 } else { 0.36 })
                        .clamp(0., 1.),
                );
                let root = Vec3::new(p.x, ground_height(map, p.x, p.y) - 0.009, p.y);
                plants.tuft(root, &mut r, h, tone, flower.then_some(bloom));
            }
        }
    }
    plants.finish()
}

#[cfg(test)]
mod tests;
