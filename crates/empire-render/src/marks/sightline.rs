//! Read selected and recently hit units through foliage without thinning the whole tree.
//! Mark only trees in front of the unit, in the orthographic camera plane.
//! The scene shader feathers the opening; uncovered branches keep their cutouts.
use super::{ActorMark, Marks};
use crate::canopy::Crown;
use crate::fog_material::FoggedMaterial;
use crate::wind::WindMaterial;
use bevy::camera::{primitives::Aabb, visibility::VisibilitySystems};
use bevy::ecs::entity::EntityHashMap;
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
    parts: EntityHashMap<usize>,
    cuts: [Vec4; MAX_GAPS],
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

// A close file shares a soft opening; never cut a single broad swath between
// separated platoons. Bound both the number of projections and material variants.
const MAX_GAPS: usize = 6;

fn add_gap(gaps: &mut Vec<Sight>, point: Sight) {
    for gap in &mut *gaps {
        let d = (gap.to_view * (point.center - gap.center)).xy().length();
        if d + point.radius <= gap.radius {
            return;
        }
        let radius = ((d + gap.radius + point.radius) * 0.5).max(point.radius);
        if radius <= 2.45 {
            gap.center = gap.center.lerp(point.center, ((radius - gap.radius) / d.max(0.001)).min(1.));
            gap.radius = radius;
            return;
        }
    }
    if gaps.len() < MAX_GAPS {
        gaps.push(point);
    }
}

fn locate(
    time: Res<Time>,
    marks: Res<Marks>,
    view: Query<(&GlobalTransform, &Camera), With<Camera3d>>,
    actors: Query<(&ActorMark, &GlobalTransform)>,
    trees: Query<(&ViewVisibility, &GlobalTransform, &Aabb, &ChildOf), With<Overhang>>,
    children: Query<&Children>,
    mut opening: ResMut<Opening>,
) {
    let Ok((camera, lens)) = view.single() else {
        opening.parts.clear();
        return;
    };
    let to_view = Mat3::from_quat(camera.rotation().inverse());
    let now = time.elapsed_secs();
    let mut targets = Vec::new();
    for (m, tr) in &actors {
        if !m.unit || m.hp <= 0 {
            continue;
        }
        let hit = now - m.hurt_at < 1.6;
        let selected = marks.selected.binary_search(&m.id).is_ok();
        if !selected && !hit {
            continue;
        }
        let center = tr.translation() + Vec3::Y * (m.height * 0.36);
        if !lens.world_to_ndc(camera, center).is_some_and(|p| p.xy().abs().max_element() < 1.06) {
            continue;
        }
        let radius = (m.height * 0.86).max(m.radius * 2.05).clamp(1.00, 1.92);
        targets.push(((!selected, !hit, m.id), Sight { center, radius, to_view }));
    }
    if targets.is_empty() && opening.radius == 0. {
        return;
    }
    let step = time.delta_secs() * 9.;
    if targets.is_empty() {
        let old = opening.radius;
        opening.radius = (old - step).max(0.);
        if opening.radius == 0. {
            opening.parts.clear();
        } else {
            let fade = opening.radius / old;
            for cut in &mut opening.cuts {
                cut.w *= fade;
            }
        }
        return;
    }
    opening.radius = (opening.radius + step).min(1.);
    opening.parts.clear();
    targets.sort_unstable_by_key(|(priority, _)| *priority);
    let mut gaps = Vec::with_capacity(MAX_GAPS);
    for (_, point) in targets {
        add_gap(&mut gaps, point);
    }
    for (slot, gap) in gaps.iter().enumerate() {
        opening.cuts[slot] = gap.center.extend(-gap.radius * opening.radius.max(0.01));
    }
    for (visible, position, bounds, node) in &trees {
        if !visible.get() {
            continue;
        }
        let Some(slot) = gaps.iter().position(|gap| gap.behind(position, bounds)) else { continue };
        if let Ok(parts) = children.get(node.parent()) {
            opening.parts.extend(parts.iter().map(|part| (part, slot)));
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
    intact: EntityHashMap<(Handle<M>, usize)>,
    shared: HashMap<(AssetId<M>, usize), Handle<M>>,
    cuts: [Vec4; MAX_GAPS],
}

impl<M: Material> Default for Copies<M> {
    fn default() -> Self {
        Self { intact: EntityHashMap::default(), shared: HashMap::new(), cuts: [Vec4::ZERO; MAX_GAPS] }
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
    copies.intact.retain(|e, (old, slot)| {
        if opening.parts.get(e) == Some(slot) {
            return true;
        }
        if let Ok(mut handle) = handles.get_mut(*e)
            && copies.shared.get(&(old.id(), *slot)).is_some_and(|ours| handle.id() == ours.id())
        {
            handle.0 = old.clone();
        }
        false
    });
    if copies.intact.is_empty() {
        copies.shared.clear();
    } else if copies.cuts != opening.cuts {
        for (&(_, slot), handle) in &copies.shared {
            if let Some(mut material) = materials.get_mut(handle) {
                *material.aperture() = opening.cuts[slot];
            }
        }
    }
    copies.cuts = opening.cuts;
    for (&entity, &slot) in &opening.parts {
        if copies.intact.contains_key(&entity) {
            continue;
        }
        let Ok(mut handle) = handles.get_mut(entity) else { continue };
        let id = handle.id();
        let cover = if let Some(shared) = copies.shared.get(&(id, slot)) {
            shared
        } else {
            let Some(mut copy) = materials.get(id).cloned() else { continue };
            *copy.aperture() = opening.cuts[slot];
            copies.shared.entry((id, slot)).or_insert_with(|| materials.add(copy))
        };
        copies.intact.insert(entity, (handle.0.clone(), slot));
        handle.0 = cover.clone();
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn files_share_a_gap_but_not_the_forest_between_squads() {
        let mut gaps = vec![];
        for x in [0., 1., 2., 10., 20., 30., 40., 50., 60.] {
            add_gap(&mut gaps, Sight { center: Vec3::X * x, radius: 1., to_view: Mat3::IDENTITY });
        }
        assert_eq!(gaps.len(), MAX_GAPS);
        assert_eq!(gaps[0].center, Vec3::X);
        assert_eq!(gaps[0].radius, 2.);
        assert_eq!(gaps[1].center.x, 10.);
    }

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
