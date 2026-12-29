//! A small processional standard, not an overlay. Its socket follows the bearer's
//! back, while the cloth stays in the valley wind even when the unit turns.
//! The cut tells the company type; dye and a contrasting charge tell the seat.
use std::collections::HashMap;

use bevy::asset::RenderAssetUsages;
use bevy::mesh::{Indices, PrimitiveTopology};
use bevy::prelude::*;
use empire_client_core::{BattlefieldMap, PlayerSettings};
use empire_contracts::generated::{RegimentArchetype as Kind, RegimentState as State};

use super::Cues;
use crate::fog::FogImage;
use crate::lab::TEAM_COLOURS;
use crate::life::{StreetMaterial, cloth_material};

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct Pattern {
    dye: usize,
    emblem: u8,
    cut: Kind,
    bold: bool,
}

pub(super) struct Order {
    pattern: Pattern,
    pose: Transform,
}

// Keep the tactical-size signal at normal zoom. In close-up the same fly
// otherwise spans an entire torso. Raise the foot from belt to shoulder
// as the staff shortens so the lower hem still clears the helmet.
pub(super) fn scale(span: f32) -> f32 {
    let t = ((span - 5.) / 10.).clamp(0., 1.);
    0.60 + 0.40 * (t * t * (3. - 2. * t))
}

pub(super) fn order(kind: Kind, owner: i32, colour: i32, at: Transform, rotation: Quat, scale: f32) -> Order {
    let mounted = matches!(kind, Kind::LightCavalry | Kind::HeavyCavalry);
    let socket = if mounted { Vec3::new(-0.105, 0.66, -0.13) } else { Vec3::new(-0.073, 0.29, -0.085) };
    let foot = socket + Vec3::Y * ((1. - scale) * 0.50);
    let pose = Transform::from_translation(at.translation + at.rotation * foot)
        .with_rotation(rotation)
        .with_scale(Vec3::splat(scale));
    let pattern = Pattern {
        dye: colour.max(0) as usize % TEAM_COLOURS.len(),
        emblem: owner.rem_euclid(8) as u8,
        cut: kind,
        bold: false,
    };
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

/// Up to four cuts per seat. Handles and uniforms are shared by the whole army.
#[derive(Default)]
pub(super) struct Wardrobe {
    meshes: HashMap<(usize, u8, u8, bool), Handle<Mesh>>,
    material: Option<Handle<StreetMaterial>>,
}

pub(super) fn carry(
    mut commands: Commands,
    assets: Res<AssetServer>,
    (field, settings): (Option<Res<BattlefieldMap>>, Option<Res<PlayerSettings>>),
    fog: Option<Res<FogImage>>,
    mut rack: Local<Wardrobe>,
    mut cues: ResMut<Cues>,
    mut existing: Query<(Entity, &Standard, &mut Transform)>,
) {
    if settings.is_some_and(|s| s.high_contrast) {
        for order in cues.standards.values_mut() {
            order.pattern.bold = true;
        }
    }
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
        let mesh = meshes
            .entry((pattern.dye, pattern.emblem, pattern.cut as u8, pattern.bold))
            .or_insert_with(|| assets.add(standard(pattern)));
        commands.spawn((Standard { company, pattern }, pose, Mesh3d(mesh.clone()), MeshMaterial3d(material.clone())));
    }
}

const HEIGHT: f32 = 1.46;
const GOLD: Vec3 = Vec3::new(0.86, 0.50, 0.12);
const SILK: Vec3 = Vec3::new(0.95, 0.86, 0.62);
const ASH: Vec3 = Vec3::new(0.121, 0.062, 0.029);

/// Positive inside the heraldic device. Distances travel with the silk
/// to give a filtered edge rather than painting each quad a flat colour.
/// The centre of the pierced device is an actual vertex in both cuts.
fn stitched_edge(seat: u8, p: Vec2, radius: usize) -> f32 {
    let a = p.abs();
    let r = radius as f32;
    let edge = match seat % 4 {
        0 => (r * r + 1.43).sqrt() - p.length(),
        1 => ((p.y + r + 0.5 - 2. * a.x) * 0.4472).min(r + 0.48 - p.y),
        2 => r + 0.48 - a.max_element(),
        _ => (r + 0.48 - a.x - a.y) * std::f32::consts::FRAC_1_SQRT_2,
    };
    if seat < 4 { edge } else { edge.min((a.x + a.y - r + 1.31) * std::f32::consts::FRAC_1_SQRT_2) }
}

#[cfg(test)]
fn embroidery(seat: u8, x: usize, y: usize, r: usize) -> bool {
    stitched_edge(seat, Vec2::new(x as f32, y as f32) - Vec2::splat(r as f32), r) > 0.
}

