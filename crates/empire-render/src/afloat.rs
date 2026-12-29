//! Hulls on the water (TASK-264 naval check): whatever unit stands on a water tile rides the swell and
//! leaves a wake while it moves. The sim places ships flat and turns them on the spot; here a hull
//! heaves, pitches and rolls a little (small boats more than galleons), lifts its bow under way and
//! heels into a turn.
//!
//! The wake is drawn as ribbons over the water sheet, one mesh per active trail rebuilt from the
//! path it has sailed: a churned wash from the stern that widens and fades, and two thin arms from the
//! bow that run outward into the V a hull draws on still water. The foam texture is laid by distance
//! sailed, so it stays put on the water while the hull moves on.
//!
//! The swell rides on the unit's VAT mesh parts (children of its root), so it never fights the root's
//! interpolated position and eased facing (`actors.rs`).
use std::collections::VecDeque;

use bevy::asset::RenderAssetUsages;
use bevy::camera::visibility::NoFrustumCulling;
use bevy::image::{ImageAddressMode, ImageSampler, ImageSamplerDescriptor};
use bevy::mesh::{Indices, MeshTag, PrimitiveTopology};
use bevy::prelude::*;
use bevy::render::render_resource::{Extent3d, TextureDimension, TextureFormat};

use super::battlefield::water_surface;
use empire_client_core::BattlefieldMap;

mod waterline;

/// The only movable primitive of a landing. The glTF centres its root on
/// both parts; the gunwale lies 0.76 tiles beyond that centre on local +Z.
#[derive(Component)]
pub(super) struct Moored;

fn mooring(time: f32, at: Vec3) -> Transform {
    let t = time + at.x * 0.27 + at.z * 0.41;
    let heave = 0.014 * (2.62 * t).sin() + 0.009 * (1.38 * t).sin();
    let roll = 0.042 * (2.21 * t + 1.1).sin();
    let pitch = 0.012 * (1.74 * t).cos();
    // The lines slide a little on the bollards; never move the planks.
    let q = Quat::from_rotation_x(roll) * Quat::from_rotation_z(pitch);
    let pivot = Vec3::new(0.283, 0.11, 0.76);
    Transform::from_translation(Vec3::Y * heave + pivot - q * pivot).with_rotation(q)
}

pub(super) fn rock_lighters(
    runtime: Option<Res<empire_client_core::HostRuntime>>,
    parents: Query<&GlobalTransform>,
    mut lighters: Query<(&ChildOf, &mut Transform), With<Moored>>,
) {
    if lighters.is_empty() { return; }
    let Some(host) = runtime else { return };
    let sample = host.sample_view();
    let tick = (sample.previous.tick as f32).lerp(sample.current.tick as f32, sample.alpha);
    let time = tick / empire_contracts::generated::SIM_TPS as f32;
    for (parent, mut transform) in &mut lighters {
        if let Ok(pier) = parents.get(parent.parent()) {
            transform.set_if_neq(mooring(time, pier.translation()));
        }
    }
}

#[test]
fn moorings_stay_within_their_bank_and_clear_the_jetty() {
    let at = Vec3::new(1.5, 0., 7.5);
    let stern = Vec3::new(-1., 0.23, 0.57);
    assert_ne!(mooring(0., at), mooring(0., at + 5. * Vec3::X));
    for n in 0..400 {
        let pose = mooring(n as f32 * 0.1, at);
        let travel = pose.transform_point(stern) - stern;
        assert!(travel.y.abs() < 0.05 && travel.xz().length() < 0.012);
    }
}

/// A unit's model extent in tiles, from its bake bounds: half its length (along +Z) and half its beam.
#[derive(Component)]
pub(super) struct Hull {
    pub half_length: f32,
    pub half_beam: f32,
}

/// A hull on the water, and what it remembers between frames.
#[derive(Component)]
pub(super) struct Afloat {
    last: Vec3,
    last_yaw: f32,
    speed: f32,
    turn: f32,
    phase: f32,
    wake: Entity,
    line: Entity,
}

/// One point of a hull's path, laid down as it sails.
struct Mark {
    stern: Vec3,
    bow: Vec3,
    right: Vec3,
    /// Distance sailed when laid, for the foam texture's coordinate along the wake.
    sailed: f32,
    at: f32,
    beam: f32,
    strength: f32,
}

/// A hull's wake: its recent path, drawn as ribbons. It outlives the hull until its foam has faded.
#[derive(Component)]
pub(super) struct Wake {
    owner: Entity,
    marks: VecDeque<Mark>,
    sailed: f32,
    surface: f32,
    phase: f32,
    life: f32,
}

