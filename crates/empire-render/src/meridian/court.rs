//! Both entries of a river pair are real sites, sometimes only √10 tiles
//! apart. Leave the original facing and capture tile alone. Give
//! each decorative terrace the land on its side of the perpendicular
//! bisector, with a gutter between them. No access to map placements.
use super::{
    BRONZE, DARK, DEEP, Dye, GOLD, JADE, Kit, LIME, PALE, ROCK, Stock, TAU, mix, point, stock,
};
use bevy::prelude::*;

/// Cut off one corner of a projecting flagstone. The cut faces the
/// verge; side walls still fall below the actual height of both ends.
pub(super) fn paving_block(k: &mut Kit, top: [Vec3; 4], ring: usize, seed: usize, dye: Dye) {
    let cut = 0.089 + (seed * 7 % 11) as f32 * 0.029;
    let [a, b, c, d] = top;
    let chip = if seed.is_multiple_of(2) {
        [a, b.lerp(a, cut * 0.73), b.lerp(c, cut), c, d]
    } else {
        [a, b, c.lerp(b, cut), c.lerp(d, cut * 0.63), d]
    };
    let perimeter: &[Vec3] = if ring >= 3 && seed % 4 != 1 {
        &chip
    } else {
        &top
    };
    let dark = if ring >= 3 { 0.804 } else { 1. };
    k.inlay(stock(dye), |k| {
        let cut = mix(dye, dark * (0.695 + seed as f32 * 0.017));
        if perimeter.len() == 5 {
            k.hewn(&chip.map(|v| v.to_array()), cut);
        } else {
            k.hewn(&top.map(|v| v.to_array()), cut);
        }
        for (j, &a) in perimeter.iter().enumerate() {
            let b = perimeter[(j + 1) % perimeter.len()];
            k.hewn(
                &[b, a, a - Vec3::Y * 0.144, b - Vec3::Y * 0.144].map(|p| p.to_array()),
                mix(dye, if ring >= 3 { 0.326 } else { 0.485 }),
            );
        }
    });
}

// A market is observed independently, not inferred from the presence
// or spacing of two shrines. Keep its whole oriented pad and entrance
// clear even if the neighbouring scenes finish loading in reverse order.
#[derive(PartialEq)]
struct Frontage {
    centre: Vec2,
    axis: Vec2,
    gap: f32,
    bearing: Vec2,
}

impl Frontage {
    fn local_offset(&self, delta: Vec2) -> Vec2 {
        Vec2::new(delta.dot(self.axis), self.axis.perp_dot(delta))
    }

    fn near(at: Vec3, yaw: Quat, market: &Transform) -> Option<Self> {
        let centre = (yaw * (market.translation - at)).xz();
        if centre.length_squared() > 4.21 * 4.21 {
            return None;
        }
        let axis = (yaw * market.rotation * Vec3::X).xz().normalize_or(Vec2::X);
        let mut lot = Self {
            centre,
            axis,
            gap: 0.,
            bearing: Vec2::ZERO,
        };
        let local = lot.local_offset(centre);
        let heel = local - local.clamp(Vec2::splat(-1.), Vec2::splat(1.));
        lot.gap = heel.length();
        lot.bearing =
            (axis * heel.x + axis.perp() * heel.y).normalize_or(centre.normalize_or_zero());
        (lot.gap < 2.733).then_some(lot)
    }
}

#[derive(Default, PartialEq)]
pub(super) struct Court {
    frontage: Vec<Frontage>,
    edges: Vec<(Vec2, f32)>,
}

