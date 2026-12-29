//! Keep the shared atlas intact. Only a battle-damaged instance gets a copy;
//! repair is reversible and never reuses the result of a previous deformation.
use super::{Effects, Fabric, Footing, StruckDown};
use crate::feedback::{BuildingModel, Construction};
use crate::fog_material::FoggedMaterial;
use bevy::mesh::{Indices, VertexAttributeValues};
use bevy::prelude::*;
use std::collections::{BTreeMap, BTreeSet};

struct Finish {
    stage: u8,
    original: Handle<FoggedMaterial>,
    paint: Handle<FoggedMaterial>,
    full: Handle<Mesh>,
    bent: Handle<Mesh>,
}

fn stage(damage: f32) -> u8 {
    [0.075, 0.20, 0.36, 0.48, 0.58, 0.70, 0.81, 0.92]
        .into_iter()
        .filter(|&edge| damage + 1e-5 >= edge)
        .count() as u8
}

// Pitch the weakened corner down around the line of the surviving rafters.
// Remove only small upper faces (shingles, trim, fine crenellations); a lone
// triangle spanning an entire wall must never punch out half the house.
fn breach(mesh: &Mesh, at: &GlobalTransform, site: Footing, stage: u8) -> Option<Mesh> {
    if stage < 3 || site.fabric == Fabric::Field {
        return None;
    }
    let points = mesh.try_attribute(Mesh::ATTRIBUTE_POSITION).ok()?.as_float3()?;
    let space = at.affine();
    // Successive cuts settle the damaged lip *into* the wall before the
    // break. Keep the plinth fixed and never skew the actor or its lot.
    let thrust = site.scar.unwrap_or_default().normalize_or_zero();
    let lean = (0.48 * site.radius() / site.height).min(0.38);
    let down = space
        .inverse()
        .transform_vector3(Vec3::NEG_Y - thrust.extend(0.).xzy() * lean);
    let radius = site.radius().max(0.58);
    let hot = site.hotspot();
    let strength = (stage as f32 - 2.) / 6.;
    let settle = if site.scar.is_some() {
        strength * (0.35 + 0.65 * strength)
    } else {
        strength * strength
    };
    let mut touched = false;
    let mut roof = Vec::with_capacity(points.len());
    let mut scored = Vec::with_capacity(points.len());
    let weight = match site.fabric {
        Fabric::Canvas => 0.40,
        Fabric::Stone if site.scar.is_some() => 0.22,
        Fabric::Stone => 0.14,
        _ => 0.27,
    };
    for p in points {
        let local = Vec3::from_array(*p);
        let world = space.transform_point3(local);
        let level = (world.y - site.center.y) / site.height;
        let xz = (world.xz() - hot.xz()) / radius;
        let near = (1. - xz.length_squared() / 1.42).clamp(0., 1.);
        let height = ((level - 0.34) / 0.57).clamp(0., 1.);
        let amount = weight * site.height * near * height * settle;
        roof.push((local + down * amount).to_array());
        touched |= amount > 0.001;
        scored.push(level > 0.49 && xz.length_squared() < 0.39 * strength.powi(2));
    }
    if !touched {
        return None;
    }
    let mut broken = mesh.clone();
    broken.insert_attribute(Mesh::ATTRIBUTE_POSITION, VertexAttributeValues::Float32x3(roof));
    if stage >= 4
        && let Ok(source) = mesh.try_indices()
    {
        let mut ids = source.iter();
        let mut kept = Vec::with_capacity(source.len());
        while let (Some(a), Some(b), Some(c)) = (ids.next(), ids.next(), ids.next()) {
            if !(scored[a] && scored[b] && scored[c]) {
                kept.extend([a as u32, b as u32, c as u32]);
            }
        }
        if !kept.is_empty() && kept.len() < source.len() {
            broken.insert_indices(Indices::U32(kept));
        }
    }
    Some(broken)
}

#[derive(Default)]
pub(super) struct Wear {
    parts: BTreeMap<Entity, Finish>,
    roots: BTreeSet<Entity>,
}

type Piece<'a> = (
    &'a mut MeshMaterial3d<FoggedMaterial>,
    &'a mut Mesh3d,
    &'a GlobalTransform,
);
type House<'a> = (Entity, &'a BuildingModel, Has<Construction>, Has<StruckDown>);

