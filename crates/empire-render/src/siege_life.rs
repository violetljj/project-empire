//! Mobile siege trains: real deck and vehicle positions, existing cultural
//! VATs for the mechanism, child meshes for the rigging and articulated crew.
//! A crew is scenery on its owning machine, never a second target or collider.
use crate::{actors::ActorMark, architecture::Kit, regiments::BattleReports, vat};
use bevy::{
    camera::primitives::{Frustum, Sphere},
    prelude::*,
};
use empire_client_core::{BattlefieldMap, GraphicsQuality};
use empire_contracts::generated::DesktopEntityActivity as Activity;
use std::collections::HashMap;
mod carriage;
mod crew;
mod drill;
mod powder;
mod stations;

pub(crate) fn install(app: &mut App) {
    app.add_systems(
        Update,
        (enrol, operate)
            .chain()
            .after(crate::feedback::sink_corpses),
    );
}

#[derive(Clone, Copy, Eq, PartialEq)]
enum Engine {
    Trebuchet,
    Gun,
    Organ,
    Thrower,
    Bolt,
    Ram,
}
impl Engine {
    fn recognize(key: &str) -> Option<Self> {
        Some(match key {
            "trebuchet" => Self::Trebuchet,
            "bombard_cannon" => Self::Gun,
            "organ_gun" => Self::Organ,
            "mangonel" => Self::Thrower,
            "springald" => Self::Bolt,
            "battering_ram" => Self::Ram,
            _ => return None,
        })
    }
    fn powder(self) -> bool {
        matches!(self, Self::Gun | Self::Organ)
    }
}

// Shared by the projectile and muzzle flash. Positions sampled at the
// existing .28 gun / .40 engine release keys, not the idle silhouette.
pub(crate) fn release_socket(key: &str, lane: f32) -> Option<Vec3> {
    Some(match Engine::recognize(key)? {
        Engine::Gun => GUN,
        Engine::Organ => ORGAN + Vec3::X * lane * 0.057,
        Engine::Bolt => Vec3::new(0., 0.502, 0.450),
        Engine::Trebuchet => Vec3::new(0., 1.233, -0.133),
        Engine::Thrower => Vec3::new(0., 0.803, -0.176),
        Engine::Ram => return None,
    })
}
const GUN: Vec3 = Vec3::new(0., 0.419, 0.489);
const ORGAN: Vec3 = Vec3::new(0., 0.419, 0.420);

#[derive(Clone, Copy, Hash, PartialEq, Eq)]
enum Part {
    Man(crew::Job, u8, bool),
    Windlass,
    Leg,
    Tray(bool),
    Quiver,
    Flare,
    Smoke,
}
#[derive(Clone, Copy)]
enum Slot {
    Master,
    Mate,
    Gear,
    Ammo,
    Left,
    Right,
    Fire,
    Vapour,
}
const SLOTS: usize = 8;

#[derive(Component)]
struct Rig {
    engine: Engine,
    clock: drill::Drill,
    children: [Option<Entity>; SLOTS],
}

fn enrol(
    mut commands: Commands,
    reports: Res<BattleReports>,
    added: Query<(Entity, &ActorMark, &Children), Added<ActorMark>>,
    parts: Query<&MeshMaterial3d<vat::VatMaterial>>,
    mut materials: ResMut<Assets<vat::VatMaterial>>,
) {
    let Some(sample) = reports.sample.as_ref() else {
        return;
    };
    let view = &sample.current;
    for (root, mark, children) in &added {
        if mark.unit
            && let Some(e) = drill::entity(view, mark.id)
            && let Some(key) = view.model_ids.get(e.model_index as usize)
            && let Some(engine) = Engine::recognize(key)
        {
            // Siege atlases use MASK even on the solid carriage. These are
            // closed, modelled parts (including spokes), not cutout planes.
            // Keep their authored PBR textures but send solid surfaces down
            // the opaque path in both colour and depth. Each VAT kind owns
            // its material, so this is a single edit per loaded bake.
            for &child in children {
                if let Ok(handle) = parts.get(child)
                    && let Some(material) = materials.get(&handle.0)
                    && matches!(material.base.alpha_mode, AlphaMode::Mask(_))
                    && let Some(mut material) = materials.get_mut(&handle.0)
                {
                    material.base.alpha_mode = AlphaMode::Opaque;
                }
            }
            commands.entity(root).insert(Rig {
                engine,
                clock: default(),
                children: [None; SLOTS],
            });
        }
    }
}

