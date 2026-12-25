//! Side-mounted undershot wheels, without a mill building on buildable land.
//! X follows the bridge. Local +Z always faces the opening camera.
use super::{Ensemble, Kind, Kit, MapDocument, TerrainType, at, carving::*, palace, tile};
use crate::battlefield::{deck_height, water_surface};
use bevy::prelude::*;
use empire_contracts::map::{MapBridge, MapBridgeStyle};
use std::f32::consts::TAU;

mod wharf;

// Water-darkened heartwood, rust on the bindings, linen gone grey.
const OAK: Vec3 = Vec3::new(0.057, 0.031, 0.017);
const CUT: Vec3 = Vec3::new(0.128, 0.069, 0.037);
const INK: Vec3 = Vec3::new(0.021, 0.016, 0.013);
const OXIDE: Vec3 = Vec3::new(0.024, 0.076, 0.065);
const FLAX: Vec3 = Vec3::new(0.307, 0.237, 0.126);

pub(super) struct Span {
    pub centre: Vec2,
    pub front: Vec2,
    pub radius: f32,
    pub half: f32,
    pub water: f32,
}
impl Span {
    pub fn survey(map: &MapDocument, b: &MapBridge) -> Option<Self> {
        let a = IVec2::new(b.start_tile_x, b.start_tile_y);
        let d = IVec2::new(b.end_tile_x, b.end_tile_y);
        if b.style != MapBridgeStyle::Stone || b.width_tiles < 3 || (a.x == d.x) == (a.y == d.y) {
            return None;
        }
        let front = if a.y == d.y { Vec2::Y } else { Vec2::X };
        let centre =
            (a + d + IVec2::ONE).as_vec2() * 0.5 + front * (if b.width_tiles % 2 == 0 { 0.5 } else { 0. });
        let radius = ((a - d).abs().max_element() + 1) as f32 * 0.5;
        if radius < 3. {
            return None;
        }
        Some(Self {
            centre,
            front,
            radius,
            half: 0.5 * b.width_tiles as f32,
            water: water_surface(map, centre.x, centre.y)?,
        })
    }

    fn world(&self, x: f32, z: f32) -> Vec2 {
        self.centre - self.front.perp() * x + self.front * z
    }
    pub fn frame(&self) -> Transform {
        at(self.centre, self.water, self.front)
    }
    pub fn y(&self, map: &MapDocument, x: f32) -> f32 {
        let p = self.world(x, 0.);
        deck_height(map, p.x, p.y).unwrap_or(self.water) - self.water
    }
    fn deep(&self, map: &MapDocument, x: f32, z: f32) -> bool {
        let p = self.world(x, z);
        tile(map, p) == Some(TerrainType::DeepWater) && water_surface(map, p.x, p.y) == Some(self.water)
    }
}

pub(super) fn crossings(map: &MapDocument, scene: &mut Ensemble) {
    for (i, b) in map.bridges.iter().flatten().enumerate() {
        let Some(span) = Span::survey(map, b) else {
            continue;
        };
        if map.template_id == "longwater_demesne" {
            scene.mark("royal", span.centre);
            palace::parade(map, &span, scene);
        } else {
            scene.mark("watermill", span.centre);
            mill(map, &span, scene, if i % 2 == 0 { 1. } else { -1. });
        }
    }
}

fn wheel() -> Kit {
    let mut k = Kit::default();
    let p = Vec3::new;
    let radial = |a: f32, r: f32, z: f32| p(r * a.cos(), r * a.sin(), z);
    for z in [-0.208, 0.208] {
        ring(&mut k, p(0., 0., z), 0.879, 0.133, OAK);
        ring(&mut k, p(0., 0., z * 1.245), 0.874, 0.038, INK);
        ring(&mut k, p(0., 0., z), 0.767, 0.083, CUT * 0.73);
        for i in 0..10 {
            let a = TAU * i as f32 / 10.;
            bar(&mut k, p(0., 0., z), radial(a, 0.93, z), 0.094, CUT * 0.75);
            spindle(
                &mut k,
                radial(a, 0.864, z),
                radial(a, 0.864, z * 1.36),
                0.034,
                0.03,
                BRASS * 0.52,
            );
        }
    }
    wharf::paddles(&mut k);
    spindle(&mut k, p(0., 0., -0.35), p(0., 0., 0.36), 0.185, 0.185, OAK);
    spindle(&mut k, p(0., 0., 0.29), p(0., 0., 0.392), 0.135, 0.125, OXIDE);
    k
}

