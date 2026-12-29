//! Short world-space handoff at the actual stop. The outbound manifest is
//! a wax-sealed waybill, never a coin. Only an accepted payment can mint one.
use super::{BattleReports, Exchange, ResourceType};
use crate::{architecture::Kit, traffic::Cart};
use bevy::{light::NotShadowCaster, prelude::*};
use std::f32::consts::PI;

#[derive(Default)]
pub(in crate::traffic) struct Desk {
    shapes: [Option<Handle<Mesh>>; 5],
    bronze: Option<Handle<StandardMaterial>>,
    paper: Option<Handle<StandardMaterial>>,
    props: Vec<Entity>,
    porters: Vec<Entity>,
    tackle: super::tackle::Gear,
    barrows: std::collections::HashMap<(u8, usize), Handle<Mesh>>,
}

#[derive(Component)]
pub(in crate::traffic) struct Token;

const RIM: [f32; 3] = [1.0, 0.64, 0.096];
const PUNCH: [f32; 3] = [0.46, 0.18, 0.018];

fn stamp(which: usize) -> Mesh {
    let mut k = Kit::default();
    match which {
        0 => {
            // Folded parchment and knotted cord with a claret wax signet.
            k.boxed([0., 0., 0.], [0.204, 0.023, 0.15], [0.63, 0.43, 0.192]);
            k.boxed([0., 0.015, 0.], [0.20, 0.012, 0.143], [0.94, 0.78, 0.51]);
            k.boxed([0., 0.003, 0.], [0.025, 0.043, 0.152], [0.21, 0.082, 0.025]);
            k.drum(
                [0., 0.024, 0.],
                0.039,
                0.033,
                0.014,
                12,
                [0.65, 0.035, 0.012],
            );
            k.drum([0., 0.038, 0.], 0.017, 0.012, 0.004, 6, RIM);
        }
        1 => {
            k.drum([0., -0.012, 0.], 0.077, 0.082, 0.025, 16, RIM);
            for s in [-1., 1.] {
                k.drum([0., s * 0.013 - 0.002, 0.], 0.063, 0.063, 0.004, 16, PUNCH);
                k.drum([0., s * 0.016 - 0.002, 0.], 0.052, 0.052, 0.004, 16, RIM);
                k.drum([0., s * 0.019 - 0.002, 0.], 0.032, 0.031, 0.004, 4, PUNCH);
            }
        }
        2 => {
            for x in [-0.042, 0.042, 0.] {
                let h = if x == 0. { 0.032 } else { -0.034 };
                k.beam(
                    [x, h, -0.116],
                    [x, h, 0.116],
                    0.074,
                    0.071,
                    [0.43, 0.195, 0.062],
                );
            }
            for z in [-0.06, 0.06] {
                k.boxed([0., -0.011, z], [0.168, 0.15, 0.016], [0.127, 0.056, 0.021]);
            }
        }
        3 => {
            k.taper(
                [0., -0.064, 0.],
                [0.184, 0.128],
                [0.167, 0.114],
                0.076,
                [0.29, 0.32, 0.34],
            );
            k.taper(
                [0., 0.013, 0.],
                [0.146, 0.105],
                [0.114, 0.089],
                0.049,
                [0.67, 0.63, 0.57],
            );
        }
        _ => {
            k.drum(
                [0., -0.072, 0.],
                0.057,
                0.098,
                0.104,
                9,
                [0.41, 0.207, 0.064],
            );
            for i in 0..6 {
                let (s, c) = (i as f32 * PI / 3.).sin_cos();
                k.dome(
                    [s * 0.061, 0.031, c * 0.061],
                    0.036,
                    0.041,
                    7,
                    [0.72, 0.11, 0.024],
                );
            }
            k.dome([0., 0.04, 0.], 0.048, 0.051, 8, [0.84, 0.38, 0.016]);
        }
    }
    k.finish()
}

fn pass(hand: Exchange, which: usize, i: usize) -> Option<Transform> {
    let age = hand.age - i as f32 * 0.115 - if hand.paid { 0.102 } else { 0. };
    let t = age / if hand.paid { 0.575 } else { 0.37 };
    if !(0.0..1.).contains(&t) {
        return None;
    }
    let u = t * t * (3. - 2. * t);
    let coin = which == 1;
    let forward = (hand.market - hand.root.translation)
        .with_y(0.)
        .normalize_or(Vec3::Z);
    let side = forward.cross(Vec3::Y);
    let rise = t * (1. - t);
    let centre = hand.root.translation;
    let at = if hand.paid {
        // Three die strikes, not a shower proportional to treasury size.
        let start = centre + forward * 0.74 + Vec3::Y * 0.76;
        let end = centre + Vec3::Y * 1.29 + side * ((i as f32 - 1.) * 0.112);
        start.lerp(end, u) + Vec3::Y * (1.64 * rise)
    } else {
        let start = hand.root.transform_point(super::BED) + Vec3::Y * 0.29 + forward * 0.37;
        start.lerp(hand.bed, u) + Vec3::Y * (0.41 * rise)
    };
    let appear = (t * 8.).min((1. - t) * 6.).min(1.);
    let tilt = if coin {
        0.24 + t * 4.67
    } else {
        -0.14 + t * 0.42
    };
    let turn = Quat::from_rotation_y(0.75 + i as f32 * 0.39) * Quat::from_rotation_x(tilt);
    Some(
        Transform::from_translation(at)
            .with_rotation(turn)
            .with_scale(Vec3::splat(appear)),
    )
}

