use super::*;

// Weld only for classification. Do not rewrite normals, UV seams or indices.
pub(super) fn panels(rig: &Rig<'_>) -> Option<(Vec<usize>, Vec<usize>)> {
    fn root(ids: &mut [usize], mut i: usize) -> usize {
        while ids[i] != i {
            ids[i] = ids[ids[i]];
            i = ids[i];
        }
        i
    }
    let mut seen = HashMap::with_capacity(rig.positions.len());
    let mut ids: Vec<_> = rig
        .positions
        .iter()
        .enumerate()
        .map(|(i, p)| *seen.entry(p.map(|v| (v + 0.).to_bits())).or_insert(i))
        .collect();
    let seams = ids.clone();
    for face in rig.indices.as_chunks::<3>().0 {
        let [a, b, c] = [face[0], face[1], face[2]].map(|i| i as usize);
        if a.max(b).max(c) >= ids.len() {
            return None;
        }
        let first = root(&mut ids, a);
        for i in [b, c] {
            let node = root(&mut ids, i);
            ids[node] = first;
        }
    }
    for i in 0..ids.len() {
        ids[i] = root(&mut ids, i);
    }
    Some((ids, seams))
}

// A few needle-thin triangles bridge long seams on the mantle and coat
// vents. If a curved fold would turn one inside out, restore just enough
// altitude at its short tip. Never split a UV seam to make the repair.
pub(super) fn keep_facing(rig: &Rig<'_>, seams: &[usize], out: &mut [Vec3]) {
    for _ in 0..3 {
        let mut changed = false;
        for face in rig.indices.as_chunks::<3>().0 {
            let ids = [face[0], face[1], face[2]].map(|i| seams[i as usize]);
            let [a, b, c] = ids.map(|i| Vec3::from(rig.positions[i]));
            let normal = (b - a).cross(c - a);
            // At sub-texel slivers (two near-coincident coat cuts) even
            // rounding an offset can reverse the very short edge. Keep
            // the original tracks and let adjacent triangles absorb it.
            if normal.length_squared() < 1e-18 {
                for i in ids {
                    out[i] = rig.positions[i].into();
                }
                continue;
            }
            let [a, b, c] = ids.map(|i| out[i]);
            let missing = 0.18 * normal.length_squared() - (b - a).cross(c - a).dot(normal);
            if missing <= 0. {
                continue;
            }
            let edges = [c - b, a - c, b - a];
            let moving = |j: usize| out[ids[j]] != Vec3::from(rig.positions[ids[j]]);
            let Some(first) = (0..3).find(|&j| moving(j)) else {
                continue;
            };
            let longest = (0..3).filter(|&j| moving(j)).fold(first, |best, j| {
                if edges[j].length_squared() > edges[best].length_squared() {
                    j
                } else {
                    best
                }
            });
            let tip = ids[longest];
            let grad = normal.cross(edges[longest]);
            if grad.length_squared() > 1e-28 {
                out[tip] += grad * (missing / grad.length_squared());
                changed = true;
            }
        }
        if !changed {
            break;
        }
    }
    for (i, &first) in seams.iter().enumerate() {
        out[i] = out[first];
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn slender_coat_faces_recover_without_splitting_the_uv_seam() {
        let positions = [
            [0., 0., 0.],
            [0.1, 0., 0.],
            [0., 0.001, 0.],
            [0., 0.001, 0.],
        ];
        let rig = Rig {
            positions: &positions,
            normals: &[],
            uv: &[],
            names: &[],
            joints: &[],
            weights: &[],
            indices: &[0, 1, 3],
        };
        let (parts, seams) = panels(&rig).expect("valid indices");
        assert!(parts.iter().all(|&id| id == parts[0]));
        let mut p = positions.map(Vec3::from);
        p[2].y = -0.002;
        keep_facing(&rig, &seams, &mut p);
        assert_eq!(p[2], p[3]);
        assert!(p[2].y > 0.);
        assert_eq!(p[1], Vec3::from(positions[1]));
    }
}
