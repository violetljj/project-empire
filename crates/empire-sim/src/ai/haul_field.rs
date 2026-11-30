use crate::engine::VisibleEntityView as Unit;
use crate::math::milli_to_tile;
use empire_contracts::generated::EntityDef;

pub(super) const HAUL_RADIUS: i32 = 22;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) struct Footprint {
    pub x: i32,
    pub y: i32,
    pub width: i32,
    pub height: i32,
}

impl Footprint {
    pub fn of(unit: &Unit, def: &EntityDef) -> Self {
        let width = def.footprint.tiles_x.unwrap_or(1);
        let height = def.footprint.tiles_y.unwrap_or(1);
        Self {
            x: milli_to_tile(unit.x - width * 500),
            y: milli_to_tile(unit.y - height * 500),
            width,
            height,
        }
    }
}

pub(super) struct HaulField {
    radius: i32,
    pub dirty: bool,
    pub left: i32,
    pub right: i32,
    pub top: i32,
    pub bottom: i32,
    world_width: i32,
    world_height: i32,
    origin: Option<Footprint>,
    stride: i32,
    read: usize,
    queue: Vec<usize>,
    depths: Vec<i32>,
}

impl HaulField {
    pub fn new(radius: i32) -> Self {
        Self {
            radius,
            dirty: true,
            left: 0,
            right: 0,
            top: 0,
            bottom: 0,
            world_width: 0,
            world_height: 0,
            origin: None,
            stride: 0,
            read: 0,
            queue: Vec::new(),
            depths: Vec::new(),
        }
    }

    pub fn prepare(
        &mut self,
        structure: Footprint,
        width: i32,
        height: i32,
        blocked: impl Fn(usize) -> bool,
    ) {
        if !self.dirty && self.origin == Some(structure) {
            return;
        }
        self.origin = Some(structure);
        self.world_width = width;
        self.world_height = height;
        self.left = 0.max(structure.x - self.radius);
        self.right = (width - 1).min(structure.x + structure.width - 1 + self.radius);
        self.top = 0.max(structure.y - self.radius);
        self.bottom = (height - 1).min(structure.y + structure.height - 1 + self.radius);
        self.stride = self.right - self.left + 1;
        let rows = self.bottom - self.top + 1;
        self.read = 0;
        self.queue.clear();
        self.depths.resize((self.stride * rows) as usize, 0);
        self.depths.fill(0);
        self.dirty = false;
        let mut seed = |x, y| {
            if (self.left..=self.right).contains(&x)
                && (self.top..=self.bottom).contains(&y)
                && !blocked((y * width + x) as usize)
            {
                let index = ((y - self.top) * self.stride + x - self.left) as usize;
                self.depths[index] = 1;
                self.queue.push(index);
            }
        };
        for x in structure.x..structure.x + structure.width {
            seed(x, structure.y - 1);
            seed(x, structure.y + structure.height);
        }
        for y in structure.y..structure.y + structure.height {
            seed(structure.x - 1, y);
            seed(structure.x + structure.width, y);
        }
    }

    pub fn could_shorten_outside(&self, tree: Footprint, depth: Option<i32>) -> bool {
        let Some(origin) = self.origin else {
            return false;
        };
        let clipped = self.left > 0
            || self.top > 0
            || self.right < self.world_width - 1
            || self.bottom < self.world_height - 1;
        if !clipped || depth.is_some_and(|d| d <= self.radius) {
            return false;
        }
        let Some(depth) = depth else { return true };
        let (x, y, w, h) = (tree.x, tree.y, tree.width, tree.height);
        let (a, b, aw, bh) = (origin.x, origin.y, origin.width, origin.height);
        let dx = 0.max(x - 1 - (a + aw)).max(a - 1 - (x + w));
        let dy = 0.max(y - 1 - (b + bh)).max(b - 1 - (y + h));
        let steps = depth - 1;
        self.left > 0 && a + x - 2 * self.left + dy < steps
            || self.right + 1 < self.world_width
                && 2 * (self.right + 1) - (a + aw + x + w) + dy < steps
            || self.top > 0 && b + y - 2 * self.top + dx < steps
            || self.bottom + 1 < self.world_height
                && 2 * (self.bottom + 1) - (b + bh + y + h) + dx < steps
    }

    pub fn distance(&mut self, tree: Footprint, blocked: impl Fn(usize) -> bool) -> Option<i32> {
        let x = tree.x - self.left;
        let y = tree.y - self.top;
        let rows = self.bottom - self.top + 1;
        let stride = self.stride;
        if x < 0 || y < 0 || x + tree.width > stride || y + tree.height > rows {
            return None;
        }
        let mut faces = Vec::new();
        for col in x..x + tree.width {
            if y > 0 {
                faces.push(((y - 1) * stride + col) as usize);
            }
            if y + tree.height < rows {
                faces.push(((y + tree.height) * stride + col) as usize);
            }
        }
        for row in y..y + tree.height {
            if x > 0 {
                faces.push((row * stride + x - 1) as usize);
            }
            if x + tree.width < stride {
                faces.push((row * stride + x + tree.width) as usize);
            }
        }
        let value = |depths: &[i32]| faces.iter().map(|&i| depths[i]).filter(|&d| d > 0).min();
        let mut best = value(&self.depths);
        while self.read < self.queue.len() && best.is_none() {
            let limit = self.queue.len();
            while self.read < limit {
                let index = self.queue[self.read];
                self.read += 1;
                let (col, row) = (index as i32 % stride, index as i32 / stride);
                let world = (self.top + row) * self.world_width + self.left + col;
                let depth = self.depths[index] + 1;
                let mut visit = |offset: i32, world: i32| {
                    let index = (index as i32 + offset) as usize;
                    if self.depths[index] == 0 && !blocked(world as usize) {
                        self.depths[index] = depth;
                        self.queue.push(index);
                    }
                };
                if col > 0 {
                    visit(-1, world - 1);
                }
                if col + 1 < stride {
                    visit(1, world + 1);
                }
                if row > 0 {
                    visit(-stride, world - self.world_width);
                }
                if row + 1 < rows {
                    visit(stride, world + self.world_width);
                }
            }
            best = value(&self.depths);
        }
        best
    }
}