impl Court {
    /// Offsets in the shrine's frame, not in the randomly spun GLB frame.
    pub(super) fn new<'a>(
        offsets: impl Iterator<Item = Vec2>,
        at: Vec3,
        inverse: Quat,
        markets: impl Iterator<Item = &'a Transform>,
    ) -> Self {
        let mut edges: Vec<_> = offsets
            .filter_map(|v| {
                let d = v.length();
                (d > 0.001 && d < 5.4).then(|| (v / d, d * 0.5 - 0.05))
            })
            .collect();
        edges.sort_by(|(a, d), (b, e)| {
            d.total_cmp(e)
                .then_with(|| a.x.total_cmp(&b.x))
                .then_with(|| a.y.total_cmp(&b.y))
        });
        let mut frontage: Vec<_> = markets
            .filter_map(|m| Frontage::near(at, inverse, m))
            .collect();
        frontage.sort_by(|a, b| {
            a.gap
                .total_cmp(&b.gap)
                .then_with(|| a.centre.x.total_cmp(&b.centre.x))
                .then_with(|| a.centre.y.total_cmp(&b.centre.y))
        });
        Self { edges, frontage }
    }

    pub(super) fn fits(&self, p: Vec3, radius: f32) -> bool {
        self.edges
            .iter()
            .all(|(normal, limit)| normal.dot(p.xz()) + radius <= *limit)
            && self.frontage.iter().all(|house| {
                let near = house
                    .local_offset(p.xz() - house.centre)
                    .abs()
                    .max_element();
                near >= 1.108 + radius
            })
    }

    // The old cup has a 1.31 tile round pavement. On a narrow trading
    // street, neck down only that plinth; the bronze mount, the instrument
    // and the interaction point stay at their original height.
    pub(super) fn plinth(&self) -> Vec3 {
        let s = self
            .frontage
            .first()
            .map_or(1., |f| ((f.gap - 0.034) / 1.31).clamp(0.29, 1.));
        Vec3::new(s, 1., s)
    }

    pub(super) fn fan(&self, r: f32, angle: f32) -> Vec3 {
        let Some(house) = self.frontage.first() else {
            return point(r, angle);
        };
        // The first course meets the old lip. Fan the outer steps
        // towards the open side; the lot edge trims the return ends.
        let loss = 1. - self.plinth().x;
        let drift = 0.538 * loss * (r - 1.294);
        point(r - 1.294 * loss, angle) - Vec3::new(house.bearing.x, 0., house.bearing.y) * drift
    }

    pub(super) fn pier(&self, k: &mut Kit) {
        if self.plinth().x >= 0.78 {
            return;
        }
        k.banded(
            Vec3::ZERO,
            20,
            &[
                (0.048, 0.324, DARK),
                (0.112, 0.322, LIME),
                (0.144, 0.295, BRONZE),
                (0.181, 0.261, JADE),
                (0.225, 0.204, DARK),
                (0.375, 0.192, BRONZE),
                (0.401, 0.216, GOLD),
                (0.417, 0.207, LIME),
                (0.50, 0.29, DARK),
                (0.542, 0.312, BRONZE),
            ],
            |d| Some(stock(d)),
        );
    }

    // A curved bench behind the instrument. Each block is a wedge of
    // the circle, including its return ends. Square bricks pushed through
    // their neighbours here and left two bare stacks above the tracery.
    pub(super) fn parapet(&self, k: &mut Kit, ground: impl Fn(Vec3) -> Option<f32>) {
        for i in 0..9 {
            let a = (i as f32 - 4.) * 0.165;
            let at = |angle: f32, radius: f32| Vec3::new(angle.sin(), 0., -angle.cos()) * radius;
            let left = at(a - 0.079, 1.);
            let right = at(a + 0.079, 1.);
            let foot = [left * 1.439, right * 1.439, right * 1.821, left * 1.821];
            if !foot
                .iter()
                .all(|p| self.fits(*p, 0.) && ground(*p).is_some())
            {
                continue;
            }
            let Some(h) = ground(at(a, 1.63)) else {
                continue;
            };
            let course = |rise: f32, width: f32| -> [Vec3; 4] {
                let p = Vec3::Y * (h + rise);
                let inner = 1.63 - width;
                let outer = 1.63 + width;
                [
                    p + left * inner,
                    p + right * inner,
                    p + right * outer,
                    p + left * outer,
                ]
            };
            let end = i == 0 || i == 8;
            let crest = [
                0.682, 0.446, 0.352, 0.348, 0.348, 0.348, 0.352, 0.446, 0.682,
            ][i];
            let limestone = mix(ROCK, 0.77 + (i % 4) as f32 * 0.093);
            let mut low = course(-0.195, 0.188);
            for (rise, half, dye) in [
                (0.109, 0.184, DARK),
                (0.144, 0.151, limestone),
                (crest, 0.134, if end { JADE } else { limestone }),
                (crest + 0.021, 0.158, BRONZE),
                (crest + 0.038, 0.178, if end { GOLD } else { DARK }),
                (crest + 0.101, 0.178, LIME),
                (crest + 0.12, 0.154, limestone),
            ] {
                let high = course(rise, half);
                k.inlay(stock(dye), |k| {
                    for j in 0..4 {
                        let q = (j + 1) % 4;
                        k.hewn(
                            &[low[j], low[q], high[q], high[j]].map(|p| p.to_array()),
                            dye,
                        );
                    }
                });
                low = high;
            }
            k.hewn(&low.map(|p| p.to_array()), LIME);
            if end {
                let mut lozenge = course(crest + 0.123, 0.111);
                for j in 0..4 {
                    lozenge[j] = lozenge[j].lerp(low[(j + 1) % 4] + Vec3::Y * 0.003, 0.46);
                }
                k.inlay(Stock::Brass, |k| {
                    k.face(&lozenge.map(|p| p.to_array()), GOLD)
                });
            }
        }
    }

    /// Keep the paired dials on individual bronze cradles. Face them
    /// slightly towards one another, resting on the far side of each
    /// altar so that their hubs clear the shaft of the capture standard.
    pub(super) fn cradle(&self) -> Option<Transform> {
        let &(axis, reach) = self.edges.first()?;
        if reach >= 2.5 {
            return None;
        }
        let side = if axis.x.abs() < 0.01 {
            axis.y
        } else {
            -axis.x.signum()
        };
        // Radius of the tilted dial and feet plus the off-centre pivot.
        let scale = (reach / 2.68).clamp(0.0, 0.74);
        let mut translation = Vec3::new(1.39 * side, 0., -0.21) * scale;
        if let Some(house) = self.frontage.first() {
            let open = 1. - self.plinth().x;
            translation.x += 0.38 * open * side;
            translation.z -= 0.39 * open * house.bearing.y;
        }
        Some(Transform {
            translation,
            rotation: Quat::from_rotation_y(-0.24 * side),
            scale: Vec3::splat(scale),
        })
    }
}

