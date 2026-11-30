#[path = "haul_field.rs"]
mod field;

use super::TacticalFrame;
use crate::engine::VisibleEntityView as Unit;
use crate::math::milli_to_tile;
use empire_contracts::generated::{EntityDef, EntityDefFootprintShape, ResourceType, Vec2i};
use field::{Footprint, HAUL_RADIUS, HaulField};
use std::collections::{BTreeMap, VecDeque};

const RESOURCE_WALL: u32 = u32::MAX;
const PREVIOUS_RESOURCE_WALL: u32 = u32::MAX - 1;
const FIELD_CACHE: usize = 16;

#[derive(Clone, Copy, PartialEq, Eq)]
struct ResourceShape {
    width: i32,
    height: i32,
    tree: bool,
}

impl ResourceShape {
    fn from_def(def: Option<&EntityDef>) -> Self {
        let grid = def.filter(|d| {
            d.footprint.shape == EntityDefFootprintShape::Grid && d.footprint.blocks_movement
        });
        if let Some(def) = grid {
            Self {
                width: def.footprint.tiles_x.unwrap_or(1),
                height: def.footprint.tiles_y.unwrap_or(1),
                tree: def
                    .resource_node
                    .as_ref()
                    .is_some_and(|r| r.resource_type == ResourceType::Wood),
            }
        } else {
            Self {
                width: 0,
                height: 0,
                tree: false,
            }
        }
    }
}

struct ResourceSite {
    id: String,
    x: i32,
    y: i32,
    shape: ResourceShape,
}

/// Routing from the observed resource and building footprints. Terrain and
/// unseen objects never enter this grid, matching the TS harvesting planner.
#[derive(Default)]
pub struct HarvestRoutes {
    width: i32,
    height: i32,
    raster: Vec<u32>,
    generation: u32,
    building_cells: Vec<usize>,
    previous_buildings: Vec<usize>,
    resource_cells: Vec<usize>,
    next_resource_cells: Vec<usize>,
    resource_sites: Vec<ResourceSite>,
    dirty_bins: Vec<bool>,
    work_areas: Vec<bool>,
    columns: i32,
    tree_bins: Vec<Vec<usize>>,
    other_resources: Vec<usize>,
    fields: BTreeMap<u32, HaulField>,
    field_order: VecDeque<u32>,
    remote: Option<HaulField>,
}

impl HarvestRoutes {
    pub fn observe(&mut self, frame: &TacticalFrame<'_>, nodes: &[&Unit]) {
        self.begin(frame.view.map_width, frame.view.map_height);
        self.observe_resources(frame, nodes);
        for &point in frame.own.items() {
            if let Some(def) = frame.definition(point)
                && def.footprint.blocks_movement
                && def.footprint.shape == EntityDefFootprintShape::Grid
            {
                self.block(Footprint::of(point, def));
            }
        }
        self.finish();
    }

    fn begin(&mut self, width: i32, height: i32) {
        if width != self.width
            || height != self.height
            || self.generation + 1 == PREVIOUS_RESOURCE_WALL
        {
            *self = Self::default();
            self.width = width;
            self.height = height;
            self.columns = (width + 7) / 8;
            let bins = (self.columns * ((height + 7) / 8)) as usize;
            self.raster.resize((width * height) as usize, 0);
            self.work_areas.resize(bins, false);
            self.dirty_bins.resize(bins, false);
            self.tree_bins.resize_with(bins, Vec::new);
        }
        self.generation += 1;
        std::mem::swap(&mut self.previous_buildings, &mut self.building_cells);
        self.building_cells.clear();
        self.dirty_bins.fill(false);
        self.work_areas.fill(false);
    }

    fn observe_resources(&mut self, frame: &TacticalFrame<'_>, nodes: &[&Unit]) {
        let shapes: BTreeMap<_, _> = nodes
            .iter()
            .map(|n| n.def_id.as_str())
            .map(|id| {
                (
                    id,
                    ResourceShape::from_def(frame.view.resolved_defs.get(id)),
                )
            })
            .collect();
        let unchanged = nodes.len() == self.resource_sites.len()
            && nodes
                .iter()
                .zip(&self.resource_sites)
                .all(|(node, previous)| {
                    node.def_id == previous.id
                        && shapes[node.def_id.as_str()] == previous.shape
                        && (previous.shape.width == 0
                            || (node.x == previous.x && node.y == previous.y))
                });
        if unchanged {
            return;
        }
        let previous = std::mem::take(&mut self.resource_cells);
        for &cell in &previous {
            self.raster[cell] = PREVIOUS_RESOURCE_WALL;
        }
        let mut next = std::mem::take(&mut self.next_resource_cells);
        next.clear();
        self.other_resources.clear();
        for bin in &mut self.tree_bins {
            bin.clear();
        }
        self.resource_sites.clear();
        for (index, &node) in nodes.iter().enumerate() {
            let shape = shapes[node.def_id.as_str()];
            self.resource_sites.push(ResourceSite {
                id: node.def_id.clone(),
                x: node.x,
                y: node.y,
                shape,
            });
            if shape.tree {
                let bin = self.bin(node.x, node.y);
                if let Some(list) = bin.and_then(|b| self.tree_bins.get_mut(b)) {
                    list.push(index);
                }
            } else {
                self.other_resources.push(index);
            }
            if shape.width == 0 {
                continue;
            }
            let left = milli_to_tile(node.x - shape.width * 500);
            let top = milli_to_tile(node.y - shape.height * 500);
            let from = 0.max(left);
            let to = self.width.min(left + shape.width);
            for y in top.max(0)..self.height.min(top + shape.height) {
                for x in from..to {
                    let index = (y * self.width + x) as usize;
                    let old = self.raster[index];
                    if old == RESOURCE_WALL {
                        continue;
                    }
                    if old != PREVIOUS_RESOURCE_WALL {
                        self.mark_changed(index);
                    }
                    self.raster[index] = RESOURCE_WALL;
                    next.push(index);
                }
            }
        }
        for &cell in &previous {
            if self.raster[cell] == PREVIOUS_RESOURCE_WALL {
                self.raster[cell] = 0;
                self.mark_changed(cell);
            }
        }
        self.resource_cells = next;
        self.next_resource_cells = previous;
    }

