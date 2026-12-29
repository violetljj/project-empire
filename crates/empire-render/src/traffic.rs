//! Freight is part of the actor, not a second simulation. Only actors actually
//! carrying a resource wear a load. Cart movement comes from interpolated distance,
//! not wall time: a halted or unloaded caravan cannot keep rattling down the road.
use crate::actors::ActorMark;
use crate::architecture::Kit;
use bevy::mesh::MeshTag;
use bevy::prelude::*;
use bevy::world_serialization::WorldAssetRoot;
use empire_contracts::generated::{DesktopEntityActivity, ResourceType};
use std::f32::consts::TAU;

mod dust;
mod passing;
mod steering;
mod trade;
pub(crate) use trade::install;
pub(super) use dust::road_dust;

#[derive(Component)]
pub(super) struct BundleMotion;

pub(crate) mod packs;

#[derive(Clone, Copy, PartialEq)]
pub(super) struct Cargo {
    pub resource: ResourceType,
    pub tier: Option<usize>,
}

impl Cargo {
    pub(super) fn visible(e: &empire_host::runner::EntityView, fitted: bool) -> Option<Self> {
        if fitted && e.activity == DesktopEntityActivity::Death {
            return None;
        }
        Some(Self {
            resource: e.carrying?,
            tier: fitted.then_some(match e.load_percent { 0..=33 => 0, 34..=66 => 1, _ => 2 }),
        })
    }
}

pub(super) struct Loads([Handle<Mesh>; 4], [[Handle<Mesh>; 4]; 3]);

const ROPE: [f32; 3] = [0.42, 0.275, 0.115];
const LASH: [f32; 3] = [0.108, 0.061, 0.030];

impl Loads {
    pub(super) fn new(meshes: &mut Assets<Mesh>) -> Self {
        Self(
            [firewood(), creel(), ore(), blocks()].map(|kit| meshes.add(kit.finish())),
            [0.30, 0.65, 1.0].map(|fill| packs::meshes(fill).map(|kit| meshes.add(kit.finish()))),
        )
    }
    pub(super) fn mesh(&self, load: Cargo) -> Handle<Mesh> {
        let set = load.tier.map_or(&self.0, |tier| &self.1[tier]);
        set[match load.resource {
            ResourceType::Wood => 0,
            ResourceType::Food => 1,
            ResourceType::Gold => 2,
            ResourceType::Stone => 3,
        }]
        .clone()
    }
}

// Three logs of slightly different lengths, pale cut ends, two lashings.
fn firewood() -> Kit {
    let mut kit = Kit::default();
    for (x, y, length) in [(0.116, 0.616, 0.363), (0.18, 0.616, 0.416), (0.148, 0.668, 0.331)] {
        let slice = |i: usize, z: f32| {
            let (s, c) = (TAU * i as f32 / 7.0).sin_cos();
            [x + 0.032 * c, y + 0.032 * s, z]
        };
        let (a, b) = (-length * 0.56, length * 0.44);
        for i in 0..7 {
            let bark = if i % 2 == 0 { [0.13, 0.066, 0.028] } else { [0.083, 0.044, 0.022] };
            kit.face(&[slice(i, a), slice(i + 1, a), slice(i + 1, b), slice(i, b)], bark);
        }
        for z in [a, b] {
            kit.face(&(0..7).map(|i| slice(i, z)).collect::<Vec<_>>(), [0.45, 0.274, 0.13]);
        }
    }
    for z in [-0.12, 0.071] {
        for ((x, y), (u, v)) in
            [((0.073, 0.584), (0.223, 0.584)), ((0.223, 0.584), (0.148, 0.725)), ((0.148, 0.725), (0.073, 0.584))]
        {
            kit.beam([x, y, z], [u, v, z], 0.009, 0.016, ROPE);
        }
    }
    kit
}

fn creel() -> Kit {
    let mut kit = Kit::default();
    kit.drum([0.178, 0.334, 0.026], 0.054, 0.089, 0.103, 10, [0.244, 0.134, 0.045]);
    for (y, r) in [(0.338, 0.058), (0.383, 0.075), (0.43, 0.092)] {
        kit.drum([0.178, y, 0.026], r, r, 0.01, 10, ROPE);
    }
    for i in 0..7 {
        let (s, c) = (i as f32 * TAU / 7.).sin_cos();
        let fruit = if i % 2 == 0 { [0.368, 0.037, 0.022] } else { [0.621, 0.17, 0.023] };
        kit.dome([0.178 + 0.052 * c, 0.437, 0.026 + 0.052 * s], 0.026, 0.028, 6, fruit);
    }
    kit.dome([0.178, 0.436, 0.024], 0.036, 0.041, 6, [0.145, 0.20, 0.042]);
    for z in [-0.052, 0.104] {
        kit.beam([0.178, 0.434, z], [0.166, 0.549, 0.026], 0.011, 0.012, LASH);
    }
    kit
}

