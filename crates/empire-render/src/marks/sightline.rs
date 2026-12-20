//! Read one selected unit through foliage without thinning the whole tree.
//! Mark only trees in front of the unit, in the orthographic camera plane.
//! The scene shader feathers the opening; uncovered branches keep their cutouts.
use super::{ActorMark, Marks};
use crate::canopy::Crown;
use crate::fog_material::FoggedMaterial;
use crate::wind::WindMaterial;
use bevy::camera::{primitives::Aabb, visibility::VisibilitySystems};
use bevy::ecs::entity::{EntityHashMap, EntityHashSet};
use bevy::gltf::GltfMaterialName;
use bevy::prelude::*;
use std::collections::HashMap;

pub(super) fn install(app: &mut App) {
    app.init_resource::<Opening>().add_systems(
        PostUpdate,
        (register, locate.after(VisibilitySystems::CheckVisibility), (apply::<FoggedMaterial>, apply::<WindMaterial>)).chain(),
    );
}

#[derive(Component)]
struct Overhang;

fn register(mut commands: Commands, loaded: Query<(Entity, &GltfMaterialName), Added<GltfMaterialName>>) {
    for (e, slot) in &loaded {
        if Crown::from_slot(&slot.0).is_some() {
            commands.entity(e).insert(Overhang);
        }
    }
}

#[derive(Default, Resource)]
struct Opening {
    parts: EntityHashSet,
    cut: Vec4,
    radius: f32,
}

struct Sight {
    center: Vec3,
    radius: f32,
    to_view: Mat3,
}

impl Sight {
    fn behind(&self, transform: &GlobalTransform, bounds: &Aabb) -> bool {
        let delta = self.to_view * (transform.transform_point(bounds.center.into()) - self.center);
        if delta.z <= 0. {
            return false;
        }
        let axes = self.to_view * Mat3::from(transform.affine().matrix3);
        let half = Vec3::from(bounds.half_extents);
        let spread = Vec2::new((axes.row(0) * half).length(), (axes.row(1) * half).length());
        (delta.xy() / (spread + self.radius)).length_squared() < 1.
    }
}

fn locate(
    time: Res<Time>,
    marks: Res<Marks>,
    view: Query<&GlobalTransform, With<Camera3d>>,
    actors: Query<(&ActorMark, &GlobalTransform)>,
    trees: Query<(&ViewVisibility, &GlobalTransform, &Aabb, &ChildOf), With<Overhang>>,
    children: Query<&Children>,
    mut opening: ResMut<Opening>,
) {
    let selected = match &marks.selected[..] {
        [id] => actors.iter().find(|(m, _)| m.id == *id && m.unit && m.hp > 0),
        _ => None,
    };
    if selected.is_none() && opening.radius == 0. {
        return;
    }
    // Close in place, even when deselecting a unit while paused.
    let step = time.delta_secs() * 9.;
    opening.radius = if selected.is_some() { (opening.radius + step).min(1.) } else { (opening.radius - step).max(0.) };
    let Some((m, tr)) = selected else {
        if opening.radius == 0. {
            opening.parts.clear();
        } else {
            opening.cut.w *= opening.radius / (opening.radius + step);
        }
        return;
    };
    opening.parts.clear();
    let Ok(camera) = view.single() else { return };
    let sight = Sight {
        center: tr.translation() + Vec3::Y * (m.height * 0.36),
        radius: (m.height * 0.86).max(m.radius * 2.05).clamp(1.00, 1.92),
        to_view: Mat3::from_quat(camera.rotation().inverse()),
    };
    opening.cut = sight.center.extend(-sight.radius * opening.radius.max(0.01));
    for (visible, position, bounds, node) in &trees {
        // The camera already culled the stand. Don't project the bounds of
        // trees outside the view when one unit is selected on a large map.
        if visible.get() && sight.behind(position, bounds)
            && let Ok(parts) = children.get(node.parent())
        {
            // The crown and wood are sibling glTF primitives. Inclined stems
            // have a different vertex pass, but share the scene fragment shader.
            opening.parts.extend(parts.iter());
        }
    }
}

