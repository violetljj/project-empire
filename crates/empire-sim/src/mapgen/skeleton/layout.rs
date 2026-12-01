//! Resolve topology once in authored space, then deal the selected sites in each cell.
mod draws;
mod geometry;
#[cfg(test)]
mod tests;
use super::super::MapError;
use crate::math::SeededRng;
use empire_contracts::generated::*;
use geometry::{Point, Symmetry, along, authored, canonical_vertices, length, nearest, tiles};
use std::collections::BTreeSet;

pub use draws::{CellDraw, ContentDraw, SitePick};

pub(super) struct Layout {
    pub cells: i32,
    pub regions: Vec<Region>,
    pub lines: Vec<Line>,
    pub sites: Vec<Site>,
    pub starts: Vec<PlayerStartSlot>,
    pub draws: Vec<CellDraw>,
}

pub(super) struct Region {
    pub id: String,
    pub kind: SkeletonRegionKind,
    pub cell: i32,
    pub seat: Option<i32>,
    pub exits: i32,
    pub centre: Point,
    pub radius: i32,
    pub outline: Vec<Point>,
    pub elevation: Option<i32>,
}

impl Region {
    pub(super) fn contains(&self, (x, y): Point) -> bool {
        if self.outline.is_empty() {
            return (x - self.centre.0).pow(2) + (y - self.centre.1).pow(2) <= self.radius.pow(2);
        }
        let mut a = self.outline[self.outline.len() - 1];
        let mut inside = false;
        for &b in &self.outline {
            let cross = (b.0 - a.0) * (y - a.1) - (b.1 - a.1) * (x - a.0);
            if cross == 0
                && (a.0.min(b.0)..=a.0.max(b.0)).contains(&x)
                && (a.1.min(b.1)..=a.1.max(b.1)).contains(&y)
            {
                return true;
            }
            if (a.1 > y) != (b.1 > y) && (cross > 0) == (b.1 > a.1) {
                inside = !inside;
            }
            a = b;
        }
        inside
    }
}

pub(super) struct Line {
    pub id: String,
    pub kind: SkeletonLineKind,
    pub cell: i32,
    pub points: Vec<Point>,
    pub width: i32,
    pub gaps: Vec<Gap>,
}

pub(super) struct Gap {
    pub kind: SkeletonGapKind,
    pub centre: Point,
    pub width: i32,
}

pub(super) struct Site {
    pub id: String,
    pub kind: SkeletonSiteKind,
    pub cell: i32,
    pub point: Point,
    pub radius: i32,
    pub contents: Vec<(String, i32)>,
    pub candidate: usize,
}

pub(super) fn transform_tile(
    kind: MapSkeletonDefSymmetryKind,
    cells: i32,
    cell: i32,
    size: i32,
    point: Point,
) -> Point {
    geometry::transform(kind, cells, cell, size - 1, point)
}

fn enabled(counts: &Option<Vec<i32>>, slot: Option<i32>, seats: i32, per_cell: i32) -> bool {
    counts.as_ref().is_none_or(|list| list.contains(&seats))
        && slot.is_none_or(|i| (0..per_cell).contains(&i))
}

fn key(shape: &[Point], symmetry: Symmetry, cell: i32, closed: bool) -> Vec<Point> {
    canonical_vertices(
        shape.iter().map(|&p| symmetry.key(cell, p)).collect(),
        closed,
    )
}

fn regions(
    region: &SkeletonRegion,
    symmetry: Symmetry,
    per_cell: i32,
    rng: &mut SeededRng,
) -> Result<Vec<Region>, MapError> {
    let polygon = region.outline.is_some();
    let shape: Vec<_> = if let Some(outline) = &region.outline {
        if outline.len() < 3 {
            return Err(MapError::Invalid(format!(
                "{} needs at least three corners",
                region.id
            )));
        }
        outline.iter().map(authored).collect()
    } else if let (Some(centre), Some(_)) = (&region.centre, region.radius_tiles) {
        vec![authored(centre)]
    } else {
        return Err(MapError::Invalid(format!(
            "{} has no outline or circle",
            region.id
        )));
    };
    let keys: Vec<_> = (0..symmetry.cells)
        .map(|cell| key(&shape, symmetry, cell, polygon))
        .collect();
    let shared = keys.iter().skip(1).any(|k| *k == keys[0]);
    let jitter = tiles(region.jitter_tiles);
    // A shared centre stays on the symmetry axis. A circular region can swell there.
    let dx = if shared {
        0
    } else {
        rng.next_int(-jitter, jitter)
    };
    let dy_limit = (jitter * jitter - dx * dx).isqrt();
    let dy = if shared {
        0
    } else {
        rng.next_int(-dy_limit, dy_limit)
    };
    let moved: Vec<_> = shape
        .iter()
        .map(|&p| {
            let (x, y) = symmetry.snap(p);
            symmetry.bounds((x + dx, y + dy))
        })
        .collect();
    let circle_radius = region.radius_tiles.map(tiles).unwrap_or(0);
    let swell = jitter - length((dx, dy));
    let circle_radius = (circle_radius + rng.next_int(-swell, swell)).max(0);
    let mut seen = BTreeSet::new();
    let mut regions = Vec::new();
    for (cell, signature) in (0..symmetry.cells).zip(keys) {
        if !seen.insert(signature) {
            continue;
        }
        let vertices: Vec<_> = moved.iter().map(|&p| symmetry.tile(cell, p)).collect();
        if vertices
            .iter()
            .any(|&point| symmetry.bounds(point) != point)
        {
            return Err(MapError::Layout(format!(
                "rotated region {} lies off map",
                region.id
            )));
        }
        let count = vertices.len() as i64;
        let centre = (
            nearest(vertices.iter().map(|p| i64::from(p.0)).sum(), count),
            nearest(vertices.iter().map(|p| i64::from(p.1)).sum(), count),
        );
        let radius = if polygon {
            vertices
                .iter()
                .map(|&(x, y)| length((x - centre.0, y - centre.1)) + 1)
                .max()
                .unwrap_or(0)
        } else {
            circle_radius
        };
        regions.push(Region {
            id: region.id.clone(),
            kind: region.kind,
            cell,
            seat: region
                .seat_slot
                .or((per_cell == 1 && region.kind == SkeletonRegionKind::Home).then_some(0))
                .map(|s| cell * per_cell + s),
            exits: region.exits.unwrap_or(2),
            centre,
            radius,
            outline: if polygon { vertices } else { vec![] },
            elevation: region.elevation,
        });
    }
    Ok(regions)
}

