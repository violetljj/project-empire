use crate::math::milli_to_tile;
use empire_contracts::generated::Vec2i;
use std::collections::BTreeMap;

#[cfg_attr(test, derive(serde::Deserialize), serde(rename_all = "camelCase"))]
pub struct SightEye {
    pub position: Vec2i,
    pub radius_tiles: i32,
    pub mobile: bool,
}

#[derive(Default)]
pub struct SightGrid {
    full: Vec<u32>,
    inner: Vec<u32>,
    conservative: Vec<u32>,
    spans: BTreeMap<i32, Vec<i32>>,
    width: i32,
    height: i32,
    stride: usize,
    stale: bool,
}

impl SightGrid {
    pub fn observe(
        &mut self,
        width: i32,
        height: i32,
        tick: u32,
        eyes: impl IntoIterator<Item = SightEye>,
    ) {
        self.width = width;
        self.height = height;
        self.stride = (width as usize).div_ceil(32);
        self.stale = tick > 0 && tick.is_multiple_of(2);
        let size = self.stride * height as usize;
        self.full.resize(size, 0);
        self.inner.resize(size, 0);
        self.conservative.resize(size, 0);
        self.full.fill(0);
        self.inner.fill(0);
        if self.stale {
            self.conservative.fill(0);
        }
        for eye in eyes {
            let radius = eye.radius_tiles;
            if radius <= 0 {
                continue;
            }
            let inner = if radius > 1 { radius - 1 } else { -1 };
            let resource = if self.stale && eye.mobile {
                radius - 2
            } else {
                radius
            };
            for r in [radius, inner, resource] {
                if r >= 0 {
                    self.spans.entry(r).or_insert_with(|| disc(r));
                }
            }
            let x = milli_to_tile(eye.position.x);
            let y = milli_to_tile(eye.position.y);
            let full = &self.spans[&radius];
            let inner = self.spans.get(&inner);
            let resource = self.spans.get(&resource);
            for row in (y - radius).max(0)..=(y + radius).min(self.height - 1) {
                let dy = row.abs_diff(y) as usize;
                let offset = row as usize * self.stride;
                let half = full[dy];
                let (left, right) = ((x - half).max(0), (x + half).min(self.width - 1));
                if left > right {
                    continue;
                }
                span(&mut self.full, offset, left, right);
                if let Some(&rim) = inner.and_then(|inner| inner.get(dy)) {
                    span(
                        &mut self.inner,
                        offset,
                        (x - rim).max(0),
                        (x + rim).min(self.width - 1),
                    );
                }
                if self.stale
                    && let Some(&reach) = resource.and_then(|r| r.get(dy))
                {
                    span(
                        &mut self.conservative,
                        offset,
                        (x - reach).max(0),
                        (x + reach).min(self.width - 1),
                    );
                }
            }
        }
    }

    pub fn sees(&self, point: &Vec2i) -> bool {
        self.contains(
            if self.stale {
                &self.conservative
            } else {
                &self.full
            },
            point,
        )
    }

    pub fn sees_inner(&self, point: &Vec2i) -> bool {
        self.contains(&self.inner, point)
    }

    pub fn sees_sector(&self, point: &Vec2i) -> bool {
        self.contains(&self.full, point)
    }

    fn contains(&self, bits: &[u32], point: &Vec2i) -> bool {
        let x = milli_to_tile(point.x);
        let y = milli_to_tile(point.y);
        if !(0..self.width).contains(&x) || !(0..self.height).contains(&y) {
            return false;
        }
        bits[y as usize * self.stride + x as usize / 32] & (1 << (x % 32)) != 0
    }
}

fn disc(radius: i32) -> Vec<i32> {
    let mut x = radius;
    let squared = i64::from(radius).pow(2);
    (0..=radius)
        .map(|y| {
            while i64::from(x).pow(2) + i64::from(y).pow(2) > squared {
                x -= 1;
            }
            x
        })
        .collect()
}

fn span(bits: &mut [u32], row: usize, left: i32, right: i32) {
    if right < left {
        return;
    }
    let first = row + left as usize / 32;
    let last = row + right as usize / 32;
    let from = u32::MAX << (left % 32);
    let to = u32::MAX >> (31 - right % 32);
    if first == last {
        bits[first] |= from & to;
    } else {
        bits[first] |= from;
        bits[first + 1..last].fill(u32::MAX);
        bits[last] |= to;
    }
}