fn ore() -> Kit {
    let mut kit = Kit::default();
    let flax = [0.25, 0.163, 0.085];
    kit.drum([0., 0.403, -0.136], 0.056, 0.099, 0.072, 9, flax);
    kit.drum([0., 0.475, -0.136], 0.099, 0.059, 0.117, 9, flax);
    kit.drum([0., 0.584, -0.136], 0.065, 0.066, 0.017, 9, LASH);
    kit.drum([0., 0.601, -0.136], 0.059, 0.074, 0.028, 9, ROPE);
    for side in [-1., 1.] {
        kit.beam([side * 0.055, 0.461, -0.191], [side * 0.1, 0.633, 0.033], 0.019, 0.014, LASH);
        kit.drum([side * 0.025, 0.629, -0.138], 0.031, 0.018, 0.024 + 0.009 * side, 5, [0.622, 0.333, 0.053]);
    }
    kit
}

fn blocks() -> Kit {
    let mut kit = Kit::default();
    kit.boxed([0.131, 0.621, -0.042], [0.17, 0.02, 0.232], LASH);
    for (y, w, c) in [(0.631, 0.16, [0.225, 0.209, 0.187]), (0.691, 0.131, [0.327, 0.31, 0.29])] {
        kit.taper([0.13, y, -0.042], [w, 0.20], [w - 0.018, 0.173], 0.058, c);
    }
    for z in [-0.097, 0.018] {
        kit.boxed([0.13, 0.685, z], [0.166, 0.137, 0.018], ROPE);
    }
    kit
}

// One swing and two heel strikes per cycle. Baskets lag the hip, a shoulder
// load is stiffer. Ease across work / gait changes, even at a loop boundary.
pub(super) fn balance(pose: &mut Transform, load: ResourceType, activity: DesktopEntityActivity, phase: f32, dt: f32, response: crate::vat::Response) {
    let t = phase * TAU;
    let (sway, bounce, nod) = match activity {
        DesktopEntityActivity::Move => (0.022 * t.sin(), 0.013 - 0.016 * (2. * t).cos(), 0.053 * (t - 0.38).cos()),
        DesktopEntityActivity::Gather | DesktopEntityActivity::Build => {
            (0.009 * t.sin(), -0.022 * (1. - t.cos()), 0.072 * (1. - t.cos()))
        }
        _ => (0.004 * t.sin(), 0.004 * t.cos(), 0.008 * t.sin()),
    };
    let give = match load {
        ResourceType::Food => 1.42,
        ResourceType::Wood => 0.87,
        _ => 0.62,
    };
    if dt <= 0. {
        return;
    }
    // Pivot about the strap, not the origin between the worker's boots.
    // Match the upper-body pivot and sole correction in vat/pose.wesl.
    let strap = match load {
        ResourceType::Food => Vec3::new(0.166, 0.549, 0.026),
        ResourceType::Gold => Vec3::new(0., 0.54, -0.085),
        _ => Vec3::new(0.132, 0.62, -0.032),
    };
    let hip = Vec3::new(0., 0.31, -0.015);
    let body = Quat::from_scaled_axis(Vec3::new(response.pitch, response.shoulder, response.shoulder * 0.34));
    let step = Vec3::new(response.offset.x, -response.sink, response.offset.y);
    let shift = Vec3::new(sway * give, bounce, nod * 0.38);
    let cargo = Quat::from_euler(EulerRot::YXZ, sway * 2., nod * give, -sway * give);
    let ease = 1. - (-31. * dt).exp();
    pose.rotation = pose.rotation.slerp(body * cargo, ease);
    pose.translation = hip + step + body * (strap - hip + shift) - pose.rotation * strap;
}

#[test]
fn the_basket_stays_on_its_strap_even_during_a_reversal_and_pause() {
    let mut pose = Transform::default();
    let strap = Vec3::new(0.166, 0.549, 0.026);
    let hip = Vec3::new(0., 0.31, -0.015);
    let response = crate::vat::Response {
        shoulder: 0.36,
        pitch: 0.15,
        sink: 0.025,
        offset: Vec2::new(-0.03, 0.025),
        ..default()
    };
    let body = Quat::from_scaled_axis(Vec3::new(0.15, 0.36, 0.36 * 0.34));
    let expected = hip + Vec3::new(-0.03, -0.025, 0.025) + body * (strap - hip);
    balance(&mut pose, ResourceType::Food, DesktopEntityActivity::Idle, 0., 0.033, response);
    assert!(pose.transform_point(strap).distance(expected) < 0.005);
    let paused = pose;
    balance(&mut pose, ResourceType::Food, DesktopEntityActivity::Move, 0.5, 0., default());
    assert_eq!(pose, paused);
}

#[derive(Component)]
pub(super) struct Cart {
    last: Vec3,
    phase: f32,
    moving: f32,
    trail: dust::Trail,
    steering: steering::Steering,
    docket: trade::Docket,
}

