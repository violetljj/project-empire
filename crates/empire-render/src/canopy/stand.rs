//! A clump has an age; a tree competes for light within that clump.
//! All inputs are initial stem locations. The answer survives a cut, a
//! return through the fog and a change from the card-reduced tree to full.
use bevy::prelude::Vec3;

// Position, not an entity number: a row of trees may have consecutive IDs.
pub(super) fn rank((x, y): (i32, i32)) -> f32 {
    let h =
        (x as u32).wrapping_mul(0x9e37_79b9) ^ (y as u32).wrapping_mul(0x85eb_ca6b) ^ 0x90da_ea43;
    let h = (h ^ (h >> 16)).wrapping_mul(0x7feb_352d);
    let h = (h ^ (h >> 15)).wrapping_mul(0x846c_a68b);
    (h >> 8) as f32 / 16_777_216.
}

// A tilted lattice of four-to-five-tile stands. Interpolate through the
// cell boundaries rather than assigning a uniform height to each block.
pub(super) fn age((x, y): (i32, i32)) -> f32 {
    let (x, y) = (x as f32, y as f32);
    let u = (2. * x + y) / 11. + 0.15;
    let v = (2. * y - x) / 9. + 0.32;
    let (i, j) = (u.floor() as i32, v.floor() as i32);
    let smooth = |t: f32| t * t * (3. - 2. * t);
    let (s, t) = (smooth(u - i as f32), smooth(v - j as f32));
    let row = |r| rank((i, r)) * (1. - s) + rank((i + 1, r)) * s;
    let stand = row(j) * (1. - t) + row(j + 1) * t;
    ((stand - 0.2) / 0.6).clamp(0., 1.)
}

pub(super) struct Form {
    pub girth: f32,
    height: f32,
    oval: f32,
}

impl Form {
    pub fn new(at: (i32, i32), adjacent: u8, behind: u8, sheltered: bool, rival: f32) -> Self {
        let seed = rank(at);
        if adjacent <= 2 {
            // Keep isolated resources full-sized and easy to pick out.
            return Self {
                girth: 1.,
                height: 0.72 + 0.32 * seed,
                oval: 0.85 + 0.30 * rank((!at.0, at.1)),
            };
        }
        let grove = age(at);
        // A gap in the overstorey is still occupied by saplings, not
        // a missing resource. Keep their roots and centre of selection.
        let opening = (1. - age((at.1 + 5, at.0 - 7))).powi(2);
        let shelter = if behind < 3 {
            0.72 + 0.056 * f32::from(behind)
        } else if !sheltered {
            0.88
        } else {
            1.
        };
        // Only a local winner can stand above its neighbours. The four-tile
        // oak and pine meshes need room to show a break between stands; in
        // a young, crowded stand the stems grow up before growing out.
        let elder = if seed > rival && seed > 0.65 { 1. } else { 0. };
        let crowd = if adjacent == 8 { 1. } else { 0.62 };
        let width = 0.64 + 0.15 * grove + 0.12 * seed + 0.12 * elder
            - 0.20 * crowd * (1. - grove)
            - 0.34 * opening;
        let height = 0.54 + 0.29 * grove + 0.23 * seed + 0.28 * elder - 0.22 * opening;
        Self {
            girth: (width * shelter).max(0.365),
            height: (height * shelter).clamp(0.50, 1.06),
            oval: 0.83 + 0.34 * rank((at.1, !at.0)),
        }
    }

    pub fn aspect(&self) -> Vec3 {
        // Vary the silhouette around the existing random yaw. Reciprocal
        // planar scales keep the root contact area and the footprint fixed.
        Vec3::new(self.oval, self.height / self.girth, self.oval.recip())
    }
}

#[cfg(test)]
mod tests {
    use super::super::Canopy;
    use super::Vec3;

    #[test]
    fn stand_shape_is_spatial_and_promotion_keeps_the_same_silhouette() {
        let trees = (0..20).flat_map(|y| (0..20).map(move |x| ((x, y), (20 * y + x) as u32)));
        let mut grove = Canopy::from_trees(trees.clone());
        let reordered = Canopy::from_trees(trees.map(|(p, id)| (p, 999 - id)).rev());
        assert_eq!(grove.aspect(400), Vec3::ONE);
        let mut low = 0;
        let mut high = 0;
        for &id in &grove.interior {
            let aspect = grove.aspect(id);
            let scale = grove.growth(id);
            assert_eq!(aspect, reordered.aspect(999 - id));
            assert_eq!(scale, reordered.growth(999 - id));
            assert!((aspect.x * aspect.z - 1.).abs() < 0.00001);
            let height = aspect.y * scale;
            assert!((0.48..1.07).contains(&height));
            low += usize::from(height < 0.74);
            high += usize::from(height > 1.);
        }
        assert!(high > 10 && low > 10, "young={low}, old={high}");
        let extent = grove.aspect(21) * grove.growth(21);
        assert_eq!(grove.fell(0), [21]);
        assert_eq!(grove.aspect(21) * grove.growth(21), extent);
    }
}
