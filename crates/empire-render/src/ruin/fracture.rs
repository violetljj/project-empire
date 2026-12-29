//! Open the *dressed* atlas only on the fatal hit. A beam or an atlas quad stays
//! together across its UV seam. Compacting indices keeps a split castle near
//! one castle's worth of GPU vertices instead of uploading it once per piece.
use bevy::asset::RenderAssetUsages;
use bevy::mesh::{Indices, PrimitiveTopology, VertexAttributeValues as Values};
use bevy::prelude::*;

use super::{Effects, Fabric, Footing, MAX_BREAKS, Strike};
use crate::fog_material::{FogExtension, FoggedMaterial, SiteMaterial};

#[derive(Default)]
struct Island {
    indices: Vec<usize>,
    sum: Vec3,
}

const BAYS: usize = 6;
const PLINTH: usize = BAYS * 2;

fn bay(site: Footing, point: Vec3) -> usize {
    let local = site.rotation.inverse() * (point - site.center);
    let p = local.xz() / site.half.max(Vec2::splat(0.25));
    let row = usize::from(local.y > site.height * 0.525);
    let side = if p.x < -0.28 {
        0
    } else if p.x > 0.28 {
        2
    } else {
        1
    };
    BAYS * row + side + 3 * usize::from(p.y > 0.)
}

fn pieces(source: &Mesh, place: &GlobalTransform, site: Footing) -> Option<Vec<(usize, Mesh, Vec3)>> {
    if source.primitive_topology() != PrimitiveTopology::TriangleList {
        return None;
    }
    let positions = source.try_attribute(Mesh::ATTRIBUTE_POSITION).ok()?.as_float3()?;
    // Material-only fixtures (and very small primitives) can fall as one.
    let indices = source.try_indices().ok()?;
    let mut bays: [Island; PLINTH + 1] = default();
    let mut assigned = vec![u8::MAX; positions.len()];
    let mut stream = indices.iter();
    let cut = site.center.y + 0.08 + (site.height - 0.08) * site.progress;
    while let (Some(a), Some(b), Some(c)) = (stream.next(), stream.next(), stream.next()) {
        let world = |i| place.transform_point(Vec3::from_array(positions[i]));
        let (p, q, r) = (world(a), world(b), world(c));
        // A demolished foundation cannot produce an unbuilt roof.
        if site.progress < 1. && p.y.max(q.y).max(r.y) > cut + 0.02 {
            continue;
        }
        let sum = p + q + r;
        let key = [assigned[a], assigned[b], assigned[c]]
            .into_iter()
            .min()
            .unwrap_or(u8::MAX);
        // A slab spanning the lot belongs to the foundation, not a wall.
        // If it followed the wall hinge its pale underside would flip above
        // the wreck like a billboard. Settle those courses straight down.
        let high = p.y.max(q.y).max(r.y) - site.center.y;
        let low = p.y.min(q.y).min(r.y) - site.center.y;
        let floor = high <= (site.height * 0.125).min(0.32)
            || (high - low < 0.03
                && high < site.height * 0.53
                && (q - p).cross(r - p).y.abs() > site.radius().powi(2) * 0.40);
        let k = if floor {
            PLINTH
        } else if key == u8::MAX {
            bay(site, sum / 3.)
        } else {
            usize::from(key)
        };
        if !floor {
            for i in [a, b, c] {
                assigned[i] = k as u8;
            }
        }
        bays[k].indices.extend([a, b, c]);
        bays[k].sum += sum;
    }
    let mut result = Vec::new();
    let mut remap = vec![u32::MAX; positions.len()];
    for (k, island) in bays.into_iter().enumerate().filter(|(_, b)| !b.indices.is_empty()) {
        let pivot = island.sum / island.indices.len() as f32;
        let mut ids = Vec::new();
        let mut indices = Vec::with_capacity(island.indices.len());
        for i in island.indices {
            if remap[i] == u32::MAX {
                remap[i] = ids.len() as u32;
                ids.push(i);
            }
            indices.push(remap[i]);
        }
        let mut part = Mesh::new(PrimitiveTopology::TriangleList, RenderAssetUsages::RENDER_WORLD);
        for (&attr, values) in source.attributes() {
            macro_rules! subset {
                ($kind:ident, $v:expr) => {
                    Values::$kind(ids.iter().map(|&i| $v[i]).collect())
                };
            }
            let selected = match values {
                Values::Float32x3(v) => subset!(Float32x3, v),
                Values::Float32x2(v) => subset!(Float32x2, v),
                Values::Float32x4(v) => subset!(Float32x4, v),
                Values::Unorm8x4(v) => subset!(Unorm8x4, v),
                _ => return None,
            };
            part.insert_attribute(attr, selected);
        }
        part.insert_indices(Indices::U32(indices));
        for i in ids {
            remap[i] = u32::MAX;
        }
        result.push((k, part, pivot));
    }
    Some(result)
}

