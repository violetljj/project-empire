//! A small processional standard, not an overlay. Its socket follows the bearer's
//! back, while the cloth stays in the valley wind even when the unit turns.
//! The cut tells the company type; dye and a contrasting charge tell the seat.
use std::collections::HashMap;

use bevy::asset::RenderAssetUsages;
use bevy::mesh::{Indices, PrimitiveTopology};
use bevy::prelude::*;
use empire_client_core::BattlefieldMap;
use empire_contracts::generated::{RegimentArchetype as Kind, RegimentState as State};

use super::Cues;
use crate::fog::FogImage;
use crate::lab::TEAM_COLOURS;
use crate::life::{StreetMaterial, cloth_material};

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct Pattern {
    dye: usize,
    cut: Kind,
}

pub(super) struct Order {
    pattern: Pattern,
    pose: Transform,
}

pub(super) fn order(kind: Kind, colour: i32, at: Transform, rotation: Quat) -> Order {
    let mounted = matches!(kind, Kind::LightCavalry | Kind::HeavyCavalry);
    let socket = if mounted { Vec3::new(-0.105, 0.66, -0.13) } else { Vec3::new(-0.073, 0.29, -0.085) };
    let pose = Transform::from_translation(at.translation + at.rotation * socket).with_rotation(rotation);
    let pattern = Pattern { dye: colour.max(0) as usize % TEAM_COLOURS.len(), cut: kind };
    Order { pattern, pose }
}

/// Tilt the entire staff about its existing socket, not the cloth or the actor.
/// Remember the previous angle only long enough to keep a change of orders from
/// snapping the pole through the bearer. All timing is in simulation seconds.
pub(super) struct Signal {
    state: State,
    since: f32,
    from: Quat,
    pose: Quat,
}

impl Signal {
    pub(super) fn new(state: State, now: f32) -> Self {
        // Coming into sight is not a new impact.
        Self { state, since: now - 1., from: Quat::IDENTITY, pose: Quat::IDENTITY }
    }

    pub(super) fn raise(&mut self, state: State, forward: Vec2, now: f32) -> Quat {
        if self.state != state {
            self.state = state;
            self.from = self.pose;
            self.since = now;
        }
        let age = (now - self.since).max(0.);
        let lean = match state {
            State::Braced => forward * 0.072,
            State::Charging => -forward * 0.24,
            State::ChargeBlocked => {
                let kick = if age < 0.65 { (age * 17.).sin() * (-age * 6.).exp() } else { 0. };
                forward * (0.08 + kick * 0.72)
            }
            State::Wavering => {
                let sway = 0.24 * (age * 8.).sin() + 0.07 * (age * 13.).sin();
                forward.perp() * sway - forward * 0.18
            }
            // A disciplined withdrawal keeps the colours high. A rout lays the
            // pole over the runner's shoulder, visibly lower even in silhouette.
            State::Withdrawing => -forward * 0.095,
            State::Routing => -forward * 0.91 + forward.perp() * (0.12 * (age * 10.).sin()),
            _ => Vec2::ZERO,
        };
        let axis = Vec3::new(lean.x, 1., lean.y).normalize();
        let target = Quat::from_rotation_arc(Vec3::Y, axis);
        let duration = if state == State::ChargeBlocked { 0.085 } else { 0.2 };
        self.pose = if age >= duration {
            target
        } else {
            let t = age / duration;
            self.from.slerp(target, t * t * (3. - 2. * t))
        };
        self.pose
    }
}

#[derive(Component)]
pub(super) struct Standard {
    company: i32,
    pattern: Pattern,
}

/// Up to four silhouettes per dye. Handles and uniforms are shared by the whole army.
#[derive(Default)]
pub(super) struct Wardrobe {
    meshes: HashMap<(usize, u8), Handle<Mesh>>,
    material: Option<Handle<StreetMaterial>>,
}

