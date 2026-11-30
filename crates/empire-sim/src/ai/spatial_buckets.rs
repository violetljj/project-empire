use crate::math::dist_sq_big_int;
use empire_contracts::generated::Vec2i;
use std::collections::BTreeMap;

const CELL: i64 = 8000;
const ROW_STRIDE: i64 = 65_536;

/// The AI's spatial buckets contain observations. Source order within each
/// bucket is significant for short-circuiting queries and equal-distance ties.
pub struct SpatialBuckets<T> {
    items: Vec<T>,
    buckets: BTreeMap<i64, Vec<usize>>,
    coordinates: fn(&T) -> (i32, i32),
}

impl<T> SpatialBuckets<T> {
    pub fn new(items: Vec<T>, coordinates: fn(&T) -> (i32, i32)) -> Self {
        let mut buckets: BTreeMap<_, Vec<_>> = BTreeMap::new();
        if items.len() > 12 {
            for (index, item) in items.iter().enumerate() {
                let (x, y) = coordinates(item);
                let col = i64::from(x).div_euclid(CELL);
                let row = i64::from(y).div_euclid(CELL);
                buckets
                    .entry(row * ROW_STRIDE + col)
                    .or_default()
                    .push(index);
            }
        }
        Self {
            items,
            buckets,
            coordinates,
        }
    }

    pub fn items(&self) -> &[T] {
        &self.items
    }

    pub fn any(&self, center: &Vec2i, radius: i32, accept: impl FnMut(&T) -> bool) -> bool {
        self.visit_in_range(center, radius, accept)
    }

    pub fn near(&self, center: &Vec2i, radius: i32) -> Vec<&T> {
        let mut result = Vec::new();
        self.visit_in_range(center, radius, |item| {
            result.push(item);
            false
        });
        result
    }

    pub fn nearest(
        &self,
        center: &Vec2i,
        radius: Option<i32>,
        mut accept: impl FnMut(&T) -> bool,
        tie: impl Fn(&T, &T) -> bool,
    ) -> Option<&T> {
        let mut best = None;
        let mut distance = radius.map_or(i128::MAX, |r| i128::from(r).pow(2));
        let mut visit = |item: &T, best: &mut Option<usize>, distance: &mut i128, index: usize| {
            let d = self.distance(center, item);
            if d <= *distance
                && (d < *distance || best.is_none_or(|i| tie(item, &self.items[i])))
                && accept(item)
            {
                *best = Some(index);
                *distance = d;
            }
        };
        let (cx, cy) = (i64::from(center.x), i64::from(center.y));
        let (x, y) = (cx.div_euclid(CELL), cy.div_euclid(CELL));
        if !self.buckets.is_empty() {
            let mut ring = 0i64;
            while (2 * ring + 1).pow(2) <= self.items.len() as i64 {
                let (left, right) = (x - ring, x + ring);
                let (top, bottom) = (y - ring, y + ring);
                let mut visit_bucket = |row, col| {
                    if let Some(indices) = self.buckets.get(&(row * ROW_STRIDE + col)) {
                        for &i in indices {
                            visit(&self.items[i], &mut best, &mut distance, i);
                        }
                    }
                };
                for col in left..=right {
                    visit_bucket(top, col);
                    if ring != 0 {
                        visit_bucket(bottom, col);
                    }
                }
                for row in top + 1..bottom {
                    visit_bucket(row, left);
                    visit_bucket(row, right);
                }
                let to_outside = [
                    cx - left * CELL,
                    (right + 1) * CELL - cx,
                    cy - top * CELL,
                    (bottom + 1) * CELL - cy,
                ]
                .into_iter()
                .min()
                .unwrap_or(0);
                if i128::from(to_outside).pow(2) > distance {
                    return best.map(|i| &self.items[i]);
                }
                ring += 1;
            }
        }
        for (i, item) in self.items.iter().enumerate() {
            visit(item, &mut best, &mut distance, i);
        }
        best.map(|i| &self.items[i])
    }

    fn visit_in_range<'a>(
        &'a self,
        center: &Vec2i,
        radius: i32,
        mut visit: impl FnMut(&'a T) -> bool,
    ) -> bool {
        let (x, y, radius) = (i64::from(center.x), i64::from(center.y), i64::from(radius));
        let left = (x - radius).div_euclid(CELL);
        let right = (x + radius).div_euclid(CELL);
        let top = (y - radius).div_euclid(CELL);
        let bottom = (y + radius).div_euclid(CELL);
        let squared = i128::from(radius) * i128::from(radius);
        let mut in_range = |item: &'a T| self.distance(center, item) <= squared && visit(item);
        if self.buckets.is_empty()
            || (right - left + 1) * (bottom - top + 1) > self.items.len() as i64
        {
            return self.items.iter().any(in_range);
        }
        for row in top..=bottom {
            for col in left..=right {
                if self
                    .buckets
                    .get(&(row * ROW_STRIDE + col))
                    .is_some_and(|indices| {
                        indices.iter().any(|&index| in_range(&self.items[index]))
                    })
                {
                    return true;
                }
            }
        }
        false
    }

    fn distance(&self, point: &Vec2i, item: &T) -> i128 {
        let (x, y) = (self.coordinates)(item);
        dist_sq_big_int(point.x, point.y, x, y)
    }
}
