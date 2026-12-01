use super::*;
use crate::mapgen::Grid;
use crate::mapgen::resources::{Patch, STANDARD};
use crate::math::{cos_deg_milli, sin_deg_milli};
use empire_contracts::map::PlayerStartSlot;

const DIRECTIONS: [Point; 4] = [(1, 0), (0, 1), (-1, 0), (0, -1)];

// A patch is two tiles deep, with an open perimeter for harvesting. Cut only
// unclaimed forest touching reachable land; authored walls and ridges survive.
struct Plot {
    nodes: Vec<Point>,
    apron: Vec<Point>,
}

fn point_valid(b: &Board, p: Point) -> bool {
    (0..b.w).contains(&p.0) && (0..b.h).contains(&p.1)
}

fn tile(b: &Board, p: Point) -> i32 {
    p.1 * b.w + p.0
}

fn forest_edge(b: &Board, t: i32) -> bool {
    b.woodland[t] != 0 && b.occupied[t] && !b.protected[t] && !b.reserved[t]
}

fn shape(at: Point, direction: usize, count: i32) -> Plot {
    let (dx, dy) = DIRECTIONS[direction];
    let pos = |u: i32, v: i32| (at.0 + dx * u - dy * v, at.1 + dy * u + dx * v);
    let nodes: Vec<_> = (0..count).map(|i| pos(i / 2, i % 2)).collect();
    let columns = (count + 1) / 2;
    let apron = (-1..=columns)
        .flat_map(|u| (-1..=2).map(move |v| pos(u, v)))
        .filter(|p| !nodes.contains(p))
        .collect();
    Plot { nodes, apron }
}

fn accessible_plot(
    b: &Board,
    plot: &Plot,
    def: &EntityDef,
    patch: Patch,
    start: &PlayerStartSlot,
    reached: &Grid<bool>,
) -> bool {
    let valid_node = |&p: &Point| {
        if !point_valid(b, p) {
            return false;
        }
        let d = (p.0 - start.tile_x).pow(2) + (p.1 - start.tile_y).pow(2);
        let t = tile(b, p);
        (patch.inner.pow(2)..=patch.outer.pow(2)).contains(&d)
            // Herds can stand on an access tile without closing it, including
            // the south-side exit which has no rotated twin on a six-way board.
            && (b.can_place(def, p.0, p.1, true, !def.footprint.blocks_movement)
                || forest_edge(b, t) && b.can_settle(&def.id, t))
    };
    if !plot.nodes.iter().all(valid_node) {
        return false;
    }
    let level = b.elevation[tile(b, plot.nodes[0])];
    plot.apron.iter().all(|&p| {
        if !point_valid(b, p) {
            return false;
        }
        let t = tile(b, p);
        // An apron at the same level stays connected after inserting the patch.
        (b.walkable(t) || forest_edge(b, t)) && b.elevation[t] == level
    }) && plot.apron.iter().any(|&p| reached[tile(b, p)])
}

// Restrict the survey to the town's catchment. A remote trail looping all the
// way round the map is not a useful starting resource access path.
fn home_access(b: &Board, start: &PlayerStartSlot, radius: i32) -> Grid<bool> {
    let mut reached = Grid::new(b.w * b.h, false);
    if !point_valid(b, (start.tile_x, start.tile_y + 3)) {
        return reached;
    }
    let root = (start.tile_y + 3) * b.w + start.tile_x;
    if !b.walkable(root) {
        return reached;
    }
    reached[root] = true;
    let mut queue = vec![root];
    let mut next = 0;
    while next < queue.len() {
        let t = queue[next];
        next += 1;
        for n in b.neighbors(t) {
            if !reached[n]
                && b.walkable(n)
                && (b.elevation[n] - b.elevation[t]).abs() <= 1
                && (n % b.w - start.tile_x).abs() <= radius
                && (n / b.w - start.tile_y).abs() <= radius
            {
                reached[n] = true;
                queue.push(n);
            }
        }
    }
    reached
}

fn plant(
    b: &mut Board,
    plot: &Plot,
    def_id: &str,
    indices: &mut Vec<usize>,
) -> Result<(), MapError> {
    for &p in plot.apron.iter().chain(&plot.nodes) {
        let t = tile(b, p);
        if forest_edge(b, t) {
            b.clear(p.0, p.1);
        }
    }
    for &p in &plot.nodes {
        // Board::place still rejects a blocking node on any reserved tile.
        let placement = insert(b, def_id, p, true)?;
        indices.push(placement);
    }
    for &p in &plot.apron {
        let t = tile(b, p);
        b.reserved[t] = true;
    }
    Ok(())
}

struct Catchment<'a> {
    start: &'a PlayerStartSlot,
    cell: i32,
    reached: Grid<bool>,
}

