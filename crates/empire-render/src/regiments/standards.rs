//! A small processional standard, not an overlay. Its socket follows the bearer's
//! back, while the cloth stays in the valley wind even when the unit turns.
//! The cut tells the company type; dye and a contrasting charge tell the seat.
use std::collections::HashMap;

use bevy::asset::RenderAssetUsages;
use bevy::mesh::{Indices, MeshTag, PrimitiveTopology};
use bevy::prelude::*;
use empire_client_core::{BattlefieldMap, PlayerSettings};
use empire_contracts::generated::{RegimentArchetype as Kind, RegimentState as State};

use super::Cues;

mod draft;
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
    tension: u32,
}

// The fly gets smaller in close-up. Keep the lower ferrule attached
// to the belt; never zoom the pole's anchor off the figure.
pub(super) fn scale(span: f32) -> f32 {
    let t = ((span - 5.) / 10.).clamp(0., 1.);
    0.60 + 0.40 * (t * t * (3. - 2. * t))
}

pub(super) fn order(kind: Kind, owner: i32, colour: i32, foot: Vec3, rotation: Quat, scale: f32) -> Order {
    let pose = Transform::from_translation(foot)
        .with_rotation(rotation)
        .with_scale(Vec3::new(scale, 0.24 + 0.69 * scale, scale));
    let pattern = Pattern {
        dye: colour.max(0) as usize % TEAM_COLOURS.len(),
        emblem: owner.rem_euclid(8) as u8,
        cut: kind,
        bold: false,
    };
    Order { pattern, pose, tension: 31 }
}

/// Tilt the entire staff about its existing socket, not the cloth or the actor.
/// Remember the previous angle only long enough to keep a change of orders from
/// snapping the pole through the bearer. All timing is in simulation seconds.
pub(super) struct Signal {
    state: State,
    since: f32,
    from: Quat,
    pose: Quat,
    heading: Vec2,
    last: f32,
    draft: draft::Draft,
}

impl Signal {
    pub(super) fn new(state: State, now: f32) -> Self {
        // Coming into sight is not a new impact.
        Self {
            state, since: now - 2., from: Quat::IDENTITY, pose: Quat::IDENTITY,
            heading: Vec2::ZERO, last: f32::NEG_INFINITY,
            draft: draft::Draft::default(),
        }
    }

    pub(super) fn follow(&mut self, bearer: u32, foot: Vec2, now: f32, reduced: bool, order: &mut Order) {
        self.draft.follow(bearer, foot, now, reduced, order);
    }

