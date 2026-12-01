//! Claim opening patches on a provisional grid for all towns. Only a layout with a certified harvesting face and route for every patch can be committed.
mod placement;
use super::*;
use std::collections::BTreeSet;

#[derive(Clone, Copy)]
pub(super) struct Patch {
    pub(super) id: &'static str,
    kind: i32,
    pub(super) count: i32,
    pub(super) inner: i32,
    pub(super) outer: i32,
}
const fn patch(id: &'static str, kind: i32, count: i32, inner: i32, outer: i32) -> Patch {
    Patch {
        id,
        kind,
        count,
        inner,
        outer,
    }
}
pub(super) const STANDARD: [Patch; 8] = [
    patch("sheep", 1, 4, 4, 6),
    patch("berry_bush", 2, 5, 6, 10),
    patch("wood", 4, 8, 7, 13),
    patch("gold_mine", 8, 7, 8, 13),
    patch("wood", 4, 8, 7, 13),
    patch("stone_mine", 16, 5, 10, 16),
    patch("deer", 32, 4, 9, 15),
    patch("gold_mine", 8, 4, 15, 22),
];
const COMPACT: [Patch; 7] = [
    STANDARD[0],
    STANDARD[1],
    patch("wood", 4, 6, 7, 10),
    patch("rich_gold_mine", 8, 1, 7, 10),
    patch("gold_mine", 8, 4, 8, 11),
    patch("rich_stone_mine", 16, 1, 8, 11),
    patch("deer", 32, 2, 9, 12),
];
const AX: [i32; 4] = [1, 0, -1, 0];
const AY: [i32; 4] = [0, 1, 0, -1];
type Claims = (Vec<(&'static str, i32)>, Grid<bool>);
struct Layout<'a> {
    b: &'a Board<'a>,
    used: Grid<bool>,
    solid: Grid<bool>,
    reserved: Grid<bool>,
    halo: Grid<i32>,
    visits: Grid<i32>,
    parents: Grid<i32>,
    faces: Grid<i32>,
    queue: Vec<i32>,
    generation: i32,
    compact: bool,
    trees: [&'static str; 8],
    nodes: Vec<(&'static str, i32)>,
    groups: Vec<(PlayerStartSlot, Vec<i32>)>,
}
impl<'a> Layout<'a> {
    fn new(b: &'a Board) -> Self {
        let n = b.w * b.h;
        let (oak, palm) = match b.template.biome.as_str() {
            "forest" => (1, 0),
            "golden_highland" => (3, 0),
            "riverlands" => (7, 0),
            "alpine" => (8, 0),
            "desert" => (0, 8),
            "archipelago" => (4, 4),
            _ => (4, 0),
        };
        let native = cultural::cultural_tree(b);
        let trees = std::array::from_fn(|i| {
            native.unwrap_or(if i < oak {
                "oak_tree"
            } else if i < oak + palm {
                "palm_tree"
            } else {
                "pine_tree"
            })
        });
        Self {
            b,
            used: b.occupied.clone(),
            solid: b.blocked.clone(),
            reserved: b.reserved.clone(),
            halo: Grid::new(n, 0),
            visits: Grid::new(n, 0),
            parents: Grid::new(n, 0),
            faces: Grid::new(n, 0),
            queue: Vec::with_capacity(n as usize),
            generation: 0,
            compact: extreme::is_compact_black_forest(b),
            trees,
            nodes: vec![],
            groups: vec![],
        }
    }
    fn neighbor(&self, t: i32, d: usize) -> i32 {
        let (x, y) = (t % self.b.w + AX[d], t / self.b.w + AY[d]);
        if x < 0 || y < 0 || x >= self.b.w || y >= self.b.h {
            -1
        } else {
            y * self.b.w + x
        }
    }
    fn free(&self, s: &PlayerStartSlot, p: Patch, x: i32, y: i32) -> bool {
        let b = self.b;
        if x < 0 || x >= b.w || y < 0 || y >= b.h {
            return false;
        }
        let d = (x - s.tile_x).pow(2) + (y - s.tile_y).pow(2);
        let t = y * b.w + x;
        (p.inner.pow(2)..=p.outer.pow(2)).contains(&d)
            && !self.used[t]
            && !self.reserved[t]
            && !b.blocked[t]
            && self.halo[t] & p.kind == 0
            && !matches!(b.terrain[t], ShallowWater | DeepWater)
            && (p.id == "wood" || b.can_settle(p.id, t))
    }
    fn pattern(&self, s: &PlayerStartSlot, p: Patch, t: i32, dir: usize) -> Vec<i32> {
        let (x, y) = (t % self.b.w, t / self.b.w);
        let arm = (dir + 1) % 4;
        let mut nodes = vec![];
        for i in 0..p.count {
            let across = i / 2 - (p.count - 1) / 4;
            let depth = i % 2;
            let (nx, ny) = (
                x + AX[dir] * across + AX[arm] * depth,
                y + AY[dir] * across + AY[arm] * depth,
            );
            if !self.free(s, p, nx, ny) {
                return vec![];
            }
            nodes.push(ny * self.b.w + nx);
        }
        nodes
    }
    fn grow(&self, s: &PlayerStartSlot, p: Patch, first: i32, dir: usize) -> Vec<i32> {
        let mut nodes = vec![first];
        let mut k = 0;
        while k < nodes.len() && nodes.len() < p.count as usize {
            for d in 0..4 {
                if nodes.len() >= p.count as usize {
                    break;
                }
                let n = self.neighbor(nodes[k], (dir + d) % 4);
                if n >= 0 && !nodes.contains(&n) && self.free(s, p, n % self.b.w, n / self.b.w) {
                    nodes.push(n);
                }
            }
            k += 1;
        }
        if nodes.len() == p.count as usize {
            nodes
        } else {
            vec![]
        }
    }
    fn connect(
        &mut self,
        s: &PlayerStartSlot,
        nodes: &[i32],
        final_paths: bool,
        reserve: bool,
    ) -> bool {
        let b = self.b;
        let blocking = self.solid[nodes[0]];
        let mut touched = vec![];
        for (i, &tile) in nodes.iter().enumerate() {
            for d in (if blocking { 0 } else { -1 })..4 {
                let n = if d < 0 {
                    tile
                } else {
                    self.neighbor(tile, d as usize)
                };
                if n < 0 || self.solid[n] || b.terrain[n] == DeepWater {
                    continue;
                }
                if self.faces[n] == 0 {
                    touched.push(n);
                }
                self.faces[n] |= 1 << i;
            }
        }
        let mut wanted = (1 << nodes.len()) - 1;
        let mut boundary = if blocking { touched.len() } else { 0 };
        let root = (s.tile_y + 3) * b.w + s.tile_x;
        self.generation += 1;
        let g = self.generation;
        self.queue.clear();
        self.queue.push(root);
        self.visits[root] = g;
        self.parents[root] = -1;
        let mut access = vec![];
        let mut k = 0;
        while k < self.queue.len() && (wanted != 0 || boundary > 0) {
            let t = self.queue[k];
            k += 1;
            let faces = self.faces[t];
            if blocking && faces != 0 {
                boundary -= 1;
            }
            if faces & wanted != 0 {
                wanted &= !faces;
                access.push(t);
            }
            for d in 0..4 {
                let n = self.neighbor(t, d);
                if n < 0
                    || self.visits[n] == g
                    || self.solid[n]
                    || b.terrain[n] == DeepWater
                    || (b.elevation[n] - b.elevation[t]).abs() > 1
                {
                    continue;
                }
                self.visits[n] = g;
                self.parents[n] = t;
                self.queue.push(n);
            }
        }
        for t in touched {
            self.faces[t] = 0;
        }
        if wanted != 0 || boundary != 0 {
            return false;
        }
        if reserve {
            if self.compact {
                access.truncate(1);
            }
            for mut t in access {
                self.reserved[t] = true;
                if final_paths {
                    while t >= 0 {
                        self.reserved[t] = true;
                        t = self.parents[t];
                    }
                }
            }
        }
        true
    }
    fn claim(
        &mut self,
        s: &PlayerStartSlot,
        p: Patch,
        nodes: &[i32],
        dir: usize,
        preview: bool,
    ) -> bool {
        let wood = p.id == "wood";
        if wood
            && nodes
                .iter()
                .enumerate()
                .any(|(j, &t)| !self.b.can_settle(self.trees[(5 * j + dir) % 8], t))
        {
            return false;
        }
        let blocking = wood
            || self
                .b
                .registry
                .find_entity(p.id)
                .is_some_and(|def| def.footprint.blocks_movement);
        if blocking {
            for &t in nodes {
                self.solid[t] = true;
            }
        }
        let ok = self.connect(s, nodes, false, !preview);
        if !ok || preview {
            if blocking {
                for &t in nodes {
                    self.solid[t] = false;
                }
            }
            return ok;
        }
        self.groups.push((s.clone(), nodes.to_vec()));
        for (j, &t) in nodes.iter().enumerate() {
            self.used[t] = true;
            self.nodes.push((
                if wood {
                    self.trees[(5 * j + dir) % 8]
                } else {
                    p.id
                },
                t,
            ));
            for d in 0..4 {
                let n = self.neighbor(t, d);
                if n >= 0 {
                    self.halo[n] |= p.kind;
                }
            }
        }
        true
    }
    fn finish(mut self) -> Option<Claims> {
        for (s, nodes) in std::mem::take(&mut self.groups) {
            if !self.connect(&s, &nodes, true, true) {
                return None;
            }
        }
        if !self.compact {
            for t in 0..self.halo.len() {
                if self.halo[t] != 0 && !self.used[t] {
                    self.reserved[t] = true;
                }
            }
        }
        Some((self.nodes, self.reserved))
    }
}
pub(super) fn place_starting_resources(b: &mut Board, rng: &mut SeededRng) -> Result<(), MapError> {
    cultural::plant_home_fringe(b);
    let starts = b.starts.clone();
    let n = starts.len() as i32;
    let compact = extreme::is_compact_black_forest(b);
    if compact && starts::needs_forest_banks(b.w, b.h, n) {
        extreme::place_compact_glades(b, rng)?;
        extreme::equip_forest_banks(b)?;
        return strategic::place_strategic_sites(b);
    }
    let mut patches = if compact || b.template.biome == "nordic_fjord" && b.w * b.h < n * 384 {
        COMPACT.to_vec()
    } else {
        STANDARD.to_vec()
    };
    if !compact && !(b.template.biome == "nordic_fjord" && b.w * b.h < n * 384) {
        if b.template.id == "black_forest_maze"
            || matches!(b.template.biome.as_str(), "mineral_crater" | "archipelago")
        {
            patches[6].count = 2;
        } else if cultural::cultural_tree(b).is_some() {
            patches[2] = patch("wood", 4, 6, 5, 8);
        }
    }
    strategic::place_strategic_sites(b)?;
    if compact {
        extreme::place_compact_glades(b, rng)?;
    }
    for attempt in 0..12 {
        let mut layout = Layout::new(b);
        let complete = if attempt < 2 && b.w.min(b.h) >= 64 {
            patches.iter().all(|&p| layout.matching(&starts, p, rng))
        } else {
            let phases: Vec<_> = starts.iter().map(|_| rng.next_int(0, 359)).collect();
            patches.iter().enumerate().all(|(k, &p)| {
                let first = rng.next_int(0, n - 1);
                (0..n).all(|j| {
                    let i = ((first + j) % n) as usize;
                    let bearing = (phases[i] + k as i32 * 137 + rng.next_int(-12, 12)) % 360;
                    layout.place(&starts[i], p, bearing, rng.next_int(0, 3) as usize)
                })
            })
        };
        if complete && let Some((nodes, reserved)) = layout.finish() {
            for (id, t) in nodes {
                if !b.place(id, t % b.w, t / b.w, true, false) {
                    return Err(MapError::Invariant(format!("reservation changed at {t}")));
                }
            }
            b.reserved = reserved;
            cultural::plant_oasis_banks(b);
            return Ok(());
        }
    }
    Err(MapError::Layout(format!(
        "could not allocate starting economy on {} seed {}",
        b.template_id, b.seed
    )))
}
pub(super) fn place_oasis_resources(b: &mut Board) {
    let (w, h, n) = (b.w, b.h, b.w * b.h);
    let mut pairs = vec![];
    for i in 0..(n + 1) / 2 {
        let j = n - 1 - i;
        let (x, y) = (
            (2 * (i % w) - w + 1) * 128 / w,
            (2 * (i / w) - h + 1) * 128 / h,
        );
        if (109i32.pow(2)..=160i32.pow(2)).contains(&(4 * x * x + 9 * y * y))
            && [i, j]
                .into_iter()
                .all(|t| matches!(b.terrain[t], Grass | Meadow) && !b.reserved[t] && !b.occupied[t])
        {
            pairs.push((i, x, y));
        }
    }
    for (id, gx, gy, wanted) in [
        ("gold_mine", -45, -35, 4),
        ("berry_bush", 48, -30, 4),
        ("deer", 15, -44, 1),
        ("palm_tree", -61, -16, 4),
    ] {
        pairs.sort_by_key(|&(i, x, y)| ((x - gx).pow(2) + (y - gy).pow(2), i));
        let mut count = 0;
        for &(i, _, _) in &pairs {
            let pair = [i, n - 1 - i];
            if !pair
                .into_iter()
                .all(|t| !b.occupied[t] && b.can_settle(id, t))
            {
                continue;
            }
            for t in pair {
                b.place(id, t % w, t / w, true, false);
            }
            count += 1;
            if count == wanted {
                break;
            }
        }
    }
}
