//! Construction grids and placement ownership. Removing an unprotected object clears its footprint; finish compacts the original insertion-order log exactly once.
use super::*;
use std::ops::{Index, IndexMut};

#[derive(Clone, Debug)]
pub(super) struct Grid<T>(pub Vec<T>);
impl<T: Clone> Grid<T> {
    pub fn new(n: i32, v: T) -> Self {
        Self(vec![v; n as usize])
    }
    pub fn len(&self) -> i32 {
        self.0.len() as i32
    }
    pub fn fill(&mut self, start: i32, end: i32, value: T) {
        self.0[start as usize..end as usize].fill(value);
    }
}
impl<T> Index<i32> for Grid<T> {
    type Output = T;
    fn index(&self, i: i32) -> &T {
        &self.0[i as usize]
    }
}
impl<T> IndexMut<i32> for Grid<T> {
    fn index_mut(&mut self, i: i32) -> &mut T {
        &mut self.0[i as usize]
    }
}

pub(super) struct Board<'a> {
    pub registry: &'a ContentRegistry,
    pub template: &'a MapTemplate,
    pub w: i32,
    pub h: i32,
    pub seed: i64,
    pub template_id: &'a str,
    pub starts: Vec<PlayerStartSlot>,
    pub placements: Vec<MapEntityPlacement>,
    pub bridges: Vec<MapBridge>,
    pub terrain: Grid<TerrainType>,
    pub elevation: Grid<i32>,
    pub woodland: Grid<i32>,
    pub local: Grid<i32>,
    pub occupied: Grid<bool>,
    pub blocked: Grid<bool>,
    pub protected: Grid<bool>,
    pub reserved: Grid<bool>,
    pub bridge_deck: Grid<bool>,
    pub missing_definition: Option<String>,
    placement_at: Grid<usize>,
    facing: SeededRng,
}
impl<'a> Board<'a> {
    pub fn new(
        registry: &'a ContentRegistry,
        template: &'a MapTemplate,
        c: &'a MapGeneratorConfig,
        starts: Vec<PlayerStartSlot>,
        facing: SeededRng,
    ) -> Self {
        let (w, h) = (c.width, c.height);
        let n = w * h;
        let mut b = Self {
            registry,
            template,
            w,
            h,
            seed: c.seed,
            template_id: &c.template_id,
            starts,
            placements: vec![],
            bridges: vec![],
            terrain: Grid::new(n, Grass),
            elevation: Grid::new(n, 1),
            woodland: Grid::new(n, 0),
            local: Grid::new(n, 0),
            occupied: Grid::new(n, false),
            blocked: Grid::new(n, false),
            protected: Grid::new(n, false),
            reserved: Grid::new(n, false),
            bridge_deck: Grid::new(n, false),
            missing_definition: None,
            placement_at: Grid::new(n, 0),
            facing,
        };
        let mut nearest = Grid::new(n, i32::MAX);
        for s in &b.starts {
            for dy in -20..=20 {
                for dx in -20..=20 {
                    let (x, y) = (s.tile_x + dx, s.tile_y + dy);
                    if x < 0 || y < 0 || x >= w || y >= h {
                        continue;
                    }
                    let i = y * w + x;
                    let d = dx * dx + dy * dy;
                    if d <= 400 && d < nearest[i] {
                        nearest[i] = d;
                        b.local[i] = s.player_index + 1;
                    }
                    if d <= 16 || (3..=5).contains(&dy) && dx.abs() <= 1 {
                        b.reserved[i] = true;
                    }
                    if (-2..2).contains(&dx) && (-2..2).contains(&dy) {
                        b.blocked[i] = true;
                        b.protected[i] = true;
                    }
                }
            }
        }
        b
    }
    pub fn can_place(
        &self,
        def: &crate::content::EntityDef,
        x: i32,
        y: i32,
        protect: bool,
        allow_reserved: bool,
    ) -> bool {
        let f = &def.footprint;
        let (w, h) = (f.tiles_x, f.tiles_y);
        let spawn = if f.passability_mask & 1 != 0 {
            1
        } else {
            f.passability_mask
        };
        if x < 0 || y < 0 || x + w > self.w || y + h > self.h {
            return false;
        }
        for dy in 0..h {
            for dx in 0..w {
                let i = (y + dy) * self.w + x + dx;
                let domain = match self.terrain[i] {
                    DeepWater => 4,
                    ShallowWater => 2,
                    _ => 1,
                };
                if self.occupied[i]
                    || self.blocked[i]
                    || self.bridge_deck[i]
                    || spawn & domain == 0
                    || self.reserved[i] && (!allow_reserved || f.blocks_movement)
                {
                    return false;
                }
            }
        }
        let tile = y * self.w + x;
        !has_habitat(&def.id)
            || if protect {
                self.can_settle(&def.id, tile)
            } else {
                self.habitat_score(&def.id, tile) >= 0
            }
    }
    pub fn place(&mut self, id: &str, x: i32, y: i32, protect: bool, allow_reserved: bool) -> bool {
        let Some(def) = self.registry.find_entity(id) else {
            self.missing_definition.get_or_insert_with(|| id.to_owned());
            return false;
        };
        if !self.can_place(def, x, y, protect, allow_reserved) {
            return false;
        }
        let f = &def.footprint;
        let (w, h) = (f.tiles_x, f.tiles_y);
        let tile = y * self.w + x;
        if has_habitat(id) {
            self.bed_resource(id, tile);
        }
        self.placements.push(MapEntityPlacement {
            def_id: id.to_owned(),
            owner_id: -1,
            tile_x: x,
            tile_y: y,
            facing_milli_deg: self.facing.next_int(0, 359) * 1000,
            footprint_tiles_x: None,
            footprint_tiles_y: None,
        });
        for dy in 0..h {
            for dx in 0..w {
                let i = (y + dy) * self.w + x + dx;
                self.placement_at[i] = self.placements.len();
                self.occupied[i] = true;
                self.blocked[i] = f.blocks_movement;
                self.protected[i] = protect;
            }
        }
        true
    }
    pub fn clear(&mut self, x: i32, y: i32) {
        if x < 0 || y < 0 || x >= self.w || y >= self.h {
            return;
        }
        let i = y * self.w + x;
        let slot = self.placement_at[i];
        if slot == 0 || self.protected[i] {
            return;
        }
        let p = &self.placements[slot - 1];
        let f = &self.registry.placed_entity(&p.def_id).footprint;
        for dy in 0..f.tiles_y {
            for dx in 0..f.tiles_x {
                let n = (p.tile_y + dy) * self.w + p.tile_x + dx;
                self.placement_at[n] = 0;
                self.occupied[n] = false;
                self.blocked[n] = false;
                self.woodland[n] = 0;
            }
        }
    }
    pub fn neighbors(&self, i: i32) -> impl Iterator<Item = i32> + use<> {
        let w = self.w;
        [
            (i % w > 0).then_some(i - 1),
            (i % w + 1 < w).then_some(i + 1),
            (i >= w).then_some(i - w),
            (i + w < w * self.h).then_some(i + w),
        ]
        .into_iter()
        .flatten()
    }
    pub fn walkable(&self, i: i32) -> bool {
        !self.blocked[i] && (self.terrain[i] != DeepWater || self.bridge_deck[i])
    }
    pub fn reachable(&self, start: i32) -> Grid<bool> {
        let mut seen = Grid::new(self.w * self.h, false);
        if !self.walkable(start) {
            return seen;
        }
        let mut q = vec![start];
        seen[start] = true;
        let mut head = 0;
        while head < q.len() {
            let i = q[head];
            head += 1;
            for n in self.neighbors(i) {
                if !seen[n]
                    && self.walkable(n)
                    && (self.elevation[n] - self.elevation[i]).abs() <= 1
                {
                    seen[n] = true;
                    q.push(n);
                }
            }
        }
        seen
    }
    pub fn flatten_home_ground(&mut self) {
        let ground = match self.template.biome.as_str() {
            "nordic_fjord" => Snow,
            "desert_oasis" | "east_asia_jiangnan" => Meadow,
            _ => Grass,
        };
        for s in &self.starts {
            for dy in -6..=6 {
                for dx in -6..=6 {
                    let (x, y) = (s.tile_x + dx, s.tile_y + dy);
                    if dx * dx + dy * dy > 36 || x < 0 || y < 0 || x >= self.w || y >= self.h {
                        continue;
                    }
                    let i = y * self.w + x;
                    self.elevation[i] = 1;
                    if !matches!(self.terrain[i], Grass | Meadow) {
                        self.terrain[i] = ground;
                    }
                    self.woodland[i] = 0;
                }
            }
        }
    }
    /// Map the placement log slots used by skeleton sites to their final document indices.
    pub(super) fn retained_placement_indices(&self) -> Vec<Option<i32>> {
        let mut next = 0;
        self.placements
            .iter()
            .enumerate()
            .map(|(index, p)| {
                (self.placement_at[p.tile_y * self.w + p.tile_x] == index + 1).then(|| {
                    let index = next;
                    next += 1;
                    index
                })
            })
            .collect()
    }