    pub(super) fn raise(&mut self, state: State, forward: Vec2, now: f32, reduced: bool) -> Quat {
        if now <= self.last {
            return self.pose;
        }
        // The hands turn first. Let the head of the staff trail the turn
        // even when a new bearing arrives on a single simulation tick.
        let follow = 1. - (-13. * (now - self.last)).exp();
        self.last = now;
        self.heading = self.heading.lerp(forward, follow);
        let forward = self.heading;
        if self.state != state {
            self.state = state;
            self.from = self.pose;
            self.since = now;
        }
        let age = (now - self.since).max(0.);
        let transient = |peak: f32, end: f32| {
            if reduced || age >= end { return 0.; }
            let x = if age < peak { age / peak } else { (end - age) / (end - peak) };
            x * x * (3. - 2. * x)
        };
        let lean = match state {
            State::Braced => forward * (0.11 + 0.16 * transient(0.21, 0.69)),
            State::Charging => -forward * (0.31 + 0.19 * transient(0.29, 0.72)),
            State::ChargeBlocked => forward * (0.065 + 0.49 * transient(0.125, 0.58)),
            State::Wavering => {
                let loss = transient(0.26, 0.98);
                forward.perp() * (0.17 + 0.28 * loss) - forward * (0.21 + 0.12 * loss)
            }
            // A disciplined withdrawal keeps the colours high. A rout lays the
            // pole over the runner's shoulder, visibly lower even in silhouette.
            State::Withdrawing => -forward * 0.095,
            State::Routing => -forward * 0.98 + forward.perp() * (0.15 + 0.19 * transient(0.38, 1.1)),
            _ => Vec2::ZERO,
        };
        let axis = Vec3::new(lean.x, 1., lean.y).normalize();
        let target = Quat::from_rotation_arc(Vec3::Y, axis);
        let duration = match state {
            State::ChargeBlocked if !reduced => 0.096,
            State::Routing | State::Withdrawing => 0.32,
            _ => 0.21,
        };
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
    materials: HashMap<(usize, u8, bool), Handle<StreetMaterial>>,
}

pub(super) fn carry(
    mut commands: Commands,
    (assets, reports): (Res<AssetServer>, Res<super::BattleReports>),
    (field, fog): (Option<Res<BattlefieldMap>>, Option<Res<FogImage>>),
    mut rack: Local<Wardrobe>,
    mut cues: ResMut<Cues>,
    mut existing: Query<(Entity, &Standard, &mut Transform, &mut MeshTag)>,
    (reduced, settings): (Res<crate::ReducedEffects>, Option<Res<PlayerSettings>>),
) {
    if settings.is_some_and(|s| s.high_contrast) {
        for order in cues.standards.values_mut() {
            order.pattern.bold = true;
        }
    }
    let reset = field.as_ref().is_none_or(|m| m.is_changed()) || fog.as_ref().is_none_or(|f| f.is_changed());
    let clock = reports.sample.as_ref().map_or(0, |sample| {
        let tick = (sample.previous.tick as f32).lerp(sample.current.tick as f32, sample.alpha);
        crate::life::fittings_clock(tick, reduced.0)
    });
    // A repeatable flutter for each company, carried through a change
    // of bearer. Keep the clock and the reduced-effects bit intact.
    let stamp = |company: i32, tension: u32| {
        let hash = (company as u32).wrapping_mul(0x9e37_79b9);
        (clock & 0x8000_ffff) | (hash & 0x01ff_0000) | (tension << 25)
    };
    for (entity, flag, mut pose, mut tag) in &mut existing {
        if !reset
            && let Some(order) = cues.standards.get(&flag.company)
            && flag.pattern == order.pattern
        {
            let mark = stamp(flag.company, order.tension);
            if tag.value != mark {
                *tag = MeshTag::new(mark);
            }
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
        rack.materials.clear();
    }
    let (Some(field), Some(fog)) = (field, fog) else { return };
    let Wardrobe { meshes, materials } = &mut *rack;
    for (company, Order { pattern, pose, tension }) in cues.standards.drain() {
        let material = materials
            .entry((pattern.dye, pattern.emblem, pattern.bold))
            .or_insert_with(|| {
                let mut cloth = cloth_material(&field, &fog);
                let weave = super::brocade::weave(pattern.emblem, pattern.dye, pattern.bold);
                cloth.base.base_color_texture = Some(assets.add(weave));
                assets.add(cloth)
            });
        let mesh = meshes
            .entry((pattern.dye, pattern.emblem, pattern.cut as u8, pattern.bold))
            .or_insert_with(|| assets.add(standard(pattern)));
        commands.spawn((Standard { company, pattern }, pose, MeshTag::new(stamp(company, tension)), Mesh3d(mesh.clone()), MeshMaterial3d(material.clone())));
    }
}

const HEIGHT: f32 = 1.46;
const GOLD: Vec3 = Vec3::new(0.86, 0.50, 0.12);
const ASH: Vec3 = Vec3::new(0.062, 0.024, 0.012);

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
    const SIDES: usize = 10;
    let radial = |i: usize| {
        let (s, c) = ((i % SIDES) as f32 * std::f32::consts::TAU / SIDES as f32).sin_cos();
        Vec3::new(c, 0., s)
    };
    // Lacquer, two brass mounting eyes, a dark neck and a leaf-shaped point.
    let turned = [
        (0.003, -0.034), (0.041, -0.022), (0.044, -0.012), (0.043, 0.006),
        (0.045, 0.009), (0.045, 0.019), (0.039, 0.022), (0.033, 0.083),
        (0.039, 0.086), (0.039, 0.098), (0.022, 0.104), (0.015, 0.121),
        (0.015, 0.166), (0.014, HEIGHT - 0.64), (0.025, HEIGHT - 0.622),
        (0.025, HEIGHT - 0.596), (0.016, HEIGHT - 0.589),
        (0.016, HEIGHT - 0.082), (0.026, HEIGHT - 0.072),
        (0.026, HEIGHT - 0.047), (0.014, HEIGHT - 0.033), (0.014, HEIGHT),
        (0.032, HEIGHT + 0.013), (0.012, HEIGHT + 0.034),
        (0.043, HEIGHT + 0.075), (0.004, HEIGHT + 0.153),
    ];
    for (j, pair) in turned.windows(2).enumerate() {
        let [(r, a), (s, b)] = [pair[0], pair[1]];
        let roll = Vec2::new(b - a, r - s).normalize();
        let boot = matches!(j, 0..=2 | 6);
        let wood = matches!(j, 10..=12 | 16 | 20);
        let (tone, finish) = if boot {
            (Vec3::new(0.085, 0.031, 0.016), [2., 0.72])
        } else if wood {
            (ASH, [2., 0.83])
        } else {
            (GOLD * if j % 3 == 1 { 0.89 } else { 0.59 }, [2.69, 0.39])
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
        let tip = (u - 0.64).max(0.) / 0.36;
        let cut = 1. - (2. * v - 1.).abs();
        let (x, drop) = match pattern.cut {
            Kind::Spear => (0.80 * u, 0.544 * v),
            Kind::Archer => (0.928 * u - tip * (0.143 * v + 0.074 * cut), 0.512 * v),
            Kind::LightCavalry => (1.09 * u, 0.49 * (v + (0.5 - v) * 0.85 * u.powi(2))),
            Kind::HeavyCavalry => (0.975 * u - tip * 0.252 * cut, 0.535 * v),
        };
        let (x, drop) = if pattern.bold { (1.18 * x, 1.18 * drop) } else { (x, drop) };
        let y = HEIGHT - 0.048 - drop - 0.055 * u - 0.048 * u * (1. - u);
        // Flat pattern. The vertex stage integrates the curved warp
        // including the sewn gathers, so don't pre-stretch it here.
        Vec3::new(0.613 * x, y, -0.35 * x)
    };
    let normal = Vec3::new(0.35, 0., 0.613).normalize();
    // A continuous grid: no duplicate edges or floating embroidery. Pack
    // the cut height in uv.y; the pole uses a separate finish tag.
    const ROWS: usize = 14;
    const COLUMNS: usize = 25;
    let stride = (COLUMNS + 1) as u32;
    for j in 0..=ROWS {
        let v = j as f32 / ROWS as f32;
        for i in 0..=COLUMNS {
            let u = i as f32 / COLUMNS as f32;
            let c = vertex(cloth(u, v), normal, Vec3::ONE, u, [6., 4. + v]);
            if j > 0 && i > 0 {
                let (a, b, d) = (c - stride - 1, c - 1, c - stride);
                indices.extend([a, b, c, a, c, d]);
            }
        }
    }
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
        let foot = super::equipment::Grip::default().socket(kind, Transform::IDENTITY);
        let pose = order(kind, 0, 0, foot, Quat::IDENTITY, scale(3.)).pose;
        assert_eq!(pose.translation, order(kind, 0, 0, foot, Quat::IDENTITY, scale(17.)).pose.translation);
        let hem = pose.transform_point(Vec3::Y * (HEIGHT - 0.69)).y;
        assert!(hem > head && hem < head + 0.2);
    }
}

#[test]
fn colours_distinguish_discipline_and_breaking_without_replaying_a_hidden_collision() {
    let mut s = Signal::new(State::Withdrawing, 0.);
    let upright = s.raise(State::Withdrawing, Vec2::X, 0.5, false);
    assert!((upright * Vec3::Y).y > 0.98);
    assert!(s.raise(State::Routing, Vec2::X, 0.6, false).abs_diff_eq(upright, 1e-5));
    let low = s.raise(State::Routing, Vec2::X, 1., false);
    assert!((low * Vec3::Y).y < 0.8 && (low * Vec3::Y).x < -0.6);
    assert_eq!(s.raise(State::Routing, Vec2::NEG_X, 1., false), low);
    let mut surprise = Signal::new(State::ChargeBlocked, 5.);
    assert!((surprise.raise(State::ChargeBlocked, Vec2::X, 5.1, false) * Vec3::Y).x < 0.1);
    s.raise(State::ChargeBlocked, Vec2::X, 5., false);
    assert!((s.raise(State::ChargeBlocked, Vec2::X, 5.1, false) * Vec3::Y).x > 0.3);
    s.raise(State::Wavering, Vec2::X, 6., false);
    let still = s.raise(State::Wavering, Vec2::X, 7., false);
    assert_eq!(still, s.raise(State::Wavering, Vec2::X, 8., false));
    s.raise(State::ChargeBlocked, Vec2::X, 9., true);
    assert!((s.raise(State::ChargeBlocked, Vec2::X, 9.1, true) * Vec3::Y).x < 0.1);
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
