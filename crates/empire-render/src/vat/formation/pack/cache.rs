//! Near cavalry only. Each animated vertex is expensive and triangles on
//! breastplates, capes and the mount often span wide adjacent face rings.
//! Finish a hot fan before walking out to the next ring. This is a draw
//! order heuristic, not a LOD: no triangles, seams or VAT IDs are merged.

pub(super) fn fans(faces: &[[usize; 3]], start: &[usize], incident: &[usize]) -> Vec<usize> {
    const WINDOW: usize = 16;
    let mut left: Vec<_> = start.windows(2).map(|s| s[1] - s[0]).collect();
    let mut stamp = vec![0; left.len()];
    let mut clock = WINDOW + 1;
    let mut used = vec![false; faces.len()];
    let mut frontier = Vec::with_capacity(left.len());
    let mut output = Vec::with_capacity(incident.len());
    for &seed in faces.iter().flatten() {
        if left[seed] == 0 {
            continue;
        }
        let mut current = seed;
        loop {
            for &id in &incident[start[current]..start[current + 1]] {
                if std::mem::replace(&mut used[id], true) {
                    continue;
                }
                let tri = faces[id];
                output.extend(tri);
                for v in tri {
                    left[v] -= 1;
                    if clock - stamp[v] > WINDOW {
                        stamp[v] = clock;
                        clock += 1;
                    }
                    if left[v] != 0 {
                        frontier.push(v);
                    }
                }
            }
            while frontier.last().is_some_and(|&v| left[v] == 0) {
                frontier.pop();
            }
            let Some(&next) = frontier.last() else {
                break;
            };
            current = next;
            let mut oldest = 0;
            // Prefer the oldest resident with room for the two other
            // corners of every remaining face. Bounded even for a huge fan.
            for &v in frontier.iter().rev().take(WINDOW) {
                let age = clock - stamp[v];
                if left[v] != 0 && age > oldest && age + 2 * left[v] <= WINDOW {
                    oldest = age;
                    current = v;
                }
            }
        }
    }
    debug_assert_eq!(output.len(), incident.len());
    output
}

#[cfg(test)]
mod tests {
    use super::super::adjacent;
    use std::collections::HashSet;

    fn work(stream: &[usize]) -> usize {
        let mut batch = HashSet::<usize>::new();
        let mut cost = 0;
        for tri in stream.as_chunks::<3>().0 {
            let new = tri.iter().filter(|&v| !batch.contains(v)).count();
            if batch.len() + new > 32 {
                cost += batch.len();
                batch.clear();
            }
            batch.extend(tri.iter().copied());
        }
        cost + batch.len()
    }

    #[test]
    fn fan_walk_preserves_oriented_faces_and_localizes_wide_surfaces() {
        let mut list = Vec::new();
        for row in 0..23 {
            for col in 0..23 {
                let i = row * 24 + col;
                list.extend([i, i + 24, i + 1, i + 1, i + 24, i + 25]);
            }
        }
        list.extend([0, 1, 1, 0, 1, 1, 800, 801, 802]);
        let grouped = adjacent(&list, 803, true);
        let sorted = |v: &[usize]| {
            let mut tris = v.as_chunks::<3>().0.to_vec();
            tris.sort_unstable();
            tris
        };
        assert_eq!(sorted(&list), sorted(&grouped));
        assert!(work(&grouped) < work(&adjacent(&list, 803, false)));
    }
}
