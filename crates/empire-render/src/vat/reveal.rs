//! A live figure may be visible to the player and still hidden behind a
//! roof or branches. Reuse its mesh, pose buffer and seat dye for the covered pixels.
//! No extra unit in the picker, world view, scene or shadow pass.
mod crowns;
use self::crowns::Crowns;
use super::{PoseClock, VatMaterial, response};
use crate::{
    actors::ActorMark,
    battlefield::settlement::Plot,
    canopy::soil::Root,
    marks::{Marks, PlacementGizmos},
    regiments::BattleReports,
};
use bevy::{
    camera::{
        primitives::{Aabb, Frustum, Sphere},
        visibility::VisibilitySystems,
    },
    ecs::entity::EntityHashSet,
    light::NotShadowCaster,
    mesh::MeshTag,
    prelude::*,
    render::render_resource::{CompareFunction, RenderPipelineDescriptor},
    shader::Shader,
};
use empire_client_core::{BattlefieldMap, HostRuntime};
use empire_contracts::generated::{DesktopEntityActivity as Activity, SimEvent};
use empire_host::runner::{ActorLook, WorldView};
use std::collections::{BTreeMap, HashMap};

const SHADER: Handle<Shader> = bevy::asset::uuid_handle!("64bc8286-c5c1-4ff4-a4b4-4304d994f150");
const FADE: f32 = 1.2;
const FIRST_MUSTER: f32 = 5.5;

#[derive(SystemSet, Debug, Clone, PartialEq, Eq, Hash)]
pub(crate) struct MatchSilhouettes;

pub(super) fn install(app: &mut App) {
    app.world_mut()
        .resource_mut::<Assets<Shader>>()
        .insert(
            SHADER.id(),
            Shader::from_wesl(
                include_str!("reveal.wesl"),
                "embedded://empire_render/vat/reveal.wesl",
            ),
        )
        .expect("a UUID shader has no stale generation");
    app.add_systems(
        PostUpdate,
        (
            super::formation::choose.before(recruit),
            recruit
                .after(response::publish)
                .before(TransformSystems::Propagate),
            match_pose
                .in_set(MatchSilhouettes)
                .after(TransformSystems::Propagate)
                .before(VisibilitySystems::CheckVisibility),
        ),
    );
}

pub(super) fn specialize(descriptor: &mut RenderPipelineDescriptor) {
    if !descriptor
        .vertex
        .shader_defs
        .contains(&"PREPASS_PIPELINE".into())
        && let Some(fragment) = &mut descriptor.fragment
        && let Some(depth) = &mut descriptor.depth_stencil
    {
        descriptor.vertex.shader = SHADER;
        fragment.shader = SHADER;
        // Bevy uses reverse Z. Only covered fragments get to draw ink.
        depth.depth_compare = Some(CompareFunction::Less);
        depth.depth_write_enabled = Some(false);
    }
}

#[derive(Component)]
struct Behind;

/// An inexpensive broad phase, not the coverage test. Project half axes
/// independently so a turned hall or an upper storey can still hide a man.
struct Roof {
    at: Vec3,
    half: Vec3,
}

impl Roof {
    fn new(camera: Mat3, building: &Transform, lot: Vec2, height: f32) -> Self {
        let half = Vec3::new(lot.x + 0.20, height * 0.5, lot.y + 0.20);
        let axes = camera * Mat3::from_quat(building.rotation);
        Self {
            at: camera * (building.translation + Vec3::Y * half.y),
            half: axes.x_axis.abs() * half.x
                + axes.y_axis.abs() * half.y
                + axes.z_axis.abs() * half.z,
        }
    }

    fn covers(&self, p: Vec3, margin: f32) -> bool {
        let d = self.at - p;
        d.z + self.half.z > 0.46 && d.xy().abs().cmplt(self.half.xy() + margin).all()
    }
}

#[derive(Default)]
struct Assembly {
    last: Option<(i32, u32)>,
    raised: BTreeMap<u32, f32>,
    roofs: Vec<Roof>,
    crowns: Crowns,
    selected: EntityHashSet,
    sleeves: HashMap<AssetId<VatMaterial>, Handle<VatMaterial>>,
}

impl Assembly {
    fn fresh(&mut self, view: &WorldView, reports: &BattleReports, now: f32, reset: bool) {
        self.roofs.clear();
        self.selected.clear();
        let Some(player) = view.player_view.as_deref() else {
            self.last = None;
            self.raised.clear();
            return;
        };
        let last = self.last.replace((player.player_id, view.tick));
        if reset || last.is_none_or(|(seat, tick)| seat != player.player_id || view.tick < tick) {
            self.raised.clear();
            self.sleeves.clear();
            return;
        }
        self.raised.retain(|_, until| *until > now);
        if view.observing {
            return;
        }
        for event in reports.batches.iter().flat_map(|batch| &batch.events) {
            if let SimEvent::EntitySpawned {
                tick,
                entity_id,
                owner_id,
                def_id,
                ..
            } = event
                && *tick > 0
                && *owner_id == player.player_id
                && let Some(def) = player.resolved_defs.get(def_id)
                && def.tags.iter().any(|tag| tag == "military")
            {
                self.raised.insert(*entity_id, now + FIRST_MUSTER);
            }
        }
    }
}

