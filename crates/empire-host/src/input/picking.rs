use std::collections::BTreeMap;

use empire_contracts::generated::{DiplomaticStance, EntityKind, Vec2i};
use glam::{IVec2, Mat4, Vec2, Vec3};

use super::frame::Frame;
use crate::{runner::EntityView, view::ViewSample};

mod arcade;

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
            // The selection radius describes a court's longest side. Do
            // not let its short front steal clicks from the adjoining lane.
            let floor = if self.width_tiles != self.height_tiles && !self.gate {
                0.0
            } else {
                radius
            };
            Vec3::new(
                (self.width_tiles as f32 * 0.5).max(floor),
                2.0,
                (self.height_tiles as f32 * 0.5).max(floor),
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
    owner: i32,
    current: Vec3,
    previous: Vec3,
    shape: PickShape,
    radius_milli: i32,
    arcade: bool,
    court_progress: u16,
}

impl PickItem {
    fn bounds(&self, root: Vec3) -> Bounds {
        let mut bounds = if self.arcade {
            arcade::bounds(root, self.shape)
        } else {
            self.shape.bounds(root, self.radius_milli)
        };
        if self.court_progress < 1000 {
            // The first course is visible immediately. Approximate the
            // renderer's cut using the low end of the eight model heights
            // (4.51–4.76 for streets, 3.33–3.89 for closed courts).
            let peak = if self.arcade { 4.5 } else { 3.3 };
            let cut = 0.08 + (peak - 0.08) * f32::from(self.court_progress) / MILLI_PER_TILE;
            bounds.max.y = bounds.max.y.min(root.y + cut);
        }
        bounds
    }
}

/// Selection can see a friendly unit through a roof or tree. Commands
/// still target the surface (e.g. depositing food or attacking a wall).
#[derive(Clone, Copy)]
pub struct PickHit {
    pub target: u32,
    pub selection: u32,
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
            let item = PickItem {
                id: entity.id,
                owner: entity.owner_id,
                current,
                previous: prior,
                shape,
                radius_milli: entity.radius_milli,
                arcade: entity.look.passage(),
                court_progress: match (entity.look, entity.build_permille) {
                    (crate::runner::ActorLook::Court { .. }, Some(p)) => p.clamp(0, 1000) as u16,
                    _ => 1000,
                },
            };
            let swept = item.bounds(prior).union(item.bounds(current));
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
            self.items.push(item);
        }
    }

    pub fn cast(&self, ray: ViewRay, alpha: f32) -> Option<u32> {
        self.trace(ray, alpha, None).map(|(target, _)| target.id)
    }

    pub fn pick(&self, ray: ViewRay, alpha: f32, frame: &Frame<'_>) -> Option<PickHit> {
        let (target, body) = self.trace(ray, alpha, Some(frame))?;
        let local = frame.local_id();
        let selection = body.filter(|unit| {
            if unit.owner != local {
                return false;
            }
            // Reveal only changes a direct left-click on a friendly body.
            // Keep the tree as a harvest target, and grazes on the scenery.
            let roof = target.shape.kind == EntityKind::Building;
            let canopy = target.shape.kind == EntityKind::Resource
                && frame.by_id(target.id).is_some_and(|a| a.tags("tree"));
            (roof
                && frame.stance(local, target.owner) == DiplomaticStance::Ally
                && frame.stance(target.owner, local) == DiplomaticStance::Ally)
                || (roof || canopy)
                    && frame.by_id(unit.id).is_some_and(|actor| {
                        actor.live() && (actor.tags("military") || actor.tags("siege"))
                    })
        });
        Some(PickHit {
            target: target.id,
            selection: selection.unwrap_or(target).id,
        })
    }

    fn trace(
        &self,
        ray: ViewRay,
        alpha: f32,
        frame: Option<&Frame<'_>>,
    ) -> Option<(&PickItem, Option<&PickItem>)> {
        let (first, last) = self.bounds?.hit(ray)?;
        let a = cell(ray.get_point(first));
        let b = cell(ray.get_point(last));
        let min = a.min(b);
        let max = a.max(b);
        let mut nearest = None;
        let mut gate = None;
        let mut body = None;
        let mut ground = None;
        for z in min.y..=max.y {
            for (_, indices) in self.buckets.range((z, min.x)..=(z, max.x)) {
                for &index in indices {
                    let item = &self.items[index];
                    let root = item.previous.lerp(item.current, alpha);
                    let bounds = item.bounds(root);
                    let Some((mut distance, _)) = bounds.hit(ray) else {
                        continue;
                    };
                    if item.arcade {
                        let at =
                            *ground.get_or_insert_with(|| frame.and_then(|f| f.terrain_hit(ray)));
                        let Some(contact) = arcade::contact(bounds, ray, at) else {
                            continue;
                        };
                        distance = contact;
                    }
                    // Ignore grazing box corners. Prefer the torso nearest the
                    // cursor when two units overlap in the angled projection.
                    if item.shape.kind == EntityKind::Unit {
                        let centre = (bounds.min + bounds.max) * 0.5;
                        let radius = (bounds.max.x - centre.x).min(0.25);
                        let offset = (centre - ray.origin).cross(ray.direction);
                        let miss = offset.length_squared();
                        let candidate = (miss, distance, item.id, index);
                        if miss <= radius * radius && body.is_none_or(|prior| candidate < prior) {
                            body = Some(candidate);
                        }
                    }
                    let hit = if item.shape.gate {
                        &mut gate
                    } else {
                        &mut nearest
                    };
                    let candidate = (distance, item.id, index);
                    if hit.is_none_or(|prior| candidate < prior) {
                        *hit = Some(candidate);
                    }
                }
            }
        }
        // A wide gate under a unit does not steal the click from the unit.
        let (_, _, index) = nearest.or(gate)?;
        let target = &self.items[index];
        let body = body.map(|(_, _, _, i)| &self.items[i]);
        // Near a portal the cursor can be on a cart while the continuation
        // of the ray meets the ground beyond the lot.
        if target.arcade
            && let Some(unit) = body
            && arcade::passage(
                target.bounds(target.previous.lerp(target.current, alpha)),
                unit.previous.lerp(unit.current, alpha),
            )
        {
            return Some((unit, body));
        }
        Some((target, body))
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

#[test]
fn ordered_courts_do_not_claim_the_adjacent_half_tile() {
    for (w, h, normal) in [(4, 3, Vec3::Z), (3, 4, Vec3::X)] {
        let shape = PickShape {
            kind: EntityKind::Building,
            width_tiles: w,
            height_tiles: h,
            gate: false,
        };
        let cast = |shape: PickShape, d: f32| {
            let ray = ViewRay::new(normal * d + Vec3::Y * 3., Vec3::NEG_Y);
            shape.bounds(Vec3::ZERO, 2000).hit(ray).is_some()
        };
        assert!(cast(shape, 1.49));
        assert!(!cast(shape, 1.51));
        assert!(cast(
            PickShape {
                gate: true,
                ..shape
            },
            1.51
        ));
    }
}
