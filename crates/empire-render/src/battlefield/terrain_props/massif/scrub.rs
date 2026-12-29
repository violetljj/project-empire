//! The tiny tree line gives a sense of scale to a horn. Roots land on
//! the carved ledge itself, never on the simulation's buried rock plane.
use super::{
    BattlefieldSurface, Kind, Quarry, Ridge, Rng, Spine,
    krummholz::{self, ThicketMesh},
};
use bevy::prelude::*;

// Keep the shadow and camera frusta useful. A single map-wide thicket
// made even a close duel submit every bough on the other side of the map.
#[derive(Default)]
pub(super) struct Thicket(std::collections::BTreeMap<(i32, i32), ThicketMesh>);

type Face = [[f32; 3]; 3];

/// Broad phase for the repeated root drops on a ridge. Keep the original
/// triangle order within each bin; the exact height test below is unchanged.
struct Shelves<'a> {
    faces: &'a [Face],
    bins: std::collections::HashMap<IVec2, Vec<usize>>,
}

impl<'a> Shelves<'a> {
    fn new(rock: &'a Quarry) -> Self {
        let faces = rock.xyz.as_chunks::<3>().0;
        let mut bins = std::collections::HashMap::<_, Vec<usize>>::new();
        for (i, &[a, b, c]) in faces.iter().enumerate() {
            let [a, b, c] = [a, b, c].map(|p| Vec3::from_array(p).xz());
            if (b - a).perp_dot(c - a) >= -0.0001 {
                continue;
            }
            // Include shared seams on both sides of an integer tile edge.
            let pad = Vec2::splat(0.001);
            let low = (a.min(b).min(c) - pad).floor().as_ivec2();
            let high = (a.max(b).max(c) + pad).floor().as_ivec2();
            for z in low.y..=high.y {
                for x in low.x..=high.x {
                    bins.entry(IVec2::new(x, z)).or_default().push(i);
                }
            }
        }
        Self { faces, bins }
    }

    fn bearing(&self, p: Vec2) -> Option<(f32, Vec3)> {
        let batch = self.bins.get(&p.floor().as_ivec2())?;
        sample(batch.iter().map(|&i| &self.faces[i]), p)
    }
}

#[cfg(test)]
pub(super) fn ledge(out: &Quarry, p: Vec2) -> Option<f32> {
    sample(out.xyz.as_chunks::<3>().0, p).map(|hit| hit.0)
}

fn sample<'a>(triangles: impl IntoIterator<Item = &'a Face>, p: Vec2) -> Option<(f32, Vec3)> {
    let mut hit: Option<(f32, Vec3)> = None;
    for &[a, b, c] in triangles {
        let a = Vec3::from_array(a);
        let u = Vec3::from_array(b) - a;
        let v = Vec3::from_array(c) - a;
        let d = p - a.xz();
        let w = u.xz().perp_dot(v.xz());
        if w >= -0.0001 {
            continue;
        }
        let s = d.perp_dot(v.xz()) / w;
        let t = u.xz().perp_dot(d) / w;
        if s >= 0. && t >= 0. && s + t <= 1. {
            let top = a.y + s * u.y + t * v.y;
            if hit.is_none_or(|(y, _)| top > y) {
                hit = Some((top, u.cross(v)));
            }
        }
    }
    hit
}

// Shift only the tiny, non-interactive cliff firs / junipers off the
// masonry and its work space. Try the next ledge behind the site; the
// caller still checks for actual rock at the new root. Never inspect a
// resource or move a tree a woodcutter can target.
fn shoulder(r: &Ridge, p: Vec2, seats: &[Transform]) -> Vec2 {
    for seat in seats {
        let delta = p - seat.translation.xz();
        if delta.length_squared() > 7.84 {
            continue;
        }
        let front = (seat.rotation * Vec3::Z).xz();
        let side = delta.perp_dot(front);
        let out = delta.dot(front);
        let (half, back, near) = if r.kind == Kind::Slate {
            (1.01 * seat.scale.x, 0.66, 1.43)
        } else {
            (1.34, 0.88, 1.64)
        };
        if side.abs() < half && out > -back && out < near {
            return p - front * (1.31 * (out + back) + 0.17 + 0.22 * side.abs());
        }
    }
    p
}

// A full tree needs a patch of soil, not just a single upward triangle.
// Follow naturally accumulating ledges and leave the steep slate exposed.
// In particular, do not manufacture one tiny pedestal per tree.
fn foothold(shelves: &Shelves<'_>, point: Vec2, y: f32, n: Vec3, size: f32) -> bool {
    if n.y < 0.42 {
        return false;
    }
    if n.y >= 0.75 {
        return true;
    }
    let radius = (size * 0.088).clamp(0.062, 0.154);
    let downhill = n.xz().normalize_or_zero() * radius;
    let beyond = point + downhill;
    shelves.bearing(beyond).is_some_and(|(toe, _)| {
        // Reject exposed knife edges and hanging lips. A broken terrace
        // below the crown may support little saplings but not a tall fir.
        y - toe < 0.112 + 0.69 * radius && toe - y < 0.14
    })
}

impl Thicket {
    pub(super) fn patch(&mut self, root: Vec3) -> &mut ThicketMesh {
        let key = (root.xz() / 8.).floor().as_ivec2();
        self.0.entry((key.x, key.y)).or_default()
    }

