use super::SpatialBuckets;
use crate::math::{MILLI_TILE, cos_deg_milli, dist_sq_big_int, sin_deg_milli};
use empire_contracts::generated::Vec2i;
use std::cell::RefCell;
use std::collections::{BTreeMap, VecDeque};

const REGION: i32 = 8 * MILLI_TILE;
const MAX_REGION_PAIRS: usize = 512;

#[derive(Clone, Debug, PartialEq, serde::Deserialize)]
pub struct Fortification {
    pub id: u32,
    #[serde(flatten)]
    pub position: Vec2i,
    pub radius: i32,
}

#[derive(Default)]
struct LegRegions {
    by_pair: BTreeMap<(i32, i32), Vec<Fortification>>,
    order: VecDeque<(i32, i32)>,
}

/// Known firing envelopes. Invalidate the region cache only when a sighting
/// changes the firing envelope of a remembered fortification.
pub struct Fortifications {
    index: SpatialBuckets<Fortification>,
    max_reach: i32,
    cols: i32,
    rows: i32,
    legs: RefCell<LegRegions>,
}

impl Fortifications {
    pub fn new(map_width: i32, map_height: i32) -> Self {
        Self {
            index: SpatialBuckets::new(Vec::new(), coordinates),
            max_reach: 0,
            cols: (map_width + 7) / 8,
            rows: (map_height + 7) / 8,
            legs: RefCell::new(LegRegions::default()),
        }
    }

    pub fn update(&mut self, observed: Vec<Fortification>) {
        if self.forts() == observed {
            return;
        }
        self.max_reach = observed.iter().map(|fort| fort.radius).max().unwrap_or(0);
        self.index = SpatialBuckets::new(observed, coordinates);
        *self.legs.get_mut() = LegRegions::default();
    }

    pub fn forts(&self) -> &[Fortification] {
        self.index.items()
    }

    pub fn safe_leg(&self, start: &Vec2i, end: &Vec2i, breach_target: Option<u32>) -> bool {
        if self.forts().is_empty() {
            return true;
        }
        let clear = |possible: &[Fortification]| {
            let dx = i128::from(end.x) - i128::from(start.x);
            let dy = i128::from(end.y) - i128::from(start.y);
            let squared = (dx * dx + dy * dy).max(1);
            possible
                .iter()
                .filter(|fort| Some(fort.id) != breach_target)
                .all(|fort| {
                    let fx = i128::from(fort.position.x) - i128::from(start.x);
                    let fy = i128::from(fort.position.y) - i128::from(start.y);
                    let dot = fx * dx + fy * dy;
                    let radius = i128::from(fort.radius).pow(2);
                    if fx * fx + fy * fy < radius {
                        return dot <= 0 && (dx != 0 || dy != 0);
                    }
                    let along = (1000 * dot / squared).clamp(0, 1000);
                    let x = dx * along / 1000 - fx;
                    let y = dy * along / 1000 - fy;
                    x * x + y * y >= radius
                })
        };
        let ax = start.x.div_euclid(REGION);
        let ay = start.y.div_euclid(REGION);
        let bx = end.x.div_euclid(REGION);
        let by = end.y.div_euclid(REGION);
        if !(0..self.cols).contains(&ax)
            || !(0..self.cols).contains(&bx)
            || !(0..self.rows).contains(&ay)
            || !(0..self.rows).contains(&by)
        {
            return clear(self.forts());
        }
        let (a, b) = (ay * self.cols + ax, by * self.cols + bx);
        let key = (a.min(b), a.max(b));
        let mut regions = self.legs.borrow_mut();
        if let Some(possible) = regions.by_pair.get(&key) {
            return clear(possible);
        }
        let left = ax.min(bx) * REGION;
        let right = (ax.max(bx) + 1) * REGION;
        let top = ay.min(by) * REGION;
        let bottom = (ay.max(by) + 1) * REGION;
        let center = Vec2i {
            x: (left + right) / 2,
            y: (top + bottom) / 2,
        };
        let radius = self.max_reach + (right - left + bottom - top) / 2;
        let candidates: Vec<_> = self
            .index
            .near(&center, radius)
            .into_iter()
            .filter(|fort| {
                let (x, y, r) = (fort.position.x, fort.position.y, fort.radius);
                x + r >= left && x - r <= right && y + r >= top && y - r <= bottom
            })
            .cloned()
            .collect();
        let safe = clear(&candidates);
        if regions.order.len() == MAX_REGION_PAIRS
            && let Some(oldest) = regions.order.pop_front()
        {
            regions.by_pair.remove(&oldest);
        }
        regions.order.push_back(key);
        regions.by_pair.insert(key, candidates);
        safe
    }

    pub fn observation_post(
        &self,
        map_width: i32,
        map_height: i32,
        start: &Vec2i,
        objective: &Vec2i,
    ) -> Option<Vec2i> {
        let fort = self.forts().iter().find(|fort| {
            dist_sq_big_int(objective.x, objective.y, fort.position.x, fort.position.y)
                <= i128::from(fort.radius).pow(2)
        })?;
        let distance = i64::from(fort.radius) + 2300;
        (0..360)
            .step_by(30)
            .map(|angle| {
                let x = i64::from(cos_deg_milli(angle)) * distance / 1000;
                let y = i64::from(sin_deg_milli(angle)) * distance / 1000;
                Vec2i {
                    x: fort.position.x + x as i32,
                    y: fort.position.y + y as i32,
                }
            })
            .filter(|point| {
                (1000..=(map_width - 1) * 1000).contains(&point.x)
                    && (1000..=(map_height - 1) * 1000).contains(&point.y)
                    && self.safe_leg(start, point, None)
            })
            .min_by_key(|point| dist_sq_big_int(start.x, start.y, point.x, point.y))
    }
}

fn coordinates(fort: &Fortification) -> (i32, i32) {
    (fort.position.x, fort.position.y)
}
