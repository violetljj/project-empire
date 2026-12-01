//! Keep the opening economy independent of the site's lottery. Each group records the
//! actual insertion slots so final certification can't count a lucky deposit twice.
mod starts;

use super::super::{Board, MapError, SeededRng};
use super::layout::{Layout, transform_tile};
use crate::content::EntityDef;
use empire_contracts::generated::{MapSkeletonDef, MapSkeletonDefSymmetryKind};

type Point = (i32, i32);

pub(super) struct Allocation {
    pub homes: Vec<Vec<usize>>,
    pub sites: Vec<Vec<usize>>,
}

#[derive(Clone, Copy)]
struct Symmetry {
    kind: MapSkeletonDefSymmetryKind,
    cells: i32,
    size: i32,
}

impl Symmetry {
    fn tile(self, cell: i32, p: Point) -> Point {
        transform_tile(self.kind, self.cells, cell, self.size, p)
    }

    // MapDocument stores the top-left footprint tile. Transform its geometric
    // centre in half tiles to preserve even-sized sites under reflection.
    fn footprint_origin(self, cell: i32, site_tile: Point, w: i32, h: i32) -> Point {
        let x = site_tile.0 - w / 2;
        let y = site_tile.1 - h / 2;
        let centre = (2 * x + w - 1, 2 * y + h - 1);
        let other = transform_tile(self.kind, self.cells, cell, 2 * self.size - 1, centre);
        (
            (other.0 - w + 2).div_euclid(2),
            (other.1 - h + 2).div_euclid(2),
        )
    }

    fn facing(self, cell: i32, facing: i32) -> i32 {
        use MapSkeletonDefSymmetryKind::*;
        if cell == 0 {
            return facing;
        }
        match self.kind {
            Rotate => facing + cell * 360_000 / self.cells,
            MirrorX => 180_000 - facing,
            MirrorY => -facing,
            MirrorDiagonal => 90_000 - facing,
            Free => facing,
        }
        .rem_euclid(360_000)
    }
}

fn entity<'a>(b: &Board<'a>, id: &str) -> Result<&'a EntityDef, MapError> {
    b.registry
        .find_entity(id)
        .ok_or_else(|| MapError::Invalid(format!("unknown skeleton resource definition {id}")))
}

fn insert(b: &mut Board, id: &str, p: Point, allow_reserved: bool) -> Result<usize, MapError> {
    let index = b.placements.len();
    if b.place(id, p.0, p.1, true, allow_reserved) {
        Ok(index)
    } else {
        Err(MapError::Layout(format!("no room for {id} at {p:?}")))
    }
}

pub(super) fn populate(
    b: &mut Board,
    def: &MapSkeletonDef,
    layout: &Layout,
    competitive: bool,
    rng: &mut SeededRng,
) -> Result<Allocation, MapError> {
    let symmetry = Symmetry {
        kind: def.symmetry.kind,
        cells: layout.cells,
        size: b.w,
    };
    let mut allocation = Allocation {
        homes: vec![vec![]; layout.starts.len()],
        sites: vec![vec![]; layout.sites.len()],
    };
    populate_sites(b, layout, competitive, symmetry, &mut allocation, rng)?;
    starts::populate(b, layout, competitive, symmetry, &mut allocation, rng)?;
    Ok(allocation)
}

// Sites have priority over starting patches when they share a clearing. Test every
// corresponding footprint before accepting a competitive site position.
fn populate_sites(
    b: &mut Board,
    layout: &Layout,
    competitive: bool,
    symmetry: Symmetry,
    allocation: &mut Allocation,
    rng: &mut SeededRng,
) -> Result<(), MapError> {
    for (index, site) in layout.sites.iter().enumerate() {
        if site.contents.is_empty() || (competitive && site.cell != 0) {
            continue;
        }
        let copies: Vec<_> = if competitive {
            layout
                .sites
                .iter()
                .enumerate()
                .filter(|(_, other)| {
                    other.source == site.source && other.candidate == site.candidate
                })
                .collect()
        } else {
            vec![(index, site)]
        };
        let mut candidates = Vec::new();
        for dy in -site.radius..=site.radius {
            for dx in -site.radius..=site.radius {
                let distance = dx * dx + dy * dy;
                if distance <= site.radius * site.radius {
                    candidates.push((
                        distance,
                        rng.next_uint32(),
                        (site.point.0 + dx, site.point.1 + dy),
                    ));
                }
            }
        }
        candidates.sort_unstable();
        for (id, count) in &site.contents {
            let definition = entity(b, id)?;
            let footprint = &definition.footprint;
            for _ in 0..*count {
                let mut positions = Vec::with_capacity(copies.len());
                let placed = candidates.iter().any(|&(_, _, p)| {
                    positions.clear();
                    copies.iter().all(|(_, other)| {
                        let cell = if competitive { other.cell } else { 0 };
                        let centre = symmetry.tile(cell, p);
                        let pos = symmetry.footprint_origin(
                            cell,
                            p,
                            footprint.tiles_x,
                            footprint.tiles_y,
                        );
                        let distance =
                            (centre.0 - other.point.0).pow(2) + (centre.1 - other.point.1).pow(2);
                        if distance > other.radius.pow(2)
                            || !b.can_place(definition, pos.0, pos.1, true, true)
                            || positions.iter().any(|&(x, y): &Point| {
                                (pos.0 - x).abs() < footprint.tiles_x
                                    && (pos.1 - y).abs() < footprint.tiles_y
                            })
                        {
                            return false;
                        }
                        positions.push(pos);
                        true
                    })
                });
                if !placed {
                    return Err(MapError::Layout(format!(
                        "site {} candidate {} has no space for {count} {id}",
                        site.id, site.candidate
                    )));
                }
                let mut facing = 0;
                for ((site_index, other), p) in copies.iter().zip(positions) {
                    let placement = insert(b, id, p, true)?;
                    if competitive {
                        if other.cell == 0 {
                            facing = b.placements[placement].facing_milli_deg;
                        }
                        b.placements[placement].facing_milli_deg =
                            symmetry.facing(other.cell, facing);
                    }
                    allocation.sites[*site_index].push(placement);
                }
            }
        }
    }
    Ok(())
}
