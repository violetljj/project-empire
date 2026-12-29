//! The secondary crops share an atlas with the irrigation locks, soil,
//! stones, tools and team cloth. Find the planted shapes, not UV rectangles
//! or index ranges that change whenever the atlas is repacked.
use super::Crop;
use bevy::{mesh::PrimitiveTopology, prelude::*};
use std::collections::HashMap;

struct Island {
    indices: Vec<usize>,
    points: usize,
    faces: usize,
    lo: Vec3,
    hi: Vec3,
}

impl Island {
    fn shape(&self) -> (usize, usize) {
        (self.faces, self.points)
    }

    fn mean_at(&self, xyz: &[[f32; 3]], height: f32) -> Vec3 {
        let mut sum = Vec3::ZERO;
        let mut count = 0;
        for &i in &self.indices {
            let p = Vec3::from(xyz[i]);
            if (p.y - height).abs() < 0.001 {
                sum += p;
                count += 1;
            }
        }
        sum / count.max(1) as f32
    }
}

fn root(parent: &mut [usize], mut i: usize) -> usize {
    while i != parent[i] {
        parent[i] = parent[parent[i]];
        i = parent[i];
    }
    i
}

// Rejoin split normals and UV seams for classification only. In particular,
// both faces of a card must bend about exactly the same buried edge.
fn islands(mesh: &Mesh, xyz: &[[f32; 3]]) -> Option<Vec<Island>> {
    let mut weld = HashMap::with_capacity(xyz.len());
    let mut parent: Vec<_> = xyz
        .iter()
        .enumerate()
        .map(|(i, p)| *weld.entry(p.map(f32::to_bits)).or_insert(i))
        .collect();
    let indices = mesh.try_indices().ok()?;
    let mut stream = indices.iter();
    while let (Some(a), Some(b), Some(c)) = (stream.next(), stream.next(), stream.next()) {
        let a = root(&mut parent, a);
        let b = root(&mut parent, b);
        let c = root(&mut parent, c);
        parent[a] = c;
        parent[b] = c;
    }
    let mut parts = HashMap::new();
    for (i, &p) in xyz.iter().enumerate() {
        let key = root(&mut parent, i);
        // The walk halves long chains; retain the actual representative
        // for the face and unique-point tallies below.
        parent[i] = key;
        let part = parts.entry(key).or_insert_with(|| Island {
            indices: Vec::new(),
            points: 0,
            faces: 0,
            lo: Vec3::splat(f32::INFINITY),
            hi: Vec3::splat(f32::NEG_INFINITY),
        });
        part.indices.push(i);
        part.lo = part.lo.min(Vec3::from(p));
        part.hi = part.hi.max(Vec3::from(p));
    }
    for &i in weld.values() {
        parts.get_mut(&parent[i])?.points += 1;
    }
    for i in indices.iter().step_by(3) {
        parts.get_mut(&parent[i])?.faces += 1;
    }
    Some(parts.into_values().collect())
}

// Detached ears and leaf fins need the *stem's* root, not the low point of
// the fin. A sheaf at the gate has no living stem within reach.
struct Stem {
    foot: Vec3,
    top: Vec3,
}

fn support(stems: &[Stem], part: &Island, xyz: &[[f32; 3]]) -> Option<Vec3> {
    let mut best = 0.16 * 0.16;
    let mut base = None;
    for stem in stems {
        let axis = stem.top - stem.foot;
        for &i in &part.indices {
            let p = Vec3::from(xyz[i]);
            let t = ((p.y - stem.foot.y) / axis.y).clamp(0., 1.);
            let d = (stem.foot + axis * t).distance_squared(p);
            if d < best {
                best = d;
                base = Some(stem.foot);
            }
        }
    }
    base
}

// xy: local xz of the root across the three-tile lot. z: height above
// its OWN terrace, not world ground. w: how much a passing hand can push.
fn encode(anchor: Vec2, bend: f32, reach: f32) -> [u8; 4] {
    let p = anchor / 3. + Vec2::splat(0.5);
    [p.x, p.y, bend, reach].map(|v| (255. * v.clamp(0., 1.)).round() as u8)
}