impl Desk {
    fn serve(
        &mut self,
        commands: &mut Commands,
        assets: &AssetServer,
        d: &super::apron::Dock,
        lift: Option<super::tackle::Lift>,
        index: usize,
    ) {
        let mesh = self
            .barrows
            .entry((d.style, d.key))
            .or_insert_with(|| assets.add(crate::street_life::barrow(d.key, d.style)))
            .clone();
        let finish = self.paper.get_or_insert_with(|| {
            assets.add(StandardMaterial {
                perceptual_roughness: 0.79,
                ..default()
            })
        });
        if let Some(lift) = lift {
            self.tackle.show(commands, assets, finish, lift);
        }
        let worker = (Mesh3d(mesh), MeshMaterial3d(finish.clone()), d.truck);
        if let Some(&entity) = self.porters.get(index) {
            commands.entity(entity).insert(worker);
        } else {
            self.porters.push(commands.spawn((Token, worker)).id());
        }
    }
    fn put(
        &mut self,
        commands: &mut Commands,
        assets: &AssetServer,
        at: Transform,
        which: usize,
        index: usize,
    ) {
        let mesh = self.shapes[which]
            .get_or_insert_with(|| assets.add(stamp(which)))
            .clone();
        let metal = which == 1;
        let slot = if metal {
            &mut self.bronze
        } else {
            &mut self.paper
        };
        let material = slot.get_or_insert_with(|| {
            assets.add(StandardMaterial {
                metallic: if metal { 0.51 } else { 0. },
                perceptual_roughness: if metal { 0.28 } else { 0.79 },
                emissive: if metal {
                    LinearRgba::rgb(0.82, 0.34, 0.034)
                } else {
                    LinearRgba::BLACK
                },
                ..default()
            })
        });
        let prop = (Mesh3d(mesh), MeshMaterial3d(material.clone()), at);
        if let Some(&entity) = self.props.get(index) {
            commands.entity(entity).insert(prop);
        } else {
            self.props
                .push(commands.spawn((Token, prop, NotShadowCaster)).id());
        }
    }
}

pub(in crate::traffic) fn exchange(
    mut commands: Commands,
    mut desk: Local<Desk>,
    reports: Res<BattleReports>,
    reduced: Res<crate::ReducedEffects>,
    assets: Res<AssetServer>,
    carts: Query<&Cart>,
    camera: Query<(&Camera, &GlobalTransform), With<Camera3d>>,
) {
    let mut live = 0;
    let mut crew = 0;
    if !reduced.0
        && !reports.reloaded
        && let Some(sample) = &reports.sample
        && let Some(seat) = sample.current.player_view.as_ref()
        && let Ok((camera, view)) = camera.single()
    {
        let now = super::clock(sample) / empire_contracts::generated::SIM_TPS as f32;
        for cart in &carts {
            if let Some(d) = &cart.docket.dock {
                let lift = super::tackle::Lift::pose(d, now)
                    .filter(|l| l.visible(|p| seat.is_visible(p.x, p.y)));
                desk.serve(&mut commands, &assets, d, lift, crew);
                crew += 1;
            }
            let Some(hand) = cart.docket.hand else {
                continue;
            };
            let which = if !hand.paid {
                0
            } else {
                match hand.resource {
                    ResourceType::Gold => 1,
                    ResourceType::Wood => 2,
                    ResourceType::Stone => 3,
                    ResourceType::Food => 4,
                }
            };
            for i in 0..if which == 1 { 3 } else { 1 } {
                let Some(at) = pass(hand, which, i) else {
                    continue;
                };
                let cell = at.translation.xz().floor().as_ivec2();
                if seat.is_visible(cell.x, cell.y)
                    && camera.world_to_viewport(view, at.translation).is_ok()
                {
                    desk.put(&mut commands, &assets, at, which, live);
                    live += 1;
                }
            }
        }
    }
    desk.tackle.prune(&mut commands);
    for entity in desk.porters.drain(crew..) {
        commands.entity(entity).try_despawn();
    }
    for entity in desk.props.drain(live..) {
        commands.entity(entity).try_despawn();
    }
}