#[derive(Resource, Default)]
pub(super) struct WakeKit {
    material: Handle<StandardMaterial>,
    line: waterline::Kit,
}

impl Hull {
    /// The bake covers every pose, including the span of an oar and the
    /// falling rigging. Only the timber at the waterline displaces water.
    fn beam_at_water(&self) -> f32 {
        self.half_beam.min(self.half_length * 0.32).max(0.08)
    }
}

impl Wake {
    fn new(owner: Entity, hull: &Hull, at: Vec3) -> Self {
        // Offset the tile in water space once: two vessels sailing abreast
        // shouldn't tow identical patches of white water.
        let phase = hash((at.x * 32.) as u32, (at.z * 32.) as u32);
        Self {
            owner, phase, surface: at.y, marks: VecDeque::new(), sailed: 0.,
            life: (0.4 + hull.half_length).clamp(0.8, 1.8),
        }
    }
}

/// Foam sits a hair above the water sheet so the two never fight.
const LIFT: f32 = 0.012;
/// How far apart, in tiles sailed, the path is marked.
const SPACING: f32 = 0.12;

pub(super) fn make_kit(
    mut commands: Commands,
    mut images: ResMut<Assets<Image>>,
    mut materials: ResMut<Assets<StandardMaterial>>,
    mut meshes: ResMut<Assets<Mesh>>,
) {
    let material = materials.add(StandardMaterial {
        // Unlit pale blue-grey: foam mostly shows the sky, so it keeps the water's cool tone in sun and
        // shade alike (lit, it took the low sun's orange and read as mud).
        base_color: Color::srgb(0.80, 0.90, 0.98),
        base_color_texture: Some(images.add(foam_image())),
        alpha_mode: AlphaMode::Blend,
        unlit: true,
        double_sided: true,
        cull_mode: None,
        ..default()
    });
    let line = waterline::Kit::new(&mut meshes, &mut materials);
    commands.insert_resource(WakeKit { material, line });
}

/// Streaky foam that tiles along the wake (u) and thins to nothing at its sides (v).
fn foam_image() -> Image {
    const W: u32 = 512;
    const H: u32 = 96;
    let mut data = Vec::with_capacity((W * H * 4) as usize);
    for y in 0..H {
        for x in 0..W {
            let v = (y as f32 + 0.5) / H as f32;
            let across = (1.0 - (2.0 * v - 1.0).abs()).powf(0.7);
            // Wind long strands around the eddies; finer bubbles break up
            // their edges. All three octaves wrap at the same four tiles.
            let (s, t) = (x as f32, y as f32);
            let eddy = smooth_noise(s / 32., t / 18., W / 32);
            let streak = smooth_noise(s / 16., t / 5. + 3.2 * eddy, W / 16);
            let fleck = smooth_noise(s / 4., t / 2. + 2. * streak, W / 4);
            let crest = eddy * 0.25 + streak * 0.50 + fleck * 0.25;
            let foam = ((crest - 0.36) * 3.0).clamp(0., 1.) * (0.68 + 0.32 * hash(x, y));
            let alpha = (foam * across).clamp(0.0, 1.0);
            data.extend_from_slice(&[255, 255, 255, (alpha * 255.0) as u8]);
        }
    }
    let mut image = Image::new(
        Extent3d { width: W, height: H, depth_or_array_layers: 1 },
        TextureDimension::D2,
        data,
        TextureFormat::Rgba8UnormSrgb,
        RenderAssetUsages::RENDER_WORLD,
    );
    image.sampler = ImageSampler::Descriptor(ImageSamplerDescriptor {
        address_mode_u: ImageAddressMode::Repeat,
        address_mode_v: ImageAddressMode::ClampToEdge,
        ..ImageSamplerDescriptor::linear()
    });
    image
}

/// Bilinear value noise on a lattice that wraps every `period` cells along x, so the texture tiles.
fn smooth_noise(x: f32, y: f32, period: u32) -> f32 {
    let (x0, y0) = (x.floor(), y.floor());
    let (tx, ty) = (x - x0, y - y0);
    let (tx, ty) = (tx * tx * (3.0 - 2.0 * tx), ty * ty * (3.0 - 2.0 * ty));
    let at = |i: f32, j: f32| hash((i as u32) % period, j as u32 + 1000);
    let top = at(x0, y0) * (1.0 - tx) + at(x0 + 1.0, y0) * tx;
    let bottom = at(x0, y0 + 1.0) * (1.0 - tx) + at(x0 + 1.0, y0 + 1.0) * tx;
    top * (1.0 - ty) + bottom * ty
}

