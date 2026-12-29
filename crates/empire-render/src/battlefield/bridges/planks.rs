//! Decks on oak trestles and the red-railed eastern viaduct. GLB rail height is not
//! the walking plane. Each bay shares the *whole* crossing's two ramps,
//! including maps whose river bed and banks have the same nominal level.
use super::{BattlefieldSurface, MapBridge, MapBridgeStyle, MapDocument, Span, ground_height};
use crate::battlefield::water_surface;
use bevy::{
    camera::primitives::MeshAabb,
    mesh::VertexAttributeValues,
    prelude::*,
    world_serialization::{WorldAssetRoot, WorldInstanceReady},
};

#[derive(Clone, Copy)]
struct Kit {
    half: f32,
    clear: f32,
    base: f32,
    rise: f32,
}

impl Kit {
    // glTF bridgeDeckLength / 2, bridgeDeckWidth, bridgeDeckBase and
    // bridgeDeckRise, exported by gen_m9b_map_props and gen_m10_map_landmarks.
    const OAK: Self = Self {
        half: 0.99,
        clear: 0.644,
        base: 0.225,
        rise: 0.043,
    };
    // The eastern asset keeps its historical prop_bamboo_bridge name.
    const EASTERN: Self = Self {
        half: 1.4,
        clear: 0.688_333_3,
        base: 0.252,
        rise: 0.168,
    };
}

#[derive(Clone, Copy)]
pub(super) struct Planks {
    kit: Kit,
    center: Vec2,
    axis: Vec2,
    radius: f32,
    width: f32,
    mean: f32,
    tilt: f32,
    rise: f32,
    water: Option<f32>,
}

impl Planks {
    pub(super) fn fit(map: &MapDocument, bridge: &MapBridge, span: &Span) -> Option<Self> {
        let kit = match bridge.style {
            MapBridgeStyle::Wood => Kit::OAK,
            MapBridgeStyle::EastAsia => Kit::EASTERN,
            MapBridgeStyle::Stone => return None,
        };
        let center = (span.min + span.max + IVec2::ONE).as_vec2() * 0.5;
        let axis = if span.across_x { Vec2::X } else { Vec2::Y };
        let radius = (span.max - span.min + IVec2::ONE).as_vec2().dot(axis) * 0.5;
        let bank = |side: f32| {
            let p = center + axis * side * (radius + 0.5);
            ground_height(map, p.x, p.y)
        };
        let (low, high) = (bank(-1.), bank(1.));
        Some(Self {
            kit,
            center,
            axis,
            radius,
            width: bridge.width_tiles as f32,
            mean: (low + high) * 0.5,
            tilt: (high - low) * 0.5,
            rise: bridge.deck_height_offset as f32,
            water: water_surface(map, center.x, center.y),
        })
    }

    pub(super) fn height(self, x: f32, z: f32) -> f32 {
        self.at((Vec2::new(x, z) - self.center).dot(self.axis))
    }

    fn at(self, along: f32) -> f32 {
        let u = (along / self.radius).clamp(-1., 1.);
        let bank = self.mean + self.tilt * u;
        let nominal = bank + self.rise * (1. - u * u);
        let Some(level) = self.water else {
            return nominal;
        };
        // Keep the first and last tile as approaches. A level floodplain
        // needs clearance, but raising the *ends* leaves a step on dry land.
        let ramp = (self.radius - along.abs()).clamp(0., 1.);
        nominal.max(bank + (level + 0.14 - bank).max(0.) * ramp)
    }

    fn bays(self) -> impl Iterator<Item = Bay> {
        let lateral = self.width / self.kit.clear;
        let count = (self.radius / (self.kit.half * lateral)).round().max(1.) as usize;
        let half = self.radius / count as f32;
        let crest = self.at(0.);
        let depth = self.water.map_or(0., |h| crest - h + 0.14);
        let thickness = self.kit.base + self.kit.rise;
        let vertical = (depth / thickness).max(0.76 * self.width).max(1.);
        (0..count).map(move |index| Bay {
            walk: self,
            middle: (2 * index + 1) as f32 * half - self.radius,
            scale: Vec3::new(half / self.kit.half, vertical, lateral),
            y: crest - thickness * vertical,
        })
    }

    pub(super) fn spawn(self, commands: &mut Commands, model: WorldAssetRoot) {
        for bay in self.bays() {
            let placement = bay.placement();
            commands
                .spawn((
                    BattlefieldSurface,
                    WorldAssetRoot(model.0.clone()),
                    placement,
                    bay,
                ))
                .observe(fit_boards);
        }
    }
}

#[derive(Component)]
struct Bay {
    walk: Planks,
    middle: f32,
    scale: Vec3,
    y: f32,
}