#[test]
fn eight_heraldic_devices_remain_different_without_the_dye() {
    for r in 2..=3 {
        let mut badges = std::collections::BTreeSet::new();
        for seat in 0..8 {
            let mut stencil = 0u64;
            for y in 0..=2 * r {
                for x in 0..=2 * r {
                    stencil = (stencil << 1) | u64::from(embroidery(seat, x, y, r));
                }
            }
            assert!(badges.insert(stencil));
        }
    }
}

fn standard(pattern: Pattern) -> Mesh {
    let mut positions = Vec::new();
    let mut normals = Vec::new();
    let mut colours = Vec::new();
    let mut motion = Vec::new();
    let mut indices = Vec::new();
    let phase = pattern.dye as f32 * 2.3 + pattern.cut as u8 as f32;
    let mut uv = Vec::new();
    let mut vertex = |p: Vec3, n: Vec3, tint: Vec3, w: f32, coords: [f32; 2]| {
        let i = positions.len() as u32;
        positions.push(p.to_array());
        normals.push(n.to_array());
        colours.push(tint.extend(1.).to_array());
        motion.push([w, phase]);
        uv.push(coords);
        i
    };
    // The fine stave fits the original socket and silhouette. Its lacquer
    // and bronze collars have continuous lathe normals around the seam.
    const SIDES: usize = 8;
    let radial = |i: usize| {
        let (s, c) = ((i % SIDES) as f32 * std::f32::consts::TAU / SIDES as f32).sin_cos();
        Vec3::new(c, 0., s)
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
        let [(r, a), (s, b)] = [pair[0], pair[1]];
        let roll = Vec2::new(b - a, r - s).normalize();
        let finish = if matches!(j, 0 | 3) { [2., 0.83] } else { [2.69, 0.39] };
        let metal = if j == 4 { 0.48 } else { 0.86 };
        let tone = match j {
            0 => ASH * 0.78,
            3 => ASH,
            _ => GOLD * metal,
        };
        let ring: [_; SIDES] = std::array::from_fn(|i| {
            let ray = radial(i);
            let n = ray * roll.x + Vec3::Y * roll.y;
            [
                vertex(ray * r + Vec3::Y * a, n, tone, 0., finish),
                vertex(ray * s + Vec3::Y * b, n, tone, 0., finish),
            ]
        });
        for i in 0..SIDES {
            let [a, b] = ring[i];
            let [d, c] = ring[(i + 1) % SIDES];
            indices.extend([a, b, c, a, c, d]);
        }
    }

    let cloth = |u: f32, v: f32| {
        let (x, drop) = match pattern.cut {
            Kind::Spear => (0.74 * u, 0.55 * v),
            Kind::Archer => (0.89 * u - u.powi(2) * v * 0.28, 0.50 * v),
            Kind::LightCavalry => (1.08 * u, 0.47 * (v + (0.5 - v) * 0.89 * u)),
            Kind::HeavyCavalry => (0.95 * u - u.powi(2) * 0.32 * (1. - (2. * v - 1.).abs()), 0.54 * v),
        };
        let (x, drop) = if pattern.bold { (1.18 * x, 1.18 * drop) } else { (x, drop) };
        let fold = u * (u * 8.3 + v * 0.6).sin();
        // The old fly hung towards the camera, across the opposing head
        // and spear point. Trim the sail along the valley instead of lifting
        // its pole. Keep x - z (screen width) and the wind weights intact.
        Vec3::new(0.58 * x, HEIGHT - 0.048 - drop - 0.09 * u, -0.33 * x + 0.034 * fold)
    };
    let [r, g, b, _] = TEAM_COLOURS[pattern.dye].to_linear().to_f32_array();
    let dye = Vec3::new(r, g, b) * 1.16 + SILK * 0.009;
    let dark_ink = !pattern.bold && matches!(pattern.dye, 3 | 4 | 7);
    let (rows, columns, radius, centre): (&[f32], usize, usize, f32) = if pattern.bold {
        (&[0., 0.045, 0.115, 0.219, 0.324, 0.422, 0.5, 0.578, 0.676, 0.781, 0.885, 0.955, 1.], 14, 3, 4.)
    } else {
        (&[0., 0.052, 0.186, 0.343, 0.5, 0.657, 0.814, 0.948, 1.], 11, 2, 3.)
    };
    let normal = |u: f32, v: f32| {
        let across = cloth(u + 0.002, v) - cloth(u - 0.002, v);
        let down = cloth(u, v + 0.002) - cloth(u, v - 0.002);
        down.cross(across).normalize_or(Vec3::Z)
    };
    let stitch = |u: f32, v: f32| {
        let p = Vec2::new(u * columns as f32 - centre, (v - 0.5) * if pattern.bold { 9.6 } else { 6.4 });
        let edge = stitched_edge(pattern.emblem, p, radius).clamp(-1.48, 1.48);
        [(if dark_ink { 12. } else { 6. }) + edge, 4. + v]
    };
    // Share a vertex on both sides of a fold. Only true dye boundaries
    // need two copies; winding, motion weights and crest distances agree.
    let mut strip = |left: usize, right: usize, ys: &[f32], tint: Vec3| {
        let stride = (right - left + 1) as u32;
        for (j, &v) in ys.iter().enumerate() {
            for i in left..=right {
                let u = i as f32 / columns as f32;
                let c = vertex(cloth(u, v), normal(u, v), tint, u, stitch(u, v));
                if j > 0 && i > left {
                    let (a, b, d) = (c - stride - 1, c - 1, c - stride);
                    indices.extend([a, b, c, a, c, d]);
                }
            }
        }
    };
    let field = &rows[1..rows.len() - 1];
    strip(0, columns, &rows[..2], GOLD);
    if pattern.bold {
        strip(0, 9, field, Vec3::new(0.018, 0.014, 0.01));
    }
    strip(if pattern.bold { 9 } else { 0 }, columns - 1, field, dye);
    strip(columns - 1, columns, field, dye * 0.53);
    strip(0, columns, &rows[rows.len() - 2..], GOLD);
    Mesh::new(PrimitiveTopology::TriangleList, RenderAssetUsages::RENDER_WORLD)
        .with_inserted_attribute(Mesh::ATTRIBUTE_UV_0, uv)
        .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, positions)
        .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, normals)
        .with_inserted_attribute(Mesh::ATTRIBUTE_UV_1, motion)
        .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, colours)
        .with_inserted_indices(Indices::U32(indices))
}

