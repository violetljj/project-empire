use std::collections::BTreeMap;

use empire_contracts::generated::{EntityKind, Vec2i};
use glam::{IVec2, Mat4, Vec2, Vec3};

use crate::{runner::EntityView, view::ViewSample};

pub(super) const MILLI_PER_TILE: f32 = 1_000.0;
const PICK_CELL_TILES: f32 = 4.0;

#[derive(Clone, Copy)]
pub struct ViewRay {
    pub origin: Vec3,
    pub direction: Vec3,
}

impl ViewRay {
    /// Construct a forward ray using a unit direction in render-world coordinates.
    pub fn new(origin: Vec3, direction: Vec3) -> Self {
        Self { origin, direction }
    }

    pub(super) fn get_point(self, distance: f32) -> Vec3 {
        self.origin + self.direction * distance
    }
}

#[derive(Clone, Copy)]
pub struct ScreenRect {
    pub min: Vec2,
    pub max: Vec2,
}

impl ScreenRect {
    pub fn from_corners(a: Vec2, b: Vec2) -> Self {
        Self {
            min: a.min(b),
            max: a.max(b),
        }
    }

    pub fn contains(self, point: Vec2) -> bool {
        self.min.cmple(point).all() && point.cmple(self.max).all()
    }

    fn size(self) -> Vec2 {
        self.max - self.min
    }
}

pub struct ScreenProjection {
    clip_from_world: Mat4,
    pub viewport: ScreenRect,
}

impl ScreenProjection {
    pub fn new(clip_from_world: Mat4, viewport: ScreenRect) -> Self {
        Self {
            clip_from_world,
            viewport,
        }
    }

    pub fn project(&self, point: Vec3) -> Option<Vec2> {
        let ndc = self.clip_from_world.project_point3(point);
        (ndc.is_finite() && (0.0..=1.0).contains(&ndc.z)).then(|| {
            let screen = Vec2::new(ndc.x, -ndc.y) * 0.5 + Vec2::splat(0.5);
            self.viewport.min + screen * self.viewport.size()
        })
    }
}

#[derive(Clone, Copy)]
struct Bounds {
    min: Vec3,
    max: Vec3,
}

impl Bounds {
    fn union(self, other: Self) -> Self {
        Self {
            min: self.min.min(other.min),
            max: self.max.max(other.max),
        }
    }

    fn hit(self, ray: ViewRay) -> Option<(f32, f32)> {
        let mut near: f32 = 0.0;
        let mut far = f32::INFINITY;
        for axis in 0..3 {
            let start = ray.origin[axis];
            let direction = ray.direction[axis];
            if direction.abs() < f32::EPSILON {
                if start < self.min[axis] || start > self.max[axis] {
                    return None;
                }
                continue;
            }
            let a = (self.min[axis] - start) / direction;
            let b = (self.max[axis] - start) / direction;
            near = near.max(a.min(b));
            far = far.min(a.max(b));
            if near > far {
                return None;
            }
        }
        Some((near, far))
    }
}

#[derive(Clone, Copy)]
pub struct PickShape {
    pub kind: EntityKind,
    pub width_tiles: i32,
    pub height_tiles: i32,
    pub gate: bool,
}

impl PickShape {
    pub const UNIT: Self = Self {
        kind: EntityKind::Unit,
        width_tiles: 1,
        height_tiles: 1,
        gate: false,
    };

    fn bounds(self, root: Vec3, radius_milli: i32) -> Bounds {
        let radius = (radius_milli as f32 / MILLI_PER_TILE).max(0.18);
        let size = if self.kind == EntityKind::Building {
            Vec3::new(
                (self.width_tiles as f32 * 0.5).max(radius),
                2.0,
                (self.height_tiles as f32 * 0.5).max(radius),
            )
        } else {
            Vec3::new(radius, (radius * 2.0).max(0.95), radius)
        };
        Bounds {
            min: root - Vec3::new(size.x, 0.0, size.z),
            max: root + size,
        }
    }
}

struct PickItem {
    id: u32,
    current: Vec3,
    previous: Vec3,
    shape: PickShape,
    radius_milli: i32,
}

#[derive(Default)]
pub struct PickGrid {
    items: Vec<PickItem>,
    buckets: BTreeMap<(i32, i32), Vec<usize>>,
    bounds: Option<Bounds>,
}

