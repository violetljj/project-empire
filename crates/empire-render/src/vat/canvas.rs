//! Recover the waterline fleet's sewn panels once, before the VAT upload.
//! Yard, bamboo battens and foot rope share the Sail joint with the cloth.
//! A joint (or team colour) alone is *not* a flexible-material mask.
use super::stride::MASK;
use bevy::{
    gltf::{Gltf, GltfSkin},
    mesh::VertexAttributeValues as V,
    prelude::*,
};
use std::collections::{BTreeMap, BTreeSet};

type Cut = [u8; 4];

// See canvas.wesl. UVs belong to the entire cut, not one dyed gore.
// The last byte is the panel's working length in 1/128 tile.
fn cut(kind: u8, u: f32, v: f32, size: f32) -> Cut {
    [
        kind,
        (u * 255.).round() as u8,
        (v * 255.).round() as u8,
        (size * 128.).round() as u8,
    ]
}

pub(super) fn rig(gltf: &Gltf, skin: &GltfSkin, source: &Mesh, vat: &mut Mesh) {
    let (
        Some(V::Float32x3(points)),
        Some(V::Uint16x4(joints)),
        Some(V::Float32x4(weights)),
        Some(V::Float32x4(dye)),
        Some(V::Uint8x4(out)),
        Some(indices),
    ) = (
        source.attribute(Mesh::ATTRIBUTE_POSITION),
        source.attribute(Mesh::ATTRIBUTE_JOINT_INDEX),
        source.attribute(Mesh::ATTRIBUTE_JOINT_WEIGHT),
        source.attribute(Mesh::ATTRIBUTE_COLOR),
        vat.attribute_mut(MASK),
        source.indices(),
    )
    else {
        return;
    };
    if !gltf.named_nodes.contains_key("Waterline rig")
        || !gltf.named_nodes.contains_key("Hull")
        || [out.len(), joints.len(), weights.len(), dye.len()]
            .iter()
            .any(|&n| n != points.len())
        || out.iter().any(|m| *m != [0; 4])
    {
        return;
    }
    let mut triangles = None;
    for name in [
        "Flag",
        "Sail",
        "Sail2",
        "Sail3",
        "SailFore",
        "SailMain",
        "SailMizzen",
        "SailGreat",
    ] {
        let Some(bone) = gltf
            .named_nodes
            .get(name)
            .and_then(|node| skin.joints.iter().position(|j| j == node))
        else {
            continue;
        };
        let members: Vec<_> = joints
            .iter()
            .zip(weights)
            .enumerate()
            .filter_map(|(i, (j, w))| (usize::from(j[0]) == bone && w[0] == 1.).then_some(i))
            .collect();
        if name == "Flag" {
            flag(points, &members, dye, out);
        } else {
            let faces = triangles.get_or_insert_with(|| indices.iter().collect::<Vec<_>>());
            sails(points, &members, faces, out);
        }
    }
}

#[derive(Default)]
struct Stitch {
    p: Vec3,
    copies: Vec<usize>,
    links: Vec<usize>,
    rim: Vec<usize>,
}

// task264_galleon::canvas duplicates the face with a constant Z offset;
// task264_fishing::linen_panel doubles it on X. Collapse thickness, UV
// splits and colour seams together. No yard has the matching two skins.
fn paired(points: &[[f32; 3]], members: &[usize], axis: usize) -> Vec<Stitch> {
    let mut layers = BTreeMap::<_, Vec<usize>>::new();
    for &i in members {
        let p = points[i];
        layers
            .entry((p[2 - axis].to_bits(), p[1].to_bits()))
            .or_default()
            .push(i);
    }
    layers
        .into_values()
        .filter_map(|copies| {
            let mut p = Vec3::from(points[copies[0]]);
            let a = p[axis];
            let b = copies.iter().map(|&i| points[i][axis]).find(|&x| x != a)?;
            if !(0.0015..0.012).contains(&(a - b).abs())
                || copies
                    .iter()
                    .any(|&i| points[i][axis] != a && points[i][axis] != b)
            {
                return None;
            }
            p[axis] = (a + b) * 0.5;
            Some(Stitch {
                p,
                copies,
                ..default()
            })
        })
        .collect()
}

// The thin strip closing the two skins collapses to a line. Follow
// that boundary, not Y bins: the lateen rows overlap in height, as do
// the lower course and topsail on the same mast.
fn trace(net: &mut [Stitch], triangles: &[usize], count: usize) {
    let mut index = vec![usize::MAX; count];
    for (k, s) in net.iter().enumerate() {
        for &i in &s.copies {
            index[i] = k;
        }
    }
    for &[a, b, c] in triangles.as_chunks::<3>().0 {
        let [a, b, c] = [a, b, c].map(|i| index.get(i).copied().unwrap_or(usize::MAX));
        if [a, b, c].contains(&usize::MAX) {
            continue;
        }
        let edge = a == b || b == c || c == a;
        for (u, v) in [(a, b), (b, c), (c, a)] {
            if u == v {
                continue;
            }
            for (i, j) in [(u, v), (v, u)] {
                if !net[i].links.contains(&j) {
                    net[i].links.push(j);
                }
                if edge && !net[i].rim.contains(&j) {
                    net[i].rim.push(j);
                }
            }
        }
    }
}

