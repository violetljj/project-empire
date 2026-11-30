#[path = "site_observations.rs"]
mod observations;

use super::battlefield::square;
use super::harvest_scores::resource_index;
use super::scout_memory::position;
use crate::engine::VisibleEntityView as Unit;
use crate::math::milli_to_tile;
use empire_contracts::generated::{
    EntityDef, EntityDefFootprintShape, EntityKind, ResourceType, Vec2i,
};
use std::collections::BTreeSet;

const VISION: u8 = 1;
const OCCUPIED: u8 = 2;
const AISLE: u8 = 4;
const HAUL: u8 = 8;
const EXIT: u8 = 16;
const BLOCKED: u8 = 32;
pub(super) const MARKET_CORNER_UNCERTAINTY: i64 = 1_000_000_000_000;

#[derive(Clone, Copy)]
pub struct SiteRect {
    pub x: i32,
    pub y: i32,
    pub width: i32,
    pub height: i32,
}

impl SiteRect {
    pub fn of(position: &Vec2i, def: &EntityDef) -> Self {
        let footprint = &def.footprint;
        let w = footprint.tiles_x.unwrap_or(1);
        let h = footprint.tiles_y.unwrap_or(1);
        let grid = footprint.shape == EntityDefFootprintShape::Grid;
        Self {
            x: milli_to_tile(position.x - if grid { w * 500 } else { 0 }),
            y: milli_to_tile(position.y - if grid { h * 500 } else { 0 }),
            width: w,
            height: h,
        }
    }
}

#[derive(Clone, Copy)]
pub struct SiteUse {
    pub producer: bool,
    pub farm: bool,
    pub market: bool,
}

pub struct SiteMap {
    pub width: i32,
    pub height: i32,
    cells: Vec<u8>,
    stride: i32,
    plain: Vec<u32>,
    fields: Vec<u32>,
    valid: Vec<bool>,
    work_faces: [BTreeSet<usize>; 4],
}

impl SiteMap {
    pub fn new(width: i32, height: i32) -> Self {
        let stride = (width + 31) / 32 + 1;
        let words = (stride * height) as usize;
        Self {
            width,
            height,
            cells: vec![0; (width * height) as usize],
            stride,
            plain: vec![0; words],
            fields: vec![0; words],
            valid: vec![false; words],
            work_faces: Default::default(),
        }
    }

    fn reset(&mut self) {
        self.cells.fill(0);
        self.valid.fill(false);
        for set in &mut self.work_faces {
            set.clear();
        }
    }

    fn index(&self, x: i32, y: i32) -> Option<usize> {
        ((0..self.width).contains(&x) && (0..self.height).contains(&y))
            .then_some((y * self.width + x) as usize)
    }

    fn mark(&mut self, x: i32, y: i32, flag: u8) {
        if let Some(index) = self.index(x, y) {
            self.cells[index] |= flag;
            if flag & (OCCUPIED | AISLE | EXIT) != 0 {
                self.valid[(y * self.stride + x / 32) as usize] = false;
            }
        }
    }

    pub fn vision(&mut self, unit: &Unit, def: &EntityDef, fresh: bool) {
        let (x, y) = (milli_to_tile(unit.x), milli_to_tile(unit.y));
        let radius = (def.vision_radius_tiles
            - if def.locomotion.is_some() && !fresh {
                2
            } else {
                0
            })
        .max(0);
        let mut dx = radius;
        for dy in 0..=radius {
            while square(dx) + square(dy) > square(radius) {
                dx -= 1;
            }
            let left = 0.max(x - dx);
            let right = self.width.min(x + dx + 1);
            if right <= left {
                continue;
            }
            for row in [y + dy, y - dy]
                .into_iter()
                .take(if dy == 0 { 1 } else { 2 })
            {
                if (0..self.height).contains(&row) {
                    let from = row * self.width;
                    self.cells[(from + left) as usize..(from + right) as usize].fill(VISION);
                }
            }
        }
    }