pub(super) fn weather(
    effects: Res<Effects>,
    houses: Query<House>,
    hierarchy: Query<&Children>,
    mut parts: Query<Piece>,
    mut wear: Local<Wear>,
    mut surfaces: ResMut<Assets<FoggedMaterial>>,
    mut meshes: ResMut<Assets<Mesh>>,
) {
    if effects.damaged.is_empty() && wear.roots.is_empty() {
        return;
    }
    wear.parts.retain(|entity, _| parts.contains(*entity));
    wear.roots.retain(|entity| houses.contains(*entity));
    for (root, model, work, dying) in &houses {
        if dying || effects.frozen.contains_key(&root) {
            continue;
        }
        let source = effects.damaged.get(&root);
        let level = source.map_or(0, |s| stage(s.damage));
        // Don't visit every healthy shop's entire hierarchy because one
        // building in a city has a chipped roof.
        if level == 0 {
            if !wear.roots.remove(&root) {
                continue;
            }
        } else {
            wear.roots.insert(root);
        }
        for part in hierarchy.iter_descendants(model.model) {
            let Ok((mut material, mut shape, at)) = parts.get_mut(part) else {
                continue;
            };
            let old = wear.parts.get(&part);
            if let Some(w) = old
                && level == w.stage
                && material.id() == w.paint.id()
                && shape.id() == w.bent.id()
            {
                continue;
            }
            if let Some(finish) = wear.parts.remove(&part) {
                if material.id() == finish.paint.id() {
                    material.0 = finish.original;
                }
                if shape.id() == finish.bent.id() {
                    shape.0 = finish.full;
                }
            }
            let Some(source) = source.filter(|_| !work && level > 0) else {
                continue;
            };
            let Some(mut paint) = surfaces.get(material.id()).cloned() else {
                continue;
            };
            let site = source.site;
            let params = &mut paint.extension.params;
            params.cut = site.hotspot().extend(2. + f32::from(level) * 0.125);
            params.map.z = match site.fabric {
                Fabric::Field => 0.,
                Fabric::Stone => 0.036,
                _ => 0.36,
            };
            params.map.w = site.radius();
            let paint = surfaces.add(paint);
            let bent = meshes
                .get(shape.id())
                .and_then(|m| breach(m, at, site, level))
                .map_or_else(|| shape.0.clone(), |m| meshes.add(m));
            wear.parts.insert(
                part,
                Finish {
                    stage: level,
                    original: material.0.clone(),
                    full: shape.0.clone(),
                    paint: paint.clone(),
                    bent: bent.clone(),
                },
            );
            material.0 = paint;
            if shape.id() != bent.id() {
                shape.0 = bent;
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::super::tests::cottage;
    use super::*;

    #[test]
    fn a_shared_house_keeps_its_roof_and_foundation() {
        let mut site = cottage();
        let source = Mesh::from(Cuboid::new(1., 2., 1.));
        site.half = Vec2::splat(1.4);
        let at = GlobalTransform::from_translation(site.center + Vec3::Y);
        let bent = breach(&source, &at, site, stage(0.94)).unwrap();
        let points = |m: &Mesh| {
            m.attribute(Mesh::ATTRIBUTE_POSITION)
                .unwrap()
                .as_float3()
                .unwrap()
                .to_vec()
        };
        let before = points(&source);
        let after = points(&bent);
        assert!(before.iter().zip(&after).any(|(a, b)| b[1] < a[1]));
        assert!(before.iter().zip(&after).all(|(a, b)| a[1] >= 0. || b == a));
        assert!(breach(&source, &at, site, stage(0.)).is_none());
    }

    #[test]
    fn a_battered_parapet_loses_its_near_lip_but_not_the_far_course() {
        let site = Footing {
            half: Vec2::splat(0.5),
            scar: Some(Vec2::X),
            fabric: Fabric::Stone,
            ..cottage()
        };
        let at = GlobalTransform::from_translation(site.center + Vec3::Y);
        let source = Mesh::from(Cuboid::new(0.96, 2., 0.6));
        let broken = breach(&source, &at, site, stage(0.94)).unwrap();
        let points = broken.attribute(Mesh::ATTRIBUTE_POSITION).unwrap().as_float3().unwrap();
        assert!(
            points
                .iter()
                .any(|p| p[0] > 0. && p[0] < 0.46 && p[1] > 0. && p[1] < 0.8)
        );
        assert!(points.iter().all(|p| p[0] >= 0. || p[1].abs() == 1.));
    }
}