#[test]
fn close_flags_fit_the_shoulder_without_shrinking_tactical_signals() {
    assert_eq!(scale(18.), 1.);
    assert!(scale(6.) < scale(10.) && scale(10.) < scale(14.));
    for (kind, head) in [(Kind::HeavyCavalry, 1.23), (Kind::Spear, 0.90)] {
        let pose = order(kind, 0, 0, Transform::IDENTITY, Quat::IDENTITY, scale(3.)).pose;
        let hem = pose.transform_point(Vec3::Y * (HEIGHT - 0.69)).y;
        assert!(hem > head && hem < head + 0.2);
    }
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
fn the_fly_hangs_clear_of_the_contact_lane_at_rest() {
    use bevy::mesh::VertexAttributeValues;

    // Screen-space tiles above the pole socket at the regular play angle.
    // This checks the sewn cut. Wind and a deliberate rout tilt are dynamic.
    let up = Transform::from_translation(crate::look::CAMERA_OFFSET).looking_at(Vec3::ZERO, Vec3::Y).up().as_vec3();
    for cut in [Kind::Spear, Kind::Archer, Kind::LightCavalry, Kind::HeavyCavalry] {
        for bold in [false, true] {
            let mesh = standard(Pattern { cut, dye: 1, emblem: 1, bold });
            let positions = mesh.attribute(Mesh::ATTRIBUTE_POSITION).unwrap().as_float3().unwrap();
            let Some(VertexAttributeValues::Float32x2(motion)) = mesh.attribute(Mesh::ATTRIBUTE_UV_1) else {
                panic!("a standard must retain its wind weights");
            };
            let bottom = positions
                .iter()
                .zip(motion)
                .filter(|(_, weight)| weight[0] > 0.)
                .map(|(p, _)| up.dot(Vec3::from(*p)))
                .reduce(f32::min)
                .expect("a flag must have a free edge");
            assert!(bottom >= if bold { 0.42 } else { 0.52 }, "{cut:?} {bold}: {bottom}");
        }
    }
}

#[test]
fn all_four_cuts_keep_their_seams_wound_and_their_normals_finite() {
    for (cut, bold) in [Kind::Spear, Kind::Archer, Kind::LightCavalry, Kind::HeavyCavalry]
        .into_iter()
        .flat_map(|cut| [(cut, true), (cut, false)])
    {
        let mesh = standard(Pattern { cut, dye: 1, emblem: 1, bold });
        let positions = mesh.attribute(Mesh::ATTRIBUTE_POSITION).unwrap().as_float3().unwrap();
        let normals = mesh.attribute(Mesh::ATTRIBUTE_NORMAL).unwrap().as_float3().unwrap();
        assert!(normals.iter().all(|&n| Vec3::from(n).is_normalized()));
        let indices: Vec<_> = mesh.indices().unwrap().iter().collect();
        for &[i, j, k, m, n, l] in indices.as_chunks::<6>().0 {
            assert_eq!((i, k), (m, n));
            let [a, b, c, d] = [i, j, k, l].map(|index| Vec3::from(positions[index]));
            assert!((b - a).cross(c - a).dot((c - a).cross(d - a)) > 0.);
        }
    }
}