pub(super) fn carry(
    mut commands: Commands,
    assets: Res<AssetServer>,
    field: Option<Res<BattlefieldMap>>,
    fog: Option<Res<FogImage>>,
    mut rack: Local<Wardrobe>,
    mut cues: ResMut<Cues>,
    mut existing: Query<(Entity, &Standard, &mut Transform)>,
) {
    let reset = field.as_ref().is_none_or(|m| m.is_changed()) || fog.as_ref().is_none_or(|f| f.is_changed());
    for (entity, flag, mut pose) in &mut existing {
        if !reset
            && let Some(order) = cues.standards.get(&flag.company)
            && flag.pattern == order.pattern
        {
            if *pose != order.pose {
                *pose = order.pose;
            }
            cues.standards.remove(&flag.company);
        } else {
            // Lost sight, new game, converted member or different company. No last-seen flag.
            commands.entity(entity).despawn();
        }
    }
    if reset {
        rack.material = None;
    }
    let (Some(field), Some(fog)) = (field, fog) else { return };
    let Wardrobe { meshes, material } = &mut *rack;
    for (company, Order { pattern, pose }) in cues.standards.drain() {
        let material = material.get_or_insert_with(|| assets.add(cloth_material(&field, &fog)));
        let mesh = meshes.entry((pattern.dye, pattern.cut as u8)).or_insert_with(|| assets.add(standard(pattern)));
        commands.spawn((Standard { company, pattern }, pose, Mesh3d(mesh.clone()), MeshMaterial3d(material.clone())));
    }
}

const HEIGHT: f32 = 1.46;
const GOLD: Vec3 = Vec3::new(0.86, 0.50, 0.12);
const SILK: Vec3 = Vec3::new(0.95, 0.86, 0.62);
const ASH: Vec3 = Vec3::new(0.23, 0.105, 0.034);

/// Dye-independent heraldry, distributed over a small grid in cloth coordinates.
/// Pale seats use dark stitching; cutting into the cloth instead of overlaying it
/// keeps the device attached through crests and troughs of the wave.
fn embroidery(dye: usize, x: usize, y: usize) -> bool {
    match dye {
        0 => x == 3 || y == 2,
        1 => x.abs_diff(3) == y.abs_diff(2),
        2 => x.abs_diff(3) + y.abs_diff(2) <= 1,
        3 => x == 2 || x == 4,
        4 => y == 1 || y == 3,
        5 => x + y == 5 || x + y == 6,
        6 => x.abs_diff(3) + y.abs_diff(2) == 2,
        _ => x.abs_diff(3) + 1 == y,
    }
}