#[derive(Component)]
pub(super) struct Fragment {
    site: Footing,
    rest: Transform,
    pivot: Vec3,
    direction: Vec3,
    impulse: Vec3,
    roll: f32,
    delay: f32,
    roof: bool,
    footing: bool,
}

impl Fragment {
    fn new(site: Footing, rest: Transform, pivot: Vec3, sector: usize, blow: Option<Strike>) -> Self {
        let bits = (site.id ^ (sector as u32).wrapping_mul(7907)).wrapping_mul(2654435761);
        let scatter = (bits >> 16) as f32 / 65535.;
        let roof = sector >= BAYS;
        let radial = (pivot - site.center)
            .with_y(0.)
            .try_normalize()
            .unwrap_or_else(|| Quat::from_rotation_y(scatter * std::f32::consts::TAU) * Vec3::Z);
        let direction = Quat::from_rotation_y((scatter - 0.5) * 0.48) * radial;
        // The burned side loses its support first. The intact opposite
        // cornice hangs briefly before following it into the breach.
        let side = (site.hotspot() - site.center).with_y(0.).normalize_or_zero();
        let front = side.dot(direction);
        let lag = (if site.scar.is_some() { 0.107 } else { 0.078 }) * (1. - front) + 0.075 * scatter;
        let delay = if roof { 0.012 + lag } else { 0.225 + lag * 0.86 };
        let roll = 0.65 + scatter * 0.55 + if site.scar.is_some() && roof { front * 0.18 } else { 0. };
        // Only the final observed impact can kick a joint inwards. A
        // remembered scorch mark alone determines support, not velocity.
        let impulse = blow.map_or(Vec3::ZERO, |hit| {
            let axis = hit.outward.extend(0.).xzy();
            let weight = if site.fabric == Fabric::Stone { 0.084 } else { 0.127 };
            let take = axis.dot(radial).max(0.) * hit.gain * weight;
            -axis * take * if roof { 0.55 } else { 1. }
        });
        Self {
            site,
            rest,
            pivot,
            direction,
            impulse,
            roll,
            delay,
            roof,
            footing: sector == PLINTH,
        }
    }

