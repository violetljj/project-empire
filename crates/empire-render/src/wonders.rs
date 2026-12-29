//! Public landmarks: banks, actual deck edges and the rock ribbon are the
//! only survey inputs. No actors from an initial placement list, no extra
//! simulation entities and, importantly, no lintel laid across a travel lane.
use crate::{
    actors::{ActorMark, ResourceChange},
    afloat::Hull,
    architecture::Kit,
    battlefield::settlement::Plot,
    regiments::BattleReports,
};
use bevy::prelude::*;
use empire_client_core::BattlefieldMap;
use empire_contracts::{
    generated::SIM_TPS,
    map::{MapDocument, TerrainType},
};

mod carving;
mod ford;
pub(crate) use ford::{moorings_in_water, towpaths};
mod grass;
pub(crate) use grass::{OPEN_POOL, is_spring, mirror_pool, spring_centre};
mod palace;
#[cfg(test)]
mod tests;
mod uplands;
pub(crate) use uplands::{benches, gate_sites};

pub(crate) fn install(app: &mut App) {
    if crate::scene() == crate::Scene::Battlefield {
        app.add_systems(
            Update,
            (
                build.run_if(resource_exists_and_changed::<BattlefieldMap>),
                breathe,
                clear_approaches,
                yield_water,
            )
                .chain(),
        );
    }
}

#[derive(Component)]
struct Landmark;

#[derive(Clone, Copy, Component)]
struct Motion {
    rest: Transform,
    kind: Kind,
}
#[derive(Clone, Copy)]
enum Kind {
    Wheel,
    Skiff,
    Pennon(f32),
}

impl Motion {
    fn at(self, t: f32) -> Transform {
        let mut out = self.rest;
        match self.kind {
            Kind::Wheel => {
                out.rotation *= Quat::from_rotation_z(-t * 0.69 - (0.8 * t).sin() * 0.038)
            }
            Kind::Skiff => {
                out.translation.y += (1.84 * t).sin() * 0.021;
                out.rotation *= Quat::from_rotation_x((2.1 * t).cos() * 0.038)
                    * Quat::from_rotation_z((1.55 * t).sin() * 0.019);
            }
            Kind::Pennon(phase) => {
                let gust = (1.68 * t + phase).sin();
                out.rotation *=
                    Quat::from_rotation_y(gust * 0.14 + (3.5 * t + phase).sin() * 0.072)
                        * Quat::from_rotation_z(0.053 * gust + (3.75 * t + phase).cos() * 0.071);
            }
        }
        out
    }
}

fn breathe(
    reports: Res<BattleReports>,
    reduced: Res<crate::ReducedEffects>,
    mut parts: Query<(&Motion, &mut Transform)>,
) {
    let Some(sample) = &reports.sample else {
        return;
    };
    // A seek evaluates the same angle as normal playback at that tick.
    let t = if reduced.0 {
        0.
    } else {
        (sample.previous.tick as f32).lerp(sample.current.tick as f32, sample.alpha)
            / SIM_TPS as f32
    };
    for (motion, mut at) in &mut parts {
        at.set_if_neq(motion.at(t));
    }
}

// Neither the old ferry nor a wooden jetty is a collision obstacle for
// WARSHIPS. Give a visible hull priority over every part of the diorama.
#[derive(Component, Clone, Copy)]
struct Mooring {
    centre: Vec2,
    reach: f32,
    approach: Option<Vec2>,
    blocked: bool,
}

// The gangway can be covered later by construction, or made usable
// again by felling a tree. Only look when known obstacles actually
// change; never read a list of opening actors through the fog.
fn clear_approaches(
    mut moorings: Query<&mut Mooring>,
    lots: Query<(&Plot, &Transform)>,
    built: Query<(), Added<Plot>>,
    mut razed: RemovedComponents<Plot>,
    scenery: Query<(&ActorMark, &Transform), Without<Plot>>,
    mut changes: MessageReader<ResourceChange>,
) {
    if moorings.is_empty() {
        return;
    }
    let changed = razed.read().count() != 0 || !built.is_empty();
    let nearby = changes.read().any(|change| {
        moorings.iter().any(|spot| {
            spot.approach.is_some_and(|p| p.distance_squared(change.0) <= (change.1 + 1.).powi(2))
        })
    });
    changes.clear();
    for mut spot in &mut moorings {
        let Some(p) = spot.approach else { continue };
        if !changed && !nearby && !spot.is_added() {
            continue;
        }
        let building = lots.iter().any(|(lot, pose)| {
            let front = (pose.rotation * Vec3::Z).xz();
            let d = p - pose.translation.xz();
            let local = Vec2::new(front.perp_dot(d), front.dot(d));
            (local.abs() - lot.half).max(Vec2::ZERO).length_squared() < 0.56 * 0.56
        });
        spot.blocked = building || scenery.iter().any(|(mark, pose)| {
            !mark.unit && !mark.building
                && p.distance_squared(pose.translation.xz()) < (0.49 + mark.radius.max(0.32)).powi(2)
        });
    }
}