fn course(net: &[Stitch], done: &mut [bool], w: usize, h: usize) -> Option<Vec<usize>> {
    // Leftmost corner; Y breaks ties on the straight luff.
    let start = (0..net.len())
        .filter(|&i| !done[i] && net[i].rim.len() == 2)
        .min_by(|&i, &j| {
            net[i]
                .p
                .x
                .total_cmp(&net[j].p.x)
                .then(net[i].p.y.total_cmp(&net[j].p.y))
        })?;
    let mut border = vec![start];
    let mut i = net[start].rim[0];
    let perimeter = 2 * (w + h) - 4;
    while i != start {
        if border.len() >= perimeter || net[i].rim.len() != 2 {
            return None;
        }
        let prev = *border.last()?;
        border.push(i);
        i = *net[i].rim.iter().find(|&&j| j != prev)?;
    }
    if border.len() != perimeter {
        return None;
    }
    if net[border[w - 1]].p.x < net[border[perimeter + 1 - w]].p.x {
        border[1..].reverse();
    }
    // All neighbours at the next distance from a full boundary row
    // belong to one strip, regardless of the triangulation diagonal.
    let mut grid = border[..w].to_vec();
    for &k in &grid {
        done[k] = true;
    }
    for row in 0..h {
        if grid.len() != (row + 1) * w {
            return None;
        }
        grid[row * w..].sort_unstable_by(|&i, &j| net[i].p.x.total_cmp(&net[j].p.x));
        for offset in row * w..(row + 1) * w {
            for &next in &net[grid[offset]].links {
                if !done[next] {
                    done[next] = true;
                    grid.push(next);
                }
            }
        }
    }
    if grid.len() != w * h {
        return None;
    }
    if net[grid[0]].p.y > net[grid[w]].p.y {
        grid.reverse();
        for row in grid.chunks_exact_mut(w) {
            row.reverse();
        }
    }
    for (k, &j) in grid.iter().enumerate() {
        let x = k % w;
        let y = k / w;
        let edge = x == 0 || x + 1 == w || y == 0 || y + 1 == h;
        if net[j].rim.len() != 2 * usize::from(edge)
            || (x > 0 && net[j].p.x <= net[grid[k - 1]].p.x)
            || (y > 0 && net[j].p.y <= net[grid[k - w]].p.y)
        {
            return None;
        }
    }
    Some(grid)
}

fn sails(points: &[[f32; 3]], members: &[usize], triangles: &[usize], out: &mut [Cut]) {
    let mut net = paired(points, members, 2);
    // Paired station counts in the shipped waterline cuts. Unknown
    // rigs, including the three felt roofs also named Sail, stay rigid.
    let (w, h) = match net.len() {
        90 => (9, 5), // two separate courses
        88 => (11, 8),
        77 => (11, 7),
        70 => (10, 7),
        63 => (9, 7),
        56 => (8, 7),
        28 => (7, 4),
        24 => (6, 4),
        0 => {
            sprit(points, members, out);
            return;
        }
        _ => return,
    };
    trace(&mut net, triangles, points.len());
    let mut done = vec![false; net.len()];
    for _ in 0..net.len() / (w * h) {
        let Some(grid) = course(&net, &mut done, w, h) else {
            return;
        };
        let yard = net[grid[w - 1]].p - net[grid[0]].p;
        let kind = match (w, h) {
            (8, 7) => 242,                       // battened lug
            (11, 7) => 243,                      // reverse-set reed sail
            _ if yard.z < -0.55 * yard.x => 241, // oblique
            _ if yard.z > 0. => 245,             // western foremast
            _ => 240,
        };
        for (k, &i) in grid.iter().enumerate() {
            let u = (k % w) as f32 / (w - 1) as f32;
            let v = (k / w) as f32 / (h - 1) as f32;
            // A lateen narrows sharply near the yard. Taking the same
            // load as its centre can double the shortest diagonal there.
            let pitch = net[i]
                .links
                .iter()
                .map(|&j| net[j].p.distance_squared(net[i].p))
                .fold(f32::INFINITY, f32::min)
                .sqrt();
            let mask = cut(kind, u, v, pitch * (h.min(w) - 1) as f32);
            for &j in &net[i].copies {
                out[j] = mask;
            }
        }
    }
}

fn sprit(points: &[[f32; 3]], members: &[usize], out: &mut [Cut]) {
    // West fishing boat: seven columns meet a single clew.
    let mut net = paired(points, members, 0);
    if net.len() != 36 {
        return;
    }
    net.sort_unstable_by(|a, b| b.p.z.total_cmp(&a.p.z).then(a.p.y.total_cmp(&b.p.y)));
    if net[..35]
        .as_chunks::<5>()
        .0
        .iter()
        .any(|col| col.iter().any(|p| p.p.z != col[0].p.z))
    {
        return;
    }
    for (i, s) in net[..35].iter().enumerate() {
        let foot = i / 5 * 5;
        let height = net[foot + 4].p.y - net[foot].p.y;
        let mask = cut(244, (i / 5) as f32 / 7., (i % 5) as f32 / 4., height);
        for &j in &s.copies {
            out[j] = mask;
        }
    }
    for &j in &net[35].copies {
        out[j] = cut(244, 1., 0., 0.);
    }
}

