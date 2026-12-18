//! A loaded building is shared even when it has a neighbour. A clear street
//! keeps the long eaves. At a party wall exchange the mesh, not the instance's
//! scale, foundation, appearance material, or collision. Only two shapes are
//! needed per painted model and plot size, and the second is lazy.
use super::{Mesh3d, VertexAttributeValues};
use crate::battlefield::settlement::Plot;
use bevy::prelude::*;
use std::collections::HashMap;

#[derive(Component)]
pub(super) struct Eave {
    pub actor: Entity,
    pub model_scale: Vec2,
    pub full: Handle<Mesh>,
}

type Profiles = HashMap<(AssetId<Mesh>, [u32; 2]), Handle<Mesh>>;
// Only root transforms describe a lot. Troops, carts and animated parts can
// change pose every frame without invalidating the neighbourhood.
type LayoutChange = Or<(
    Changed<Eave>,
    Changed<Plot>,
    (With<Plot>, Changed<Transform>),
)>;

pub(super) fn fit(
    mut roofs: Query<(&Eave, &mut Mesh3d)>,
    changes: Query<(), LayoutChange>,
    mut razed: RemovedComponents<Plot>,
    plots: Query<(Entity, &Plot, &Transform)>,
    mut variants: Local<Profiles>,
    mut meshes: ResMut<Assets<Mesh>>,
) {
    let removed = razed.read().count() != 0;
    if roofs.is_empty() || (!removed && changes.is_empty()) {
        return;
    }
    // The local XZ rectangle is deliberately not a selection radius.
    // Keep a short-lived list of real lots only on a change of occupation.
    let bounds: Vec<_> = plots
        .iter()
        .map(|(id, plot, at)| (id, at.translation.xz(), world_half(plot.half, at.rotation)))
        .collect();
    for (eave, mut handle) in &mut roofs {
        let joined = plots.get(eave.actor).ok().and_then(|(_, here, at)| {
            let half = world_half(here.half, at.rotation);
            let origin = at.translation.xz();
            bounds
                .iter()
                .any(|&(id, there, size)| {
                    id != eave.actor && shares_wall(half, size, there - origin)
                })
                // Contact uses the lot, deformation uses unscaled mesh space.
                .then_some(here.half / eave.model_scale)
        });
        let desired = if let Some(local) = joined {
            // A world-axis turn reuses the profile; a differently sized
            // foundation with the same fallback mesh must not.
            let key = (eave.full.id(), [local.x.to_bits(), local.y.to_bits()]);
            if let std::collections::hash_map::Entry::Vacant(slot) = variants.entry(key) {
                let Some(full) = meshes.get(&eave.full) else {
                    continue;
                };
                let narrow = tucked(full, local);
                slot.insert(narrow.map_or_else(|| eave.full.clone(), |m| meshes.add(m)));
            }
            &variants[&key]
        } else {
            &eave.full
        };
        if handle.0.id() != desired.id() {
            handle.0 = desired.clone();
        }
    }
}

fn world_half(local: Vec2, rotation: Quat) -> Vec2 {
    let z = (rotation * Vec3::Z).xz();
    z.abs() * local.y + z.perp().abs() * local.x
}

fn shares_wall(a: Vec2, b: Vec2, delta: Vec2) -> bool {
    // Even two opposed 0.32-tile eaves leave a third of a tile of sky
    // over a one-tile lane. No setback needed until foundations meet.
    (delta.abs() - a - b).max_element() < 0.001
}

fn tucked(source: &Mesh, half: Vec2) -> Option<Mesh> {
    let Some(VertexAttributeValues::Float32x3(data)) = source.attribute(Mesh::ATTRIBUTE_POSITION)
    else {
        return None;
    };
    let span = [half.x, half.x, half.y, half.y];
    let mut reach = span;
    for &[x, y, z] in data {
        if y <= 1.18 {
            continue;
        }
        for (axis, value) in reach.iter_mut().zip([x, -x, z, -z]) {
            *axis = axis.max(value);
        }
    }
    if reach
        .iter()
        .zip(span)
        .all(|(tip, edge)| tip - edge <= 0.001)
    {
        return None;
    }
    let mut joined = source.clone();
    let Some(VertexAttributeValues::Float32x3(out)) =
        joined.attribute_mut(Mesh::ATTRIBUTE_POSITION)
    else {
        return None;
    };
    for p in out {
        let weight = ((p[1] - 1.18) / 0.42).clamp(0., 1.);
        for (i, span) in [(0, half.x), (2, half.y)] {
            let side = i + usize::from(p[i] < 0.);
            let extension = reach[side] - span;
            if extension <= 0.001 {
                continue;
            }
            let from = span - 0.62;
            let pull = (p[i].abs() - from).max(0.) * (extension + 0.012) / (extension + 0.62);
            p[i] -= weight * p[i].signum() * pull;
        }
    }
    Some(joined)
}

#[cfg(test)]
mod tests;
