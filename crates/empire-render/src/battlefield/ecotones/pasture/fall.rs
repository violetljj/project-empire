//! The dense sward lies along a bank rather than blowing across it.
//! Sample the slope once per tile, not per stem or vertex. Only the map
//! defines a bank; moving actors and fog never affect the direction.
use super::{MapDocument, TerrainType, Vec2, Vec3};
use crate::battlefield::is_water;

pub(super) struct Lay {
    tilt: Vec3,
    leaf: Vec3,
    straw: Vec3,
    wet: f32,
}

impl Lay {
    pub(super) fn survey(map: &MapDocument, x: i32, z: i32, grain: f32) -> Self {
        let mut slope = Vec2::ZERO;
        let mut water = 0_f32;
        let mut trampled = 0_f32;
        let level = map.elevation[(z * map.width + x) as usize];
        for (dx, dz) in [(1, 0), (0, 1), (-1, 0), (0, -1)] {
            let dir = Vec2::new(dx as f32, dz as f32);
            for r in 1..=2 {
                let (a, b) = (x + dx * r, z + dz * r);
                if a < 0 || b < 0 || a >= map.width || b >= map.height {
                    break;
                }
                let i = (b * map.width + a) as usize;
                let strength = if r == 1 { 1. } else { 0.37 };
                if is_water(map.terrain[i]) {
                    water = water.max(strength);
                    slope += dir * strength;
                    break;
                } else if map.terrain[i] == TerrainType::Dirt {
                    trampled = trampled.max(strength);
                    slope += dir * strength;
                    break;
                }
                slope += dir * (level as f32 - map.elevation[i] as f32).clamp(-1., 1.) * strength;
            }
        }
        let wind = Vec2::new(0.8, 0.6);
        let normal = slope.normalize_or_zero();
        let bent = wind - normal * (wind.dot(normal) * 0.86 * slope.length().min(1.));
        let (leaf, straw) = match map.template_id.as_str() {
            "grass_sea" => (
                Vec3::new(0.403, 0.451, 0.217),
                Vec3::new(0.784, 0.661, 0.354),
            ),
            "golden_basin_highlands" => (
                Vec3::new(0.403, 0.427, 0.203),
                Vec3::new(0.753, 0.537, 0.305),
            ),
            "blackwood_pass" => (
                Vec3::new(0.203, 0.362, 0.236),
                Vec3::new(0.562, 0.532, 0.249),
            ),
            _ => (
                Vec3::new(0.241, 0.397, 0.222),
                Vec3::new(0.669, 0.565, 0.273),
            ),
        };
        let straw = straw.lerp(Vec3::new(0.433, 0.545, 0.323), water);
        let green = leaf.lerp(Vec3::new(0.116, 0.313, 0.287), water);
        Self {
            tilt: Vec3::new(bent.x, 0., bent.y),
            leaf: green.lerp(straw, grain * 0.23 + trampled * 0.19),
            straw,
            wet: water,
        }
    }

    pub(super) fn spray(&self, h: f32, dry: f32, drift: f32, verge: bool) -> (f32, Vec3, Vec3) {
        // Tops turn gold together on a few broken wind crests; the gaps
        // between them are closely grazed. Scuff the edge of a new street.
        let crest = ((drift - 0.56) * 3.1).clamp(0., 1.);
        let tone = self.leaf.lerp(self.straw, dry + 0.29 * crest);
        let lean = self.tilt * (0.23 + 0.39 * crest);
        let size = if verge {
            0.68
        } else {
            0.91 + 0.26 * crest + 0.14 * self.wet
        };
        ((h * size).min(0.336), tone, lean)
    }
}