type Body = (&'static ActorMark, &'static Transform, &'static Children);
type Source = (
    &'static Mesh3d,
    &'static MeshMaterial3d<VatMaterial>,
    &'static MeshTag,
    &'static Aabb,
);
type Echo = (Entity, &'static ChildOf, &'static mut MeshTag);

type RoofScene<'w, 's> = (
    Query<'w, 's, (&'static ActorMark, &'static Plot, &'static Transform)>,
    Query<'w, 's, Body>,
    Query<'w, 's, &'static Transform, With<Root>>,
    Query<'w, 's, (&'static GlobalTransform, &'static Frustum), With<Camera3d>>,
);
type Outline = (With<Behind>, Without<PoseClock>);
type Layers<'w, 's> = (
    Query<'w, 's, Source, With<PoseClock>>,
    Query<'w, 's, Echo, Outline>,
);

fn recruit(
    mut commands: Commands,
    (runtime, field): (Option<Res<HostRuntime>>, Option<Res<BattlefieldMap>>),
    (reports, time, marks): (Res<BattleReports>, Res<Time>, Res<Marks>),
    (buildings, bodies, trees, cameras): RoofScene,
    (parts, mut echoes): Layers,
    (mut materials, mut assembly): (ResMut<Assets<VatMaterial>>, Local<Assembly>),
    mut ink: Gizmos<PlacementGizmos>,
) {
    let now = time.elapsed_secs();
    let state = &mut *assembly;
    state.selected.clear();
    if let (Some(host), Some(map), Ok((camera, frustum)), Some(sample)) = (
        runtime.as_ref(),
        field.as_ref(),
        cameras.single(),
        reports.sample.as_ref(),
    ) {
        let view = &sample.current;
        state.fresh(
            view,
            &reports,
            now,
            reports.reloaded || host.is_added() || map.is_changed(),
        );
        let plane = Mat3::from_quat(camera.rotation().inverse());
        let on_screen = |p: Vec3, radius: f32| {
            frustum.intersects_sphere(
                &Sphere {
                    center: p.into(),
                    radius,
                },
                true,
            )
        };
        for (b, lot, at) in &buildings {
            if b.hp > 0 && !lot.field() && on_screen(at.translation, lot.half.length() + b.height) {
                state.roofs.push(Roof::new(plane, at, lot.half, b.height));
            }
        }
        if let Some(player) = view.player_view.as_deref() {
            let mut called = Vec::new();
            let mut indexed = false;
            let mut under_branches = 0;
            for (unit, pose, children) in &bodies {
                if !unit.unit || unit.hp <= 0 || !on_screen(pose.translation, 1.6) {
                    continue;
                }
                let Ok(i) = view.entities.binary_search_by_key(&unit.id, |e| e.id) else {
                    continue;
                };
                let actor = &view.entities[i];
                if actor.owner_id < 0
                    || actor.activity == Activity::Death
                    || matches!(actor.look, ActorLook::Captive { .. })
                    || !player.is_visible(actor.x.div_euclid(1000), actor.y.div_euclid(1000))
                    || !player.is_visible(
                        pose.translation.x.floor() as i32,
                        pose.translation.z.floor() as i32,
                    )
                {
                    continue;
                }
                let selected = marks.selected.binary_search(&unit.id).is_ok();
                let enlistment = state
                    .raised
                    .get(&unit.id)
                    .filter(|_| actor.owner_id == player.player_id);
                let fresh = enlistment.is_some() && !selected;
                let focused = selected || fresh || marks.hovered == Some(unit.id);
                let at = pose.translation + Vec3::Y * (unit.height * 0.38);
                let margin = unit.radius.max(0.58);
                let check = plane * at;
                let roof = state.roofs.iter().any(|r| r.covers(check, margin));
                if !roof {
                    // Scenery isn't a source of intelligence. Only our seat can
                    // ask a tree for a silhouette, after both visibility tests.
                    if actor.owner_id != player.player_id
                        || (!focused && (under_branches >= 12 || state.selected.len() >= 32))
                    {
                        continue;
                    }
                    if !indexed {
                        state.crowns.index(
                            plane,
                            trees
                                .iter()
                                .map(|t| t.translation)
                                .filter(|&p| on_screen(p, 4.5)),
                        );
                        indexed = true;
                    }
                    if !state.crowns.covers(check, margin) {
                        continue;
                    }
                }
                // The gold chevron expires. A lone soldier parked at the
                // rear rally point must not vanish with it. Restrict this
                // exception to currently observed, locally owned troops.
                if !focused && (!roof || actor.regiment_id.is_none() && now - unit.hurt_at > 3.) {
                    if actor.owner_id != player.player_id {
                        continue;
                    }
                    let Ok(index) = player.own_entities.binary_search_by_key(&unit.id, |e| e.id)
                    else {
                        continue;
                    };
                    let own = &player.own_entities[index];
                    if own.garrisoned_in_id.is_some()
                        || player
                            .resolved_defs
                            .get(&own.def_id)
                            .is_none_or(|def| !def.tags.iter().any(|tag| tag == "military"))
                    {
                        continue;
                    }
                }
                if !roof && !focused {
                    under_branches += 1;
                }
                if fresh
                    && called.len() < 6
                    && let Some(&until) = enlistment
                {
                    let key = (
                        actor.regiment_id,
                        actor.regiment_id.is_none().then_some(unit.id),
                    );
                    if !called.contains(&key) {
                        called.push(key);
                        let strength = ((until - now) / FADE).clamp(0., 1.);
                        let tip = pose.translation + Vec3::Y * (unit.height + 0.17);
                        let up = camera.up().as_vec3();
                        let side = camera.right().as_vec3() * 0.22;
                        let wings = tip + up * 0.14;
                        // A dark lower hem stays legible against straw or a
                        // light shield; the brass edge reads over slate.
                        let shadow = up * 0.043;
                        ink.linestrip(
                            [wings - side - shadow, tip - shadow, wings + side - shadow],
                            Color::linear_rgba(0.019, 0.013, 0.008, strength),
                        );
                        ink.linestrip(
                            [wings - side, tip, wings + side],
                            Color::linear_rgba(2.26, 1.72, 0.66, strength),
                        );
                    }
                }
                // Limit the cost in a mass fight without losing the selection.
                if focused || state.selected.len() < 32 {
                    state
                        .selected
                        .extend(children.iter().filter(|&child| parts.contains(child)));
                }
            }
        }
    } else {
        state.last = None;
    }

    for (entity, parent, mut tag) in &mut echoes {
        if state.selected.remove(&parent.parent())
            && let Ok((_, _, source, _)) = parts.get(parent.parent())
        {
            if tag.value != source.value {
                *tag = source.clone();
            }
        } else {
            commands.entity(entity).despawn();
        }
    }
    for &source in &state.selected {
        let Ok((mesh, original, tag, bounds)) = parts.get(source) else {
            continue;
        };
        let behind = if let Some(copy) = state.sleeves.get(&original.id()) {
            copy.clone()
        } else {
            let Some(material) = materials.get(original.id()) else {
                continue;
            };
            let mut copy = material.clone();
            copy.extension.behind = true;
            copy.base.alpha_mode = AlphaMode::Blend;
            let handle = materials.add(copy);
            state.sleeves.insert(original.id(), handle.clone());
            handle
        };
        commands.spawn((
            Behind,
            ChildOf(source),
            mesh.clone(),
            MeshMaterial3d(behind),
            tag.clone(),
            *bounds,
            NotShadowCaster,
        ));
    }
}

/// Kinetics adjust the VAT leaves after ordinary propagation. The copy
/// must share the final planted pose, not the parent's earlier rest pose.
fn match_pose(
    actors: Query<&GlobalTransform, With<PoseClock>>,
    mut echoes: Query<(&ChildOf, &mut GlobalTransform), Outline>,
) {
    for (parent, mut at) in &mut echoes {
        if let Ok(actor) = actors.get(parent.parent()) {
            at.set_if_neq(*actor);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn an_eave_blocks_the_rear_rank_in_every_rotation_but_not_the_front_rank() {
        for quarter in 0..4 {
            let yaw = std::f32::consts::FRAC_PI_2 * quarter as f32;
            let plane = Mat3::from_rotation_x(0.5) * Mat3::from_rotation_y(yaw);
            let roof = Roof::new(
                plane,
                &Transform::from_rotation(Quat::from_rotation_y(yaw)),
                Vec2::new(1., 2.),
                3.,
            );
            let near = plane.transpose() * Vec3::Z;
            assert!(roof.covers(plane * (Vec3::Y - near * 2.), 0.4));
            assert!(!roof.covers(plane * (Vec3::Y + near * 5.), 0.4));
            assert!(!roof.covers(plane * Vec3::Y + Vec3::X * 6., 0.4));
        }
    }
}
