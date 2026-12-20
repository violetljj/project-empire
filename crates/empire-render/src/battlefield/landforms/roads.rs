//! Cartography, not pathfinding. Recover a smooth spine inside each
//! continuous swath of authored dirt. This changes no tile or movement cost.
use bevy::prelude::*;
use empire_contracts::map::{MapDocument, TerrainType};

use super::SCALE;

#[derive(Clone, Copy, Default)]
struct Knot {
    at: Vec2,
    radius: f32,
    through: f32,
}

// Leave a one-sample moat around the drawing so even roads ending at the
// map edge have eight readable neighbours. Clockwise from north.
fn neighbours(i: usize, w: usize) -> [usize; 8] {
    [
        i - w,
        i - w + 1,
        i + 1,
        i + w + 1,
        i + w,
        i + w - 1,
        i - 1,
        i - w - 1,
    ]
}

// Zhang-Suen thinning. Both subpasses erase simultaneously; a one-tile
// path, a fork and a loop must retain their connectivity. Don't try to
// turn an entire dirt plaza into a road.
fn skeleton(soil: &[bool], w: usize) -> Vec<bool> {
    let mut marks = soil.to_vec();
    let mut trim = Vec::new();
    for _ in 0..6 {
        let mut done = true;
        for turn in [0, 4] {
            for (i, &filled) in marks.iter().enumerate() {
                if !filled {
                    continue;
                }
                let n = neighbours(i, w).map(|j| marks[j]);
                let degree = n.iter().filter(|&&p| p).count();
                if !(2..=6).contains(&degree) || (0..8).filter(|&k| !n[k] && n[(k + 1) % 8]).count() != 1 {
                    continue;
                }
                let [north, east, south, west] = [0, 2, 4, 6].map(|k| n[(turn + k) % 8]);
                if !(east && south && (north || west)) {
                    trim.push(i);
                }
            }
            done &= trim.is_empty();
            for i in trim.drain(..) {
                marks[i] = false;
            }
        }
        if done {
            break;
        }
    }
    marks
}

fn edges(i: usize, w: usize, spine: &[bool]) -> impl Iterator<Item = usize> + '_ {
    let n = neighbours(i, w);
    // At a bend use the two cardinals, not a shortcut across the corner.
    (0..8).filter_map(move |k| {
        (spine[n[k]] && (k % 2 == 0 || !(spine[n[(k + 7) % 8]] || spine[n[(k + 1) % 8]]))).then_some(n[k])
    })
}

fn knots(soil: &[bool], spine: &[bool], w: usize) -> Vec<Knot> {
    let centre = |i: usize| Vec2::new((i % w) as f32, (i / w) as f32) - 0.5;
    let mut points = vec![Knot::default(); soil.len()];
    let mut corridor = Vec::new();
    let inside = |p: Vec2| {
        p.x >= 0.
            && p.y >= 0.
            && p.x < (w - 2) as f32
            && p.y < (soil.len() / w - 2) as f32
            && soil[(p.y as usize + 1) * w + p.x as usize + 1]
    };
    for (i, &active) in spine.iter().enumerate() {
        if !active {
            continue;
        }
        let p = centre(i);
        points[i] = Knot {
            at: p,
            radius: 1.,
            through: 0.,
        };
        let mut links = edges(i, w, spine);
        // Fade out the tracks at a junction: no spiderweb of black lines.
        let (Some(a), Some(b), None) = (links.next(), links.next(), links.next()) else {
            continue;
        };
        let across = (centre(b) - centre(a)).normalize().perp();
        let extent = |sign: f32| {
            let steps = (1..=12)
                .take_while(|k| inside(p + across * (sign * (*k as f32 - 0.5) * 0.25)))
                .count();
            steps as f32 * 0.25
        };
        let (left, right) = (extent(-1.), extent(1.));
        let at = p + across * ((right - left) * 0.5).clamp(-0.78, 0.78);
        let radius = ((right + left) * 0.5).clamp(0.71, 2.15);
        points[i] = Knot {
            at,
            radius,
            through: 1.,
        };
        corridor.push((i, a, b));
    }
    // Relax the staircase but pin forks, dead ends and the outline.
    let mut next = points.clone();
    for _ in 0..3 {
        for &(i, a, b) in &corridor {
            let (p, l, r) = (points[i], points[a], points[b]);
            let at = p.at.lerp((l.at + r.at) * 0.5, 0.53);
            if inside(at) {
                next[i].at = at;
            }
            next[i].radius = p.radius * 0.5 + (l.radius + r.radius) * 0.25;
            next[i].through = (p.through * 0.6 + (l.through + r.through) * 0.2).min(1.);
        }
        std::mem::swap(&mut points, &mut next);
    }
    points
}

