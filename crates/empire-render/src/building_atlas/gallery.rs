//! Fire from the silhouette of the actual wall. The walk below a tower
//! roof need not fill its tile, and a keep can sit far behind a curtain.
//! Intersect mesh triangles with the fighting courses once per source;
//! no ECS mesh walks, raycasts or access to targets during a volley.
use bevy::prelude::*;
use std::{collections::HashMap, sync::Arc};

#[derive(Default)]
pub(super) struct Patterns(HashMap<AssetId<Mesh>, Arc<[Course]>>);

#[derive(Component, Clone)]
pub(crate) struct Gallery {
    courses: Arc<[Course]>,
    scale: Vec3,
}

struct Course {
    y: f32,
    spans: Vec<[Vec2; 2]>,
}

fn heights(role: &str) -> Option<[f32; 3]> {
    Some(match role {
        "castle" => [0.434, 0.388, 0.496],
        "stone_bastion" | "theodosian_bastion" => [0.516, 0.443, 0.587],
        "watch_tower" | "keep_tower" => [0.676, 0.619, 0.707],
        "pagoda_beacon" => [0.641, 0.533, 0.393],
        "harbor_fort" => [0.569, 0.502, 0.426],
        "town_center" => [0.485, 0.408, 0.352],
        _ => return None,
    })
}

impl Patterns {
    pub(super) fn fit(
        &mut self,
        role: &str,
        model: &Mesh3d,
        meshes: &Assets<Mesh>,
        scale: Vec3,
    ) -> Option<Gallery> {
        let layers = heights(role)?;
        let id = model.0.id();
        if let Some(courses) = self.0.get(&id) {
            return Some(Gallery {
                courses: courses.clone(),
                scale,
            });
        }
        let mesh = meshes.get(id)?;
        let points = mesh.attribute(Mesh::ATTRIBUTE_POSITION)?.as_float3()?;
        let mut faces = mesh.indices()?.iter();
        let top = points.iter().map(|p| p[1]).reduce(f32::max)?;
        if !(1.0..10.).contains(&top) {
            return None;
        }
        let mut cuts = layers.map(|f| Course {
            y: f * top,
            spans: Vec::new(),
        });
        while let Some(i) = faces.next() {
            let tri = [i, faces.next()?, faces.next()?].map(|v| points.get(v).copied());
            let [Some(a), Some(b), Some(c)] = tri else {
                return None;
            };
            let lo = a[1].min(b[1]).min(c[1]);
            let hi = a[1].max(b[1]).max(c[1]);
            for cut in &mut cuts {
                if lo <= cut.y && cut.y < hi {
                    cut.add([a, b, c].map(Vec3::from_array));
                }
            }
        }
        let courses = Arc::<[Course]>::from(cuts);
        self.0.insert(id, courses.clone());
        Some(Gallery { courses, scale })
    }
}

impl Course {
    fn add(&mut self, [a, b, c]: [Vec3; 3]) {
        let mut hits = [Vec2::ZERO; 2];
        let mut i = 0;
        for (p, q) in [(a, b), (b, c), (c, a)] {
            // Half-open ownership: a vertex on the plane belongs to
            // just one side. Flat caps and points have no firing surface.
            if (p.y > self.y) != (q.y > self.y) {
                hits[i] = p.xz().lerp(q.xz(), (self.y - p.y) / (q.y - p.y));
                i += 1;
            }
        }
        if i == 2 && hits[0].distance_squared(hits[1]) > 1e-10 {
            self.spans.push(hits);
        }
    }

    fn outer(&self, aim: Vec2, across: f32) -> Option<f32> {
        let tangent = aim.perp();
        let mut front = 0.08;
        let mut found = false;
        for &[a, b] in &self.spans {
            let x = tangent.dot(a) - across;
            let y = tangent.dot(b) - across;
            if (x > 0.) != (y > 0.) {
                let depth = a.lerp(b, x / (x - y)).dot(aim);
                if depth > front {
                    found = true;
                    front = depth;
                }
            }
        }
        found.then_some(front)
    }
}

impl Gallery {
    pub(crate) fn opening(&self, aim: Vec2, half: Vec2, lane: f32) -> Option<Vec3> {
        let scale = self.scale.xz().abs().max(Vec2::splat(0.001));
        let dir = (aim / scale).normalize_or(Vec2::Y);
        let width = dir.perp().abs().dot(half / scale);
        // A burst opens separate lanes on the same face. Try the outside
        // course first; let a recessed balcony win over a lower plinth when
        // they are within one stone of each other.
        for spread in [0.33, 0.19, 0.] {
            let across = width * lane * spread;
            let mut best = None;
            let mut score = 0.;
            for (i, layer) in self.courses.iter().enumerate() {
                if let Some(depth) = layer.outer(dir, across) {
                    let rank = depth + if i == 0 { 0.117 } else { 0. };
                    if rank > score {
                        score = rank;
                        let p = (dir * depth + dir.perp() * across) * scale + aim * 0.013;
                        best = Some(Vec3::new(p.x, layer.y * self.scale.y, p.y));
                    }
                }
            }
            if best.is_some() || lane == 0. {
                return best;
            }
        }
        None
    }
}

#[test]
fn different_lanes_reach_real_outer_faces_not_the_roof_or_the_plot_edge() {
    let mut layer = Course {
        y: 1.,
        spans: Vec::new(),
    };
    for (z, width) in [(0.45, 0.48), (0.78, 0.20)] {
        let a = Vec3::new(-width, 0., z);
        let b = Vec3::new(width, 0., z);
        let lift = Vec3::Y * 2.;
        layer.add([a, b, b + lift]);
        layer.add([b + lift, a + lift, a]);
    }
    let gallery = Gallery {
        courses: Arc::from([layer]),
        scale: Vec3::new(1., 1.4, 1.25),
    };
    for lane in [0., -1., 1.] {
        let p = gallery.opening(Vec2::Y, Vec2::ONE, lane).unwrap();
        let z = if lane == 0. { 0.78 } else { 0.45 };
        assert!(p.distance(Vec3::new(-lane * 0.33, 1.4, z * 1.25 + 0.013)) < 1e-5);
    }
    assert!(gallery.opening(-Vec2::Y, Vec2::ONE, 0.).is_none());
}
