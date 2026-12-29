//! One depth-tested translucent batch, with painter's order *inside* the batch.
//! All animation derives from the witnessed state and its pause-aware clock.
use bevy::asset::{RenderAssetUsages, embedded_asset};
use bevy::camera::visibility::NoFrustumCulling;
use bevy::image::{ImageAddressMode, ImageSampler, ImageSamplerDescriptor};
use bevy::mesh::{Indices, PrimitiveTopology};
use bevy::pbr::{ExtendedMaterial, MaterialExtension};
use bevy::prelude::*;
use bevy::render::render_resource::{AsBindGroup, Extent3d, TextureDimension, TextureFormat};
use bevy::shader::ShaderRef;

use super::Effects;
use crate::fog::FogImage;

mod embers;
mod percussion;

/// One tileable noise field. Fire reads red; the dust fans modulate
/// density and light with the same curl instead of flat alpha discs.
#[derive(Resource)]
pub(crate) struct Turbulence(pub Handle<Image>);

impl Turbulence {
    const SIDE: u32 = 128;
    pub(crate) const CONTACT: [f32; 2] = [0.5 / Self::SIDE as f32; 2];
}

pub(super) fn install(app: &mut App) {
    let weather = app.world().resource::<AssetServer>().add(turbulence());
    app.insert_resource(Turbulence(weather));
    embedded_asset!(app, "plumes/embers.wesl");
    app.add_plugins(MaterialPlugin::<Veil>::default()).add_systems(
        Update,
        (
            draw.after(super::rubble::remains),
            embers::firelight.after(super::gather),
        ),
    );
}

type Veil = ExtendedMaterial<StandardMaterial, Vapour>;

#[derive(Asset, AsBindGroup, Reflect, Debug, Clone)]
struct Vapour {
    #[texture(120)]
    #[sampler(121)]
    fog: Handle<Image>,
    #[texture(122)]
    #[sampler(123)]
    noise: Handle<Image>,
}

impl MaterialExtension for Vapour {
    fn fragment_shader() -> ShaderRef {
        "embedded://empire_render/ruin/plumes/embers.wesl".into()
    }

    fn enable_prepass() -> bool {
        false
    }
    fn enable_shadows() -> bool {
        false
    }
}

#[derive(Clone, Copy, PartialEq)]
struct Stamp {
    at: Vec3,
    radius: Vec2,
    tilt: f32,
    tint: Vec4,
    mode: [f32; 2],
}

#[derive(Default)]
struct Sheet {
    previous: Vec<Stamp>,
    next: Vec<Stamp>,
    live: Option<(Entity, Handle<Mesh>)>,
    material: Option<Handle<Veil>>,
}

fn draw(
    mut commands: Commands,
    fog: Option<Res<FogImage>>,
    (effects, debris): (Res<Effects>, Res<super::rubble::Debris>),
    reduced: Res<crate::ReducedEffects>,
    mut meshes: ResMut<Assets<Mesh>>,
    (assets, weather): (Res<AssetServer>, Res<Turbulence>),
    mut sheet: Local<Sheet>,
) {
    let sheet = &mut *sheet;
    if fog.as_ref().is_none_or(|f| f.is_changed()) {
        if let Some((entity, _)) = sheet.live.take() {
            commands.entity(entity).despawn();
        }
        sheet.material = None;
        sheet.previous.clear();
    }
    let Some(fog) = fog else { return };
    let stamps = &mut sheet.next;
    stamps.clear();
    for source in &effects.sources {
        embers::emit(stamps, source);
        percussion::emit(stamps, source, reduced.0);
    }
    if !reduced.0 {
        debris.landings(|at, age, width, key| percussion::landing(stamps, at, age, width, key));
    } else {
        // Keep the fire warning and smoke column; discard the bright,
        // short-lived sparks, not the building's damage state.
        stamps.retain_mut(|s| {
            if s.mode[0] == 1. {
                s.tint.w *= 0.68;
            }
            s.mode[0] != 2.
        });
    }
    let eye = crate::look::CAMERA_OFFSET.normalize();
    stamps.sort_by(|a, b| a.at.dot(eye).total_cmp(&b.at.dot(eye)));
    if *stamps == sheet.previous {
        return;
    }
    if stamps.is_empty() {
        if let Some((entity, _)) = sheet.live.take() {
            commands.entity(entity).despawn();
        }
    } else if let Some((_, handle)) = &sheet.live {
        let mut mesh = meshes.get_mut(handle).expect("live plume batch");
        write(&mut mesh, stamps, eye);
    } else {
        let mut mesh = Mesh::new(PrimitiveTopology::TriangleList, RenderAssetUsages::default());
        write(&mut mesh, stamps, eye);
        let handle = meshes.add(mesh);
        let material = sheet.material.get_or_insert_with(|| {
            assets.add(Veil {
                base: StandardMaterial {
                    alpha_mode: AlphaMode::Blend,
                    ..default()
                },
                extension: Vapour {
                    fog: fog.0.clone(),
                    noise: weather.0.clone(),
                },
            })
        });
        let id = commands
            .spawn((
                Mesh3d(handle.clone()),
                MeshMaterial3d(material.clone()),
                NoFrustumCulling,
            ))
            .id();
        sheet.live = Some((id, handle));
    }
    std::mem::swap(stamps, &mut sheet.previous);
}