impl PickGrid {
    pub fn rebuild(
        &mut self,
        sample: &ViewSample,
        mut shape_for: impl FnMut(&EntityView) -> Option<PickShape>,
    ) {
        self.items.clear();
        self.buckets.clear();
        self.bounds = None;
        let mut previous = sample.previous.entities.iter().peekable();
        for entity in &sample.current.entities {
            while previous.peek().is_some_and(|prior| prior.id < entity.id) {
                previous.next();
            }
            let Some(shape) = shape_for(entity) else {
                continue;
            };
            let current = world_position(entity);
            let prior = previous
                .peek()
                .filter(|prior| prior.id == entity.id)
                .map_or(current, |prior| world_position(prior));
            let swept = shape
                .bounds(prior, entity.radius_milli)
                .union(shape.bounds(current, entity.radius_milli));
            self.bounds = Some(self.bounds.map_or(swept, |bounds| bounds.union(swept)));
            let (min, max) = (cell(swept.min), cell(swept.max));
            for z in min.y..=max.y {
                for x in min.x..=max.x {
                    self.buckets
                        .entry((z, x))
                        .or_default()
                        .push(self.items.len());
                }
            }
            self.items.push(PickItem {
                id: entity.id,
                current,
                previous: prior,
                shape,
                radius_milli: entity.radius_milli,
            });
        }
    }

    pub fn cast(&self, ray: ViewRay, alpha: f32) -> Option<u32> {
        let (first, last) = self.bounds?.hit(ray)?;
        let a = cell(ray.get_point(first));
        let b = cell(ray.get_point(last));
        let min = a.min(b);
        let max = a.max(b);
        let mut nearest: Option<(f32, u32)> = None;
        let mut gate: Option<(f32, u32)> = None;
        for z in min.y..=max.y {
            for (_, indices) in self.buckets.range((z, min.x)..=(z, max.x)) {
                for &index in indices {
                    let item = &self.items[index];
                    let root = item.previous.lerp(item.current, alpha);
                    let Some((distance, _)) = item.shape.bounds(root, item.radius_milli).hit(ray)
                    else {
                        continue;
                    };
                    let hit = if item.shape.gate {
                        &mut gate
                    } else {
                        &mut nearest
                    };
                    if hit.is_none_or(|prior| (distance, item.id) < prior) {
                        *hit = Some((distance, item.id));
                    }
                }
            }
        }
        // A wide gate under a unit does not steal the click from the unit.
        nearest.or(gate).map(|(_, id)| id)
    }
}

fn cell(point: Vec3) -> IVec2 {
    (Vec2::new(point.x, point.z) / PICK_CELL_TILES)
        .floor()
        .as_ivec2()
}

fn world_position(view: &EntityView) -> Vec3 {
    Vec3::new(view.x as f32, view.z as f32, view.y as f32) / MILLI_PER_TILE
}

pub fn positions(sample: &ViewSample) -> impl Iterator<Item = (&EntityView, Vec3)> {
    let mut previous = sample.previous.entities.iter().peekable();
    sample.current.entities.iter().map(move |view| {
        while previous.peek().is_some_and(|prior| prior.id < view.id) {
            previous.next();
        }
        let current = world_position(view);
        let root = previous
            .peek()
            .filter(|prior| prior.id == view.id)
            .map_or(current, |prior| {
                world_position(prior).lerp(current, sample.alpha)
            });
        (view, root)
    })
}

pub(super) fn projected_bounds(
    projection: &ScreenProjection,
    root: Vec3,
    shape: PickShape,
    radius_milli: i32,
) -> Option<ScreenRect> {
    let Bounds { min, max } = shape.bounds(root, radius_milli);
    let mut points = [min.x, max.x]
        .into_iter()
        .flat_map(|x| [min.y, max.y].into_iter().map(move |y| (x, y)))
        .flat_map(|(x, y)| [min.z, max.z].into_iter().map(move |z| Vec3::new(x, y, z)))
        .filter_map(|point| projection.project(point));
    let first = points.next()?;
    Some(
        points.fold(ScreenRect::from_corners(first, first), |mut rect, point| {
            rect.min = rect.min.min(point);
            rect.max = rect.max.max(point);
            rect
        }),
    )
}

pub(super) fn overlap(a: ScreenRect, b: ScreenRect) -> bool {
    a.min.cmple(b.max).all() && b.min.cmple(a.max).all()
}

pub fn milli(point: Vec3) -> Vec2i {
    Vec2i {
        x: (point.x * MILLI_PER_TILE + 0.5).floor() as i32,
        y: (point.z * MILLI_PER_TILE + 0.5).floor() as i32,
    }
}

pub fn plane_hit(ray: ViewRay, elevation: f32) -> Option<Vec3> {
    if ray.direction.y.abs() < f32::EPSILON {
        return None;
    }
    let distance = (elevation - ray.origin.y) / ray.direction.y;
    (distance >= 0.0).then(|| ray.get_point(distance))
}