    pub fn resource_order(&self, remote_wood: bool) -> impl Iterator<Item = usize> + '_ {
        let non_wood = self
            .other_resources
            .iter()
            .copied()
            .filter(move |_| !remote_wood);
        non_wood.chain(
            self.tree_bins
                .iter()
                .zip(&self.work_areas)
                .filter(move |(_, active)| **active != remote_wood)
                .flat_map(|(nodes, _)| nodes.iter().copied()),
        )
    }

    fn block(&mut self, shape: Footprint) {
        for y in shape.y.max(0)..self.height.min(shape.y + shape.height) {
            for x in shape.x.max(0)..self.width.min(shape.x + shape.width) {
                let index = (y * self.width + x) as usize;
                let last = self.raster[index];
                if last == self.generation || last == RESOURCE_WALL {
                    continue;
                }
                if last != self.generation - 1 {
                    self.mark_changed(index);
                }
                self.raster[index] = self.generation;
                self.building_cells.push(index);
            }
        }
    }

    fn mark_changed(&mut self, index: usize) {
        let width = self.width as usize;
        let bin = (index / width / 8) * (self.columns as usize) + index % width / 8;
        self.dirty_bins[bin] = true;
    }

    fn finish(&mut self) {
        for index in 0..self.previous_buildings.len() {
            let cell = self.previous_buildings[index];
            if self.raster[cell] == self.generation - 1 {
                self.mark_changed(cell);
            }
        }
        if self.dirty_bins.iter().all(|&dirty| !dirty) {
            return;
        }
        for field in self.fields.values_mut() {
            if field.dirty {
                continue;
            }
            field.dirty = (field.top / 8..=field.bottom / 8).any(|row| {
                (field.left / 8..=field.right / 8)
                    .any(|col| self.dirty_bins[(row * self.columns + col) as usize])
            });
        }
        if let Some(field) = &mut self.remote {
            field.dirty = true;
        }
    }

    pub fn mark_work_area(&mut self, unit: &Unit, radius: i32) {
        let x = milli_to_tile(unit.x);
        let y = milli_to_tile(unit.y);
        let left = 0.max((x - radius).div_euclid(8));
        let right = (self.columns - 1).min((x + radius).div_euclid(8));
        let bottom = ((self.height - 1) / 8).min((y + radius).div_euclid(8));
        for row in 0.max((y - radius).div_euclid(8))..=bottom {
            for col in left..=right {
                self.work_areas[(row * self.columns + col) as usize] = true;
            }
        }
    }

    pub fn in_work_area(&self, unit: &Unit) -> bool {
        self.bin(unit.x, unit.y)
            .is_some_and(|bin| self.work_areas[bin])
    }

    fn bin(&self, x: i32, y: i32) -> Option<usize> {
        let (x, y) = (milli_to_tile(x), milli_to_tile(y));
        ((0..self.width).contains(&x) && (0..self.height).contains(&y))
            .then_some((y / 8 * self.columns + x / 8) as usize)
    }

    pub fn open_faces(&self, at: &Vec2i) -> i32 {
        let x = milli_to_tile(at.x);
        let y = milli_to_tile(at.y);
        let result = [(x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)]
            .into_iter()
            .filter(|&(tx, ty)| {
                (0..self.width).contains(&tx)
                    && (0..self.height).contains(&ty)
                    && !blocked(
                        self.raster[(ty * self.width + tx) as usize],
                        self.generation,
                    )
            })
            .count();
        result as i32
    }

    pub fn distance(
        &mut self,
        depot: &Unit,
        def: &EntityDef,
        node: &Unit,
        target_def: &EntityDef,
    ) -> Option<i64> {
        let footprint = Footprint::of(depot, def);
        let tree = Footprint::of(node, target_def);
        let (generation, raster) = (self.generation, &self.raster);
        let is_blocked = |cell: usize| blocked(raster[cell], generation);
        if !self.fields.contains_key(&depot.id) {
            let field = if self.field_order.len() >= FIELD_CACHE {
                self.field_order
                    .pop_front()
                    .and_then(|id| self.fields.remove(&id))
            } else {
                None
            };
            self.fields.insert(
                depot.id,
                field.unwrap_or_else(|| HaulField::new(HAUL_RADIUS)),
            );
            self.field_order.push_back(depot.id);
        }
        let field = self.fields.get_mut(&depot.id)?;
        field.prepare(footprint, self.width, self.height, is_blocked);
        let mut depth = field.distance(tree, is_blocked);
        if field.could_shorten_outside(tree, depth) {
            let radius = self.width.max(self.height);
            let remote = self.remote.get_or_insert_with(|| HaulField::new(radius));
            remote.prepare(footprint, self.width, self.height, is_blocked);
            depth = remote.distance(tree, is_blocked);
        }
        depth.map(|d| (800 * (i64::from(d) - 1) - 350).max(0))
    }
}

fn blocked(cell: u32, generation: u32) -> bool {
    cell == generation || cell == RESOURCE_WALL
}