impl Bay {
    fn placement(&self) -> Transform {
        let p = self.walk.center + self.walk.axis * self.middle;
        let yaw = if self.walk.axis == Vec2::X {
            0.
        } else {
            -std::f32::consts::FRAC_PI_2
        };
        Transform::from_xyz(p.x, self.y, p.y)
            .with_rotation(Quat::from_rotation_y(yaw))
            .with_scale(self.scale)
    }

    fn offset(&self, x: f32) -> f32 {
        let kit = self.walk.kit;
        let u = x / kit.half;
        let source = kit.base + kit.rise * (1. - u * u);
        let y = self.walk.at(self.middle + x * self.scale.x);
        (y - self.y) / self.scale.y - source
    }

    fn bend(&self, src: &Mesh) -> Option<Mesh> {
        // These meshes already have 20+ transverse joints, so keep their
        // indices and UVs. Do not duplicate or mutate the shared GLB.
        let mut mesh = src.clone();
        let VertexAttributeValues::Float32x3(points) =
            mesh.attribute_mut(Mesh::ATTRIBUTE_POSITION)?
        else {
            return None;
        };
        let mut slopes = Vec::with_capacity(points.len());
        for p in points {
            let x = p[0];
            p[1] += self.offset(x);
            slopes.push((self.offset(x + 0.0005) - self.offset(x - 0.0005)) * 1000.);
        }
        if let Some(VertexAttributeValues::Float32x3(normals)) =
            mesh.attribute_mut(Mesh::ATTRIBUTE_NORMAL)
        {
            for (normal, slope) in normals.iter_mut().zip(&slopes) {
                normal[0] -= slope * normal[1];
                *normal = Vec3::from(*normal).normalize_or_zero().to_array();
            }
        }
        if let Some(VertexAttributeValues::Float32x4(tangents)) =
            mesh.attribute_mut(Mesh::ATTRIBUTE_TANGENT)
        {
            for (tangent, slope) in tangents.iter_mut().zip(slopes) {
                tangent[1] += slope * tangent[0];
                *tangent = Vec4::from(*tangent)
                    .truncate()
                    .normalize_or_zero()
                    .extend(tangent[3])
                    .to_array();
            }
        }
        Some(mesh)
    }
}

fn fit_boards(
    ready: On<WorldInstanceReady>,
    mut commands: Commands,
    bays: Query<&Bay>,
    children: Query<&Children>,
    mut instances: Query<&mut Mesh3d>,
    mut meshes: ResMut<Assets<Mesh>>,
    mut reflections: crate::battlefield::shore::mirror::Crossings,
) {
    let Ok(bay) = bays.get(ready.entity) else {
        return;
    };
    for entity in children.iter_descendants(ready.entity) {
        let Ok(mut instance) = instances.get_mut(entity) else {
            continue;
        };
        let Some(mesh) = meshes.get(&instance.0).and_then(|src| bay.bend(src)) else {
            warn!(target:"empire_client::render::battlefield","unreadable bridge planks");
            continue;
        };
        if let Some(bounds) = mesh.get_aabb() {
            commands.entity(entity).insert(bounds);
        }
        if let Some(level) = bay.walk.water {
            reflections.project(&mesh, bay.placement(), level);
        }
        instance.0 = meshes.add(mesh);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn each_glb_crown_follows_one_unbroken_ramp_even_on_long_spans() {
        for kit in [Kit::OAK, Kit::EASTERN] {
            for axis in [Vec2::X, Vec2::Y] {
                let walk = Planks {
                    kit,
                    center: Vec2::splat(32.),
                    axis,
                    radius: 15.,
                    width: 2.,
                    mean: 1.125,
                    tilt: 0.375,
                    rise: 0.4,
                    water: Some(0.29),
                };
                assert!(walk.bays().count() >= 3);
                let mut last = None;
                for bay in walk.bays() {
                    let tx = bay.placement();
                    for j in -20..=20 {
                        let t = j as f32 / 20.;
                        let x = kit.half * t;
                        let plank = kit.base + kit.rise * (1. - t * t);
                        let world = tx.transform_point(Vec3::new(x, plank + bay.offset(x), 0.));
                        assert!((walk.height(world.x, world.z) - world.y).abs() < 0.001);
                        if j == -20
                            && let Some(previous) = last
                        {
                            assert!(world.distance(previous) < 0.001);
                        }
                        last = Some(world);
                    }
                }
                assert!((walk.at(-15.) - 0.75).abs() < 0.001);
                assert!((walk.at(15.) - 1.5).abs() < 0.001);
            }
        }
    }
}
