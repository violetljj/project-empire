//! Screen-scale infantry details use the *same* baked vertices and shader.
//! Collapse only adjacent rest points, never a chain of successive offsets.
//! At the upper cutoff a 1.22x soldier can move by at most .70 screen pixels
//! in the bind pose. Keep both banks of an atlas seam or neither.
use bevy::{
    mesh::{Indices, PrimitiveTopology, VertexAttributeValues},
    prelude::*,
};
use std::collections::HashMap;

const LIMIT: f32 = 0.0124;

struct Skin<'a> {
    position: &'a [[f32; 3]],
    normal: &'a [[f32; 3]],
    uv: &'a [[f32; 2]],
    occlusion: &'a [[f32; 2]],
    joints: &'a [[u16; 4]],
    weights: &'a [[f32; 4]],
    team: &'a [[f32; 4]],
    gait: &'a [[u8; 4]],
}

impl<'a> Skin<'a> {
    fn from_mesh(mesh: &'a Mesh, gait: &'a [[u8; 4]]) -> Option<Self> {
        use VertexAttributeValues::*;
        let Float32x3(position) = mesh.attribute(Mesh::ATTRIBUTE_POSITION)? else {
            return None;
        };
        let Float32x3(normal) = mesh.attribute(Mesh::ATTRIBUTE_NORMAL)? else {
            return None;
        };
        let Float32x2(uv) = mesh.attribute(Mesh::ATTRIBUTE_UV_0)? else {
            return None;
        };
        let Float32x2(occlusion) = mesh.attribute(Mesh::ATTRIBUTE_UV_1)? else {
            return None;
        };
        let Uint16x4(joints) = mesh.attribute(Mesh::ATTRIBUTE_JOINT_INDEX)? else {
            return None;
        };
        let Float32x4(weights) = mesh.attribute(Mesh::ATTRIBUTE_JOINT_WEIGHT)? else {
            return None;
        };
        let Float32x4(team) = mesh.attribute(Mesh::ATTRIBUTE_COLOR)? else {
            return None;
        };
        if ![
            normal.len(),
            uv.len(),
            occlusion.len(),
            joints.len(),
            weights.len(),
            team.len(),
            gait.len(),
        ]
        .iter()
        .all(|&len| len == position.len())
        {
            return None;
        }
        Some(Self {
            position,
            normal,
            uv,
            occlusion,
            joints,
            weights,
            team,
            gait,
        })
    }

    fn matches(&self, a: usize, b: usize) -> bool {
        let ga = self.gait[a];
        let gb = self.gait[b];
        self.joints[a] == self.joints[b]
            && self.team[a][0] == self.team[b][0]
            // 255 is a distinct head marker, not the end of a weight range.
            && (ga[3] == 255) == (gb[3] == 255)
            && ga.into_iter().zip(gb).all(|(x,y)| x.abs_diff(y) <= 5)
            && (Vec4::from(self.weights[a]) - Vec4::from(self.weights[b])).abs().max_element() <= 0.016
            && (Vec2::from(self.uv[a]) - Vec2::from(self.uv[b])).abs().max_element() <= 0.014
            && (Vec2::from(self.occlusion[a]) - Vec2::from(self.occlusion[b])).abs().max_element() <= 0.026
            && Vec3::from(self.normal[a]).dot(Vec3::from(self.normal[b])) >= 0.80
    }
}

// A seam may carry several UVs/normals at one point. Every split must go
// to an authored counterpart at the chosen target, without blending across
// atlas pages or interpolating IDs. An anchor is never moved a second time.
#[derive(Default)]
struct Point {
    splits: Vec<usize>,
    anchored: bool,
}

struct Collapse {
    points: Vec<Point>,
    id: Vec<usize>,
    to: Vec<usize>,
    pairs: Vec<(usize, usize)>,
}

impl Collapse {
    fn new(vertices: &[[f32; 3]]) -> Self {
        let n = vertices.len();
        let mut ids = HashMap::with_capacity(n);
        let mut points = Vec::<Point>::with_capacity(n);
        let mut id = Vec::with_capacity(n);
        for (i, position) in vertices.iter().enumerate() {
            let key = position.map(|value| (value * 1_000_000.).round() as i32);
            let index = *ids.entry(key).or_insert_with(|| {
                points.push(Point::default());
                points.len() - 1
            });
            points[index].splits.push(i);
            id.push(index);
        }
        Self {
            points,
            id,
            to: (0..n).collect(),
            pairs: Vec::new(),
        }
    }

    fn try_edge(&mut self, skin: &Skin, a: usize, b: usize) {
        let (mut x, mut y) = (self.id[self.to[a]], self.id[self.to[b]]);
        if x == y || self.points[x].anchored && self.points[y].anchored {
            return;
        }
        let distance = Vec3::from(skin.position[self.to[a]])
            .distance_squared(Vec3::from(skin.position[self.to[b]]));
        if distance > LIMIT * LIMIT {
            return;
        }
        if self.points[x].anchored
            || (!self.points[y].anchored
                && self.points[x].splits.len() > self.points[y].splits.len())
        {
            std::mem::swap(&mut x, &mut y);
        }
        self.pairs.clear();
        for &i in &self.points[x].splits {
            // Require a distinct counterpart for each atlas bank. Otherwise
            // trying this edge backwards can weld both splits to one UV.
            let Some(&j) = self.points[y]
                .splits
                .iter()
                .find(|&&j| skin.matches(i, j) && !self.pairs.iter().any(|&(_, taken)| taken == j))
            else {
                return;
            };
            self.pairs.push((i, j));
        }
        for &(i, j) in &self.pairs {
            self.to[i] = j;
        }
        self.points[y].anchored = true;
    }
}

pub(super) fn reduce(mesh: &Mesh, gait: &[[u8; 4]]) -> Option<Indices> {
    let skin = Skin::from_mesh(mesh, gait)?;
    let source = mesh.indices()?;
    if matches!(source, Indices::U16(_)) && gait.len() > 65536 {
        return None;
    }
    if mesh.primitive_topology() != PrimitiveTopology::TriangleList
        || !source.len().is_multiple_of(3)
    {
        return None;
    }
    let list: Vec<_> = source.iter().collect();
    if list.iter().any(|&i| i >= gait.len()) {
        return None;
    }
    let mut pass = Collapse::new(skin.position);
    let triangles = list.as_chunks::<3>().0;
    for &[a, b, c] in triangles {
        pass.try_edge(&skin, a, b);
        pass.try_edge(&skin, b, c);
        pass.try_edge(&skin, c, a);
    }
    let mut compact = Vec::with_capacity(list.len());
    for tri in triangles {
        let [a, b, c] = tri.map(|i| pass.to[i]);
        // Different UVs can carry the same geometric point: retaining a
        // triangle between them would overstate the surviving face count.
        let [x, y, z] = [a, b, c].map(|i| pass.id[i]);
        if x != y && y != z && x != z {
            compact.extend([a, b, c]);
        }
    }
    // Unexpected rigs and tiny savings do not justify a second mesh.
    if compact.len() * 2 < list.len() || compact.len() * 10 > list.len() * 9 {
        return None;
    }
    Some(match source {
        Indices::U16(_) => Indices::U16(compact.into_iter().map(|x| x as u16).collect()),
        Indices::U32(_) => Indices::U32(compact.into_iter().map(|x| x as u32).collect()),
    })
}

#[cfg(test)]
mod tests;