pub(super) fn weights(crop: Crop, mesh: &Mesh) -> Option<Vec<[u8; 4]>> {
    if mesh.primitive_topology() != PrimitiveTopology::TriangleList {
        return None;
    }
    let xyz = mesh
        .try_attribute(Mesh::ATTRIBUTE_POSITION)
        .ok()?
        .as_float3()?;
    let parts = islands(mesh, xyz)?;
    let mut out = vec![[0; 4]; xyz.len()];
    let stems: Vec<_> = parts
        .iter()
        .filter(|p| {
            matches!(
                (crop, p.shape()),
                (Crop::Maize, (12, 9)) | (Crop::Millet, (36, 25))
            ) && p.hi.y > p.lo.y + 0.12
        })
        .map(|p| Stem {
            foot: p.mean_at(xyz, p.lo.y),
            top: p.mean_at(xyz, p.hi.y),
        })
        .collect();
    for part in &parts {
        let height = part.hi.y - part.lo.y;
        let base = || part.mean_at(xyz, part.lo.y);
        let (foot, flex, reach) = match (crop, part.shape()) {
            (Crop::Ford, (2, 4)) if height > 0.16 => (base(), 1., 1.),
            (Crop::Grain | Crop::Rice, (4, 4)) if height > 0.24 => (base(), 1., 1.),
            (Crop::Legacy, (8, 6)) if part.lo.y < 0.1 && height > 0.22 => (base(), 1., 1.),
            // The leaves move, the supporting trellis and fruit do not.
            (Crop::Vines, (4, 4)) if height > 0.30 => (base(), 0.48, 0.35),
            (Crop::Millet, (36, 25)) => (base(), 1.12, 1.),
            (Crop::Maize, (12, 9)) => (base(), 0.79, 0.76),
            (Crop::Millet, (6, 5)) | (Crop::Maize, (14, 9) | (18, 12) | (12, 10)) => {
                let Some(stem) = support(&stems, part, xyz) else {
                    continue;
                };
                if crop == Crop::Millet {
                    (stem, 1.12, 1.)
                } else {
                    (stem, 0.79, 0.76)
                }
            }
            // Bean plants and the open leaves around each cabbage head.
            (Crop::Garden | Crop::Maize, (12, 19)) | (Crop::Garden, (6, 5)) => (base(), 1.05, 0.64),
            // The two date palms have eight and ten split fronds, each
            // fanning out from the most-repeated vertex of its own crown.
            (Crop::Garden, (384, 217) | (480, 271)) => {
                let mut counts = HashMap::new();
                for &i in &part.indices {
                    *counts.entry(xyz[i].map(f32::to_bits)).or_insert(0) += 1;
                }
                let (p, _) = counts.into_iter().max_by_key(|&(_, n)| n)?;
                let hub = Vec3::from(p.map(f32::from_bits));
                for &i in &part.indices {
                    let tip = Vec3::from(xyz[i]).xz();
                    out[i] = encode(tip, hub.xz().distance_squared(tip) * 1.41, 0.);
                }
                continue;
            }
            _ => continue,
        };
        for &i in &part.indices {
            out[i] = encode(foot.xz(), (xyz[i][1] - foot.y) * flex, reach);
        }
    }
    out.iter().any(|p| p[2] > 0).then_some(out)
}

#[cfg(test)]
mod tests {
    use super::*;
    use bevy::mesh::Indices;

    #[test]
    fn raised_atlas_crop_is_welded_at_the_seams_but_not_to_its_terrace() {
        let mut mesh = Mesh::new(PrimitiveTopology::TriangleList, default());
        let stalk: [[f32; 3]; 4] = [
            [0.1, 0.26, 0.],
            [0.6, 0.26, 0.],
            [0.2, 0.92, 0.],
            [0.7, 0.89, 0.],
        ];
        let ground = stalk.map(|[x, y, z]| [x, 0.24, z + y]);
        mesh.insert_attribute(
            Mesh::ATTRIBUTE_POSITION,
            [stalk, ground, stalk, ground].concat(),
        );
        mesh.insert_indices(Indices::U16(vec![
            0, 1, 2, 1, 3, 2, 4, 6, 5, 6, 7, 5, 8, 10, 9, 9, 10, 11, 12, 13, 14, 13, 15, 14,
        ]));
        let result = weights(Crop::Rice, &mesh).expect("two faces of one rice card");
        assert_eq!(result[0][2], 0);
        assert_eq!(result[2][2], 168);
        assert_eq!(result[0][..2], result[2][..2]);
        assert_eq!(result[..8], result[8..]);
        assert!(result[4..8].iter().all(|p| *p == [0; 4]));
        assert!(weights(Crop::Garden, &mesh).is_none());
    }
}