fn write(mesh: &mut Mesh, stamps: &[Stamp], eye: Vec3) {
    // The orthographic view pans and zooms but never orbits.
    let right = Vec3::Y.cross(eye).normalize();
    let up = eye.cross(right);
    let n = stamps.len() * 4;
    let mut vertices = Vec::with_capacity(n);
    let mut colours = Vec::with_capacity(n);
    let mut modes = Vec::with_capacity(n);
    let mut uvs = Vec::with_capacity(n);
    let mut indices = Vec::with_capacity(stamps.len() * 6);
    for stamp in stamps {
        let (s, c) = stamp.tilt.sin_cos();
        let x = (right * c + up * s) * stamp.radius.x;
        // Fire uses parallel vertical cuts through the hearth. The hidden
        // half of a flame really can be behind a beam or below a parapet.
        let y = if stamp.mode[0] == 1. {
            (Vec3::Y + right * stamp.tilt) * stamp.radius.y
        } else {
            (up * c - right * s) * stamp.radius.y
        };
        let base = vertices.len() as u32;
        for (u, v) in [(-1., -1.), (1., -1.), (1., 1.), (-1., 1.)] {
            vertices.push((stamp.at + x * u + y * v).to_array());
            colours.push(stamp.tint.to_array());
            modes.push(stamp.mode);
            uvs.push([u, v]);
        }
        indices.extend([base, base + 1, base + 2, base, base + 2, base + 3]);
    }
    mesh.insert_attribute(Mesh::ATTRIBUTE_POSITION, vertices);
    mesh.insert_attribute(Mesh::ATTRIBUTE_NORMAL, vec![eye.to_array(); n]);
    mesh.insert_attribute(Mesh::ATTRIBUTE_COLOR, colours);
    mesh.insert_attribute(Mesh::ATTRIBUTE_UV_0, uvs);
    mesh.insert_attribute(Mesh::ATTRIBUTE_UV_1, modes);
    mesh.insert_indices(Indices::U32(indices));
}

// Bilinear tileable octaves, shared by the fire's updraught and the slower
// dust fronts. A second sample of the same field distorts its coordinates.
fn turbulence() -> Image {
    const SIDE: u32 = Turbulence::SIDE;
    let mut data = Vec::with_capacity((SIDE * SIDE * 4) as usize);
    for y in 0..SIDE {
        for x in 0..SIDE {
            let mut sum = 0.;
            for (period, weight) in [(4u32, 0.46), (8, 0.28), (16, 0.16), (32, 0.10)] {
                let p = Vec2::new(x as f32, y as f32) * (period as f32 / SIDE as f32);
                let a = p.fract();
                let t = a * a * (3. - 2. * a);
                let at = |i: u32, j: u32| {
                    let col: u32 = (p.x as u32 + i) % period;
                    let row: u32 = (p.y as u32 + j) % period;
                    embers::sample((row * period + col) ^ (period << 22))
                };
                let lo = at(0, 0).lerp(at(1, 0), t.x);
                let hi = at(0, 1).lerp(at(1, 1), t.x);
                sum += weight * lo.lerp(hi, t.y);
            }
            let value = (255. * sum) as u8;
            let density = (255. * (0.69 + 1.76 * (sum - 0.50)).clamp(0.09, 1.)) as u8;
            // Contact triangles sample one texel centre, never a noisy
            // patch. Keep fire's red-channel noise unchanged everywhere.
            let alpha = if x == 0 && y == 0 { 255 } else { density };
            data.extend([value, value, value, alpha]);
        }
    }
    let mut image = Image::new(
        Extent3d {
            width: SIDE,
            height: SIDE,
            depth_or_array_layers: 1,
        },
        TextureDimension::D2,
        data,
        TextureFormat::Rgba8Unorm,
        RenderAssetUsages::RENDER_WORLD,
    );
    image.sampler = ImageSampler::Descriptor(ImageSamplerDescriptor {
        address_mode_u: ImageAddressMode::Repeat,
        address_mode_v: ImageAddressMode::Repeat,
        ..ImageSamplerDescriptor::linear()
    });
    image
}
