//! A double vault is fitted to the banks, not scaled uniformly with the road width.
//! The walking surface, masonry and its shadow use the same profile, in tile units.
use super::{BattlefieldSurface, MapBridge, MapBridgeStyle, MapDocument, Span, ground_height};
use crate::battlefield::water_surface;
use bevy::camera::primitives::MeshAabb;
use bevy::gltf::GltfExtras;
use bevy::light::NotShadowCaster;
use bevy::prelude::*;
use bevy::world_serialization::{WorldAssetRoot, WorldInstanceReady};

mod courses;
mod reflection;
#[cfg(test)]
mod tests;

// prop_stone_arch_bridge: the end pavers drop from .432 to .36667 over
// the last 1/11 of each half. Parapet height is NOT the walking level.
const HALF: f32 = 1.33;
const WIDTH: f32 = 0.98;
const PAVING: f32 = 0.432;
const LIP: f32 = WIDTH * 0.20 / 3.0;

#[derive(Component)]
pub(super) struct Vault {
    centre: Vec2,
    axis: Vec2,
    radius: f32,
    width: f32,
    level: f32,
    crest: f32,
    tilt: f32,
    camber: f32,
    vertical: f32,
}

impl Vault {
    pub(super) fn fit(map: &MapDocument, bridge: &MapBridge, span: &Span) -> Option<Self> {
        if bridge.style != MapBridgeStyle::Stone {
            return None;
        }
        let centre = (span.min + span.max + IVec2::ONE).as_vec2() * 0.5;
        let axis = if span.across_x { Vec2::X } else { Vec2::Y };
        let radius = (span.max - span.min + IVec2::ONE).as_vec2().dot(axis) * 0.5;
        let width = bridge.width_tiles as f32;
        // Leave short culverts and multi-bay viaducts to the straight kit.
        if !(2.0..=width * 2.25).contains(&radius) {
            return None;
        }
        let level = water_surface(map, centre.x, centre.y)?;
        let bank = |side: f32| {
            let p = centre + axis * side * (radius + 0.5);
            ground_height(map, p.x, p.y)
        };
        let (low, high) = (bank(-1.0), bank(1.0));
        let rise = bridge.deck_height_offset as f32 + (0.09 * radius).min(0.44);
        let crest = 0.5 * (low + high) + rise;
        if crest <= level {
            return None;
        }
        // Sink the cutwater toe by 0.16 tile even on the wider
        // royal causeway. The springers must not follow the deck's width.
        let vertical = (crest - level + 0.16) / PAVING;
        Some(Self {
            centre,
            axis,
            radius,
            width,
            level,
            crest,
            tilt: 0.5 * (high - low),
            camber: rise - LIP * vertical,
            vertical,
        })
    }

    // u = -1, +1 are the two bank seams. The middle is almost level.
    fn lift(&self, u: f32) -> f32 {
        (self.tilt - self.camber * u) * u
    }

    pub(super) fn height(&self, x: f32, z: f32) -> f32 {
        let u = (Vec2::new(x, z) - self.centre).dot(self.axis) / self.radius;
        let lip = (11.0 * u.abs() - 10.0).clamp(0.0, 1.0);
        self.crest + self.lift(u) - self.vertical * LIP * lip
    }

    fn placement(&self) -> Transform {
        let at = Vec3::new(
            self.centre.x,
            self.crest - self.vertical * PAVING,
            self.centre.y,
        );
        let yaw = if self.axis == Vec2::X {
            0.0
        } else {
            -std::f32::consts::FRAC_PI_2
        };
        Transform::from_translation(at)
            .with_rotation(Quat::from_rotation_y(yaw))
            .with_scale(Vec3::new(
                self.radius / HALF,
                self.vertical,
                self.width / WIDTH,
            ))
    }

    pub(super) fn spawn(self, commands: &mut Commands, model: WorldAssetRoot) {
        commands
            .spawn((BattlefieldSurface, model, self.placement(), self))
            .observe(fit_courses);
    }
}

// The GLB is shared. Shape only this instance's primitive, and attach the
// contact wash to it so that both are retired on world reload or map change.
fn fit_courses(
    ready: On<WorldInstanceReady>,
    mut commands: Commands,
    (vaults, children, extras): (Query<&Vault>, Query<&Children>, Query<&GltfExtras>),
    mut instances: Query<&mut Mesh3d>,
    mut meshes: ResMut<Assets<Mesh>>,
    mut reflections: crate::battlefield::shore::mirror::Crossings,
    mut materials: ResMut<Assets<StandardMaterial>>,
) {
    let Ok(vault) = vaults.get(ready.entity) else {
        return;
    };
    let profile = children
        .iter_descendants(ready.entity)
        .find_map(|e| courses::Profile::read(extras.get(e).ok()?))
        .unwrap_or(courses::Profile::FLAT);
    for entity in children.iter_descendants(ready.entity) {
        let Ok(mut instance) = instances.get_mut(entity) else {
            continue;
        };
        let Some(fitted) = meshes
            .get(&instance.0)
            .and_then(|src| courses::fit(src, vault, profile))
        else {
            warn!(target: "empire_client::render::battlefield", "unreadable stone bridge primitive");
            continue;
        };
        if let Some(bounds) = fitted.get_aabb() {
            commands.entity(entity).insert(bounds);
        }
        reflections.project(&fitted, vault.placement(), vault.level);
        instance.0 = meshes.add(fitted);
        commands.entity(entity).with_child((
            Mesh3d(meshes.add(reflection::wash(vault, profile))),
            MeshMaterial3d(materials.add(StandardMaterial {
                alpha_mode: AlphaMode::Blend,
                perceptual_roughness: 1.0,
                reflectance: 0.0,
                ..default()
            })),
            NotShadowCaster,
        ));
    }
}