// Red: lateral distance (3 tiles). Green: road half-width. Blue: through
// passage, not crossroads. Alpha: reserved for the stone thresholds.
fn stroke(out: &mut [u8], width: usize, a: Knot, b: Knot) {
    let scale = SCALE as f32;
    let lo = ((a.at.min(b.at) - 3.) * scale).max(Vec2::ZERO).as_uvec2();
    let size = Vec2::new(width as f32, (out.len() / 4 / width) as f32);
    let hi = ((a.at.max(b.at) + 3.) * scale).ceil().min(size).as_uvec2();
    let ab = b.at - a.at;
    let inverse = 1. / ab.length_squared().max(0.0001);
    for y in lo.y..hi.y {
        for x in lo.x..hi.x {
            let p = (Vec2::new(x as f32, y as f32) + 0.5) / scale - a.at;
            let t = (p.dot(ab) * inverse).clamp(0., 1.);
            let distance = (p - ab * t).length();
            let k = (y as usize * width + x as usize) * 4;
            let code = (distance * 85.).round() as u8;
            if code < out[k] {
                out[k] = code;
                out[k + 1] = ((a.radius + (b.radius - a.radius) * t) * 100.) as u8;
                out[k + 2] = ((a.through + (b.through - a.through) * t) * 255.) as u8;
            }
        }
    }
}

// The two bridge roads are stamped from opposite banks. On the alluvial
// plain their squared-off ends stop a few tiles apart. Continue the worn
// centre between them over open traversable turf; not a new movement lane.
pub(super) fn floodplain(map: &MapDocument, surface: &[u8]) -> Option<Vec<u8>> {
    if map.template_id != "twin_river_crossings" {
        return None;
    }
    let [a, b] = map.bridges.as_deref()? else {
        return None;
    };
    let (north, south) = if a.start_tile_y < b.start_tile_y {
        (a, b)
    } else {
        (b, a)
    };
    if [a, b].iter().any(|b| b.start_tile_x != b.end_tile_x) {
        return None;
    }
    let (x, u) = (north.start_tile_x, south.start_tile_x);
    let lo = north.start_tile_y.max(north.end_tile_y) + 1;
    let hi = south.start_tile_y.min(south.end_tile_y) - 1;
    if lo >= hi || (x - u).abs() > 2 || x.min(u) < 2 || x.max(u) >= map.width - 2 || lo < 0 || hi >= map.height
    {
        return None;
    }
    let at = |x: i32, y: i32| (y * map.width + x) as usize;
    let head = (lo..=hi).find(|&y| map.terrain[at(x, y)] == TerrainType::Dirt)?;
    let tail = (lo..=hi)
        .rev()
        .find(|&y| map.terrain[at(u, y)] == TerrainType::Dirt)?;
    if tail <= head + 1 {
        return None;
    }
    let mut plate = surface.to_vec();
    for y in head + 1..tail {
        let t = (y - head) as f32 / (tail - head) as f32;
        let centre = x as f32 + (u - x) as f32 * t * t * (3. - 2. * t);
        for col in centre.floor() as i32 - 1..=centre.ceil() as i32 + 1 {
            let distance = (centre - col as f32).abs();
            if distance > 1.4 {
                continue;
            }
            let i = at(col, y);
            if map.terrain[i] == TerrainType::Dirt {
                continue;
            }
            if !matches!(map.terrain[i], TerrainType::Grass | TerrainType::Meadow)
                || map.elevation[i].abs_diff(map.elevation[i - map.width as usize]) > 1
                || map.elevation[i].abs_diff(map.elevation[i + map.width as usize]) > 1
                || surface[i * 4 + 1] >= 145
            {
                if distance <= 0.52 {
                    return None;
                }
                continue;
            }
            plate[i * 4] = (246. - 74. * distance * distance) as u8;
        }
    }
    Some(plate)
}