    pub(super) fn colonise(
        &mut self,
        r: &Ridge,
        spine: &Spine,
        rock: &Quarry,
        rng: &mut Rng,
        seats: &[Transform],
    ) {
        let shelves = Shelves::new(rock);
        let pine = r.kind == Kind::Slate;
        let base = r.level as f32 * super::ELEVATION_STEP;
        let phase = rng.range(-1., 1.);
        // Congregate in two distinct coves rather than following the grid.
        for &point in &spine.points {
            let s = point.dot(spine.axis) - spine.start;
            let run = s / spine.span;
            let centre = spine.sample(s);
            let edge = point - centre;
            let aspect = edge.dot(Vec2::ONE);
            let cluster = 0.54 * (run * 16. + phase).cos() + 0.46 * (run * 6.7 - phase * 2.8).sin();
            if !pine && (cluster < 0.24 || rng.float() < 0.47) {
                continue;
            }
            if aspect < -0.3 && cluster < 0.33 {
                continue;
            }
            if rng.float()
                > (if pine {
                    0.87 + 0.57 * cluster
                } else {
                    0.61 + 0.84 * cluster
                })
            {
                continue;
            }
            let mut group = point;
            if let Some(dir) = edge.try_normalize() {
                group += r.limit(point, dir * 0.62) * 0.93;
            }
            let mut size = if pine {
                rng.range(1.08, 2.04)
            } else {
                rng.range(0.40, 0.71)
            };
            let steps = if pine { 11 } else { 2 };
            for _ in 0..steps {
                let p = group + Vec2::new(rng.range(-0.46, 0.46), rng.range(-0.46, 0.46));
                let p = shoulder(r, p, seats);
                if !r.tile(p) {
                    continue;
                }
                let Some((y, plane)) = shelves.bearing(p) else {
                    continue;
                };
                if y > base + if pine { 2.57 } else { 1.04 } {
                    continue;
                }
                let root = Vec3::new(p.x, y - 0.08, p.y);
                if pine {
                    let n = plane.normalize_or(Vec3::Y);
                    if !foothold(&shelves, p, y, n, size) {
                        continue;
                    }
                    let gold = (run * 23. + phase).sin() + 0.61 * (point.x * 0.63).sin();
                    let larch = gold > 0.79 && rng.float() < 0.52;
                    let stress = ((0.79 - n.y) * 2.12).clamp(0., 1.);
                    let lean = Vec3::new(n.x, 0., n.z) * stress;
                    self.patch(root).fir(rng, root, size, larch, lean);
                } else {
                    self.patch(root).juniper(rng, root, size);
                }
                size *= 0.86;
            }
        }
    }

    pub(super) fn finish(self) -> Vec<Mesh> {
        self.0.into_values().map(ThicketMesh::finish).collect()
    }

    pub(super) fn place(patches: Vec<Mesh>, commands: &mut Commands) {
        if patches.is_empty() {
            return;
        }
        commands.queue(move |world: &mut World| {
            let mask = world
                .resource_mut::<Assets<Image>>()
                .add(krummholz::atlas());
            let m = world
                .resource_mut::<Assets<StandardMaterial>>()
                .add(StandardMaterial {
                    base_color_texture: Some(mask),
                    alpha_mode: AlphaMode::Mask(0.52),
                    cull_mode: None,
                    perceptual_roughness: 0.93,
                    reflectance: 0.18,
                    ..default()
                });
            for mesh in patches {
                let h = world.resource_mut::<Assets<Mesh>>().add(mesh);
                world.spawn((BattlefieldSurface, Mesh3d(h), MeshMaterial3d(m.clone())));
            }
        });
    }
}

#[test]
fn binned_shelves_match_exhaustive_roots_across_tile_seams() {
    use super::cut::Corner;
    let mut rock = Quarry::default();
    for (i, y) in [1.5, 3.0, 2.0, 4.0].into_iter().enumerate() {
        let point = |x, z| Corner {
            at: Vec3::new(x, y + 0.1 * z, z),
            tint: Vec3::ONE,
        };
        let a = point(-1.5 + i as f32, -1.0);
        let b = point(0.25, 2.0);
        let c = point(3.0, 0.0);
        rock.face(a, b, c, 1.);
        rock.face(c, b, a, 1.);
    }
    let shelves = Shelves::new(&rock);
    for z in -12..=20 {
        for x in -20..=28 {
            let p = Vec2::new(x as f32, z as f32) / 8.;
            assert_eq!(
                shelves.bearing(p).map(|hit| hit.0),
                ledge(&rock, p),
                "root at {p}"
            );
        }
    }
}

#[test]
fn the_highest_shelf_supports_the_root() {
    use super::cut::Corner;
    let mut quarry = Quarry::default();
    for h in [3.25, 1.75] {
        let point = |p: Vec3| Corner {
            at: p + Vec3::Y * h,
            tint: Vec3::ONE,
        };
        quarry.face(point(Vec3::ZERO), point(Vec3::Z), point(Vec3::X), 1.);
    }
    assert_eq!(ledge(&quarry, Vec2::splat(0.16)), Some(3.25));
    assert_eq!(ledge(&quarry, Vec2::ONE), None);
}