    fn pose(&self, age: f32) -> Transform {
        // Ripe stalks fold across the furrows rather than erupting into
        // masonry, or vanishing before the first puff touches the plot.
        if self.site.fabric == Fabric::Field {
            let t = ((age - self.delay * 0.56) / 0.56).clamp(0., 1.);
            let fall = t * t * (3. - 2. * t);
            let at = self.site.center;
            let rotate = Quat::from_rotation_z(-0.18 * fall);
            return Transform {
                translation: at + rotate * (self.rest.translation - at)
                    - Vec3::Y * fall * (self.site.height + self.site.radius() * 0.28),
                rotation: rotate * self.rest.rotation,
                ..self.rest
            };
        }
        if self.footing {
            let distance = (age - 0.32).max(0.).powi(2) * 8.0;
            return Transform {
                translation: self.rest.translation - Vec3::Y * distance,
                ..self.rest
            };
        }
        let t = (age - self.delay).max(0.);
        let shock = (age / 0.18).clamp(0., 1.);
        let yield_in = self.impulse * (6.75 * shock * (1. - shock).powi(2));
        if t == 0. && yield_in == Vec3::ZERO {
            return self.rest;
        }
        let canvas = self.site.fabric == Fabric::Canvas;
        let stone = self.site.fabric == Fabric::Stone;
        let h = self.site.height * self.site.progress;
        let height = (self.pivot.y - self.site.center.y).max(0.025);
        // A roof hinges inward while the lower walls tip out of the lot.
        // Stone has little lateral travel. Canvas follows its broken centre pole.
        let speed = if canvas {
            1.32
        } else if stone {
            0.92
        } else {
            1.
        };
        let duration = if self.roof { 0.51 } else { 0.46 };
        let u = t * speed / (duration * (0.93 + h * 0.038).clamp(0.9, 1.17));
        let fall = u.min(1.).powi(2);
        let knock = (u - 1.).clamp(0., 0.38) / 0.38;
        let rebound = 4. * knock * (1. - knock);
        let drop = height * (fall - rebound * 0.061);
        let sink = (u - 1.04).clamp(0., 1.0);
        let sweep = if self.roof || canvas { -1. } else { 1. };
        let angle = sweep * self.roll * (if self.roof { 0.93 } else { 1.34 }) * (fall - 0.075 * rebound + 0.08 * sink);
        let hinge = Vec3::Y.cross(self.direction);
        let tilt = Quat::from_axis_angle(hinge, angle);
        let travel = if canvas {
            0.56
        } else if self.roof {
            0.27
        } else if stone {
            0.17
        } else {
            0.36
        };
        let shift = yield_in + self.direction * (sweep * self.site.radius().min(1.8) * travel * u.min(1.))
            - Vec3::Y * (drop + sink * (h + self.site.half.max_element()));
        let mut next = self.rest;
        next.rotation = tilt * next.rotation;
        next.translation = self.pivot + shift + tilt * (self.rest.translation - self.pivot);
        next
    }
}

type Part<'a> = (
    &'a Mesh3d,
    &'a GlobalTransform,
    Option<&'a MeshMaterial3d<FoggedMaterial>>,
    Option<&'a MeshMaterial3d<SiteMaterial>>,
    &'a InheritedVisibility,
);

pub(super) fn break_apart(
    mut commands: Commands,
    effects: Res<Effects>,
    hierarchy: Query<&Children>,
    parts: Query<Part>,
    mut meshes: ResMut<Assets<Mesh>>,
    cut: Res<Assets<SiteMaterial>>,
    mut surfaces: ResMut<Assets<FoggedMaterial>>,
) {
    for (i, &(root, site)) in effects.breaking.iter().enumerate() {
        commands.entity(root).despawn();
        if i >= MAX_BREAKS {
            continue;
        }
        let Some(loss) = effects.sources.iter().find(|s| s.site.id == site.id && s.age.is_some()) else {
            continue;
        };
        // Include the separate joinery, turning sails and builder's staging.
        for part in hierarchy.iter_descendants(root) {
            let Ok((mesh, at, surface, unfinished, visible)) = parts.get(part) else {
                continue;
            };
            if !visible.get() {
                continue;
            }
            let paint = if let Some(m) = surface {
                m.0.clone()
            } else if let Some(m) = unfinished.and_then(|m| cut.get(m.id())) {
                let mut params = m.extension.params;
                params.cut = Vec4::ZERO;
                surfaces.add(FoggedMaterial {
                    base: m.base.clone(),
                    extension: FogExtension {
                        params,
                        fog: m.extension.fog.clone(),
                    },
                })
            } else {
                continue;
            };
            let built = if unfinished.is_none() {
                Footing { progress: 1., ..site }
            } else {
                site
            };
            let pieces = meshes.get(mesh.id()).and_then(|m| pieces(m, at, built));
            let rest = at.compute_transform();
            let mut spawn = |handle, pivot, sector| {
                commands.spawn((
                    Mesh3d(handle),
                    MeshMaterial3d(paint.clone()),
                    rest,
                    Fragment::new(site, rest, pivot, sector, loss.strike),
                ));
            };
            if let Some(parts) = pieces {
                for (sector, part, pivot) in parts {
                    spawn(meshes.add(part), pivot, sector);
                }
            } else if unfinished.is_none() {
                // Pure render-world details have already released their CPU
                // vertices. Do not read extracted data or reveal unbuilt parts.
                let pivot = site.center + Vec3::Y * site.height * 0.55;
                spawn(mesh.0.clone(), pivot, BAYS);
            }
        }
    }
}

