//! A negative path certificate. Every separating loop here consists of
//! strictly forbidden segments. Missing even a single link is harmless:
//! then we just continue the original ordered, budgeted lattice search.
use super::{ParkedArea, sq};
use crate::math::{MILLI_TILE, milli_to_tile};
use empire_contracts::generated::Vec2i;

#[cfg(test)]
mod tests;

type Point = (i32, i32);
const TILE: i32 = MILLI_TILE;
const EMPTY: usize = usize::MAX;

#[derive(Clone, Copy)]
struct Node {
    parent: usize,
    depth: u8,
    parity: bool,
}

impl Node {
    fn root(index: usize) -> Self {
        Self {
            parent: index,
            depth: 0,
            parity: false,
        }
    }
}

#[derive(Default)]
pub(super) struct Barrier {
    checked: bool,
    nodes: Vec<Node>,
}

struct Rays {
    from: Point,
    to: Point,
}

impl Rays {
    // The half-open test counts a vertex only once. Endpoints of an
    // admissible route cannot lie on one of the forbidden segments.
    #[inline]
    fn separates(&self, a: Point, b: Point) -> bool {
        let crosses = |p: Point| {
            if (a.1 > p.1) == (b.1 > p.1) {
                return false;
            }
            let cross = i64::from(b.0 - a.0) * i64::from(p.1 - a.1)
                - i64::from(b.1 - a.1) * i64::from(p.0 - a.0);
            (cross > 0) == (b.1 > a.1)
        };
        crosses(self.from) != crosses(self.to)
    }
}

struct Frame {
    left: i32,
    top: i32,
    width: i32,
    height: i32,
}

impl Frame {
    fn new((x0, y0, x1, y1): super::Bounds) -> Self {
        let left = milli_to_tile(x0);
        let top = milli_to_tile(y0);
        Self {
            left,
            top,
            width: milli_to_tile(x1) + 1 - left,
            height: milli_to_tile(y1) + 1 - top,
        }
    }

    fn center(&self, x: i32, y: i32) -> Point {
        (
            (self.left + x) * TILE + TILE / 2,
            (self.top + y) * TILE + TILE / 2,
        )
    }

    fn index(&self, x: i32, y: i32) -> usize {
        (y * self.width + x) as usize
    }
}

impl Barrier {
    pub fn reset(&mut self) {
        self.checked = false;
    }

    #[inline]
    fn root(&self, mut id: usize) -> (usize, bool) {
        let mut parity = false;
        loop {
            let node = self.nodes[id];
            if node.parent == id {
                return (id, parity);
            }
            parity ^= node.parity;
            id = node.parent;
        }
    }

    // Union by rank, carrying the crossing parity along the spanning tree.
    // An edge disagreeing with the tree closes a loop whose winding parity
    // differs between start and goal. No continuous path can cross that loop.
    #[inline]
    fn link(&mut self, i: usize, j: usize, different: bool) -> bool {
        let (mut left, a) = self.root(i);
        let (mut right, b) = self.root(j);
        let parity = a ^ b ^ different;
        if left == right {
            return parity;
        }
        if self.nodes[left].depth < self.nodes[right].depth {
            std::mem::swap(&mut left, &mut right);
        }
        if self.nodes[left].depth == self.nodes[right].depth {
            self.nodes[left].depth += 1;
        }
        self.nodes[right].parent = left;
        self.nodes[right].parity = parity;
        false
    }

    pub fn sealed(&mut self, area: &ParkedArea<'_>, start: &Vec2i, goal: &Vec2i) -> bool {
        if self.checked || area.profile.radius <= 0 {
            return false;
        }
        self.checked = true;
        // This is an optional proof, never the search budget. Avoid a
        // quadratic crowd scan when a dense battle could cost more than
        // finishing both grids normally.
        if area.discs.len() > 256 {
            return false;
        }
        let (x0, y0, x1, y1) = area.bounds;
        if [start, goal]
            .iter()
            .any(|p| p.x < x0 || p.x > x1 || p.y < y0 || p.y > y1)
            || x0 < 0
            || y0 < 0
            || x1 >= area.nav.width * TILE
            || y1 >= area.nav.height * TILE
        {
            return false;
        }
        let field = Frame::new(area.bounds);
        let count = (field.width * field.height) as usize;
        let rays = Rays {
            from: (start.x, start.y),
            to: (goal.x, goal.y),
        };
        self.nodes.clear();
        let outside = count + area.discs.len();
        self.nodes.resize(outside, Node::root(EMPTY));
        self.nodes.push(Node::root(outside));
        if self.terrain(area, &field, &rays) {
            return true;
        }
        self.residents(area, &field, count, &rays)
    }