#[derive(Default)]
struct Locker {
    meshes: HashMap<Part, Handle<Mesh>>,
    wood: Option<Handle<StandardMaterial>>,
    smoke: Option<Handle<StandardMaterial>>,
    fire: Option<Handle<StandardMaterial>>,
    plume: Option<Handle<Image>>,
}
impl Locker {
    fn finish(&mut self, assets: &AssetServer, p: Part) -> Handle<StandardMaterial> {
        let (handle, opacity, light) = match p {
            Part::Flare => (&mut self.fire, 0.80, true),
            Part::Smoke => (&mut self.smoke, 0.41, false),
            _ => (&mut self.wood, 1., false),
        };
        handle
            .get_or_insert_with(|| {
                assets.add(StandardMaterial {
                    base_color: Color::srgba(1., 1., 1., opacity),
                    base_color_texture: (opacity < 1.).then(|| {
                        self.plume
                            .get_or_insert_with(|| assets.add(powder::plume()))
                            .clone()
                    }),
                    alpha_mode: if light {
                        AlphaMode::Add
                    } else if opacity < 1. {
                        AlphaMode::Blend
                    } else {
                        AlphaMode::Opaque
                    },
                    double_sided: true,
                    cull_mode: None,
                    unlit: opacity < 1.,
                    reflectance: 0.22,
                    perceptual_roughness: 0.82,
                    ..default()
                })
            })
            .clone()
    }
}

struct Layout([Option<(Part, Transform)>; SLOTS]);
impl Layout {
    fn put(&mut self, slot: Slot, part: Part, pose: Transform) {
        self.0[slot as usize] = Some((part, pose));
    }
}

#[derive(Component)]
struct Fitting;
type Props<'w, 's> =
    Query<'w, 's, (&'static mut Transform, &'static mut Mesh3d), (With<Fitting>, Without<Rig>)>;

impl Rig {
    fn apply(
        &mut self,
        root: Entity,
        layout: Layout,
        props: &mut Props,
        locker: &mut Locker,
        assets: &AssetServer,
        commands: &mut Commands,
    ) {
        for (child, entry) in self.children.iter_mut().zip(layout.0) {
            let Some((part, at)) = entry else {
                if let Some(id) = child.take() {
                    commands.entity(id).try_despawn();
                }
                continue;
            };
            let mesh = locker
                .meshes
                .entry(part)
                .or_insert_with(|| assets.add(carriage::build(part)))
                .clone();
            if let Some(id) = *child
                && let Ok((mut pose, mut model)) = props.get_mut(id)
            {
                pose.set_if_neq(at);
                if model.0 != mesh {
                    model.0 = mesh;
                }
                continue;
            }
            let material = locker.finish(assets, part);
            let mut item = commands.spawn((
                Fitting,
                ChildOf(root),
                Mesh3d(mesh),
                MeshMaterial3d(material),
                at,
            ));
            if matches!(part, Part::Smoke | Part::Flare) {
                item.insert(bevy::light::NotShadowCaster);
            }
            *child = Some(item.id());
        }
    }
}

// All shipped carriage VATs use idle/walk/run/attack/death in that order.
// The explicit phase form of a VAT tag bypasses wall time for wheel travel
// and for the brief, single release. Never overwrite a death clip.
fn mechanics(
    phase: Option<(u32, f32)>,
    children: &Children,
    poses: &mut Query<&mut vat::PoseClock>,
) {
    let Some((clip, phase)) = phase else { return };
    let mut cycle = vat::Footfalls::start(0);
    cycle.phase = phase.clamp(0., 0.999);
    for &child in children {
        let Ok(mut part) = poses.get_mut(child) else {
            continue;
        };
        let team = ((part.tag.value >> 3) & 7) as usize;
        let updated = cycle.tag(&vat::vat_tag(clip, team, 0.), 1.);
        if updated.value != part.tag.value {
            part.tag = updated;
        }
    }
}

