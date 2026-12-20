use empire_contracts::generated::TerrainType;
use glam::Vec3;

use super::picking::ViewRay;

const ELEVATION_STEP: f32 = 0.75;
const WATER_DEPTH: f32 = 0.29;

fn water(kind: TerrainType) -> bool {
    matches!(kind, TerrainType::DeepWater | TerrainType::ShallowWater)
}

/// Reconstruct a continuous grassy slope from discrete playable bands.
/// The renderer and the input ray use the same tile-centre filter. A missing
/// neighbour (rock, water, unknown) never pulls the beach or the cliff lip.
/// Integer weights are a compact bell with a two-tile radius.
#[inline]
pub fn graded_elevation(level: i32, sample: impl Fn(i32, i32) -> Option<i32>) -> f32 {
    let mut shift = 0;
    for z in -2..=2 {
        for x in -2..=2 {
            let (weight, reach) = match x * x + z * z {
                1 => (8, 1),
                2 => (6, 1),
                4 => (4, 2),
                5 => (2, 2),
                _ => continue,
            };
            match sample(x, z) {
                Some(h) if (h - level).abs() <= reach => shift += (h - level) * weight,
                _ if reach == 1 => return level as f32,
                _ => {}
            }
        }
    }
    level as f32 + (shift as f32 * 0.01).clamp(-0.64, 0.64)
}

fn hard(t: TerrainType) -> bool {
    water(t) || t == TerrainType::Rock
}

fn corner(
    x: i32,
    y: i32,
    tile: &impl Fn(i32, i32) -> Option<(TerrainType, i32)>,
    current: (TerrainType, i32),
    (width, height): (i32, i32),
) -> (Vec3, Vec3) {
    let mut ground = 0.0;
    let mut wet_height = 0.0;
    let mut wet_count = 0;
    for dy in [-1, 0] {
        for dx in [-1, 0] {
            // Clamp the centre, not the filter offsets: otherwise a
            // virtual row outside the map softens its last real cliff.
            let u = (x + dx).clamp(0, width - 1);
            let v = (y + dy).clamp(0, height - 1);
            let known = tile(u, v);
            let (kind, elevation) = known.unwrap_or(current);
            let height = if hard(kind) || known.is_none() {
                elevation as f32
            } else {
                graded_elevation(elevation, |i, j| {
                    let (sx, sy) = (u + i, v + j);
                    if !(0..width).contains(&sx) || !(0..height).contains(&sy) {
                        return None;
                    }
                    let (surface, h) = tile(sx, sy)?;
                    (!hard(surface)).then_some(h)
                })
            } * ELEVATION_STEP;
            ground += (height
                - if kind == TerrainType::DeepWater {
                    0.19
                } else {
                    0.0
                })
                * 0.25;
            if water(kind) {
                wet_count += 1;
                wet_height += height + WATER_DEPTH;
            }
        }
    }
    let surface = if wet_count == 0 {
        ground
    } else {
        wet_height / wet_count as f32
    };
    (
        Vec3::new(x as f32, ground, y as f32),
        Vec3::new(x as f32, surface, y as f32),
    )
}

fn ray_triangle(ray: ViewRay, a: Vec3, b: Vec3, c: Vec3) -> Option<Vec3> {
    let (ab, ac) = (b - a, c - a);
    let p = ray.direction.cross(ac);
    let determinant = ab.dot(p);
    if determinant <= f32::EPSILON {
        return None;
    }
    let from_a = ray.origin - a;
    let u = from_a.dot(p) / determinant;
    if !(0.0..=1.0).contains(&u) {
        return None;
    }
    let q = from_a.cross(ab);
    let v = ray.direction.dot(q) / determinant;
    let distance = ac.dot(q) / determinant;
    (v >= 0.0 && u + v <= 1.0 && distance >= 0.0).then(|| ray.get_point(distance))
}

/// Logical ground follows the browser's tile triangles and water fans. Only revealed
/// tiles participate. A hidden neighbor inherits the known tile's edge height.
pub(super) fn hit(
    ray: ViewRay,
    width: i32,
    height: i32,
    tile: impl Fn(i32, i32) -> Option<(TerrainType, i32)>,
) -> Option<Vec3> {
    if ray.direction.y >= -f32::EPSILON || width <= 0 || height <= 0 {
        return None;
    }
    let begin =
        super::picking::plane_hit(ray, 5.0 * ELEVATION_STEP + WATER_DEPTH).unwrap_or(ray.origin);
    let end = super::picking::plane_hit(ray, -1.0)?;
    let left = (begin.x.min(end.x).ceil() as i32 - 1).max(0);
    let right = (begin.x.max(end.x).floor() as i32).min(width - 1);
    let top = (begin.z.min(end.z).ceil() as i32 - 1).max(0);
    let bottom = (begin.z.max(end.z).floor() as i32).min(height - 1);
    let mut closest = None::<Vec3>;
    let mut visit = |a, b, c| {
        if let Some(point) = ray_triangle(ray, a, b, c)
            && closest.is_none_or(|current| point.y > current.y)
        {
            closest = Some(point);
        }
    };
    for y in top..=bottom {
        for x in left..=right {
            let Some(current) = tile(x, y) else { continue };
            let [nw, sw, se, ne] = [(x, y), (x, y + 1), (x + 1, y + 1), (x + 1, y)]
                .map(|(x, y)| corner(x, y, &tile, current, (width, height)));
            visit(nw.0, sw.0, ne.0);
            visit(ne.0, sw.0, se.0);
            if water(current.0) {
                let center = Vec3::new(
                    x as f32 + 0.5,
                    current.1 as f32 * ELEVATION_STEP + WATER_DEPTH,
                    y as f32 + 0.5,
                );
                visit(center, nw.1, sw.1);
                visit(center, sw.1, se.1);
                visit(center, se.1, ne.1);
                visit(center, ne.1, nw.1);
            }
        }
    }
    closest
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn soft_bands_keep_their_plateau_and_never_pull_a_waterline() {
        let hillside = |x: i32| if x >= 0 { 2 } else { 1 };
        let sample = |x| graded_elevation(hillside(x), |dx, _| Some(hillside(x + dx)));
        assert_eq!(sample(-3), 1.);
        assert_eq!(sample(2), 2.);
        assert!(sample(-2) < sample(-1) && sample(-1) < sample(0));
        assert!((sample(0) - sample(-1)) < 0.5);
        assert_eq!(graded_elevation(1, |x, _| (x != 1).then_some(2)), 1.);
        assert_eq!(graded_elevation(1, |_, _| Some(3)), 1.);
    }

    #[test]
    fn intersects_sloped_ground_and_the_water_surface() {
        let ray = ViewRay::new(Vec3::new(0.75, 5.0, 0.5), Vec3::NEG_Y);
        let hillside = hit(ray, 2, 1, |x, _| Some((TerrainType::Grass, 2 * x))).unwrap();
        assert!((hillside.y - 0.5625).abs() < 0.0001);
        let pond = hit(ray, 2, 1, |_, _| Some((TerrainType::ShallowWater, 0))).unwrap();
        assert!((pond.y - WATER_DEPTH).abs() < 0.0001);
        assert!(hit(ray, 2, 1, |_, _| None).is_none());
    }
}