fn hash(x: u32, y: u32) -> f32 {
    let mut h = x.wrapping_mul(0x9e37_79b9) ^ y.wrapping_mul(0x85eb_ca6b);
    h ^= h >> 13;
    h = h.wrapping_mul(0xc2b2_ae35);
    ((h ^ (h >> 16)) & 0xffff) as f32 / 65535.0
}

#[allow(clippy::type_complexity, clippy::too_many_arguments)] // one query per role: hulls, their parts, their wakes
pub(super) fn float_hulls(
    mut commands: Commands,
    field: Option<Res<BattlefieldMap>>,
    time: Res<Time>,
    playback: Res<super::vat::Playback>,
    kit: Res<WakeKit>,
    mut hulls: Query<(Entity, &Hull, &mut Transform, &Children, Option<&mut Afloat>)>,
    // Only the VAT mesh parts sway; a carried load keeps its own place on the unit.
    mut parts: Query<&mut Transform, (With<MeshTag>, Without<Hull>)>,
    mut wakes: Query<&mut Wake>,
) {
    let Some(field) = field else { return };
    let (dt, now) = (time.delta_secs().max(0.0001), playback.elapsed(time.elapsed()).as_secs_f32());
    for (entity, hull, mut root, children, afloat) in &mut hulls {
        let Some(surface) = water_surface(&field.document, root.translation.x, root.translation.z) else {
            if let Some(state) = afloat {
                // Ashore (a landing transport): stand straight again; the wake fades on by itself.
                for &child in children {
                    if let Ok(mut part) = parts.get_mut(child) {
                        *part = Transform::IDENTITY;
                    }
                }
                commands.entity(state.line).try_despawn();
                commands.entity(entity).remove::<Afloat>();
            }
            continue;
        };
        // The vessel rig is authored around its waterline. Actor interpolation follows the
        // river bed for wading figures; float the ship root (including its marks) instead.
        root.translation.y = surface;
        let at = root.translation;
        let yaw = root.rotation.to_euler(EulerRot::YXZ).0;
        let Some(mut state) = afloat else {
            let wake = commands.spawn((Transform::IDENTITY, NoFrustumCulling, Wake::new(entity, hull, at))).id();
            let phase = hash(entity.to_bits() as u32, 7) * 40.0;
            let line = kit.line.spawn(&mut commands, entity, hull);
            commands.entity(entity).insert(Afloat { last: at, last_yaw: yaw, speed: 0.0, turn: 0.0, phase, wake, line });
            continue;
        };
        let ease = if playback.paused() { 0. } else { 1.0 - (-5.0 * dt).exp() };
        let moved = (at - state.last).with_y(0.0).length();
        let turn = (yaw - state.last_yaw + std::f32::consts::PI).rem_euclid(std::f32::consts::TAU) - std::f32::consts::PI;
        state.speed += ((moved / dt).min(4.0) - state.speed) * ease;
        state.turn += (turn / dt - state.turn) * ease;
        state.last = at;
        state.last_yaw = yaw;

        // The swell: small hulls ride it harder than big ones.
        let t = now + state.phase;
        let small = (0.6 / hull.half_length.max(0.15)).clamp(0.4, 1.6);
        let heave = small * (0.022 * (1.6 * t).sin() + 0.01 * (2.7 * t + 1.3).sin());
        let under_way = (state.speed / 1.5).min(1.0);
        let pitch = small * 0.03 * (1.3 * t + 0.7).sin() - 0.035 * under_way;
        let roll = small * 0.045 * (1.05 * t + 2.1).sin() + (state.turn * 0.08).clamp(-0.14, 0.14) * under_way;
        let sway = Transform::from_xyz(0.0, heave, 0.0).with_rotation(Quat::from_rotation_x(pitch) * Quat::from_rotation_z(roll));
        for &child in children {
            if let Ok(mut part) = parts.get_mut(child) {
                *part = sway;
            }
        }

        // Mark the path by distance sailed, while under way.
        let Ok(mut wake) = wakes.get_mut(state.wake) else { continue };
        wake.sailed += moved;
        wake.surface = surface;
        let spaced = wake.marks.back().is_none_or(|m| wake.sailed - m.sailed >= SPACING);
        if state.speed > 0.15 && spaced {
            let (forward, right) = (root.rotation * Vec3::Z, root.rotation * Vec3::X);
            let sailed = wake.sailed;
            let beam = hull.beam_at_water();
            wake.marks.push_back(Mark {
                stern: at - forward * hull.half_length * 0.67,
                bow: at + forward * hull.half_length * 0.74,
                right,
                sailed,
                at: now,
                beam,
                strength: (state.speed / 1.2).clamp(0.3, 1.0) * (0.25 + 1.8 * beam).min(1.),
            });
        }
    }
}

