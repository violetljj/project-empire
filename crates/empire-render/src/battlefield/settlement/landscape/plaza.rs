//! A bridge landing widens into the market only when an actual passage
//! opens across the street. The border is paving, never a raised obstruction.
use super::{Block, Lot, MeshBuilder, Paint};
use crate::battlefield::ground_height;
use bevy::prelude::*;

const BLOCKS: u32 = 12; // per wing

#[derive(Clone, Copy, PartialEq)]
pub(in crate::battlefield::settlement) struct Plaza {
    pub(super) block: Block,
    centre: Vec2,
    inward: Vec2,
    radii: Vec2,
    wings: u32,
}

impl Plaza {
    fn at(&self, p: Vec2) -> Vec2 {
        self.centre + self.inward.perp() * p.x + self.inward * p.y
    }

    pub(super) fn overlaps(&self, other: &Self) -> bool {
        self.centre.distance(other.centre) < self.radii.x + other.radii.x
    }

    fn arc(&self, index: u32, along: f32, scale: f32) -> Vec2 {
        let side = if index < BLOCKS { 1. } else { -1. };
        let theta = ((index % BLOCKS) as f32 + along) * (2.28 / BLOCKS as f32) - 1.14;
        let (s, c) = theta.sin_cos();
        Vec2::new(c * side, s * side) * self.radii * scale
    }

    pub(super) fn lay(
        paint: &mut Paint,
        lots: &[Lot],
        fixed: &[(Vec2, f32)],
        start: Vec2,
        end: Vec2,
        inward: Vec2,
        width: f32,
    ) -> Option<Self> {
        let run = (end - start).dot(inward);
        if run < 1.45 {
            return None;
        }
        let host = lots
            .iter()
            .filter(|l| l.complete && l.plot.ward && l.plot.role == "granary")
            .min_by(|a, b| {
                a.centre
                    .distance_squared(end)
                    .total_cmp(&b.centre.distance_squared(end))
            })?;
        let cell = (host.centre / 16.).floor().as_ivec2();
        let depth = (run * 0.54).min(2.55);
        let centre = start.lerp(end, depth / run);
        let radii = Vec2::new((width + 1.55).min(1.2 + depth), depth * 0.86);
        let mut plan = Self {
            block: (cell.x, cell.y),
            centre,
            inward,
            radii,
            wings: 0,
        };
        let extent = radii.max_element() + 0.94;
        let plots: Vec<_> = lots.iter().filter(|l| l.touches(centre, extent)).collect();
        let trunks: Vec<_> = fixed
            .iter()
            .filter(|(p, r)| p.distance(centre) < extent + r)
            .collect();
        let clear = |p: Vec2| {
            plots.iter().all(|l| !l.touches(p, 0.12))
                && trunks.iter().all(|(q, r)| p.distance(*q) > r + 0.14)
        };
        // Let carts polish the throat while the perimeter crumbles into
        // compacted earth. A broken dark bedding line sits behind the inlay.
        paint.brush(centre, centre, extent, |p| {
            let v = p - centre;
            let q = Vec2::new(inward.perp_dot(v), inward.dot(v)) / radii;
            let r = q.length();
            if r > 1.46 || !clear(p) {
                return Vec4::ZERO;
            }
            let wear = 0.074 * (p.x * 5.2 + p.y * 2.5).sin() + 0.046 * (p.y * 7.8 - p.x).cos();
            let lip = (1. - (r - 0.94).abs() * 9.).max(0.);
            let dust = ((1.39 + wear - r) * 2.9).clamp(0., 1.);
            let paving = ((1.22 + wear - r) * 3.25).clamp(0., 1.);
            let scuff = (1. - (q.x.abs() - 0.21).abs() * 7.).max(0.) * q.y.abs().min(1.);
            Vec4::new(
                dust,
                paving * (0.91 - scuff * 0.38 + wear),
                lip * 0.54,
                scuff * dust * 0.49,
            )
        });

        // On steep shoulders retain the terrain material alone. Clip curved
        // courses stone by stone, but never leave a cut-off heraldic device.
        let map = paint.map;
        let h = ground_height(map, centre.x, centre.y);
        let level = |q: Vec2| {
            let p = plan.at(q);
            p.min_element() > 0.2
                && p.x < map.width as f32 - 0.2
                && p.y < map.height as f32 - 0.2
                && clear(p)
                && paint.texel(p)[1] > 70
                && (ground_height(map, p.x, p.y) - h).abs() < 0.045
        };
        if depth < 1.32
            || !level(Vec2::ZERO)
            || !(0..16)
                .all(|i| level(Vec2::from_angle(i as f32 * std::f32::consts::FRAC_PI_8) * 0.82))
        {
            return None;
        }
        let mut wings = 0;
        for i in 0..BLOCKS * 2 {
            if [0., 0.5, 1.]
                .into_iter()
                .all(|u| level(plan.arc(i, u, 0.99)) && level(plan.arc(i, u, 0.89)))
            {
                wings |= 1 << i;
            }
        }
        plan.wings = wings;
        Some(plan)
    }

