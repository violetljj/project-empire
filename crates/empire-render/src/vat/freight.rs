//! The convoy workshop builds the vehicle, axles and merchandise as one
//! VAT surface. Recover those disjoint islands without rebaking the animal,
//! renumbering a VAT track, or drawing a second copy of an entire wagon.
use super::{VatBake, VatUnitKind, formation};
pub(super) mod fabric;
use bevy::{
    gltf::{Gltf, GltfMesh},
    mesh::{Indices, VertexAttributeValues},
    prelude::*,
};

#[derive(Clone, Copy, Component)]
pub(crate) enum RunningGear {
    Frame(f32),
    Wheel { circumference: f32, lateral: f32 },
    Freight(f32, f32),
}

impl RunningGear {
    pub(crate) fn travel(self) -> f32 {
        match self {
            Self::Frame(d) | Self::Freight(d, _) => d,
            Self::Wheel { circumference, .. } => circumference,
        }
    }
}

impl VatUnitKind {
    // Prepare the single primitive first. A compact VAT maps its original
    // vertices to *packed addresses*, not consecutive vertex numbers. Split
    // after rekey, before any face/LOD localization, on either atlas path.
    pub(crate) fn hitch(
        &mut self,
        gltf: &Gltf,
        primitives: &Assets<GltfMesh>,
        meshes: &mut Assets<Mesh>,
    ) {
        if self.bake.params.guard_atlas != 0
            || !(gltf.named_nodes.contains_key("Cart")
                || gltf.named_nodes.contains_key("MerchantSign"))
        {
            return;
        }
        let ([(index, _)], [(near, surface)]) =
            (self.bake.primitives.as_slice(), self.parts.as_slice())
        else {
            return;
        };
        let Some(source) = gltf
            .meshes
            .first()
            .and_then(|key| primitives.get(key))
            .and_then(|g| g.primitives.get(*index))
            .and_then(|p| meshes.get(&p.mesh))
        else {
            return;
        };
        let Some(vat) = meshes.get(near) else { return };
        let Some(parts) = partition(gltf, source, vat, &self.bake) else {
            return;
        };
        let Some(original) = meshes.get_mut_untracked(near) else {
            return;
        };
        let mut parts = parts.into_iter();
        let Some((body, frame)) = parts.next() else {
            return;
        };
        *original = body;
        let material = surface.clone();
        self.running_gear.push(frame);
        for (mesh, gear) in parts {
            self.parts.push((meshes.add(mesh), material.clone()));
            self.running_gear.push(gear);
        }
    }
}

// Source islands from convoy-workshop/caravans.py::goods and ::train.
// Each half-open range has a landmark in millitiles and the index of
// its rigid support. Do not take down the roof, saddle, flag, or cradle
// when a merchant returns an empty bed to the road.
type Island = (usize, usize, u16, [i16; 3]);

struct Pattern {
    goods: &'static [Island],
    lift: f32,
}

fn pattern(vertices: usize) -> Option<Pattern> {
    let (goods, lift): (&'static [Island], _) = match vertices {
        // Casks, bales and their lashings.
        19462 => (&[(16726, 19462, 0, [-140, 505, -763])], 1.),
        // Felt tilt and the raised awning retain their wooden ribs.
        18866 => (&[(18036, 18708, 0, [-258, 762, -965])], 0.076),
        19562 => (&[(17882, 19562, 0, [-244, 669, -952])], 0.024),
        // Jar racks remain on the vehicle. Leave clearance under the rails.
        20977 => (
            &[
                (16740, 18212, 0, [-138, 505, -814]),
                (18260, 19732, 0, [-138, 505, -531]),
                (20268, 20827, 0, [-266, 743, -391]),
            ],
            0.11,
        ),
        20108 => (&[(16698, 19890, 0, [-134, 505, -845])], 0.18),
        17399 => (&[(16177, 17249, 0, [-280, 797, -963])], 0.32),
        // Camel: tied top, then the cloth and ceramic inside the panniers.
        14562 => (
            &[
                (8070, 8742, 1, [-201, 1260, -481]),
                (11225, 11781, 22, [-427, 922, -392]),
                (13498, 14562, 23, [347, 845, -294]),
            ],
            0.11,
        ),
        _ => return None,
    };
    Some(Pattern { goods, lift })
}

