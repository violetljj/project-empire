//! Change the contents of an existing fitted creel, not its transform, load
//! tier or lifetime. No phantom goods on the verge. If the origin of a food
//! load isn't public, it remains the ordinary basket.
use super::{Crop, shift::Shift};
use crate::{
    actors::ActorMark,
    architecture::Kit,
    feedback::FeedbackKit,
    traffic::{BundleMotion, Cargo, packs::wicker},
};
use bevy::prelude::*;
use empire_contracts::generated::ResourceType;
use std::{collections::HashMap, f32::consts::TAU};

#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug)]
enum Produce {
    Sheaf,
    Rice,
    Grapes,
    Maize,
    Garden,
}

impl From<Crop> for Produce {
    fn from(crop: Crop) -> Self {
        match crop {
            Crop::Vines => Self::Grapes,
            Crop::Maize => Self::Maize,
            Crop::Garden => Self::Garden,
            Crop::Rice => Self::Rice,
            Crop::Ford | Crop::Legacy | Crop::Millet | Crop::Grain => Self::Sheaf,
        }
    }
}

#[derive(Default)]
pub(super) struct Stock {
    dressed: HashMap<(Produce, usize), Handle<Mesh>>,
    tiers: HashMap<AssetId<Mesh>, usize>,
}

pub(super) fn pack(
    shift: Res<Shift>,
    kit: Res<FeedbackKit>,
    marks: Query<&ActorMark>,
    mut loads: Query<(&ChildOf, &mut Mesh3d), With<BundleMotion>>,
    mut meshes: ResMut<Assets<Mesh>>,
    mut stock: Local<Stock>,
) {
    if loads.is_empty() || (shift.loads.is_empty() && stock.dressed.is_empty()) {
        return;
    }
    let creel = |tier| {
        kit.loads.mesh(Cargo {
            resource: ResourceType::Food,
            tier: Some(tier),
        })
    };
    if stock.tiers.is_empty() {
        for tier in 0..3 {
            stock.tiers.insert(creel(tier).id(), tier);
        }
    }
    for (parent, mut mesh) in &mut loads {
        // This also rules out the old hip socket, with its different pivot.
        let Some(&tier) = stock.tiers.get(&mesh.id()) else {
            continue;
        };
        let farm = marks
            .get(parent.parent())
            .ok()
            .and_then(|mark| shift.loads.get(&mark.id));
        let next = if let Some(delivery) = farm {
            let produce = Produce::from(delivery.crop);
            let key = (produce, tier);
            if let Some(h) = stock.dressed.get(&key) {
                h.clone()
            } else {
                let fresh = meshes.add(basket(produce, tier));
                stock.tiers.insert(fresh.id(), tier);
                stock.dressed.insert(key, fresh.clone());
                fresh
            }
        } else {
            creel(tier)
        };
        if next.id() != mesh.id() {
            mesh.0 = next;
        }
    }
}

type Dye = [f32; 3];

fn basket(produce: Produce, tier: usize) -> Mesh {
    let (mut k, level) = wicker(tier);
    for side in [-1., 1.] {
        k.beam(
            [side * 0.055, 0.033, -0.03],
            [side * 0.05, 0.058, 0.],
            0.015,
            0.01,
            [0.095, 0.043, 0.018],
        );
    }
    match produce {
        Produce::Sheaf | Produce::Rice => sheaf(&mut k, level, tier, produce == Produce::Rice),
        Produce::Maize => corn(&mut k, level, tier),
        Produce::Grapes | Produce::Garden => fruit(&mut k, level, tier, produce == Produce::Grapes),
    }
    k.finish()
}

// Faceted kernels turned around the leaning culm. The tall tips flare
// backwards from the shoulder line, clear of the hair even in the stoop.
fn ear(k: &mut Kit, a: Vec3, b: Vec3, r: f32, colour: Dye) {
    let axis = (b - a).normalize();
    let u = axis.cross(Vec3::Z).normalize();
    let v = axis.cross(u);
    let ring = |i: usize| {
        let (s, c) = (i as f32 * TAU / 5.).sin_cos();
        a.lerp(b, 0.43) + r * (c * u + s * v)
    };
    for i in 0..5 {
        let (p, q) = (ring(i).to_array(), ring(i + 1).to_array());
        k.face(&[a.to_array(), q, p], colour.map(|x| x * 0.69));
        k.face(&[p, q, b.to_array()], colour);
    }
}