    pub(super) fn inlay(&self, paint: &Paint, mesh: &mut MeshBuilder) {
        let point = |v| {
            let p = self.at(v);
            Vec3::new(p.x, ground_height(paint.map, p.x, p.y) + 0.021, p.y)
        };
        let chalk = Vec3::new(0.81, 0.72, 0.57);
        let slate = Vec3::new(0.49, 0.494, 0.463);
        for i in 0..BLOCKS * 2 {
            if self.wings & (1 << i) == 0 {
                continue;
            }
            let arc = |u, r| point(self.arc(i, u, r));
            let tone = [0.91, 0.79, 0.97, 0.83, 0.88][i as usize % 5];
            // Alternating long headers and a thin slate string. These joints
            // reveal the original road surface instead of drawn black lines.
            let inner = if i % 3 == 1 { 0.835 } else { 0.865 };
            mesh.quad(
                arc(0.02, inner),
                arc(0.05, 0.949),
                arc(0.96, 0.948),
                arc(0.98, inner + 0.012),
                chalk * tone,
            );
            mesh.quad(
                arc(0.06, 0.955),
                arc(0.02, 1.),
                arc(0.98, 1.),
                arc(0.92, 0.955),
                slate * tone,
            );
        }
        // Small shield in alternating slate quarters, with a pale stone
        // fillet. All faces meet at seams rather than stacking thin decals.
        let outline = [
            Vec2::new(0., 0.53),
            Vec2::new(-0.57, 0.53),
            Vec2::new(-0.55, 0.),
            Vec2::new(-0.46, -0.30),
            Vec2::new(-0.27, -0.51),
            Vec2::new(0., -0.69),
            Vec2::new(0.27, -0.51),
            Vec2::new(0.46, -0.30),
            Vec2::new(0.55, 0.),
            Vec2::new(0.57, 0.53),
        ];
        for (i, &a) in outline.iter().enumerate() {
            let b = outline[(i + 1) % outline.len()];
            let colour = if matches!(i, 0 | 1 | 5..=7) {
                slate
            } else {
                Vec3::new(0.71, 0.566, 0.375)
            };
            let tile = |u: f32, r: f32| point(a.lerp(b, u) * r * 0.90);
            let age = [0.97, 0.84, 1.03, 0.93][i % 4];
            mesh.tri(
                point(Vec2::ZERO),
                tile(0.023, 0.35),
                tile(0.977, 0.35),
                colour * age,
            );
            mesh.quad(
                tile(0.025, 0.38),
                tile(0.02, 0.75),
                tile(0.98, 0.75),
                tile(0.975, 0.38),
                colour * (1.91 - age),
            );
            for u in [0., 0.5] {
                mesh.quad(
                    tile(u + 0.02, 0.78),
                    tile(u + 0.04, 1.),
                    tile(u + 0.48, 1.),
                    tile(u + 0.47, 0.78),
                    chalk * (age - 0.09 * u),
                );
            }
        }
    }
}

#[test]
fn plaza_follows_open_gate_and_yields_to_a_new_site() {
    use super::super::{Plot, blank, tests::valley};
    use empire_contracts::map::{MapBridge, MapBridgeStyle};
    let mut map = valley();
    map.bridges = Some(vec![MapBridge {
        id: "wharf".into(),
        style: MapBridgeStyle::Stone,
        start_tile_x: 7,
        start_tile_y: 8,
        end_tile_x: 7,
        end_tile_y: 11,
        width_tiles: 3,
        deck_height_offset: 0.,
    }]);
    let gate = super::Portal {
        centre: Vec2::new(7.5, 3.),
        front: Vec2::Y,
        gap: 2,
        owner: 0,
    };
    let mut plot = Plot::new("granary", 0, 1, 1.);
    plot.ward = true;
    let pier = Lot::new(
        Entity::PLACEHOLDER,
        &plot,
        &Transform::from_xyz(5.5, 0., 3.),
        true,
    );
    let sample = |lots: &[Lot<'_>], doors: &[super::Portal]| {
        let mut mask = blank(&map);
        let mut paint = Paint {
            cache: None,
            map: &map,
            pixels: mask.data.as_mut().unwrap(),
        };
        let (_, plans) = super::routes(&mut paint, lots, doors, &[], false);
        let mut mesh = MeshBuilder::default();
        for plan in plans {
            plan.inlay(&paint, &mut mesh);
        }
        assert!(mesh.normals.iter().all(|n| n[1] > 0.99));
        (paint.texel(Vec2::new(9.25, 6.))[1], mesh.len())
    };
    let full = sample(&[pier], &[gate]);
    assert!(full.0 > 140 && (74..=166).contains(&full.1));
    let house = Plot::new("house", 0, 2, 1.);
    let site = Lot::new(
        Entity::PLACEHOLDER,
        &house,
        &Transform::from_xyz(10.1, 0., 6.),
        false,
    );
    let clipped = sample(&[pier, site], &[gate]);
    assert_eq!(clipped.0, 0);
    assert!((70..full.1).contains(&clipped.1));
    assert_eq!(sample(&[pier], &[]).1, 0);
}