fn partition(
    gltf: &Gltf,
    source: &Mesh,
    vat: &Mesh,
    bake: &VatBake,
) -> Option<Vec<(Mesh, RunningGear)>> {
    let VertexAttributeValues::Uint16x4(joints) = source.attribute(Mesh::ATTRIBUTE_JOINT_INDEX)?
    else {
        return None;
    };
    let p = source.attribute(Mesh::ATTRIBUTE_POSITION)?.as_float3()?;
    if p.len() != joints.len() || p.len() != vat.count_vertices() || bake.find("walk") != Some(1) {
        return None;
    }
    let pattern = pattern(p.len())?;
    let has = |names: &[&str]| {
        names
            .iter()
            .all(|name| gltf.named_nodes.contains_key(*name))
    };
    let camel = pattern.goods[0].2 != 0;
    let mut groups = vec![0u8; p.len()];
    let gear = if camel {
        if !has(&[
            "CamelHead",
            "MerchantSign",
            "Withers",
            "PannierL",
            "PannierR",
        ]) {
            return None;
        }
        let stride = 1.067;
        vec![
            RunningGear::Frame(stride),
            RunningGear::Freight(stride, 0.29),
            RunningGear::Freight(stride, pattern.lift),
        ]
    } else {
        if !has(&["Cart", "WheelL", "WheelR", "ForeLHoof"]) {
            return None;
        }
        let mut bounds = [(Vec3::splat(f32::INFINITY), Vec3::splat(f32::NEG_INFINITY)); 2];
        for ((pos, joint), group) in p.iter().zip(joints).zip(&mut groups) {
            if matches!(joint[0], 1 | 2) {
                *group = if joint[0] == 1 { 1 } else { 3 };
                let (min, max) = &mut bounds[usize::from(joint[0] - 1)];
                *min = min.min(Vec3::from_array(*pos));
                *max = max.max(Vec3::from_array(*pos));
            }
        }
        // The inner rim backs up while the outer one takes the long way
        // round. Measure the axle in model space: the steppe track is narrower.
        let wheel = |(min, max): (Vec3, Vec3), sign: f32| {
            let diameter = max.y - min.y;
            let lateral = (min.x + max.x) * 0.5;
            ((0.42..0.61).contains(&diameter) && (0.39..0.48).contains(&(lateral * sign)))
                .then_some(RunningGear::Wheel {
                    circumference: diameter * std::f32::consts::PI,
                    lateral,
                })
        };
        // One turn of the rim but two different draught takes.
        let stride = if bake.clip_timing(1).0 > 3. {
            3.72
        } else {
            1.80
        };
        vec![
            RunningGear::Frame(stride),
            wheel(bounds[0], -1.)?,
            RunningGear::Freight(stride, pattern.lift),
            wheel(bounds[1], 1.)?,
        ]
    };
    for &(a, b, parent, anchor) in pattern.goods {
        let seam = Vec3::from_array(*p.get(a)?) * 1000.;
        if (seam - Vec3::from_array(anchor.map(f32::from)))
            .abs()
            .max_element()
            > 1.
            || !joints.get(a..b)?.iter().all(|j| j[0] == parent)
        {
            return None;
        }
        groups
            .get_mut(a..b)?
            .fill(if camel && parent == 1 { 1 } else { 2 });
    }
    separate(vat.indices()?, &groups, gear.len())?
        .into_iter()
        .zip(gear)
        .map(|(set, part)| Some((formation::gathered(vat, &Indices::U32(set))?, part)))
        .collect()
}

fn separate(indices: &Indices, groups: &[u8], count: usize) -> Option<Vec<Vec<u32>>> {
    let mut faces = vec![Vec::new(); count];
    let mut group = 0;
    for (i, v) in indices.iter().enumerate() {
        let part = usize::from(*groups.get(v)?);
        if i % 3 == 0 {
            group = part;
        }
        if group != part {
            return None;
        }
        faces.get_mut(group)?.push(v as u32);
    }
    faces
        .iter()
        .all(|g| !g.is_empty() && g.len().is_multiple_of(3))
        .then_some(faces)
}

#[test]
fn an_unverified_seam_never_opens_a_hole_in_the_cart() {
    let groups = [0, 0, 0, 1, 1, 1, 2, 2, 2];
    let grouped = separate(&Indices::U16(vec![6, 8, 7, 1, 2, 0, 5, 3, 4]), &groups, 3);
    assert_eq!(
        grouped,
        Some(vec![vec![1, 2, 0], vec![5, 3, 4], vec![6, 8, 7]])
    );
    assert!(separate(&Indices::U32(vec![0, 1, 2, 3, 4, 6, 5, 7, 8]), &groups, 3).is_none());
    assert!(separate(&Indices::U16(vec![0, 1, 2, 3, 4, 5, 6, 7, 99]), &groups, 3).is_none());
    assert!(pattern(19461).is_none());
}

#[test]
fn seams_keep_the_permanent_saddlery_and_furniture() {
    for (count, carried) in [
        (19462, 2736),
        (18866, 672),
        (19562, 1680),
        (20977, 3503),
        (20108, 3192),
        (17399, 1072),
        (14562, 2292),
    ] {
        let chart = pattern(count).unwrap();
        let mut last = 0;
        let mut size = 0;
        for &(a, b, _, _) in chart.goods {
            assert!(last <= a && a < b && b <= count);
            size += b - a;
            last = b;
        }
        assert_eq!(size, carried);
    }
}