trait Screen: Material + Clone {
    fn aperture(&mut self) -> &mut Vec4;
}

impl Screen for FoggedMaterial {
    fn aperture(&mut self) -> &mut Vec4 {
        self.base.alpha_mode = AlphaMode::Blend;
        &mut self.extension.params.cut
    }
}

impl Screen for WindMaterial {
    fn aperture(&mut self) -> &mut Vec4 {
        self.base.alpha_mode = AlphaMode::Blend;
        &mut self.extension.params.cut
    }
}

struct Copies<M: Material> {
    intact: EntityHashMap<Handle<M>>,
    shared: HashMap<AssetId<M>, Handle<M>>,
    cut: Vec4,
}

impl<M: Material> Default for Copies<M> {
    fn default() -> Self {
        Self { intact: EntityHashMap::default(), shared: HashMap::new(), cut: Vec4::ZERO }
    }
}

fn apply<M: Screen>(
    opening: Res<Opening>,
    mut handles: Query<&mut MeshMaterial3d<M>>,
    mut materials: ResMut<Assets<M>>,
    mut copies: Local<Copies<M>>,
) {
    if opening.parts.is_empty() && copies.intact.is_empty() {
        return;
    }
    let copies = &mut *copies;
    copies.intact.retain(|e, old| {
        if opening.parts.contains(e) {
            return true;
        }
        if let Ok(mut handle) = handles.get_mut(*e)
            && copies.shared.get(&old.id()).is_some_and(|ours| handle.id() == ours.id())
        {
            handle.0 = old.clone();
        }
        false
    });
    if copies.intact.is_empty() {
        copies.shared.clear();
    } else if copies.cut != opening.cut {
        for handle in copies.shared.values() {
            if let Some(mut material) = materials.get_mut(handle) {
                *material.aperture() = opening.cut;
            }
        }
    }
    copies.cut = opening.cut;
    for &entity in &opening.parts {
        if copies.intact.contains_key(&entity) {
            continue;
        }
        let Ok(mut handle) = handles.get_mut(entity) else { continue };
        let id = handle.id();
        let cover = if let Some(shared) = copies.shared.get(&id) {
            shared
        } else {
            let Some(mut copy) = materials.get(id).cloned() else { continue };
            *copy.aperture() = opening.cut;
            copies.shared.entry(id).or_insert_with(|| materials.add(copy))
        };
        copies.intact.insert(entity, handle.0.clone());
        handle.0 = cover.clone();
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_intervening_foliage_opens() {
        let target = Sight { center: Vec3::ZERO, radius: 0.25, to_view: Mat3::IDENTITY };
        let crown = Aabb::from_min_max(Vec3::NEG_ONE, Vec3::ONE);
        let blocks = |at| target.behind(&GlobalTransform::from_translation(at), &crown);
        assert!(blocks(Vec3::Z * 3.));
        assert!(!blocks(Vec3::NEG_Z));
        assert!(!blocks(Vec3::new(2., 0., 1.)));
        assert!(blocks(Vec3::new(0., 1.1, 1.)));
    }

    #[test]
    fn aperture_follows_view_rotation_and_crown_scale() {
        let sight = Sight {
            center: Vec3::X * 4.,
            radius: 0.15,
            to_view: Mat3::from_rotation_y(-std::f32::consts::FRAC_PI_2),
        };
        let bounds = Aabb::from_min_max(Vec3::NEG_ONE, Vec3::ONE);
        let at = Transform::from_xyz(6., 0., 1.5);
        assert!(!sight.behind(&at.into(), &bounds));
        assert!(sight.behind(&at.with_scale(Vec3::splat(2.)).into(), &bounds));
        assert!(!sight.behind(&GlobalTransform::from_xyz(2., 0., 0.), &bounds));
    }
}