pub(super) fn draw(map: &MapDocument, surface: &[u8], out: &mut [u8]) {
    let w = map.width as usize;
    let stride = w + 2;
    let mut soil = vec![false; stride * (map.height as usize + 2)];
    for (i, pixel) in surface.as_chunks::<4>().0.iter().enumerate() {
        soil[(i / w + 1) * stride + i % w + 1] = pixel[0] >= 196;
    }
    // A water tile below a bridge must not split the road into two
    // disconnected stubs. Only join the surveyed deck, never a generic ford.
    for b in map.bridges.iter().flatten() {
        let along = if b.start_tile_y == b.end_tile_y {
            IVec2::X
        } else {
            IVec2::Y
        };
        let side = IVec2::ONE - along;
        let start = IVec2::new(b.start_tile_x, b.start_tile_y);
        let end = IVec2::new(b.end_tile_x, b.end_tile_y);
        for d in 0..=(end - start).abs().element_sum() {
            for offset in 0..b.width_tiles {
                let q = start.min(end) + along * d + side * (offset - (b.width_tiles - 1) / 2);
                if (0..map.width).contains(&q.x) && (0..map.height).contains(&q.y) {
                    soil[(q.y as usize + 1) * stride + q.x as usize + 1] = true;
                }
            }
        }
        if b.style != empire_contracts::map::MapBridgeStyle::Stone {
            continue;
        }
        // A fan of worn setts runs out onto each bank, in the width and
        // orientation of the actual landing. No apron under deep water.
        for (edge, normal) in [(start.min(end), -along), (start.max(end), along)] {
            for offset in 0..b.width_tiles {
                let tile = edge + normal + side * (offset - (b.width_tiles - 1) / 2);
                for step in 0..3 {
                    let q = tile + normal * step;
                    if !(0..map.width).contains(&q.x) || !(0..map.height).contains(&q.y) {
                        continue;
                    }
                    if map.terrain[q.y as usize * w + q.x as usize] != TerrainType::Dirt {
                        continue;
                    }
                    for y in 0..SCALE {
                        for x in 0..SCALE {
                            let along = match (normal.x, normal.y) {
                                (1, _) => x,
                                (-1, _) => SCALE - 1 - x,
                                (_, 1) => y,
                                _ => SCALE - 1 - y,
                            };
                            let ix = q.x as usize * SCALE + x;
                            let iy = q.y as usize * SCALE + y;
                            let k = (iy * w * SCALE + ix) * 4 + 3;
                            let dist = (step as f32 + (along as f32 + 0.5) / SCALE as f32) / 2.1;
                            out[k] = out[k].max((255. * (1. - dist)) as u8);
                        }
                    }
                }
            }
        }
    }
    for pixel in out.as_chunks_mut::<4>().0 {
        pixel[0] = 255;
    }
    let spine = skeleton(&soil, stride);
    let knots = knots(&soil, &spine, stride);
    for (i, &active) in spine.iter().enumerate() {
        if active {
            for j in edges(i, stride, &spine).filter(|&j| j > i) {
                stroke(out, w * SCALE, knots[i], knots[j]);
            }
        }
    }
}

#[test]
fn facing_roads_fade_across_the_plain_but_never_draw_an_extra_ford() {
    use empire_contracts::map::{MapBridge, MapBridgeStyle};
    let bridge = |x, y| MapBridge {
        id: format!("bridge-{x}"),
        style: MapBridgeStyle::Stone,
        start_tile_x: x,
        end_tile_x: x,
        start_tile_y: y,
        end_tile_y: y + 2,
        width_tiles: 3,
        deck_height_offset: 0.4,
    };
    let mut map = MapDocument {
        format_version: 1,
        id: "test".into(),
        name: String::new(),
        template_id: "twin_river_crossings".into(),
        seed: 1000,
        width: 10,
        height: 16,
        elevation: vec![1; 160],
        terrain: vec![TerrainType::Grass; 160],
        player_starts: vec![],
        placements: vec![],
        bridges: Some(vec![bridge(5, 12), bridge(4, 1)]),
        territory: None,
        triggers: vec![],
    };
    let mut surface = vec![0u8; 160 * 4];
    for i in [44, 115] {
        map.terrain[i] = TerrainType::Dirt;
        surface[i * 4] = 255;
    }
    let plate = floodplain(&map, &surface).expect("a level meadow between bridge roads");
    assert!((5..11).all(|y| (4..=5).any(|x| plate[(y * 10 + x) * 4] >= 196)));
    assert_eq!(map.terrain[74], TerrainType::Grass);
    assert_eq!(surface[74 * 4], 0);
    map.elevation[74] = 2;
    assert!(floodplain(&map, &surface).is_some());
    map.elevation[74] = 3;
    assert!(floodplain(&map, &surface).is_none());
    map.elevation[74] = 1;
    map.terrain[74] = TerrainType::DeepWater;
    assert!(floodplain(&map, &surface).is_none());
}

#[test]
fn a_two_tile_lane_gets_one_centred_track_without_shortening_a_side_turn() {
    let w = 20;
    let mut mask = vec![false; w * 14];
    for i in 2..18 {
        mask[5 * w + i] = true;
        mask[6 * w + i] = true;
    }
    for z in 7..12 {
        mask[z * w + 13] = true;
    }
    let s = skeleton(&mask, w);
    assert!(s[11 * w + 13]);
    let points = knots(&mask, &s, w);
    let line = (5..=6).map(|z| z * w + 7).filter(|&i| s[i]).collect::<Vec<_>>();
    assert_eq!(line.len(), 1);
    assert!((points[line[0]].at.y - 5.).abs() < 0.1);
    assert!(points[line[0]].through > 0.9);
}