fn flag(points: &[[f32; 3]], members: &[usize], dye: &[[f32; 4]], out: &mut [Cut]) {
    let mut sewn = BTreeSet::new();
    let mut lo = Vec3::splat(f32::INFINITY);
    let mut hi = -lo;
    for &i in members {
        if dye[i][0] > 0.5 {
            let p = Vec3::from(points[i]);
            lo = lo.min(p);
            hi = hi.max(p);
            sewn.insert(points[i].map(f32::to_bits));
        }
    }
    let size = hi - lo;
    if size.min_element() <= 0. {
        return;
    }
    let (kind, length, badge) = match (sewn.len(), size.x > size.z) {
        (70, true) => (246, size.xz().length(), true),
        (14 | 20, false) => (247, size.z, false),
        (36, false) => (250, size.z, true),      // sewn chevrons, not a blank signal
        (28 | 36, true) => (248, size.y, false), // hung from a crosspiece
        (196, false) => (249, size.z, false),    // ferry: rigid staff, finial and wire
        _ => return,
    };
    for &i in members {
        let p = Vec3::from(points[i]);
        let cloth = sewn.contains(&points[i].map(f32::to_bits));
        let u = match kind {
            // Match the skins exactly across their thickness. Project
            // the raised seals along the fly, not their face offset.
            246 if !cloth => (p.x - lo.x + 0.70 * (hi.z - p.z)) / (size.x + 0.70 * size.z),
            246 | 248 => (p.x - lo.x) / size.x,
            _ => (hi.z - p.z) / size.z,
        };
        let v = (hi.y - p.y) / size.y;
        let applique = badge
            && (0.10..0.90).contains(&u)
            && (0.08..0.92).contains(&v)
            && p.distance_squared(p.clamp(lo, hi)) < 0.02 * 0.02;
        if cloth || applique {
            out[i] = cut(kind, u, v, length);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reefed_course_crosses_uv_seams_but_not_its_yard() {
        // Seven by four, two skins and a strip closing the perimeter.
        // Rows overlap vertically: a simple Y sort would tear this cut.
        let mut points = vec![];
        for z in [0., -0.006] {
            for y in 0..4 {
                for x in 0..7 {
                    let x = x as f32 * 0.1;
                    points.push([x, y as f32 * 0.1 + x * 0.33, z - 0.18 * x]);
                }
            }
        }
        points.extend([points[10], [0., 0.32, 0.02], [0.6, 0.52, -0.08]]);
        let members: Vec<_> = (0..points.len()).collect();
        let mut indices = vec![];
        for y in 0..3 {
            for x in 0..6 {
                let i = y * 7 + x;
                indices.extend([i, i + 1, i + 8, i, i + 8, i + 7]);
            }
        }
        let edge = [
            0, 1, 2, 3, 4, 5, 6, 13, 20, 27, 26, 25, 24, 23, 22, 21, 14, 7, 0,
        ];
        for ab in edge.windows(2) {
            let (i, j) = (ab[0], ab[1]);
            indices.extend([i, j, j + 28, i, j + 28, i + 28]);
        }
        let mut out = vec![[0; 4]; points.len()];
        sails(&points, &members, &indices, &mut out);
        assert_eq!(out[10][..3], [240, 128, 85]);
        assert_eq!(out[10], out[38]);
        assert_eq!(out[10], out[56]);
        assert_eq!(out[27][..3], [240, 255, 255]);
        assert_eq!(out[57..], [[0; 4]; 2]);
        points[38][1] += 0.005;
        out.fill([0; 4]);
        sails(&points, &members, &indices, &mut out);
        assert!(out.iter().all(|m| *m == [0; 4]));
    }

    #[test]
    fn ferry_hoist_and_cable_have_different_bindings() {
        let mut points = vec![];
        for x in [0., 0.001] {
            for u in 0..14 {
                for v in 0..7 {
                    points.push([x, 1. - 0.025 * v as f32, -0.015 * u as f32]);
                }
            }
        }
        let mut dye = vec![[1.; 4]; points.len()];
        points.extend([[0., 1.01, -0.08], [0., 0.83, 0.]]);
        dye.extend([[0.; 4]; 2]);
        let members: Vec<_> = (0..points.len()).collect();
        let mut out = vec![[0; 4]; points.len()];
        flag(&points, &members, &dye, &mut out);
        assert_eq!(out[6][..3], [249, 0, 255]);
        assert_eq!(out[97][..3], [249, 255, 255]);
        assert_eq!(out[97], out[195]);
        assert_eq!(out[196..], [[0; 4]; 2]);
    }
}
