use super::SightGrid;
use crate::math::{milli_to_tile, tile_to_milli_center};
use empire_contracts::generated::Vec2i;

use std::cell::Cell;

const SECTOR: i32 = 7;

#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct Sector {
    center: Vec2i,
    seen: Option<u32>,
    ordered: Cell<Option<u32>>,
}

#[derive(Debug, PartialEq, serde::Deserialize)]
pub struct ScoutingDestination {
    pub sector: usize,
    pub point: Vec2i,
}

/// A recon itinerary built from one's own sight. It stores the observation and
/// order times of a single representative tile per sector.
#[derive(Clone, serde::Deserialize, serde::Serialize)]
pub struct ScoutingChart {
    width: i32,
    height: i32,
    sectors: Vec<Sector>,
}

impl ScoutingChart {
    pub fn new(width: i32, height: i32) -> Self {
        let columns = (width + SECTOR - 1) / SECTOR;
        let rows = (height + SECTOR - 1) / SECTOR;
        let sectors = (0..rows)
            .flat_map(|row| {
                (0..columns).map(move |col| Sector {
                    center: Vec2i {
                        x: tile_to_milli_center((width - 1).min(col * SECTOR + SECTOR / 2)) as i32,
                        y: tile_to_milli_center((height - 1).min(row * SECTOR + SECTOR / 2)) as i32,
                    },
                    seen: None,
                    ordered: Cell::new(None),
                })
            })
            .collect();
        Self {
            width,
            height,
            sectors,
        }
    }

    pub fn observe(&mut self, tick: u32, sight: &SightGrid) {
        for sector in &mut self.sectors {
            if sight.sees_sector(&sector.center) {
                sector.seen = Some(tick);
            }
        }
    }

    pub fn frontier(
        &self,
        tick: u32,
        scout: &Vec2i,
        origin: &Vec2i,
        safe_leg: impl Fn(&Vec2i, &Vec2i) -> bool,
    ) -> Option<ScoutingDestination> {
        let sx = i64::from(milli_to_tile(scout.x));
        let sy = i64::from(milli_to_tile(scout.y));
        let heading_x = i64::from(self.width / 2 - milli_to_tile(origin.x));
        let heading_y = i64::from(self.height / 2 - milli_to_tile(origin.y));
        let scale = (heading_x.abs() + heading_y.abs()).max(1);
        let current = i64::from(tick);
        let mut best = None;
        for (index, sector) in self.sectors.iter().enumerate() {
            let dx = i64::from(milli_to_tile(sector.center.x)) - sx;
            let dy = i64::from(milli_to_tile(sector.center.y)) - sy;
            let distance = dx * dx + dy * dy;
            if distance < 9 {
                continue;
            }
            let fresh = sector
                .seen
                .map_or(200_000, |last| (current - i64::from(last)).min(6000));
            let retry = sector
                .ordered
                .get()
                .map_or(0, |last| (2400 - (current - i64::from(last))).max(0) * 160);
            let bearing = (dx * heading_x + dy * heading_y) / scale;
            let score = fresh - retry - distance + 14 * bearing;
            if best.is_none_or(|(_, best_score)| score > best_score)
                && safe_leg(scout, &sector.center)
            {
                best = Some((index, score));
            }
        }
        best.map(|(sector, _)| ScoutingDestination {
            sector,
            point: self.sectors[sector].center.clone(),
        })
    }

    pub fn record_destination(&self, sector: usize, tick: u32) {
        if let Some(destination) = self.sectors.get(sector) {
            destination.ordered.set(Some(tick));
        }
    }
}
