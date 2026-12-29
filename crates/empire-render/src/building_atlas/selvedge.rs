//! Replace the private, paired loops of a striped awning in the already
//! settled shell. No new entity/material, no per-frame CPU or shader work.
//! A changed pattern, unfamiliar atlas or shared corner keeps the old bake.
mod loom;
mod pavilion;
#[cfg(test)]
mod tests;
mod weave;

use bevy::{
    mesh::{Indices, PrimitiveTopology, VertexAttributeValues::*},
    prelude::*,
};
use loom::Cloth;

#[derive(Clone, Copy, PartialEq)]
enum Cut {
    Gallery, // boroughs/guild_canvas.py: from the wall towards the street
    Council, // ford_river_kit.py: over the ridge, from front to back
    Fair,    // ford_fair.py: raked sails with a separate honey border
}

impl Cut {
    fn courses(self) -> usize {
        match self {
            Self::Gallery => 2,
            Self::Council => 4,
            Self::Fair => 3,
        }
    }

    fn stride(self) -> usize {
        self.courses() * 8
            + match self {
                Self::Gallery => 10, // two pentagons
                Self::Council => 5,
                Self::Fair => 11, // pentagon and a six-corner binding
            }
    }

    // Order every face from the high left corner, down the slope, across
    // the rail and back. The back has its own UV island and opposite loops.
    fn quad(self, start: usize, row: usize, back: bool) -> [usize; 4] {
        let (course, corners) = match self {
            Self::Gallery => (row, [0, 1, 2, 3]),
            _ => (self.courses() - 1 - row, [3, 0, 1, 2]),
        };
        corners.map(|i| start + course * 8 + if back { 7 - i } else { i })
    }
}

struct Shell<'a> {
    p: &'a [[f32; 3]],
    n: &'a [[f32; 3]],
    uv: &'a [[f32; 2]],
    uv1: &'a [[f32; 2]],
    dye: &'a [[f32; 4]],
}

impl Shell<'_> {
    fn bay(&self, cut: Cut, start: usize) -> bool {
        let p = self.p;
        let end = start + cut.stride();
        if end > p.len() || p[start] != p[start + 7] {
            return false;
        }
        // Gallery team masks have already been painted. Unlike swatch
        // colour in MAT_FORD, an atlas dye is only grey grime at this point.
        if cut == Cut::Gallery
            && self.dye[start..end]
                .iter()
                .any(|c| c[0] != c[1] || c[1] != c[2])
        {
            return false;
        }
        let mut prior = None;
        for row in 0..cut.courses() {
            let face = cut.quad(start, row, false);
            let [a, b, c, d] = face.map(|i| p[i]);
            if self.n[face[0]][1] < 0.65
                || !(0.12..0.24).contains(&(d[0] - a[0]))
                || !(0.14..0.62).contains(&(b[2] - a[2]))
                || prior.is_some_and(|edge| edge != [a, d])
                || [a, b, c, d] != cut.quad(start, row, true).map(|i| p[i])
            {
                return false;
            }
            prior = Some([b, c]);
        }
        let hem = start + 8 * cut.courses();
        let [a, b, c, d, e] = [0, 1, 2, 3, 4].map(|i| p[hem + i]);
        if prior != Some([a, e])
            || self.n[hem][2] < 0.91
            || !(0.05..0.085).contains(&(a[1] - b[1]))
            || !(0.05..0.085).contains(&(e[1] - d[1]))
            || !(0.08..0.16).contains(&((a[1] + e[1]) * 0.5 - c[1]))
        {
            return false;
        }
        match cut {
            Cut::Gallery => (0..5).all(|i| p[hem + i] == p[end - 1 - i]),
            Cut::Fair => [b, c, d] == [5, 10, 9].map(|i| p[hem + i]),
            Cut::Council => true,
        }
    }

    fn survey(&self, cut: Cut, expected: &[usize]) -> Option<Vec<usize>> {
        let mut bolts = Vec::new();
        let mut cursor = 0;
        for &width in expected {
            let start = (cursor..self.p.len()).find(|&i| self.bay(cut, i))?;
            cursor = start;
            for bay in 0..width {
                if !self.bay(cut, cursor) {
                    return None;
                }
                if bay > 0 {
                    // Both seams must meet all the way down to the rail.
                    for row in 0..cut.courses() {
                        let left = cut.quad(cursor - cut.stride(), row, false);
                        let right = cut.quad(cursor, row, false);
                        if self.p[left[3]] != self.p[right[0]]
                            || self.p[left[2]] != self.p[right[1]]
                        {
                            return None;
                        }
                    }
                }
                bolts.push(cursor);
                cursor += cut.stride();
            }
            if self.bay(cut, cursor) {
                return None;
            }
        }
        Some(bolts)
    }
}