fn lines(
    line: &SkeletonLine,
    symmetry: Symmetry,
    rng: &mut SeededRng,
) -> Result<Vec<Line>, MapError> {
    if line.points.len() < 2 {
        return Err(MapError::Invalid(format!(
            "{} needs at least two points",
            line.id
        )));
    }
    let shape: Vec<_> = line.points.iter().map(authored).collect();
    let base: Vec<_> = shape.iter().map(|&p| symmetry.snap(p)).collect();
    let keys: Vec<_> = (0..symmetry.cells)
        .map(|cell| key(&shape, symmetry, cell, false))
        .collect();
    let shared = keys.iter().skip(1).any(|k| *k == keys[0]);
    let mut course = base.clone();
    for (i, p) in course.iter_mut().enumerate() {
        if shared || (1..symmetry.cells).any(|cell| symmetry.key(cell, shape[i]) == shape[i]) {
            continue;
        }
        let a = base[i.saturating_sub(1)];
        let b = base[(i + 1).min(base.len() - 1)];
        let tangent = (b.0 - a.0, b.1 - a.1);
        let len = length(tangent).max(1);
        let sway = tiles(line.sway_tiles);
        let delta = i64::from(rng.next_int(-sway, sway));
        *p = symmetry.bounds((
            p.0 + nearest(-i64::from(tangent.1) * delta, i64::from(len)),
            p.1 + nearest(i64::from(tangent.0) * delta, i64::from(len)),
        ));
    }
    let gap_positions: Vec<_> = line
        .gaps
        .iter()
        .map(|gap| {
            let slide = tiles(gap.slide_tiles);
            (
                along(&shape, gap.at, 0),
                along(&course, gap.at, rng.next_int(-slide, slide)),
            )
        })
        .collect();
    let mut emitted = Vec::<(Vec<Point>, Line)>::new();
    for (cell, signature) in (0..symmetry.cells).zip(keys) {
        let gaps = line
            .gaps
            .iter()
            .zip(&gap_positions)
            .map(|(gap, &(key, pos))| Gap {
                kind: gap.kind,
                centre: symmetry.feature_tile(cell, key, pos),
                width: tiles(gap.width_tiles),
            });
        if let Some((_, existing)) = emitted.iter_mut().find(|(k, _)| *k == signature) {
            // A barrier can be invariant while two of its openings are exchanged.
            for gap in gaps {
                if !existing
                    .gaps
                    .iter()
                    .any(|g| g.centre == gap.centre && g.kind == gap.kind && g.width == gap.width)
                {
                    existing.gaps.push(gap);
                }
            }
        } else {
            let points: Vec<_> = shape
                .iter()
                .zip(&course)
                .map(|(&key, &p)| symmetry.feature_tile(cell, key, p))
                .collect();
            if points.iter().any(|&point| symmetry.bounds(point) != point) {
                return Err(MapError::Layout(format!(
                    "rotated line {} lies off map",
                    line.id
                )));
            }
            emitted.push((
                signature,
                Line {
                    id: line.id.clone(),
                    kind: line.kind,
                    cell,
                    points,
                    width: tiles(line.width_tiles),
                    gaps: gaps.collect(),
                },
            ));
        }
    }
    Ok(emitted.into_iter().map(|(_, line)| line).collect())
}

pub(super) fn resolve(
    def: &MapSkeletonDef,
    seats: i32,
    size: i32,
    competitive: bool,
    rng: &mut SeededRng,
) -> Result<Layout, MapError> {
    let cells = super::cell_count(def);
    if !(1..=8).contains(&cells) || !(2..=8).contains(&seats) || seats % cells != 0 {
        return Err(MapError::Invalid(format!(
            "{seats} seats cannot be split across {cells} cells"
        )));
    }
    let per_cell = seats / cells;
    let symmetry = Symmetry {
        kind: def.symmetry.kind,
        cells,
        size,
    };
    let mut layout = Layout {
        cells,
        regions: vec![],
        lines: vec![],
        starts: vec![],
        sites: vec![],
        draws: vec![],
    };
    for region in &def.regions {
        if enabled(&region.seat_counts, region.seat_slot, seats, per_cell) {
            layout
                .regions
                .extend(regions(region, symmetry, per_cell, rng)?);
        }
    }
    for line in &def.lines {
        layout.lines.extend(lines(line, symmetry, rng)?);
    }
    for site in &def.sites {
        if enabled(&site.seat_counts, site.seat_slot, seats, per_cell) {
            draws::resolve_site(site, symmetry, per_cell, competitive, rng, &mut layout)?;
        }
    }
    layout.starts.sort_by_key(|s| s.player_index);
    if layout.starts.len() != seats as usize
        || layout
            .starts
            .iter()
            .enumerate()
            .any(|(i, s)| s.player_index != i as i32)
    {
        return Err(MapError::Invalid(format!(
            "{} must provide one start for each of {seats} seats",
            def.id
        )));
    }
    Ok(layout)
}