    pub fn footprint(&mut self, point: &Vec2i, def: &EntityDef, busy: bool) {
        let SiteRect {
            x,
            y,
            width: w,
            height: h,
        } = SiteRect::of(point, def);
        let blocks = def.footprint.blocks_movement;
        let gap = i32::from(def.kind == EntityKind::Building && blocks);
        for j in -gap..h + gap {
            for i in -gap..w + gap {
                let flag = if i < 0 || j < 0 || i >= w || j >= h {
                    AISLE
                } else {
                    OCCUPIED | if blocks { BLOCKED } else { 0 }
                };
                self.mark(x + i, y + j, flag);
            }
        }
        if busy && gap != 0 {
            for i in -2..=w + 1 {
                self.mark(x + i, y - 2, HAUL);
                self.mark(x + i, y + h + 1, HAUL);
            }
            for j in -1..=h {
                self.mark(x - 2, y + j, HAUL);
                self.mark(x + w + 1, y + j, HAUL);
            }
        }
        if def
            .production
            .as_ref()
            .is_some_and(|p| !p.trainable_ids.is_empty())
        {
            for j in 0..if busy { 4 } else { 2 } {
                for i in -1..=1 {
                    self.mark(x + w / 2 + i, y + h + j, EXIT);
                }
            }
        }
    }

    fn perimeter(rect: SiteRect, width: i32, height: i32) -> impl Iterator<Item = usize> {
        let SiteRect {
            x,
            y,
            width: w,
            height: h,
        } = rect;
        let horizontal = (x..x + w).flat_map(move |tx| [(tx, y - 1), (tx, y + h)]);
        let vertical = (y..y + h).flat_map(move |ty| [(x - 1, ty), (x + w, ty)]);
        horizontal
            .chain(vertical)
            .filter(move |&(x, y)| (0..width).contains(&x) && (0..height).contains(&y))
            .map(move |(x, y)| (y * width + x) as usize)
    }

    fn record_work_faces(&mut self, unit: &Unit, def: &EntityDef) {
        let Some(resource) = &def.resource_node else {
            return;
        };
        if unit.resource_remaining.unwrap_or(0) <= 0
            || !def.footprint.blocks_movement
            || def.footprint.shape != EntityDefFootprintShape::Grid
        {
            return;
        }
        let rect = SiteRect::of(&position(unit), def);
        let set = &mut self.work_faces[resource_index(resource.resource_type)];
        for index in Self::perimeter(rect, self.width, self.height) {
            if self.cells[index] & BLOCKED == 0 {
                set.insert(index);
            }
        }
    }

    fn reserve_faces(&mut self, unit: &Unit, def: &EntityDef) {
        let rect = SiteRect::of(&position(unit), def);
        for &resource in def.drop_off_resources.iter().flatten() {
            let set = &mut self.work_faces[resource_index(resource)];
            for index in Self::perimeter(rect, self.width, self.height) {
                if set.remove(&index) {
                    self.cells[index] |= HAUL;
                }
            }
        }
    }

    pub fn camp_faces(&self, rect: SiteRect, accepts: &[ResourceType]) -> i32 {
        Self::perimeter(rect, self.width, self.height)
            .filter(|&index| {
                self.cells[index] & BLOCKED == 0
                    && accepts
                        .iter()
                        .any(|&r| self.work_faces[resource_index(r)].contains(&index))
            })
            .take(4)
            .count() as i32
    }

    pub fn building_approaches(&self, rect: SiteRect) -> u8 {
        let SiteRect {
            x,
            y,
            width: w,
            height: h,
        } = rect;
        let walkable = |x, y| {
            self.index(x, y)
                .is_some_and(|i| self.cells[i] & (VISION | BLOCKED) == VISION)
        };
        let clear = |sx, sy, dx: i32, dy: i32, span| {
            let mut previous = false;
            for i in 0..span {
                let (x, y) = (sx + dy.abs() * i, sy + dx.abs() * i);
                let open = walkable(x, y) && walkable(x + dx, y + dy);
                if open && (previous || span == 1) {
                    return true;
                }
                previous = open;
            }
            false
        };
        u8::from(clear(x - 1, y, -1, 0, h))
            | (u8::from(clear(x + w, y, 1, 0, h)) << 1)
            | (u8::from(clear(x, y - 1, 0, -1, w)) << 2)
            | (u8::from(clear(x, y + h, 0, 1, w)) << 3)
    }

    fn haul_lane(&mut self, from: &Vec2i, to: &Vec2i) {
        for (x, y) in line(from, milli_to_tile(to.x), milli_to_tile(to.y)) {
            self.mark(x, y, HAUL);
        }
    }