    /// Collapse the continuous outer boundary to one node. The anchor is
    /// the top left corner just outside the search box. A connection to the
    /// right edge crosses the two horizontal rays according to its height;
    /// left, top and bottom are reachable via the left edge with parity zero.
    /// Strict overlap: the boundary itself is still part of the search.
    fn boundary(
        &mut self,
        bounds: super::Bounds,
        rays: &Rays,
        node: usize,
        center: Point,
        extent: i32,
    ) -> bool {
        let outside = self.nodes.len() - 1;
        let (x, y) = center;
        let (l, t, r, b) = bounds;
        (x - extent < l && self.link(node, outside, false))
            || (x + extent > r && self.link(node, outside, (y > rays.from.1) != (y > rays.to.1)))
            || (y - extent < t && self.link(node, outside, rays.separates(center, (x, t - 1))))
            || (y + extent > b && self.link(node, outside, rays.separates(center, (x, b + 1))))
    }

    fn terrain(&mut self, area: &ParkedArea<'_>, field: &Frame, rays: &Rays) -> bool {
        let p = area.profile;
        for y in 0..field.height {
            let ty = field.top + y;
            let mut base = 0;
            while base < field.width {
                let left = field.left + base;
                let len = 64.min(field.width - base);
                let mut blocked = if p.excluded_tiles.is_none() {
                    area.nav.obstacles_in_row(left, left + len - 1, ty, p.mask)
                } else {
                    u64::MAX >> (64 - len)
                };
                while blocked != 0 {
                    let x = base + blocked.trailing_zeros() as i32;
                    blocked &= blocked - 1;
                    let i = field.index(x, y);
                    if area
                        .nav
                        .is_walkable(x + field.left, ty, p.mask, p.team, p.excluded_tiles)
                    {
                        continue;
                    }
                    self.nodes[i] = Node::root(i);
                    let center = field.center(x, y);
                    if self.boundary(area.bounds, rays, i, center, TILE / 2 + p.radius) {
                        return true;
                    }
                    // Even diagonally touching solid tiles share a forbidden
                    // corner, since the actor has positive radius.
                    for (dx, dy) in [(-1, 0), (-1, -1), (0, -1), (1, -1)] {
                        let (nx, ny) = (x + dx, y + dy);
                        if nx < 0 || nx >= field.width || ny < 0 {
                            continue;
                        }
                        let j = field.index(nx, ny);
                        if self.nodes[j].parent != EMPTY
                            && self.link(i, j, rays.separates(center, field.center(nx, ny)))
                        {
                            return true;
                        }
                    }
                }
                base += len;
            }
        }
        false
    }

    fn residents(
        &mut self,
        area: &ParkedArea<'_>,
        field: &Frame,
        count: usize,
        rays: &Rays,
    ) -> bool {
        let hull = area.profile.radius;
        for (id, disc) in area.discs.iter().enumerate() {
            let node = count + id;
            self.nodes[node] = Node::root(node);
            // Directed sweeps may escape an initial overlap. They can never
            // enter deeper than that starting distance. Round DOWN, and
            // exclude exact tangencies from the obstacle graph.
            let radius = crate::math::length_from_sq(disc.reachable_sq) as i32;
            if radius == 0 {
                continue;
            }
            let center = (disc.x, disc.y);
            if self.boundary(area.bounds, rays, node, center, radius) {
                return true;
            }
            for (index, other) in area.discs[..id].iter().enumerate() {
                let dx = disc.x - other.x;
                let dy = disc.y - other.y;
                let span = radius + other.radius;
                if dx.abs() >= span || dy.abs() >= span || other.reachable_sq == 0 {
                    continue;
                }
                let gap = radius + crate::math::length_from_sq(other.reachable_sq) as i32;
                if sq(dx, dy) < i64::from(gap).pow(2)
                    && self.link(
                        node,
                        count + index,
                        rays.separates(center, (other.x, other.y)),
                    )
                {
                    return true;
                }
            }
            let pad = hull + radius;
            let columns = 0.max(milli_to_tile(disc.x - pad) - field.left)
                ..=(field.width - 1).min(milli_to_tile(disc.x + pad) - field.left);
            let rows = 0.max(milli_to_tile(disc.y - pad) - field.top)
                ..=(field.height - 1).min(milli_to_tile(disc.y + pad) - field.top);
            for y in rows {
                for x in columns.clone() {
                    let tile = field.index(x, y);
                    if self.nodes[tile].parent == EMPTY {
                        continue;
                    }
                    let c = field.center(x, y);
                    let corner = (
                        disc.x.clamp(c.0 - TILE / 2, c.0 + TILE / 2),
                        disc.y.clamp(c.1 - TILE / 2, c.1 + TILE / 2),
                    );
                    if sq(disc.x - corner.0, disc.y - corner.1) < i64::from(pad).pow(2)
                        && self.link(
                            node,
                            tile,
                            rays.separates(center, corner) ^ rays.separates(corner, c),
                        )
                    {
                        return true;
                    }
                }
            }
        }
        false
    }
}