fn sheaf(k: &mut Kit, level: f32, tier: usize, rice: bool) {
    let count = [5, 9, 13][tier];
    let radius = [0.029, 0.042, 0.053][tier];
    let foot = Vec3::new(0., level, -0.091);
    let stem = if rice {
        [0.328, 0.339, 0.056]
    } else {
        [0.674, 0.392, 0.072]
    };
    k.drum(foot.to_array(), radius, radius * 0.81, 0.047, 8, stem);
    for y in [0.023, 0.037] {
        k.drum(
            (foot + Vec3::Y * y).to_array(),
            radius * 1.04,
            radius,
            0.009,
            8,
            [0.143, 0.053, 0.016],
        );
    }
    for i in 0..count {
        let a = 2.4 * i as f32;
        let (s, c) = a.sin_cos();
        let shade = (0.79 + 0.16 * (a * 2.6).sin()).clamp(0., 1.);
        let root = foot + Vec3::new(c * radius * 0.64, 0.042, s * radius * 0.64);
        let bend = Vec3::new(
            c * 0.042,
            0.037 + 0.014 * (a * 1.7).sin(),
            s * 0.016 - 0.027,
        );
        let head = root + bend;
        let tip = head
            + Vec3::new(
                c * 0.022,
                if rice { 0.026 } else { 0.051 },
                s * 0.011 - 0.029,
            );
        k.beam(
            root.to_array(),
            head.to_array(),
            0.012,
            0.011,
            stem.map(|x| x * shade),
        );
        let hull = if rice {
            [0.908, 0.801, 0.327]
        } else {
            [1., 0.668, 0.135]
        };
        ear(k, head - 0.14 * bend, tip, 0.016, hull.map(|x| x * shade));
    }
}

fn leaf(k: &mut Kit, root: Vec3, tip: Vec3, w: f32) {
    let mid = root.lerp(tip, 0.47);
    let fold = mid + Vec3::new(0., 0.009, -0.01);
    for side in [-1., 1.] {
        let lobe = mid + Vec3::new(w * side, 0., w * side * 0.21);
        let dye = if side < 0. {
            [0.184, 0.345, 0.038]
        } else {
            [0.272, 0.451, 0.074]
        };
        k.face(
            &[
                root.to_array(),
                lobe.to_array(),
                tip.to_array(),
                fold.to_array(),
            ],
            dye,
        );
    }
}

fn corn(k: &mut Kit, level: f32, tier: usize) {
    for (x, z) in [
        (-0.026, -0.098),
        (0.034, -0.074),
        (0.024, -0.115),
        (-0.04, -0.056),
    ]
    .into_iter()
    .take([1, 2, 4][tier])
    {
        let foot = Vec3::new(x, level - 0.016, z);
        let top = foot + Vec3::new(x * 0.93, 0.14 + 0.31 * x, -0.039);
        ear(k, foot, top, 0.033, [0.991, 0.516, 0.045]);
        for sign in [-1., 1.] {
            leaf(
                k,
                foot,
                top + Vec3::new(sign * 0.035, -0.046, -0.016),
                0.027,
            );
        }
    }
}

fn fruit(k: &mut Kit, level: f32, tier: usize, grapes: bool) {
    for (i, (x, z)) in [
        (-0.031, -0.093),
        (0.039, -0.106),
        (0., -0.053),
        (0., -0.093),
    ]
    .into_iter()
    .take([1, 3, 4][tier])
    .enumerate()
    {
        let base = Vec3::new(x, level + if i == 3 { 0.036 } else { 0. }, z);
        if grapes {
            for j in 0..5 {
                let (s, c) = (j as f32 * TAU * 0.25).sin_cos();
                let berry = if j == 4 {
                    Vec3::Y * 0.023
                } else {
                    Vec3::new(0.019 * s, 0., 0.019 * c)
                };
                k.dome(
                    (base + berry).to_array(),
                    0.022,
                    0.026,
                    5,
                    if j % 2 == 0 {
                        [0.197, 0.055, 0.306]
                    } else {
                        [0.351, 0.067, 0.143]
                    },
                );
            }
        } else {
            k.pome(
                base,
                0.041,
                i as f32,
                if i % 2 == 0 {
                    [0.903, 0.29, 0.032]
                } else {
                    [0.424, 0.59, 0.095]
                },
            );
        }
        let root = base + Vec3::Y * 0.018;
        leaf(k, root, root + Vec3::new(1.28 * x, 0.058, -0.037), 0.028);
    }
}

#[test]
fn a_full_fitted_creel_keeps_the_neck_clear_at_every_tier() {
    for produce in [
        Produce::Sheaf,
        Produce::Rice,
        Produce::Maize,
        Produce::Grapes,
        Produce::Garden,
    ] {
        let mut prev = 0;
        for tier in 0..3 {
            let mesh = basket(produce, tier);
            let points = mesh
                .attribute(Mesh::ATTRIBUTE_POSITION)
                .expect("creel positions")
                .as_float3()
                .expect("uncompressed kit");
            assert!(points.len() > prev);
            prev = points.len();
            for &p in points {
                let [x, y, z] = p;
                assert!(
                    x.abs() < 0.14 && (-0.1..0.23).contains(&y) && (-0.21..0.13).contains(&z),
                    "{produce:?} {tier}: {p:?}"
                );
                if y > 0.13 {
                    assert!(z < -0.055, "{produce:?} {tier}: {p:?}");
                }
            }
        }
    }
}