// Do not assume triangle order or index width. Even after the Ford joinery
// pass the loops must be private and the entire fabric still present.
fn without_cloth(
    indices: &Indices,
    vertices: usize,
    groups: impl Iterator<Item = (usize, usize, i32)>,
) -> Option<Indices> {
    let mut panel = vec![0; vertices];
    let mut counts = vec![0];
    for (first, len, triangles) in groups {
        let owner = panel.get_mut(first..first + len)?;
        if owner.iter().any(|&id| id != 0) {
            return None;
        }
        owner.fill(counts.len());
        counts.push(triangles);
    }
    // All five deployed meshes use 16-bit indices. Bevy promotes the
    // stream automatically if a future joined roof outgrows it.
    let mut keep = Indices::U16(Vec::with_capacity(indices.len()));
    let mut it = indices.iter();
    while let Some(a) = it.next() {
        let [b, c] = [it.next()?, it.next()?];
        let id = *panel.get(a)?;
        if id != *panel.get(b)? || id != *panel.get(c)? {
            return None;
        }
        if id == 0 {
            keep.extend([a, b, c].map(|i| i as u32));
        } else {
            counts[id] -= 1;
        }
    }
    counts.iter().all(|&n| n == 0).then_some(keep)
}

pub(super) fn fit(mesh: &mut Mesh, model: &Handle<Mesh>, ford: bool) {
    let Some(name) = model
        .path()
        .and_then(|p| p.path().file_name())
        .and_then(|s| s.to_str())
    else {
        return;
    };
    let (cut, widths): (_, &[usize]) = match (ford, name) {
        (false, "v2_market_west_europe_arcade.glb") => (Cut::Gallery, &[13, 9]),
        (false, "v2_market_west_europe_through.glb") => (Cut::Gallery, &[7, 7, 11]),
        (true, "lot-hall-league.glb") => (Cut::Council, &[7]),
        (true, "lot-market.glb" | "lot-weigh.glb") => (Cut::Fair, &[7, 5]),
        _ => return,
    };
    let triangles = |m: &Mesh| m.indices().map_or(0, |i| i.len() / 3);
    let before = triangles(mesh);
    tailor(mesh, cut, widths, name == "lot-weigh.glb");
    if std::env::var_os("EMPIRE_STREET_REVIEW").is_some() {
        info!(
            "street: awning {name} triangles={before}->{}",
            triangles(mesh)
        );
    }
}

fn tailor(mesh: &mut Mesh, cut: Cut, widths: &[usize], pavilion: bool) {
    if mesh.has_morph_targets()
        || mesh.primitive_topology() != PrimitiveTopology::TriangleList
        || mesh.attributes().count() != 6
    {
        return;
    }
    let (
        Some(Float32x3(p)),
        Some(Float32x3(n)),
        Some(Float32x2(uv)),
        Some(Float32x2(uv1)),
        Some(Float32x4(dye)),
        Some(Float32x4(_)),
        Some(indices),
    ) = (
        mesh.attribute(Mesh::ATTRIBUTE_POSITION),
        mesh.attribute(Mesh::ATTRIBUTE_NORMAL),
        mesh.attribute(Mesh::ATTRIBUTE_UV_0),
        mesh.attribute(Mesh::ATTRIBUTE_UV_1),
        mesh.attribute(Mesh::ATTRIBUTE_COLOR),
        mesh.attribute(Mesh::ATTRIBUTE_TANGENT),
        mesh.indices(),
    )
    else {
        return;
    };
    if mesh.attributes().any(|(_, stream)| stream.len() != p.len()) {
        return;
    }
    let shell = Shell { p, n, uv, uv1, dye };
    let Some(bolts) = shell.survey(cut, widths) else {
        return;
    };
    let roof = if pavilion {
        pavilion::survey(&shell)
    } else {
        Vec::new()
    };
    let expected = if cut == Cut::Gallery { 14 } else { 19 };
    let groups = bolts
        .iter()
        .map(|&start| (start, cut.stride(), expected))
        .chain(roof.iter().map(|&start| (start, 16, 8)));
    let Some(keep) = without_cloth(indices, p.len(), groups) else {
        return;
    };
    let mut cloth = Cloth::default();
    for start in bolts {
        weave::sew(&mut cloth, &shell, cut, start);
    }
    pavilion::sew(&mut cloth, &shell, &roof);
    let Some(detail) = cloth.finish(p) else {
        return;
    };
    mesh.insert_indices(keep);
    mesh.merge(&detail).expect("verified six-stream awning");
}