fn standard(pattern: Pattern) -> Mesh {
    let mut positions = Vec::new();
    let mut normals = Vec::new();
    let mut colours = Vec::new();
    let mut motion = Vec::new();
    let mut indices = Vec::new();
    let phase = pattern.dye as f32 * 2.3 + pattern.cut as u8 as f32;
    let mut face = |[a, b, c, d]: [Vec3; 4], tint: Vec3, weights: [f32; 4]| {
        let i = positions.len() as u32;
        let normal = (b - a).cross(d - a).normalize();
        indices.extend([i, i + 1, i + 2, i, i + 2, i + 3]);
        positions.extend([a, b, c, d].map(|v| v.to_array()));
        normals.extend([normal.to_array(); 4]);
        colours.extend([tint.extend(1.).to_array(); 4]);
        motion.extend(weights.map(|u| [u, phase]));
    };
    // Tapered ash pole, gold socket rings and a faceted finial.
    let pole = |angle: usize, (r, y): (f32, f32)| {
        let (s, c) = (angle as f32 * std::f32::consts::FRAC_PI_3).sin_cos();
        Vec3::new(c * r, y, s * r)
    };
    let turned = [
        (0.021, 0.),
        (0.015, HEIGHT - 0.60),
        (0.025, HEIGHT - 0.56),
        (0.016, HEIGHT - 0.54),
        (0.016, HEIGHT),
        (0.042, HEIGHT + 0.038),
        (0.004, HEIGHT + 0.111),
    ];
    for (j, pair) in turned.windows(2).enumerate() {
        for i in 0..6 {
            let [a, b] = [pair[0], pair[1]];
            let tone = if j == 0 || j == 3 { ASH } else { GOLD };
            face([pole(i, a), pole(i, b), pole(i + 1, b), pole(i + 1, a)], tone, [0.; 4]);
        }
    }

    let cloth = |u: f32, v: f32| {
        let (x, drop) = match pattern.cut {
            Kind::Spear => (0.74 * u, 0.55 * v),
            Kind::Archer => (0.89 * u - u.powi(2) * v * 0.28, 0.50 * v),
            Kind::LightCavalry => (1.08 * u, 0.47 * (v + (0.5 - v) * 0.89 * u)),
            Kind::HeavyCavalry => (0.95 * u - u.powi(2) * 0.32 * (1. - (2. * v - 1.).abs()), 0.54 * v),
        };
        let fold = u * (u * 8.3 + v * 0.6).sin();
        Vec3::new(x, HEIGHT - 0.048 - drop - 0.09 * u, x * 0.09 + 0.034 * fold)
    };
    let [r, g, b, _] = TEAM_COLOURS[pattern.dye].to_linear().to_f32_array();
    let dye = Vec3::new(r, g, b) * 1.26 + SILK * 0.023;
    let badge = if matches!(pattern.dye, 3 | 4 | 7) { Vec3::new(0.045, 0.028, 0.018) } else { SILK };
    let rows = [0., 0.052, 0.208, 0.371, 0.531, 0.692, 0.847, 0.948, 1.];
    for i in 0..11 {
        let (u, w) = (i as f32 / 11., (i + 1) as f32 / 11.);
        for (j, pair) in rows.windows(2).enumerate() {
            let (a, b) = (pair[0], pair[1]);
            let tint = match (i, j) {
                (_, 0 | 7) => GOLD,
                (1..=5, 1..=5) if embroidery(pattern.dye, i, j - 1) => badge,
                _ => dye,
            };
            face([cloth(u, a), cloth(u, b), cloth(w, b), cloth(w, a)], tint, [u, u, w, w]);
        }
    }
    Mesh::new(PrimitiveTopology::TriangleList, RenderAssetUsages::RENDER_WORLD)
        .with_inserted_attribute(Mesh::ATTRIBUTE_UV_0, vec![[0., 0.]; positions.len()])
        .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, positions)
        .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, normals)
        .with_inserted_attribute(Mesh::ATTRIBUTE_UV_1, motion)
        .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, colours)
        .with_inserted_indices(Indices::U32(indices))
}

#[test]
fn colours_distinguish_discipline_and_breaking_without_replaying_a_hidden_collision() {
    let mut s = Signal::new(State::Withdrawing, 0.);
    let upright = s.raise(State::Withdrawing, Vec2::X, 0.5);
    assert!((upright * Vec3::Y).y > 0.98);
    assert!(s.raise(State::Routing, Vec2::X, 0.6).abs_diff_eq(upright, 1e-5));
    let low = s.raise(State::Routing, Vec2::X, 1.);
    assert!((low * Vec3::Y).y < 0.8 && (low * Vec3::Y).x < -0.6);
    assert_eq!(s.raise(State::Routing, Vec2::X, 1.), low);
    let mut surprise = Signal::new(State::ChargeBlocked, 5.);
    assert!((surprise.raise(State::ChargeBlocked, Vec2::X, 5.1) * Vec3::Y).x < 0.1);
    s.raise(State::ChargeBlocked, Vec2::X, 5.);
    assert!((s.raise(State::ChargeBlocked, Vec2::X, 5.1) * Vec3::Y).x > 0.3);
}

#[test]
fn all_four_cuts_keep_their_seams_wound_and_their_normals_finite() {
    for cut in [Kind::Spear, Kind::Archer, Kind::LightCavalry, Kind::HeavyCavalry] {
        let mesh = standard(Pattern { cut, dye: 1 });
        let positions = mesh.attribute(Mesh::ATTRIBUTE_POSITION).unwrap().as_float3().unwrap();
        let normals = mesh.attribute(Mesh::ATTRIBUTE_NORMAL).unwrap().as_float3().unwrap();
        assert!(normals.iter().all(|&n| Vec3::from(n).is_normalized()));
        for quad in positions.chunks_exact(4) {
            let [a, b, c, d] = [quad[0], quad[1], quad[2], quad[3]].map(Vec3::from);
            assert!((b - a).cross(c - a).dot((c - a).cross(d - a)) > 0.);
        }
    }
}
