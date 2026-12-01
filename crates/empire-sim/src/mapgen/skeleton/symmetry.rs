//! Certify the resources that survived compaction into the game document. Allocation
//! groups distinguish a promised home deposit from a nearby, identically named lucky one.
use super::layout::{Layout, transform_tile};
use crate::content::ContentRegistry;
use empire_contracts::generated::{
    MapDocument, MapEntityPlacement, MapSkeletonDef, MapSkeletonDefSymmetryKind as Kind,
    SkeletonPoint,
};
use std::collections::BTreeMap;

type Point = (i32, i32);

struct Survey<'a> {
    registry: &'a ContentRegistry,
    kind: Kind,
    cells: i32,
    size: i32,
    actual: Vec<Option<&'a MapEntityPlacement>>,
    allocated: Vec<bool>,
}

impl Survey<'_> {
    fn index(&self, x: i32, y: i32) -> Option<usize> {
        ((0..self.size).contains(&x) && (0..self.size).contains(&y))
            .then(|| (y * self.size + x) as usize)
    }
    fn dims(&self, p: &MapEntityPlacement) -> Point {
        let f = &self.registry.placed_entity(&p.def_id).footprint;
        (
            p.footprint_tiles_x.unwrap_or(f.tiles_x),
            p.footprint_tiles_y.unwrap_or(f.tiles_y),
        )
    }
    fn lattice(&self, cell: i32) -> bool {
        self.kind != Kind::Rotate || (4 * cell) % self.cells == 0
    }
    fn tile(&self, cell: i32, p: Point) -> Point {
        transform_tile(self.kind, self.cells, cell, self.size, p)
    }

    fn transformed_dims(&self, cell: i32, p: &MapEntityPlacement) -> Point {
        let dims = self.dims(p);
        let quarter =
            self.kind == Kind::Rotate && self.lattice(cell) && (4 * cell / self.cells) % 2 == 1;
        let span = self
            .registry
            .placed_entity(&p.def_id)
            .footprint
            .fields
            .contains_key("variableSpan");
        if span && (quarter || self.kind == Kind::MirrorDiagonal) {
            (dims.1, dims.0)
        } else {
            dims
        }
    }

    // Work in half-tile coordinates so a 2x2 site's centre is kept between tiles.
    // Only quarter turns and mirrors are exact isometries of the square grid.
    fn rotated(&self, cell: i32, a: &MapEntityPlacement, b: &MapEntityPlacement) -> bool {
        if a.def_id != b.def_id || a.owner_id != b.owner_id {
            return false;
        }
        let (w, h) = self.dims(a);
        let (bw, bh) = self.dims(b);
        if (bw, bh) != self.transformed_dims(cell, a) {
            return false;
        }
        let centre = (2 * a.tile_x + w - 1, 2 * a.tile_y + h - 1);
        let expected = transform_tile(self.kind, self.cells, cell, 2 * self.size - 1, centre);
        let actual = (2 * b.tile_x + bw - 1, 2 * b.tile_y + bh - 1);
        // Fixed rectangular definitions keep their runtime footprint. Select the nearest
        // representable centre if a turn exchanges an odd and an even dimension.
        let tolerance = |ideal: i32, dimension: i32| {
            i32::from(!self.lattice(cell) || (ideal - dimension + 1).rem_euclid(2) == 1)
        };
        (actual.0 - expected.0).abs() <= tolerance(expected.0, bw)
            && (actual.1 - expected.1).abs() <= tolerance(expected.1, bh)
    }

    fn group(
        &self,
        cell: i32,
        source: &[MapEntityPlacement],
        target: &[MapEntityPlacement],
    ) -> Result<(), String> {
        if source.len() != target.len() {
            return Err(format!(
                "{} resources versus {}",
                source.len(),
                target.len()
            ));
        }
        let mut used = vec![false; target.len()];
        for p in source {
            let matched = target
                .iter()
                .enumerate()
                .position(|(i, q)| !used[i] && self.rotated(cell, p, q));
            let Some(i) = matched else {
                return Err(format!(
                    "missing transformed {} at ({},{})",
                    p.def_id, p.tile_x, p.tile_y
                ));
            };
            used[i] = true;
        }
        Ok(())
    }

    fn record(&mut self, p: &MapEntityPlacement) -> Result<(), String> {
        let Some(i) = self
            .index(p.tile_x, p.tile_y)
            .filter(|&i| self.actual[i] == Some(p) && !self.allocated[i])
        else {
            return Err(format!(
                "{} at ({},{}) is missing, changed, or assigned twice",
                p.def_id, p.tile_x, p.tile_y
            ));
        };
        self.allocated[i] = true;
        Ok(())
    }

    // Once one generator step is verified for every tile, the entire orbit follows.
    // A 60° or 120° turn does not map square tiles one-to-one; those maps use the
    // independently checked, rounded placement of every authored site and home item.
    fn natural_wood(&self) -> Option<String> {
        if self.cells == 1 || !self.lattice(1) {
            return None;
        }
        for (i, slot) in self.actual.iter().enumerate() {
            let Some(p) = slot else { continue };
            if self.allocated[i]
                || !self
                    .registry
                    .placed_entity(&p.def_id)
                    .resource_node
                    .as_ref()
                    .is_some_and(|r| r.resource_type == "wood")
            {
                continue;
            }
            let (w, h) = self.dims(p);
            let (bw, bh) = self.transformed_dims(1, p);
            let centre = (2 * p.tile_x + w - 1, 2 * p.tile_y + h - 1);
            let expected = transform_tile(self.kind, self.cells, 1, self.size * 2 - 1, centre);
            let pos = (
                (expected.0 - bw + 2).div_euclid(2),
                (expected.1 - bh + 2).div_euclid(2),
            );
            let matched = self
                .index(pos.0, pos.1)
                .filter(|&j| !self.allocated[j])
                .and_then(|j| self.actual[j])
                .is_some_and(|q| self.rotated(1, p, q));
            if !matched {
                return Some(format!(
                    "wood {} at ({},{}) has no counterpart at {pos:?}",
                    p.def_id, p.tile_x, p.tile_y
                ));
            }
        }
        None
    }
}