fn mill(map: &MapDocument, b: &Span, scene: &mut Ensemble, sign: f32) {
    let p = Vec3::new;
    let frame = b.frame();
    let mut k = Kit::default();
    // Keep the baked bridge piers: the end course already has its own posts.
    wharf::ties(&mut k, b, map);
    scene.put(k, frame, None);
    let x = sign * (b.radius * 0.30).min(1.61);
    let side = b.half + 0.61;
    let axis = p(x, 0.86, side);
    if [-0.91, 0., 0.91].into_iter().all(|u| b.deep(map, x + u, side)) {
        let first = scene.0.len();
        let mut k = Kit::default();
        wharf::wash(&mut k, axis);
        // Open A-bearing frame: no post cuts through a paddle.
        for s in [-1., 1.] {
            let foot = p(x + 0.69 * s, -0.62, side + 0.56);
            let bearing = p(x, 0.89, side + 0.56);
            let tide = foot.lerp(bearing, 0.513);
            bar(&mut k, foot, tide, 0.161, OXIDE * 0.51);
            bar(&mut k, tide, bearing, 0.151, CUT * 0.68);
            bar(&mut k, tide, foot.lerp(bearing, 0.593), 0.17, INK);
        }
        bar(
            &mut k,
            p(x - 0.56, 0.32, side + 0.56),
            p(x + 0.56, 0.32, side + 0.56),
            0.111,
            OAK,
        );
        bar(
            &mut k,
            p(x - 0.32, 0.857, side + 0.56),
            p(x + 0.32, 0.857, side + 0.56),
            0.189,
            OAK,
        );
        spindle(
            &mut k,
            p(x, 0.86, b.half - 0.053),
            p(x, 0.86, side + 0.71),
            0.079,
            0.079,
            INK,
        );
        spindle(
            &mut k,
            p(x, 0.86, side + 0.708),
            p(x, 0.86, side + 0.75),
            0.065,
            0.051,
            BRASS,
        );
        scene.put(k, frame, None);
        scene.put(
            wheel(),
            frame.mul_transform(Transform::from_translation(axis)),
            Some(Kind::Wheel),
        );
        scene.protect_water(first, b.world(x, side), 1.14);
    }
    let x = -x;
    if [-1., 0., 1.].into_iter().all(|u| {
        [0.42, 1.21, 1.61]
            .into_iter()
            .all(|z| b.deep(map, x + u, b.half + z))
    }) {
        let first = scene.0.len();
        let mut k = Kit::default();
        wharf::landing(&mut k, x, b.half);
        for s in [-1., 1.] {
            let base = p(x + s * 0.859, 0., b.half + 0.76);
            spindle(
                &mut k,
                base - Vec3::Y * 0.74,
                base + Vec3::Y * 0.586,
                0.082,
                0.067,
                OAK * 0.82,
            );
            twist(
                &mut k,
                base + Vec3::Y * 0.32,
                base + Vec3::Y * 0.494,
                0.077,
                FLAX * 0.51,
            );
            bar(
                &mut k,
                base + p(0., 0.39, 0.),
                p(x + s * 0.43, 0.25, b.half + 1.08),
                0.021,
                FLAX * 0.71,
            );
            let pot = p(x + s * 0.58, 0.279, b.half + 0.294);
            k.drum(pot.to_array(), 0.145, 0.151, 0.274, 10, OAK.to_array());
            for d in [0.044, 0.19] {
                k.drum(
                    (pot + Vec3::Y * d).to_array(),
                    0.158,
                    0.158,
                    0.032,
                    10,
                    INK.to_array(),
                );
            }
        }
        scene.put(k, frame, None);
        let boat = frame.mul_transform(Transform::from_xyz(x, 0., b.half + 1.35));
        scene.put(skiff(), boat, Some(Kind::Skiff));
        scene.protect_water(first, b.world(x, b.half + 0.89), 1.27);
    }
}

fn skiff() -> Kit {
    let mut k = Kit::default();
    let p = Vec3::new;
    wharf::fishing_tackle(&mut k);
    for sign in [-1., 1.] {
        let gunwale = |x: f32, h: f32| {
            p(
                x,
                -0.098 + 0.279 * h + 0.145 * x.powi(4),
                sign * (0.14 + 0.19 * h) * (1. - 0.951 * x * x),
            )
        };
        for i in 0..10 {
            let x = i as f32 * 0.2 - 1.;
            for j in 0..4 {
                let a = j as f32 * 0.25;
                quad(
                    &mut k,
                    [
                        gunwale(x, a),
                        gunwale(x, a + 0.253),
                        gunwale(x + 0.2, a + 0.253),
                        gunwale(x + 0.2, a),
                    ],
                    if j == 3 { OXIDE } else { OAK * (0.54 + a) },
                );
            }
            bar(&mut k, gunwale(x, 1.), gunwale(x + 0.2, 1.), 0.041, CUT * 0.73);
        }
        bar(
            &mut k,
            p(sign * 0.43, 0.157, -0.245),
            p(sign * 0.43, 0.157, 0.245),
            0.106,
            CUT,
        );
    }
    for i in 0..5 {
        k.boxed(
            [0., 0.042, -0.167 + i as f32 * 0.084],
            [1.4, 0.029, 0.083],
            (OAK * 0.69).to_array(),
        );
    }
    bar(
        &mut k,
        p(-0.68, 0.229, 0.196),
        p(0.49, 0.219, 0.306),
        0.026,
        CUT * 0.97,
    );
    bar(&mut k, p(0.49, 0.219, 0.306), p(0.8, 0.201, 0.362), 0.075, CUT);
    k
}