impl Cart {
    pub(super) fn new(at: Vec3, id: u32) -> Self {
        Self { last: at, phase: (id % 31) as f32 * 0.47, moving: 0., trail: default(), steering: default(), docket: default() }
    }
}

type Parts<'w, 's> = Query<'w, 's, (
    &'static mut Transform,
    Option<&'static crate::vat::RunningGear>,
    Option<&'static mut crate::vat::PoseClock>,
    &'static mut Visibility,
), (Or<(With<MeshTag>, With<WorldAssetRoot>)>, Without<Cart>)>;

#[derive(Default)]
pub(super) struct Roadside {
    occupied: std::collections::HashSet<u32>,
    road: passing::Road,
}

pub(super) fn travel(
    (time, playback): (Res<Time>, Res<crate::vat::Playback>),
    reduced: Res<crate::ReducedEffects>,
    reports: Res<crate::regiments::BattleReports>,
    mut carts: Query<(&Transform, &Children, &mut Cart, &ActorMark)>,
    mut parts: Parts,
    (field, street): (Option<Res<empire_client_core::BattlefieldMap>>, Option<Res<crate::street_life::Street>>),
    mut roadside: Local<Roadside>,
) {
    let dt = (time.delta_secs() * playback.rate()).max(0.0001);
    let Roadside { occupied, road } = &mut *roadside;
    let view = reports.sample.as_ref().map(|s| s.current.as_ref());
    occupied.clear();
    occupied.extend(carts.iter().filter_map(|(_, _, c, _)| c.docket.reserved()));
    road.gather(view, carts.iter().filter(|(_, _, _, mark)| mark.hp > 0)
        .map(|(root, _, c, mark)| passing::Wagon::observe(mark.id, root, &c.steering)));
    let mut berths = trade::Berths {
        occupied,
        watch: crate::street_life::Reception::new(&reports, street.as_deref()),
        field: field.as_deref(),
    };
    for (root, children, mut cart, mark) in &mut carts {
        let at = root.translation;
        let delta = at - cart.last;
        cart.last = at;
        let moved = if playback.paused() {
            0.
        } else {
            delta.xz().length()
        };
        let reset = reports.reloaded || moved > 0.5;
        let open = !reset
            && !reduced.0
            && children.into_iter().any(|&child| {
                parts.get(child).is_ok_and(|(_, gear, ..)| {
                    matches!(gear, Some(crate::vat::RunningGear::Freight(_, c)) if *c >= 0.99)
                })
            });
        cart.docket
            .observe(&reports, mark, root, open.then_some(&mut berths));
        let room = cart.docket.room();
        let turn_dt = if playback.paused() || mark.hp <= 0 { 0. } else { dt };
        let here = passing::Wagon::observe(mark.id, root, &cart.steering);
        let space = road.yield_to(here, field.as_deref(), view);
        let stroke = cart.steering.step(root, delta, turn_dt, reset, room, space);
        cart.docket.follow(&stroke.shown);
        if let Some(sample) = &reports.sample {
            trace!(target: "empire_client::render::haul",
                "drawbar {} {} {} {} {} {} {} {} {} {} {} {} {} {}",
                mark.id, trade::clock(sample), turn_dt, root.scale.x,
                at.x, at.z, (root.rotation * Vec3::Z).x, (root.rotation * Vec3::Z).z,
                stroke.shown.translation.x, stroke.shown.translation.z,
                (stroke.shown.rotation * Vec3::Z).x, (stroke.shown.rotation * Vec3::Z).z,
                room, reset);
        }
        if reset {
            cart.trail = default();
            cart.moving = 0.;
        } else if !playback.paused() {
            cart.moving += ((moved / dt).min(1.) - cart.moving) * (1. - (-8. * dt).exp());
            cart.phase = (cart.phase + moved * 7.9) % TAU;
            if moved > 0.0001 {
                cart.trail.advance(at, delta, moved, playback.elapsed(time.elapsed()).as_secs_f32());
            }
        }
        let (s, c) = cart.phase.sin_cos();
        let strength = cart.moving;
        for &child in children {
            let Ok((mut body, gear, pose, mut visible)) = parts.get_mut(child) else { continue };
            let mut at = Transform::from_xyz(0., 0.008 * strength * (1. + s), 0.)
                .with_rotation(Quat::from_euler(EulerRot::XZY, 0.012 * c * strength, 0.014 * s * strength, 0.));
            if let Some(&gear) = gear {
                if let Some(mut pose) = pose {
                    let (start, end) = stroke.track(gear);
                    trade::roll(&mut pose.tag, gear, start, end);
                }
                if let crate::vat::RunningGear::Freight(_, clearance) = gear {
                    let settle = if reduced.0 { 0. } else { clearance };
                    visible.set_if_neq(cart.docket.fit(&mut at, settle));
                }
                stroke.apply(&mut at);
            }
            body.set_if_neq(at);
        }
    }
}
