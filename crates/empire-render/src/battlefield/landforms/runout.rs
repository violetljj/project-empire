//! Erosion crosses the blocking contour. A fan is sampled twice: once as a
//! stain in the soil and once as a sparse trail of progressively finer rock.
//! Both come from the public ground alone, never from the resource layer.
use super::{MapDocument, SCALE, TerrainType};
use bevy::prelude::*;

pub(in crate::battlefield) struct Fan {
    pub head: Vec2,
    pub axis: Vec2,
    pub length: f32,
    width: f32,
    curl: f32,
}
impl Fan {
    fn bend(&self, t: f32) -> f32 {
        self.curl * t * (1. - 0.48 * t)
    }

    pub fn spread(&self, t: f32) -> f32 {
        self.width * (0.52 + t * 1.05)
    }

    pub fn station(&self, t: f32, side: f32) -> Vec2 {
        self.head + self.axis * (self.length * t) + self.axis.perp() * (self.bend(t) + self.spread(t) * side)
    }
}

// The spacing and direction of gullies belong to the rock, not to the grid.
pub(in crate::battlefield) fn fold(p: Vec2) -> f32 {
    let broad = (p.x * 0.76 - p.y * 0.38).sin();
    let rib = (p.y * 1.46 + 0.38 * p.x + 1.32 * broad).cos();
    0.5 + 0.29 * broad + 0.21 * rib
}

pub(in crate::battlefield) fn fans(map: &MapDocument) -> Vec<Fan> {
    let mut out = Vec::new();
    if !map.id.starts_with("skeleton_") {
        return out;
    }
    let w = map.width;
    let wall = |p: IVec2| {
        (0..w).contains(&p.x)
            && (0..map.height).contains(&p.y)
            && map.terrain[(p.x + p.y * w) as usize] == TerrainType::Rock
    };
    for (i, &tile) in map.terrain.iter().enumerate() {
        if tile != TerrainType::Rock || map.elevation[i] < 2 {
            continue;
        }
        let p = IVec2::new(i as i32 % w, i as i32 / w);
        let centre = p.as_vec2() + 0.5;
        let strength = fold(centre);
        let mut outward = Vec2::ZERO;
        for z in -2..=2 {
            for x in -2..=2 {
                let d = IVec2::new(x, z);
                if !wall(p + d) {
                    outward += d.as_vec2() / d.length_squared().max(1) as f32;
                }
            }
        }
        let isolated = outward.length_squared() < 0.16;
        for normal in [IVec2::X, IVec2::Y, IVec2::NEG_X, IVec2::NEG_Y] {
            let q = p + normal;
            if !(0..w).contains(&q.x) || !(0..map.height).contains(&q.y) || wall(q) {
                continue;
            }
            // Flat stone at a mine is not a cliff. It must not emit a
            // ring of dark debris, particularly around a low ore pit.
            let lip = map.elevation[i] - map.elevation[(q.x + q.y * w) as usize];
            if lip < 2 {
                continue;
            }
            let cross = normal.as_vec2();
            let n = if isolated { cross } else { outward.normalize() };
            let axis = (n + cross * 0.31).normalize();
            let head = centre + cross * 0.30;
            let vein = (head.x * 2.04 - head.y * 2.37 + 3.7 * strength).sin();
            out.push(Fan {
                head,
                axis,
                length: 2.67 + 3.6 * strength + 1.26 * vein,
                width: 0.96 + 0.56 * strength - 0.37 * vein,
                curl: 1.38 * (0.53 * centre.x + 0.22 * centre.y).cos(),
            });
        }
    }
    out
}

pub(super) fn stain(map: &MapDocument, field: &mut [u8]) {
    let w = map.width * SCALE as i32;
    let h = map.height * SCALE as i32;
    // Sky visibility at two landscape scales. Green hollows stay cool
    // even when they face the key light. Never cast a ring around a step.
    let cols = map.width as usize;
    let mut skylight = vec![0; map.terrain.len() * 4];
    for (i, &y) in map.elevation.iter().enumerate() {
        let origin = IVec2::new(i as i32 % map.width, i as i32 / map.width);
        let sample = |x, z| {
            let p = origin + IVec2::new(x, z);
            if !(0..map.width).contains(&p.x) || !(0..map.height).contains(&p.y) {
                return 0.;
            }
            let j = (p.x + p.y * map.width) as usize;
            if super::super::is_water(map.terrain[j]) {
                return 0.;
            }
            (map.elevation[j] - y) as f32
        };
        let mut cover = 0.;
        for (x, z) in [
            (1, 0),
            (1, 1),
            (0, 1),
            (-1, 1),
            (-1, 0),
            (-1, -1),
            (0, -1),
            (1, -1),
        ] {
            cover += (sample(2 * x, 2 * z) * 0.34)
                .max(sample(5 * x, 5 * z) * 0.22)
                .clamp(0., 1.);
        }
        skylight[i * 4 + 3] = (cover * 50.).round() as u8;
    }
    super::enlarge(cols, map.height as usize, &skylight, field);
    for fan in fans(map) {
        let reach = (fan.length + 2.9) * SCALE as f32;
        let at = fan.head * SCALE as f32;
        let lo = (at - reach).as_ivec2().max(IVec2::ZERO);
        let hi = (at + reach).as_ivec2().min(IVec2::new(w - 1, h - 1));
        for z in lo.y..=hi.y {
            for x in lo.x..=hi.x {
                let d = (Vec2::new(x as f32, z as f32) + 0.5) / SCALE as f32 - fan.head;
                let t = d.dot(fan.axis) / fan.length;
                if !(-0.16..1.).contains(&t) {
                    continue;
                }
                let side = (fan.axis.perp_dot(d) - fan.bend(t)).abs();
                let at = (z * w + x) as usize * 4;
                let distance = d.length();
                let width = fan.spread(t);
                let flow = (1. - t) * (1. - (side / width).powi(2)).max(0.);
                let skirt = (1. - distance / (fan.length * 1.18)).max(0.) * (1. - side / (2.3 * width)).max(0.);
                let contact = (1. - distance / 2.10).max(0.);
                for (channel, value) in [flow, skirt, contact].into_iter().enumerate() {
                    field[at + channel] = field[at + channel].max((value * 255.) as u8);
                }
            }
        }
    }
}

#[test]
fn debris_is_born_at_a_cliff_and_travels_with_its_wash() {
    let mut map = MapDocument {
        format_version: 1,
        id: "skeleton_test".into(),
        name: String::new(),
        template_id: String::new(),
        seed: 1000,
        width: 22,
        height: 12,
        elevation: vec![1; 264],
        terrain: vec![TerrainType::Grass; 264],
        player_starts: vec![],
        placements: vec![],
        bridges: None,
        territory: None,
        triggers: vec![],
    };
    let i = 22 * 4 + 10;
    map.terrain[i] = TerrainType::Rock;
    for grade in [0, 1, 2] {
        map.elevation[i] = grade;
        assert!(fans(&map).is_empty());
    }
    map.elevation[i] = 4;
    let mut bytes = vec![0; map.terrain.len() * 4 * SCALE * SCALE];
    stain(&map, &mut bytes);
    let run = fans(&map);
    assert_eq!(run.len(), 4);
    let at = |p: Vec2| {
        let q = (p * SCALE as f32).as_uvec2();
        (q.x as usize + q.y as usize * 22 * SCALE) * 4
    };
    for f in run {
        let toe = at(f.station(0.25, 0.));
        assert!(bytes[toe] > 0 && bytes[toe + 1] > 0);
    }
    assert_eq!(bytes[at(Vec2::new(0.5, 0.5))], 0);
}