pub(super) fn column(k: &mut Kit, at: Vec3, h: f32, s: f32) {
    k.banded(
        at,
        20,
        &[
            (-0.245, 0.32, DARK),
            (0.065, 0.32, LIME),
            (0.102, 0.297, ROCK),
            (0.115, 0.296, BRONZE),
            (0.152, 0.284, GOLD),
            (0.169, 0.265, JADE),
            (0.195, 0.243, BRONZE),
            (0.217, 0.259, LIME),
            (0.249, 0.256, ROCK),
            (0.281, 0.218, DEEP),
            (0.32, 0.207, ROCK),
        ],
        |d| Some(stock(d)),
    );
    let shaft = at + Vec3::Y * 0.319;
    // Cut long flutes in a tapering shaft instead of seven tiers of
    // square rods. Quiet verticals under the very busy sundial.
    let feet = |i: usize, y: f32, r: f32| {
        (shaft + point(r, -TAU * (i % 36) as f32 / 36.) + Vec3::Y * y).to_array()
    };
    let radius = |i: usize| if i.is_multiple_of(3) { 0.18 } else { 0.204 };
    for i in 0..36 {
        let r = radius(i);
        let q = radius(i + 1);
        k.hewn(
            &[
                feet(i, 0., r),
                feet(i, h, r * 0.85),
                feet(i + 1, h, q * 0.85),
                feet(i + 1, 0., q),
            ],
            [mix(ROCK, 0.82), LIME, ROCK][i % 3],
        );
    }
    let top = shaft + Vec3::Y * h;
    k.banded(
        top,
        20,
        &[
            (-0.062, 0.19, BRONZE),
            (-0.045, 0.213, GOLD),
            (-0.028, 0.214, JADE),
            (0., 0.228, BRONZE),
            (0.033, 0.258, GOLD),
            (0.05, 0.254, ROCK),
            (0.115, 0.279, LIME),
            (0.139, 0.266, DEEP),
            (0.152, 0.236, BRONZE),
            (0.171, 0.228, GOLD),
        ],
        |d| Some(stock(d)),
    );
    if h < 1. {
        k.banded(
            top,
            14,
            &[
                (0.169, 0.182, DEEP),
                (0.196, 0.172, JADE),
                (0.223, 0.137, JADE),
                (0.236, 0.089, BRONZE),
                (0.249, 0.107, GOLD),
                (0.268, 0.101, DEEP),
                (0.294, 0.082, BRONZE),
                (0.341, 0.084, GOLD),
                (0.382, 0.049, PALE),
                (0.406, 0.006, BRONZE),
            ],
            |d| Some(stock(d)),
        );
        return;
    }
    for i in 0..7 {
        let t = i as f32 / 6.;
        let root = top + Vec3::new(s * (0.08 - 0.16 * t), 0.17, 0.043 * t);
        let end = top + Vec3::new(s * (0.655 - 0.678 * t), 0.84 - 0.32 * t, -0.083 + 0.116 * t);
        k.inlay(Stock::Brass, |k| {
            k.pinion(
                root,
                end,
                Vec3::new(-s * 0.083 * t, -0.109, 0.026),
                0.065,
                [DEEP, if i % 2 == 0 { JADE } else { BRONZE }, GOLD],
            )
        });
    }
    k.banded(
        top + Vec3::Z * 0.078,
        14,
        &[
            (0.157, 0.11, BRONZE),
            (0.212, 0.126, GOLD),
            (0.237, 0.092, JADE),
            (0.34, 0.047, BRONZE),
            (0.401, 0.058, GOLD),
            (0.516, 0.006, PALE),
        ],
        |d| Some(stock(d)),
    );
}