/// Rebuild each wake's ribbons from its marks; drop faded marks, and wakes with nothing left whose
/// hull is gone.
pub(super) fn draw_wakes(
    mut commands: Commands,
    time: Res<Time>,
    playback: Res<super::vat::Playback>,
    kit: Res<WakeKit>,
    mut meshes: ResMut<Assets<Mesh>>,
    hulls: Query<(), With<Afloat>>,
    mut wakes: Query<(Entity, &mut Wake, Option<&Mesh3d>)>,
) {
    let now = playback.elapsed(time.elapsed()).as_secs_f32();
    for (entity, mut wake, mesh) in &mut wakes {
        while wake.marks.front().is_some_and(|m| now - m.at > wake.life) {
            wake.marks.pop_front();
        }
        let retired = !hulls.contains(wake.owner);
        if retired && (wake.marks.len() < 2 || playback.paused()) {
            commands.entity(entity).despawn();
            continue;
        }
        // Two stations make the first strip. Never upload an empty mesh
        // for a moored boat, or rebuild a frozen trail during a pause.
        if wake.marks.len() < 2 {
            if mesh.is_some() {
                commands.entity(entity).remove::<(Mesh3d, MeshMaterial3d<StandardMaterial>)>();
            }
            continue;
        }
        if playback.paused() && mesh.is_some() { continue; }
        let mut ribbons = Ribbons::default();
        let y = wake.surface + LIFT;
        // The wash: churned water off the stern, widening and settling.
        ribbons.strip(wake.marks.iter().map(|m| {
            let age = (now - m.at) / wake.life;
            let half = m.beam * (0.88 + 1.55 * age.sqrt());
            let alpha = m.strength * 0.62 * (1.0 - age).powf(1.8) * (age / 0.06).min(1.0);
            (m.stern.with_y(y), m.right, half, m.sailed * 0.25 + wake.phase, alpha)
        }));
        // The two arms of the V, running outward from the bow as they age.
        for side in [-1.0f32, 1.0] {
            ribbons.strip(wake.marks.iter().map(|m| {
                let seconds = now - m.at;
                let age = seconds / wake.life;
                let out = m.beam * (0.40 + 1.58 * age.sqrt()) + seconds * 0.40 * m.strength;
                let alpha = m.strength * 0.83 * (1.0 - age).powi(2) * (age / 0.04).min(1.0);
                let along = m.sailed * 0.44 + wake.phase + side * 0.31;
                (m.bow.with_y(y) + m.right * side * out, m.right, 0.065 + 0.14 * age, along, alpha)
            }));
        }
        if let Some(mut mesh) = mesh.and_then(|handle| meshes.get_mut(&handle.0)) {
            ribbons.write(&mut mesh);
        } else {
            let mut mesh = Mesh::new(PrimitiveTopology::TriangleList, RenderAssetUsages::default());
            ribbons.write(&mut mesh);
            commands.entity(entity).insert((Mesh3d(meshes.add(mesh)), MeshMaterial3d(kit.material.clone())));
        }
    }
}

#[derive(Default)]
struct Ribbons {
    positions: Vec<[f32; 3]>,
    normals: Vec<[f32; 3]>,
    uvs: Vec<[f32; 2]>,
    colours: Vec<[f32; 4]>,
    indices: Vec<u32>,
}

impl Ribbons {
    /// A ribbon through (centre, across, half width, distance along for the texture, opacity) points.
    fn strip(&mut self, points: impl Iterator<Item = (Vec3, Vec3, f32, f32, f32)>) {
        let first = self.positions.len() as u32;
        for (count, (centre, across, half, along, alpha)) in (0u32..).zip(points) {
            for (side, v) in [(-1.0, 0.0), (1.0, 1.0)] {
                self.positions.push((centre + across * side * half).to_array());
                self.normals.push([0.0, 1.0, 0.0]);
                self.uvs.push([along, v]);
                self.colours.push([1.0, 1.0, 1.0, alpha.clamp(0.0, 1.0)]);
            }
            if count > 0 {
                let (a, b) = (first + 2 * (count - 1), first + 2 * count);
                self.indices.extend_from_slice(&[a, b, a + 1, a + 1, b, b + 1]);
            }
        }
    }

    fn write(self, mesh: &mut Mesh) {
        mesh.insert_attribute(Mesh::ATTRIBUTE_POSITION, self.positions);
        mesh.insert_attribute(Mesh::ATTRIBUTE_NORMAL, self.normals);
        mesh.insert_attribute(Mesh::ATTRIBUTE_UV_0, self.uvs);
        mesh.insert_attribute(Mesh::ATTRIBUTE_COLOR, self.colours);
        mesh.insert_indices(Indices::U32(self.indices));
    }
}

#[cfg(test)]
mod tests;