type Trains<'w, 's> = Query<
    'w,
    's,
    (
        Entity,
        &'static mut Rig,
        Option<&'static ActorMark>,
        &'static Transform,
        &'static Children,
    ),
>;

fn operate(
    mut commands: Commands,
    (reports, field, assets): (
        Res<BattleReports>,
        Option<Res<BattlefieldMap>>,
        Res<AssetServer>,
    ),
    (quality, reduced): (Res<GraphicsQuality>, Res<crate::ReducedEffects>),
    cameras: Query<(&Frustum, &Camera, &Projection, &GlobalTransform), With<Camera3d>>,
    mut rigs: Trains,
    (mut poses, mut props): (Query<&mut vat::PoseClock>, Props),
    mut locker: Local<Locker>,
) {
    if rigs.is_empty() {
        return;
    }
    let (Some(sample), Some(field), Ok((frustum, cam, lens, eye))) =
        (reports.sample.as_ref(), field, cameras.single())
    else {
        return;
    };
    let density = match lens {
        Projection::Orthographic(o) => {
            cam.physical_viewport_size().unwrap_or_default().y as f32 / o.area.height().max(0.001)
        }
        _ => 0.,
    };
    let mut budget = match *quality {
        GraphicsQuality::High => 48,
        GraphicsQuality::Medium => 32,
        GraphicsQuality::Low => 18,
    };
    let view = &sample.current;
    for (root, mut rig, mark, at, children) in &mut rigs {
        let mut layout = Layout([None; SLOTS]);
        if let Some(e) = mark.and_then(|m| drill::entity(view, m.id))
            && e.activity != Activity::Death
            && e.hp_permille > 0
            && e.death_tick.is_none()
        {
            let engine = rig.engine;
            let previous = if reports.reloaded || field.is_changed() {
                rig.clock = default();
                view
            } else {
                &sample.previous
            };
            let beat = rig
                .clock
                .observe(engine, e, view, previous, sample.alpha, at);
            mechanics(beat.phase, children, &mut poses);
            if budget > 0
                && density >= 11.
                && view.player_view.as_ref().is_none_or(|seat| {
                    e.owner_id == seat.player_id
                        || (seat.is_visible(e.x.div_euclid(1000), e.y.div_euclid(1000))
                            && seat.is_visible(
                                at.translation.x.floor() as i32,
                                at.translation.z.floor() as i32,
                            ))
                })
                && frustum.intersects_sphere(
                    &Sphere {
                        center: at.translation.into(),
                        radius: 1.6,
                    },
                    true,
                )
            {
                layout.fit(
                    engine,
                    e.id,
                    &beat,
                    at,
                    &field,
                    (density, reduced.0, eye.rotation()),
                );
                budget -= 1;
            }
        }
        rig.apply(
            root,
            layout,
            &mut props,
            &mut locker,
            &assets,
            &mut commands,
        );
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn every_costume_and_machine_strip_is_finite() {
        use bevy::mesh::VertexAttributeValues;
        let mut parts = vec![
            Part::Leg,
            Part::Windlass,
            Part::Tray(false),
            Part::Tray(true),
            Part::Quiver,
            Part::Flare,
            Part::Smoke,
        ];
        use crew::Job::*;
        for job in [Stand, Walk, Haul, Wind, Swab, Light, Heave, Flinch] {
            for frame in [0, 5, 10, 15, 19] {
                parts.push(Part::Man(job, frame, frame % 2 == 0));
            }
        }
        for part in parts {
            let mesh = carriage::build(part);
            let Some(VertexAttributeValues::Float32x3(points)) =
                mesh.attribute(Mesh::ATTRIBUTE_POSITION)
            else {
                panic!("no geometry")
            };
            assert!(
                !points.is_empty()
                    && points
                        .iter()
                        .all(|v| v.iter().all(|c| c.is_finite() && c.abs() < 1.2))
            );
        }
    }
}
