use super::World;
use empire_contracts::generated::{TerrainType, Vec2i};
use std::sync::Arc;
const LAND: u8 = 1;
const ICE: u8 = 2;
const BLOCKED: u8 = 3;
pub(super) struct Chart {
    year: u32,
    tiles: Arc<[u8]>,
}
pub(super) fn observe(w: &World, owner: i32) -> Option<Arc<[u8]>> {
    let s = w.season.as_ref()?;
    if !s.frozen() {
        return None;
    }
    let year = w.tick / s.progress().1;
    let fog = w.fog.grid(owner);
    let fresh = || Chart {
        year,
        tiles: vec![0; fog.len()].into(),
    };
    let mut charts = w.winter_charts.lock().expect("winter chart mutex");
    let chart = charts.entry(owner).or_insert_with(fresh);
    if chart.year != year {
        *chart = fresh();
    }
    for (i, &f) in fog.iter().enumerate() {
        if f == 0 {
            continue;
        }
        let value = match w.map.terrain[i] {
            TerrainType::ShallowWater | TerrainType::DeepWater if f == 2 => {
                if w.nav.is_winter_ice(i) { ICE } else { BLOCKED }
            }
            TerrainType::ShallowWater | TerrainType::DeepWater => continue,
            _ => LAND,
        };
        if chart.tiles[i] != value {
            Arc::make_mut(&mut chart.tiles)[i] = value;
        }
    }
    Some(Arc::clone(&chart.tiles))
}
pub(super) fn crosses(tiles: &[u8], width: i32, from: &Vec2i, to: &Vec2i) -> bool {
    let (mut x, mut y) = (from.x.div_euclid(1000), from.y.div_euclid(1000));
    let (ex, ey) = (to.x.div_euclid(1000), to.y.div_euclid(1000));
    let at = |x: i32, y: i32| {
        if x < 0 || x >= width || y < 0 {
            0
        } else {
            tiles
                .get((i64::from(y) * i64::from(width) + i64::from(x)) as usize)
                .copied()
                .unwrap_or(0)
        }
    };
    let dx = i64::from(to.x) - i64::from(from.x);
    let dy = i64::from(to.y) - i64::from(from.y);
    let (sx, sy) = (dx.signum() as i32, dy.signum() as i32);
    let (dx, dy) = (dx.abs(), dy.abs());
    let mut cx = (i64::from(x + i32::from(sx > 0)) * 1000 - i64::from(from.x)).abs() * dy;
    let mut cy = (i64::from(y + i32::from(sy > 0)) * 1000 - i64::from(from.y)).abs() * dx;
    let mut ice = false;
    loop {
        let tile = at(x, y);
        if !matches!(tile, LAND | ICE) {
            return false;
        }
        ice |= tile == ICE;
        if x == ex && y == ey {
            return ice;
        }
        let stepx = x != ex && (y == ey || cx <= cy);
        let stepy = y != ey && (x == ex || cy <= cx);
        if stepx
            && stepy
            && (!matches!(at(x + sx, y), LAND | ICE) || !matches!(at(x, y + sy), LAND | ICE))
        {
            return false;
        }
        if stepx {
            x += sx;
            cx += 1000 * dy;
        }
        if stepy {
            y += sy;
            cy += 1000 * dx;
        }
    }
}