pub(super) fn fall(
    mut commands: Commands,
    effects: Res<Effects>,
    mut parts: Query<(Entity, &Fragment, &mut Transform)>,
) {
    for (entity, part, mut transform) in &mut parts {
        let age = effects
            .sources
            .iter()
            .find(|s| s.site.id == part.site.id)
            .and_then(|s| s.age);
        if let Some(age) = age.filter(|&t| t < 1.32) {
            transform.set_if_neq(part.pose(age));
        } else {
            commands.entity(entity).despawn();
        }
    }
}

#[cfg(test)]
mod tests {
    use super::super::tests::cottage;
    use super::*;

    #[test]
    fn split_preserves_atlas_faces_and_suppresses_an_unbuilt_roof() {
        let mut source = Mesh::from(Cuboid::new(1.8, 1.8, 1.8));
        let n = source.indices().unwrap().len();
        let at = GlobalTransform::from_translation(cottage().center + Vec3::Y);
        source.insert_attribute(
            Mesh::ATTRIBUTE_COLOR,
            vec![[0.7, 0.2, 0.1, 1.]; source.count_vertices()],
        );
        let full = pieces(&source, &at, cottage()).unwrap();
        assert!(full.len() >= 4);
        assert_eq!(
            full.iter().map(|(_, m, _)| m.indices().unwrap().len()).sum::<usize>(),
            n
        );
        assert!(full.iter().all(|(_, m, _)| m.contains_attribute(Mesh::ATTRIBUTE_COLOR)));
        let site = Footing {
            progress: 0.23,
            ..cottage()
        };
        let low = pieces(&source, &at, site).unwrap();
        assert!(!low.is_empty() && low.iter().all(|(_, _, pivot)| pivot.y < site.center.y + 0.48));
    }

    #[test]
    fn the_roof_gives_before_the_wall_and_time_is_seekable() {
        let lot = cottage();
        let rest = Transform::from_translation(lot.center);
        let roof = Fragment::new(lot, rest, lot.hotspot(), BAYS, None);
        let wall = Fragment::new(lot, rest, lot.hotspot(), 0, None);
        let age = (roof.delay + wall.delay) * 0.5;
        assert!(roof.delay < wall.delay);
        assert_eq!(wall.pose(age), rest);
        assert!(roof.pose(age).rotation != rest.rotation);
        assert_eq!(roof.pose(0.55), roof.pose(0.55));
        assert!(wall.pose(1.3).translation.y < rest.translation.y);
        let slab = Fragment::new(lot, rest, lot.center, PLINTH, None);
        assert_eq!(slab.pose(0.57).rotation, rest.rotation);
        assert!(slab.pose(0.57).translation.y < rest.translation.y);
    }

    #[test]
    fn only_the_contacted_joint_kicks_then_the_far_corner_follows() {
        let site = Footing {
            scar: Some(Vec2::X),
            ..cottage()
        };
        let rest = Transform::from_translation(site.center);
        let at = site.center + Vec3::X + Vec3::Y * 0.45;
        let hit = Some(Strike {
            at,
            outward: Vec2::X,
            gain: 1.,
        });
        let near = Fragment::new(site, rest, at, 2, hit);
        let back = Fragment::new(site, rest, at - Vec3::X * 2., 0, hit);
        assert_eq!(near.pose(0.), rest);
        assert!(near.pose(0.06).translation.x < rest.translation.x - 0.09);
        assert_eq!(back.pose(0.06), rest);
        assert!(near.delay + 0.09 < back.delay);
    }
}