// An authored point on the mathematical axis still exists once on an even board.
// Check its fixed point before asking where a reflected integer tile would fall.
fn shared(kind: Kind, p: &SkeletonPoint) -> bool {
    let half = 0.5_f64.to_bits();
    match kind {
        Kind::Rotate => p.x.to_bits() == half && p.y.to_bits() == half,
        Kind::MirrorX => p.x.to_bits() == half,
        Kind::MirrorY => p.y.to_bits() == half,
        Kind::MirrorDiagonal => p.x.to_bits() == p.y.to_bits(),
        Kind::Free => true,
    }
}

pub(super) fn mismatch(
    registry: &ContentRegistry,
    def: &MapSkeletonDef,
    map: &MapDocument,
    layout: &Layout,
    homes: &[Vec<MapEntityPlacement>],
    sites: &[Vec<MapEntityPlacement>],
) -> Option<String> {
    let mut survey = Survey {
        registry,
        kind: def.symmetry.kind,
        cells: layout.cells,
        size: map.width,
        actual: vec![None; map.terrain.len()],
        allocated: vec![false; map.terrain.len()],
    };
    for p in &map.placements {
        let Some(i) = survey.index(p.tile_x, p.tile_y) else {
            return Some(format!(
                "off-board {} at ({},{})",
                p.def_id, p.tile_x, p.tile_y
            ));
        };
        if survey.actual[i].replace(p).is_some() {
            return Some(format!(
                "duplicate placement at ({},{})",
                p.tile_x, p.tile_y
            ));
        }
    }
    if homes.len() != map.player_starts.len() || sites.len() != layout.sites.len() {
        return Some("allocation group count differs from the realized layout".into());
    }
    for group in homes.iter().chain(sites) {
        for p in group {
            if let Err(reason) = survey.record(p) {
                return Some(reason);
            }
        }
    }
    let per_cell = homes.len() / layout.cells as usize;
    for seat in per_cell..homes.len() {
        let slot = seat % per_cell;
        let cell = (seat / per_cell) as i32;
        let a = &map.player_starts[slot];
        let b = &map.player_starts[seat];
        if survey.tile(cell, (a.tile_x, a.tile_y)) != (b.tile_x, b.tile_y) {
            return Some(format!(
                "seat {seat} start does not match cell 0 slot {slot}"
            ));
        }
        if let Err(reason) = survey.group(cell, &homes[slot], &homes[seat]) {
            return Some(format!("seat {seat} compared with slot {slot}: {reason}"));
        }
    }
    for (index, site) in layout.sites.iter().enumerate() {
        let mut expected = BTreeMap::new();
        for (id, count) in &site.contents {
            if *count > 0 {
                *expected.entry(id.as_str()).or_insert(0) += count;
            }
        }
        let mut actual = BTreeMap::new();
        for p in &sites[index] {
            let (w, h) = survey.dims(p);
            let axis_distance = |origin: i32, dimension: i32, centre: i32| {
                ((2 * origin + dimension - 1 - 2 * centre).abs()
                    - (dimension - 1).rem_euclid(2)
                    - i32::from(!survey.lattice(site.cell)))
                .max(0)
            };
            let dx = axis_distance(p.tile_x, w, site.point.0);
            let dy = axis_distance(p.tile_y, h, site.point.1);
            if dx * dx + dy * dy > (2 * site.radius).pow(2) {
                return Some(format!(
                    "site {} cell {}: {} is outside its {} tile radius",
                    site.id, site.cell, p.def_id, site.radius
                ));
            }
            *actual.entry(p.def_id.as_str()).or_insert(0) += 1;
        }
        if expected != actual {
            return Some(format!(
                "site {} cell {} candidate {}: expected {expected:?}, found {actual:?}",
                site.id, site.cell, site.candidate
            ));
        }
        if site.cell != 0 {
            continue;
        }
        let authored = def
            .sites
            .iter()
            .find(|s| s.id == site.id)
            .and_then(|s| s.candidates.get(site.candidate))
            .expect("layout retains its source candidate");
        for cell in 1..layout.cells {
            let invariant = shared(def.symmetry.kind, authored);
            let point = if invariant {
                site.point
            } else {
                survey.tile(cell, site.point)
            };
            let counterpart = layout
                .sites
                .iter()
                .position(|s| s.id == site.id && s.point == point);
            let Some(other) = counterpart else {
                return Some(format!(
                    "site {} candidate {} cell {cell} missing at {point:?}",
                    site.id, site.candidate
                ));
            };
            if other == index && invariant {
                continue;
            }
            if let Err(reason) = survey.group(cell, &sites[index], &sites[other]) {
                return Some(format!(
                    "site {} candidate {} cell {cell}: {reason}",
                    site.id, site.candidate
                ));
            }
        }
    }
    survey.natural_wood()
}
