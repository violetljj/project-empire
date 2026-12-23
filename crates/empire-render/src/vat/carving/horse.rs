//! The riding stock shares a sculpt, not a scale. Its muzzle is turned
//! relative to the poll even in bind pose, so don't mirror about world X.
use super::*;

const HEAD: &str = "HorseHead";
const NECK: &str = "HorseNeck";

struct Stock {
    scale: Vec3,
    offset: Vec3,
    crest: f32,
}

impl Stock {
    // Measurements in mm in the tall chestnut's bind space. The shorter
    // horses have independently fitted barrels, legs and head lengths.
    fn fit(c: &Carver) -> Option<Self> {
        let head = c.points(HEAD);
        let neck = c.points(NECK);
        let height = neck.iter().map(|p| p.y).reduce(f32::max)? * 1000.;
        // Highest rigid neck sample, XYZ ratios, YZ translation, height
        // of the mane's bend. Check both ear tips and the nose afterwards:
        // neither the bridles nor the armour are reliable bounding boxes.
        let (_, ratios, dy, dz, crest) = [
            (787.7, [1., 1., 1.], 0., 0., 804.),
            (683.3, [0.8955; 3], 0., 0., 782.),
            (695.2, [1.106, 0.9703, 0.922], -45., 0., 782.),
            (649.6, [1., 0.944, 0.839], -69., 23., 768.),
            (715.8, [0.904, 0.977, 0.894], -28., 32., 768.),
            (638.6, [0.807, 0.870, 0.794], -23., 30., 768.),
        ]
        .into_iter()
        .find(|(h, ..)| (height - h).abs() < 1.)?;
        let stock = Self {
            scale: Vec3::from(ratios) * 0.001,
            offset: Vec3::new(0., dy, dz) * 0.001,
            crest,
        };
        for marker in [[11., 820., 425.], [-85., 818., 440.], [2., 579., 543.]] {
            let at = stock.at(marker);
            if !head
                .iter()
                .any(|p| p.distance_squared(at) < 0.016_f32.powi(2))
            {
                return None;
            }
        }
        Some(stock)
    }

    fn at(&self, point: [f32; 3]) -> Vec3 {
        Vec3::from(point) * self.scale + self.offset
    }

    fn eyes(&self, c: &mut Carver) {
        // Lateral sockets with an overhanging lid, a dark limbus and a
        // small, warm reflection. The near cheek turns further forward.
        for (side, centre, yaw) in [
            (-1., [-70., 704., 459.], 0.78),
            (1., [33., 703., 442.], -0.49),
        ] {
            let rotation = Quat::from_rotation_y(yaw) * Quat::from_rotation_x(0.24);
            let mut layer = |out: f32, up, forward, radii: [f32; 3], tint, sides, rings| {
                let shift = rotation * Vec3::new(side * out, up, forward);
                c.ellipsoid(
                    HEAD,
                    self.at(centre) + shift * self.scale,
                    Vec3::from(radii) * self.scale,
                    rotation,
                    tint,
                    sides,
                    rings,
                );
            };
            layer(-3., 2., 0., [11., 15., 23.], [83, 52, 37], 9, 5);
            layer(2., 10., -2., [8., 7., 22.], [76, 44, 29], 8, 4);
            layer(5., 0., 1., [8., 9., 15.], [24, 17, 14], 10, 5);
            layer(12., 3., 4., [2., 2., 3.], [181, 157, 127], 5, 3);
        }
    }

    fn muzzle(&self, c: &mut Carver) {
        // Separate the mobile upper lip from the chin; the corners tuck
        // into the supplied jaw rather than drawing a line over the reins.
        let tilt = Quat::from_rotation_x(-0.35);
        for (centre, radii, colour) in [
            ([0., 541., 497.], [34., 17., 29.], [72, 54, 45]),
            ([1., 546., 508.], [36., 12., 32.], [37, 26, 22]),
            ([2., 557., 517.], [40., 20., 36.], [90, 69, 57]),
        ] {
            c.ellipsoid(
                HEAD,
                self.at(centre),
                Vec3::from(radii) * self.scale,
                tilt,
                colour,
                10,
                5,
            );
        }
        for s in [-1., 1.] {
            let yaw = Quat::from_rotation_y(-s * 0.84);
            let at = self.at([1. + 26. * s, 577., 529.]);
            let wing = yaw * Quat::from_rotation_x(-0.44);
            c.ellipsoid(
                HEAD,
                at,
                Vec3::new(18., 21., 17.) * self.scale,
                wing,
                [100, 76, 62],
                8,
                5,
            );
            let inset = at + (yaw * Vec3::new(s * 14., 0., 1.)) * self.scale;
            c.ellipsoid(
                HEAD,
                inset,
                Vec3::new(5., 14., 8.) * self.scale,
                wing,
                [33, 23, 20],
                8,
                4,
            );
        }
    }

    fn mane(&self, c: &mut Carver) {
        // Overlapping locks turn over the crest and fall to one side.
        // Each is embedded in just one rigid part. Never bridge a hinge
        // with a triangle: the poll twists independently during the gallop.
        let locks = [
            (NECK, 240., self.crest - 43., 43.),
            (NECK, 255., self.crest - 23., 57.),
            (NECK, 274., self.crest - 9., 55.),
            (NECK, 290., self.crest, 64.),
            (NECK, 307., self.crest + 3., 51.),
            (HEAD, 325., 791., 55.),
            (HEAD, 341., 790., 42.),
            (HEAD, 356., 787., 48.),
            (HEAD, 369., 783., 38.),
        ];
        let hair = [[49, 30, 22], [61, 36, 24], [54, 29, 23], [65, 38, 26]];
        for (i, (bone, z, y, length)) in locks.into_iter().enumerate() {
            let shade = hair[i % hair.len()];
            let crown = self.at([-43., y - 9., z - 5.]);
            let shoulder = self.at([-51., y - 6., z - 9.]);
            let end = self.at([-84., y - length, z - 35.]);
            let radius = self.scale.x;
            c.ellipsoid(
                bone,
                crown,
                Vec3::new(20., 14., 31.) * self.scale,
                Quat::from_rotation_x(if i < 3 { -0.62 } else { 0.14 })
                    * Quat::from_rotation_z(-0.31),
                shade,
                6,
                4,
            );
            c.taper(bone, shoulder, end, radius * 11., radius, shade, 6);
        }
        // A parted forelock keeps both ears and most of the blaze exposed.
        for (i, tip) in [
            [-53., 743., 467.],
            [-45., 734., 476.],
            [-32., 739., 475.],
            [-23., 749., 470.],
        ]
        .into_iter()
        .enumerate()
        {
            let root = self.at([-36., 782., 391.]);
            let knot = self.at([-47. + i as f32 * 9., 780., 424.]);
            let radius = self.scale.x;
            c.ellipsoid(
                HEAD,
                root.lerp(knot, 0.55),
                Vec3::new(13., 14., 27.) * self.scale,
                Quat::from_rotation_arc(Vec3::Z, (knot - root).normalize()),
                hair[i],
                6,
                4,
            );
            c.taper(HEAD, knot, self.at(tip), radius * 13., radius, hair[i], 6);
        }
    }
}

pub(super) fn carve(c: &mut Carver) {
    if let Some(stock) = Stock::fit(c) {
        stock.eyes(c);
        stock.muzzle(c);
        stock.mane(c);
    }
}