fn yield_water(
    ships: Query<(&Hull, &Transform, &InheritedVisibility)>,
    mut props: Query<(&Mooring, &mut Visibility)>,
) {
    for (spot, mut shown) in &mut props {
        // A long galley passing parallel to the shore need not clear a
        // circle as wide as it is long. Check its actual oriented bounds
        // after a cheap rejection, retaining a handspan while it departs.
        let reach = spot.reach + if *shown == Visibility::Hidden { 0.14 } else { 0. };
        let busy = spot.blocked || ships.iter().any(|(hull, position, visible)| {
            let delta = spot.centre - position.translation.xz();
            if !visible.get() || delta.length_squared() >= (hull.half_length + hull.half_beam + reach).powi(2) {
                return false;
            }
            let axis = (position.rotation * Vec3::Z).xz();
            let along = (axis.dot(delta).abs() - hull.half_length).max(0.);
            let across = (axis.perp_dot(delta).abs() - hull.half_beam).max(0.);
            along * along + across * across < reach * reach
        });
        shown.set_if_neq(if busy {
            Visibility::Hidden
        } else {
            Visibility::Inherited
        });
    }
}

struct Part {
    mesh: Kit,
    rest: Transform,
    motion: Option<Kind>,
    water: Option<Mooring>,
}

#[derive(Default)]
struct Ensemble(Vec<Part>);
impl Ensemble {
    fn put(&mut self, mesh: Kit, rest: Transform, motion: Option<Kind>) {
        self.0.push(Part {
            mesh,
            rest,
            motion,
            water: None,
        });
    }
    fn mark(&self, key: &str, p: Vec2) {
        info!(target:"empire_client::render::battlefield","wonder: {key} EMPIRE_LAB_FOCUS={:.2},{:.2}",p.x,p.y);
    }
    fn protect_water(&mut self, start: usize, centre: Vec2, reach: f32, approach: Option<Vec2>) {
        for part in &mut self.0[start..] {
            part.water = Some(Mooring { centre, reach, approach, blocked: false });
        }
    }
}

fn build(
    mut commands: Commands,
    field: Res<BattlefieldMap>,
    previous: Query<Entity, With<Landmark>>,
    mut meshes: ResMut<Assets<Mesh>>,
    mut materials: ResMut<Assets<StandardMaterial>>,
    mut images: ResMut<Assets<Image>>,
    mut finish: ResMut<crate::architecture::Joinery>,
) {
    for entity in &previous {
        commands.entity(entity).try_despawn();
    }
    let map = &field.document;
    let mut scene = Ensemble::default();
    match map.template_id.as_str() {
        "blackwood_pass" => uplands::gates(map, &field.rock_cells, &mut scene),
        "golden_basin_highlands" => uplands::headframes(map, &field.rock_cells, &mut scene),
        "grass_sea" => grass::rings(map, &field.water_areas, &mut scene),
        "twin_river_crossings" | "longwater_demesne" => ford::crossings(map, &mut scene),
        _ => return,
    }
    if scene.0.is_empty() {
        return;
    }
    // StandardMaterial is wrapped once by fog_scenery in PostUpdate.
    let material = finish
        .material
        .get_or_insert_with(|| materials.add(crate::architecture::surfaces::material(&mut images)));
    for Part {
        mesh,
        rest,
        motion,
        water,
    } in scene.0
    {
        let mut model = mesh.finish();
        crate::architecture::patina::bake(&mut model);
        let silhouette = water.as_ref().and_then(|spot| {
            let level = crate::battlefield::water_surface(map, spot.centre.x, spot.centre.y)?;
            Some(crate::battlefield::Berth::cast(map, &model, rest, level))
        });
        let mut entity = commands.spawn((
            Landmark,
            Mesh3d(meshes.add(model)),
            MeshMaterial3d(material.clone()),
            rest,
        ));
        if let Some(kind) = motion {
            entity.insert(Motion { rest, kind });
        }
        if let Some(m) = water {
            entity.insert(m);
        }
        if let Some(berth) = silhouette {
            entity.insert(berth);
        }
    }
}

fn plane(p: Vec2, y: f32) -> Vec3 {
    Vec3::new(p.x, y, p.y)
}

fn at(p: Vec2, y: f32, front: Vec2) -> Transform {
    Transform::from_translation(plane(p, y))
        .with_rotation(Quat::from_rotation_y(front.x.atan2(front.y)))
}

fn tile(map: &MapDocument, p: Vec2) -> Option<TerrainType> {
    let c = p.floor().as_ivec2();
    if c.min_element() < 0 || c.x >= map.width || c.y >= map.height {
        return None;
    }
    map.terrain.get((c.y * map.width + c.x) as usize).copied()
}
