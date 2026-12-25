//! Public landmarks: banks, actual deck edges and the rock ribbon are the
//! only survey inputs. No actors from an initial placement list, no extra
//! simulation entities and, importantly, no lintel laid across a travel lane.
use crate::{afloat::Hull, architecture::Kit, regiments::BattleReports};
use bevy::prelude::*;
use empire_client_core::BattlefieldMap;
use empire_contracts::{
    generated::SIM_TPS,
    map::{MapDocument, TerrainType},
};

mod carving;
mod ford;
mod grass;
mod palace;
#[cfg(test)]
mod tests;
mod uplands;

pub(crate) fn install(app: &mut App) {
    if crate::scene() == crate::Scene::Battlefield {
        app.add_systems(
            Update,
            (
                build.run_if(resource_exists_and_changed::<BattlefieldMap>),
                breathe,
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
}

fn yield_water(
    ships: Query<(&Hull, &Transform, &InheritedVisibility)>,
    mut props: Query<(&Mooring, &mut Visibility)>,
) {
    for (spot, mut shown) in &mut props {
        let busy = ships.iter().any(|(hull, position, visible)| {
            visible.get()
                && spot.centre.distance_squared(position.translation.xz())
                    < (hull.half_length.max(hull.half_beam) + spot.reach).powi(2)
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
    fn protect_water(&mut self, start: usize, centre: Vec2, reach: f32) {
        for part in &mut self.0[start..] {
            part.water = Some(Mooring { centre, reach });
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
        let mut entity = commands.spawn((
            Landmark,
            Mesh3d(meshes.add({
                let mut model = mesh.finish();
                crate::architecture::patina::bake(&mut model);
                model
            })),
            MeshMaterial3d(material.clone()),
            rest,
        ));
        if let Some(kind) = motion {
            entity.insert(Motion { rest, kind });
        }
        if let Some(m) = water {
            entity.insert(m);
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