    pub fn finish(mut self, c: &MapGeneratorConfig) -> MapDocument {
        let mut slot = 0;
        self.placements.retain(|p| {
            slot += 1;
            self.placement_at[p.tile_y * self.w + p.tile_x] == slot
        });
        self.blend_resource_beds();
        MapDocument {
            format_version: 1,
            id: format!("rms_{}_{}", c.template_id, c.seed),
            name: format!("{} #{}", c.template_id, c.seed),
            template_id: c.template_id.clone(),
            seed: c.seed,
            width: self.w,
            height: self.h,
            elevation: self.elevation.0,
            terrain: self.terrain.0,
            placements: self.placements,
            player_starts: self.starts,
            bridges: Some(self.bridges),
            territory: None,
            triggers: vec![],
        }
    }
}
pub(super) fn noise_field(w: i32, h: i32, period: i32, rng: &mut SeededRng) -> Grid<i32> {
    let cols = (w + period - 1) / period + 1;
    let rows = (h + period - 1) / period + 1;
    let lattice = Grid((0..cols * rows).map(|_| rng.next_int(0, 255)).collect());
    let blend = Grid(
        (0..period)
            .map(|i| {
                let t = i * 256 / period;
                (t * t * (768 - 2 * t)) >> 16
            })
            .collect(),
    );
    let mut out = Grid::new(w * h, 0);
    for y in 0..h {
        for x in 0..w {
            let cell = y / period * cols + x / period;
            let tx = blend[x % period];
            let ty = blend[y % period];
            let a = lattice[cell] * (256 - tx) + lattice[cell + 1] * tx;
            let b = lattice[cell + cols] * (256 - tx) + lattice[cell + cols + 1] * tx;
            out[y * w + x] = (a * (256 - ty) + b * ty) >> 16;
        }
    }
    out
}