    pub fn observed_line(&self, from: &Vec2i, to_x: i32, to_y: i32, solid_blocks: bool) -> bool {
        let mask = if solid_blocks {
            VISION | BLOCKED
        } else {
            VISION
        };
        line(from, to_x, to_y).all(|(x, y)| {
            let index = y * self.width + x;
            self.cells
                .get(index as usize)
                .is_some_and(|&cell| cell & mask == VISION)
        })
    }

    pub fn clear_work_approach(&self, from: &Vec2i, rect: SiteRect) -> bool {
        let SiteRect {
            x,
            y,
            width: w,
            height: h,
        } = rect;
        let dx = milli_to_tile(from.x).clamp(x - 1, x + w);
        let dy = milli_to_tile(from.y).clamp(y - 1, y + h);
        !((x..x + w).contains(&dx) && (y..y + h).contains(&dy))
            && self.observed_line(from, dx, dy, true)
    }

    fn word(&mut self, row: i32, col: i32, farm: bool) -> u32 {
        let index = (row * self.stride + col) as usize;
        if !self.valid[index] {
            let count = 32.min(self.width - col * 32);
            let start = row * self.width + col * 32;
            let (mut ordinary, mut fields) = (0, 0);
            for i in 0..count {
                let flags = self.cells[(start + i) as usize];
                if flags & (VISION | OCCUPIED | EXIT) != VISION {
                    continue;
                }
                fields |= 1 << i;
                if flags & AISLE == 0 {
                    ordinary |= 1 << i;
                }
            }
            self.plain[index] = ordinary;
            self.fields[index] = fields;
            self.valid[index] = true;
        }
        if farm {
            self.fields[index]
        } else {
            self.plain[index]
        }
    }

    pub fn legal_starts(
        &mut self,
        row: i32,
        origins: std::ops::RangeInclusive<i32>,
        w: i32,
        h: i32,
        usage: SiteUse,
    ) -> u32 {
        let (left, right) = (*origins.start(), *origins.end());
        if right < left {
            return 0;
        }
        let mut mask = (1u32 << ((right - left + 1) % 32)).wrapping_sub(1);
        if usage.market {
            return mask;
        }
        for dy in 0..h {
            for dx in 0..w {
                if mask == 0 {
                    return 0;
                }
                let at = left + dx;
                let shift = at % 32;
                let col = at / 32;
                let lo = self.word(row + dy, col, usage.farm) >> shift;
                let hi = if shift == 0 {
                    0
                } else {
                    self.word(row + dy, col + 1, usage.farm) << (32 - shift)
                };
                mask &= lo | hi;
            }
        }
        mask
    }

    pub fn footprint_penalty(&self, rect: SiteRect, usage: SiteUse) -> Option<i64> {
        let SiteRect {
            x,
            y,
            width: w,
            height: h,
        } = rect;
        let mut penalty = 0;
        for dy in 0..h {
            for dx in 0..w {
                let cell = self.cells[((y + dy) * self.width + x + dx) as usize];
                if cell & (OCCUPIED | EXIT) != 0 || !usage.farm && cell & AISLE != 0 {
                    return None;
                }
                if cell & VISION == 0 {
                    let corner = (dx == 0 || dx == w - 1) && (dy == 0 || dy == h - 1);
                    if !(usage.market
                        && w >= 3
                        && h >= 3
                        && penalty < MARKET_CORNER_UNCERTAINTY
                        && corner)
                    {
                        return None;
                    }
                    penalty += MARKET_CORNER_UNCERTAINTY;
                }
                if !usage.farm && cell & HAUL != 0 {
                    penalty += 100_000_000;
                }
            }
        }
        if usage.producer {
            let (exit_x, y) = (x + w / 2, y + h);
            if y >= self.height - 1 {
                return None;
            }
            for row in y..y + 2 {
                let cell = self.cells[(row * self.width + exit_x) as usize];
                if cell & (VISION | OCCUPIED) != VISION {
                    return None;
                }
            }
        }
        Some(penalty)
    }
}

fn line(from: &Vec2i, to_x: i32, to_y: i32) -> impl Iterator<Item = (i32, i32)> {
    let (x, y) = (milli_to_tile(from.x), milli_to_tile(from.y));
    let (dx, dy) = (to_x - x, to_y - y);
    let steps = i64::from(dx.abs().max(dy.abs()).max(1));
    (0..=steps).map(move |step| {
        let round =
            |offset: i32| ((2 * i64::from(offset) * step + steps).div_euclid(2 * steps)) as i32;
        (x + round(dx), y + round(dy))
    })
}