fn anchors(b: &Board, start: &PlayerStartSlot, patch: Patch, angle: i32) -> Vec<(i32, Point)> {
    let radius = (patch.inner + patch.outer) / 2;
    let target = (
        start.tile_x + radius * cos_deg_milli(angle) / 1000,
        start.tile_y + radius * sin_deg_milli(angle) / 1000,
    );
    let mut candidates = Vec::new();
    for y in (start.tile_y - patch.outer).max(1)..=(start.tile_y + patch.outer).min(b.h - 2) {
        for x in (start.tile_x - patch.outer).max(1)..=(start.tile_x + patch.outer).min(b.w - 2) {
            let d = (x - start.tile_x).pow(2) + (y - start.tile_y).pow(2);
            if (patch.inner.pow(2)..=patch.outer.pow(2)).contains(&d) {
                candidates.push(((x - target.0).pow(2) + (y - target.1).pow(2), (x, y)));
            }
        }
    }
    candidates.sort_unstable();
    candidates
}

impl Plot {
    fn in_cell(&self, symmetry: Symmetry, cell: i32) -> Self {
        let locate = |&p: &Point| symmetry.tile(cell, p);
        let nodes: Vec<_> = self.nodes.iter().map(locate).collect();
        // Non-quarter turns can round an access tile onto a node.
        let apron = self
            .apron
            .iter()
            .map(locate)
            .filter(|p| !nodes.contains(p))
            .collect();
        Self { nodes, apron }
    }

    fn overlaps(&self, other: &Self) -> bool {
        self.nodes
            .iter()
            .any(|p| other.nodes.contains(p) || other.apron.contains(p))
            || self.apron.iter().any(|p| other.nodes.contains(p))
    }
}

fn find_plots(
    b: &Board,
    homes: &[Catchment<'_>],
    definition: &EntityDef,
    patch: Patch,
    symmetry: Symmetry,
    angle: i32,
    first: usize,
) -> Option<Vec<Plot>> {
    let mut chosen = Vec::with_capacity(homes.len());
    for (_, at) in anchors(b, homes[0].start, patch, angle) {
        'orientation: for turn in 0..4 {
            chosen.clear();
            let source = shape(at, (first + turn) % 4, patch.count);
            for home in homes {
                let plot = source.in_cell(symmetry, home.cell);
                if !accessible_plot(b, &plot, definition, patch, home.start, &home.reached)
                    || plot
                        .nodes
                        .iter()
                        .enumerate()
                        .any(|(i, p)| plot.nodes[..i].contains(p))
                    || chosen.iter().any(|other| plot.overlaps(other))
                {
                    continue 'orientation;
                }
                chosen.push(plot);
            }
            return Some(chosen);
        }
    }
    None
}

pub(super) fn populate(
    b: &mut Board,
    layout: &Layout,
    competitive: bool,
    symmetry: Symmetry,
    allocation: &mut Allocation,
    rng: &mut SeededRng,
) -> Result<(), MapError> {
    let seats = layout.starts.len();
    let per_cell = seats / layout.cells as usize;
    for seat in 0..if competitive { per_cell } else { seats } {
        let copies: Vec<_> = if competitive {
            (seat..seats).step_by(per_cell).collect()
        } else {
            vec![seat]
        };
        let start = &layout.starts[seat];
        let phase = rng.next_int(0, 359);
        for (group, patch) in STANDARD.iter().copied().enumerate() {
            let def_id = if patch.id == "wood" {
                if group == 2 { "oak_tree" } else { "pine_tree" }
            } else {
                patch.id
            };
            let definition = entity(b, def_id)?;
            let homes: Vec<_> = copies
                .iter()
                .map(|&copy| {
                    let start = &layout.starts[copy];
                    Catchment {
                        start,
                        cell: if competitive {
                            (copy / per_cell) as i32
                        } else {
                            0
                        },
                        reached: home_access(b, start, patch.outer + 4),
                    }
                })
                .collect();
            let angle = (phase + 137 * group as i32 + rng.next_int(-12, 12)).rem_euclid(360);
            let first = rng.next_int(0, 3) as usize;
            let chosen = find_plots(b, &homes, definition, patch, symmetry, angle, first)
                .ok_or_else(|| {
                    MapError::Layout(format!(
                        "home {} has no accessible plot for {} {def_id} at {}–{} tiles",
                        start.player_index, patch.count, patch.inner, patch.outer
                    ))
                })?;
            let mut facings = vec![];
            for (&copy, plot) in copies.iter().zip(&chosen) {
                let indices = &mut allocation.homes[copy];
                let begin = indices.len();
                plant(b, plot, def_id, indices)?;
                if competitive {
                    for (i, &placement) in indices[begin..].iter().enumerate() {
                        let facing = &mut b.placements[placement].facing_milli_deg;
                        if copy == seat {
                            facings.push(*facing);
                        } else {
                            *facing = symmetry.facing((copy / per_cell) as i32, facings[i]);
                        }
                    }
                }
            }
        }
    }
    Ok(())
}
