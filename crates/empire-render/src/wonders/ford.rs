//! The bridge is a crossing, not a mount for loose props. Look for actual
//! working banks on either river; the clear arch belongs to passing ships.
use super::{Ensemble, Kind, Kit, MapDocument, TerrainType, at, carving::*, palace, tile};
use crate::architecture::Stock;
use crate::battlefield::{deck_height, water_surface};
use bevy::prelude::*;
use empire_contracts::map::{MapBridge, MapBridgeStyle};
use std::f32::consts::TAU;

mod bank;
mod handwork;
mod wharf;
mod wheelhouse;

use bank::Quay;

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
        let centre = (a + d + IVec2::ONE).as_vec2() * 0.5 + front * (if b.width_tiles % 2 == 0 { 0.5 } else { 0. });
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
    let spans: Vec<_> = map.bridges.iter().flatten().filter_map(|b| Span::survey(map, b)).collect();
    if map.template_id == "longwater_demesne" {
        for span in &spans {
            scene.mark("royal", span.centre);
            palace::parade(map, span, scene);
        }
        return;
    }
    for b in &spans {
        let mut timber = Kit::default();
        wharf::ties(&mut timber, b, map);
        scene.put(timber, b.frame(), None);
    }
    // Give each river its own silhouette rather than repeating the same
    // mirrored pair. No usable bank means no prop, never a midstream fallback.
    let [mill_site, ferry] = moorings(map, &spans);
    if let Some(quay) = mill_site {
        scene.mark("watermill", quay.point(1.));
        mill(scene, &quay);
    }
    if let Some(quay) = ferry {
        scene.mark("ferry", quay.point(1.));
        landing(scene, &quay);
    }
}

fn moorings(map: &MapDocument, spans: &[Span]) -> [Option<Quay>; 2] {
    let mill = spans.iter().find_map(|b| Quay::find(map, b, 1., 2.76));
    let ferry = spans
        .iter()
        .rev()
        .filter_map(|b| Quay::find(map, b, -1., 2.02))
        .find(|q| mill.as_ref().is_none_or(|m| m.point(1.25).distance(q.point(0.9)) > 4.));
    [mill, ferry]
}

// Public terrain wear is permanent even when a vessel temporarily needs
// the water. Both the shoreline and the path use the *actual* landings.
// Only run the small bridge survey when a bank is built or repainted.
fn quays(map: &MapDocument) -> impl Iterator<Item = Quay> {
    let sites = if map.template_id == "twin_river_crossings" {
        let spans: Vec<_> = map.bridges.iter().flatten().filter_map(|b| Span::survey(map, b)).collect();
        moorings(map, &spans)
    } else {
        [None, None]
    };
    sites.into_iter().flatten()
}

pub(crate) fn towpaths(map: &MapDocument) -> Vec<[Vec2; 3]> {
    quays(map).map(|q| q.path).collect()
}

pub(crate) fn moorings_in_water(map: &MapDocument) -> impl Iterator<Item = Vec2> {
    quays(map).map(|q| q.point(1.28))
}

fn wheel() -> Kit {
    let mut k = Kit::default();
    let p = Vec3::new;
    let radial = |a: f32, r: f32, z: f32| p(r * a.cos(), r * a.sin(), z);
    for z in [-0.208, 0.208] {
        ring(&mut k, p(0., 0., z), 0.879, 0.133, OAK);
        k.inlay(Stock::Steel, |k| {
            ring(k, p(0., 0., z * 1.245), 0.874, 0.038, Vec3::new(0.053, 0.051, 0.048));
        });
        ring(&mut k, p(0., 0., z), 0.767, 0.083, CUT * 0.93);
        for i in 0..10 {
            let a = TAU * i as f32 / 10.;
            bar(&mut k, p(0., 0., z), radial(a, 0.93, z), 0.094, CUT * (0.84 + 0.18 * (a * 3.).cos()));
            k.inlay(Stock::Brass, |k| {
                spindle(k, radial(a, 0.864, z), radial(a, 0.864, z * 1.36), 0.034, 0.03, BRASS * 0.52)
            });
        }
    }
    wharf::paddles(&mut k);
    spindle(&mut k, p(0., 0., -0.35), p(0., 0., 0.36), 0.185, 0.185, OAK);
    spindle(&mut k, p(0., 0., 0.29), p(0., 0., 0.392), 0.135, 0.125, OXIDE);
    k
}

fn mill(scene: &mut Ensemble, quay: &Quay) {
    let p = Vec3::new;
    let frame = quay.frame();
    let first = scene.0.len();
    let mut k = Kit::default();
    // The shaft runs from the millstones out across the current. The
    // paddle edges follow the flow, rather than scooping towards the bridge.
    let side = 1.99;
    let axis = p(0., 0.86, side);
    wheelhouse::shed(&mut k, quay);
    wharf::wash(&mut k, axis);
    for s in [-1., 1.] {
        let foot = p(0.69 * s, -0.62, side + 0.56);
        let bearing = p(0., 0.89, side + 0.56);
        // The feet meet the water part-way up the splayed legs, not
        // directly below their bearings. Wrap the lee of the actual piles.
        let meeting = foot.lerp(bearing, -foot.y / (bearing.y - foot.y));
        wharf::eddy(&mut k, meeting.with_y(0.), 0.57 + s * 0.82);
        let tide = foot.lerp(bearing, 0.513);
        bar(&mut k, foot, tide, 0.161, OXIDE * 0.51);
        bar(&mut k, tide, bearing, 0.151, CUT * 0.68);
        bar(&mut k, tide, foot.lerp(bearing, 0.593), 0.17, INK);
    }
    for (h, r, w) in [(0.32, 0.56, 0.111), (0.857, 0.32, 0.189)] {
        bar(&mut k, p(-r, h, side + 0.56), p(r, h, side + 0.56), w, OAK);
    }
    spindle(&mut k, p(0., 0.86, 0.79), p(0., 0.86, side + 0.71), 0.079, 0.079, INK);
    handwork::bearing(&mut k, axis);
    scene.put(k, frame, None);
    scene.put(wheel(), frame.mul_transform(Transform::from_translation(axis)), Some(Kind::Wheel));
    scene.protect_water(first, quay.point(1.28), 1.88, Some(quay.point(-0.41)));
}

// The freeboard is shared by the yard, the lashings and the moving rail.
// Tie to actual stations, not imaginary points over the middle of the boat.
const BERTH: f32 = 1.35;
const BITT: f32 = 0.75;

fn mould(x: f32, h: f32) -> Vec3 {
    let beam = (0.133 + (0.238 - 0.042 * h) * h) * (1. - 0.814 * x * x - 0.161 * x.powi(4));
    let sweep = (0.139 + 0.033 * x) * x.powi(4);
    Vec3::new(x, -0.098 + 0.279 * h + sweep, beam)
}

fn fairlead(sign: f32) -> Vec3 {
    let rail = mould(sign * BITT, 1.);
    rail.with_z(-rail.z + 0.011)
}

fn landing(scene: &mut Ensemble, quay: &Quay) {
    let first = scene.0.len();
    let frame = quay.frame();
    let mut k = Kit::default();
    let side = 0.185;
    let p = |x, y, z| Vec3::new(x, y, z + side);
    wharf::landing(&mut k, 0., side);
    quay.stair(&mut k, 0.269);
    for s in [-1., 1.] {
        let base = p(s * 0.859, 0., 0.76);
        let dark = (OAK * Vec3::new(0.32,0.45,0.37)).to_array();
        let oak = (OAK * 0.836).to_array();
        let lip = (CUT * 0.871).to_array();
        k.turned(base, 10, &[
            (-0.36, 0.083, dark), (0.084,0.081,dark), (0.214,0.077,oak),
            (0.528,0.067,oak), (0.564,0.072,lip), (0.585,0.063,lip),
        ]);
        twist(&mut k, base + Vec3::Y * 0.32, base + Vec3::Y * 0.494, 0.077, FLAX * 0.51);
        // Moor to the two raised horns. The short fall lies against the
        // shank throughout the heave and roll, without a moving rope mesh.
        let post = base + Vec3::new(-s * 0.045, 0.457, 0.052);
        let eye = p(0., 0.045, BERTH) + fairlead(s);
        cord(&mut k, 7, Vec3::Y, 0.017, FLAX * 1.03, |t| {
            let slack = 4. * t * (1. - t);
            post.lerp(eye, t) + Vec3::new(-s * 0.029, -0.078, 0.) * slack
        });
        let pot = p(s * 0.656, 0.263, 0.294);
        if s > 0. {
            handwork::creel(&mut k, pot);
            continue;
        }
        let wood = (CUT * 0.92).to_array();
        let hoop = INK.to_array();
        k.banded(
            pot,
            14,
            &[
                (0., 0.115, wood),
                (0.029, 0.132, hoop),
                (0.052, 0.138, wood),
                (0.144, 0.153, wood),
                (0.229, 0.14, hoop),
                (0.251, 0.135, wood),
                (0.277, 0.128, wood),
                (0.28, 0.114, hoop),
                (0.269, 0.111, OAK.to_array()),
            ],
            |dye| (dye == hoop).then_some(Stock::Steel),
        );
        for u in [-0.052, 0.029] {
            bar(&mut k, pot + Vec3::new(u, 0.27, -0.087), pot + Vec3::new(u, 0.27, 0.087), 0.009, INK);
        }
    }
    scene.put(k, frame, None);
    let boat = frame.mul_transform(Transform::from_xyz(0., 0., side + BERTH));
    scene.put(skiff(), boat, Some(Kind::Skiff));
    scene.protect_water(first, quay.point(0.79), 1.58, Some(quay.point(-0.41)));
}

fn skiff() -> Kit {
    let mut k = Kit::default();
    let p = Vec3::new;
    wharf::fishing_tackle(&mut k);
    // Continuous lapstrake planking. The bow climbs more steeply than
    // the stern; each strake has a cut lip and its own strip of grain.
    const BENDS: usize = 16;
    for sign in [-1., 1.] {
        let cleat = fairlead(sign);
        spindle(&mut k, cleat - Vec3::Y * 0.052, cleat + Vec3::Y * 0.099, 0.026, 0.023, OAK * 1.27);
        let head = cleat + Vec3::Y * 0.089;
        let rake = p(0.057, 0., sign * 0.028);
        spindle(&mut k, head - rake, head + rake, 0.015, 0.016, CUT);
        cord(&mut k, 9, Vec3::Y, 0.012, FLAX * 0.81, |t| {
            let (s, c) = (1.38 * TAU * t).sin_cos();
            cleat + p(s * 0.031, 0.033 + 0.036 * t, -c * 0.031)
        });
        let hull = |x, h| mould(x, h) * p(1., 1., sign);
        for (j, dye) in [OAK * 0.38, OAK * 0.86, CUT * 0.67, OXIDE * 0.83].into_iter().enumerate() {
            k.strake(BENDS, j, |i, edge| {
                let x = sign * (1. - 2. * i as f32 / BENDS as f32);
                let h = (j as f32 + [0., 0.91, 1.][edge]) * 0.25;
                let lip = if edge == 1 { 0.009 } else { 0. };
                let pt = hull(x, h) + Vec3::Z * sign * lip;
                // Wet lap and tide stain follow the rising sheer at bow
                // and stern, not a painted stripe across all four planks.
                let damp = ((0.069 - pt.y) * 12.5).clamp(0., 1.);
                let pitch = dye.lerp(Vec3::new(0.029, 0.041, 0.032), damp * 0.79);
                (pt, pitch * [0.66, 1.05, 1.21][edge])
            });
        }
        cord(&mut k, BENDS, Vec3::Y, 0.021, CUT * 0.84, |t| hull(2. * t - 1., 1.));
        let stem = hull(sign, 1.).with_z(0.);
        spindle(&mut k, hull(sign, 0.).with_z(0.), stem + Vec3::Y * 0.036, 0.014, 0.024, CUT * 0.72);
        bar(&mut k, p(sign * 0.43, 0.157, -0.245), p(sign * 0.43, 0.157, 0.245), 0.106, CUT);
    }
    // Scribe the floorboards to the same rising, tapering mould. Straight
    // boxes used to punch through both sides just beyond the thwarts.
    for board in 0..5 {
        k.strake(12, board, |i, j| {
            let x = (i as f32 - 6.) * 0.125;
            let v = (board as f32 - 2.) * 0.38 + (j as f32 - 1.) * 0.187;
            let rib = mould(x, 0.532);
            let pt = rib.with_z(rib.z * v);
            (pt, OAK * [0.47, 0.79, 0.66][j] * (0.84 + 0.14 * (board % 3) as f32))
        });
    }
    let grip = p(-0.68, 0.229, 0.196);
    let throat = p(0.49, 0.219, 0.306);
    spindle(&mut k, grip, throat, 0.016, 0.021, CUT * 0.97);
    let spoon = p(0.829, 0.191, 0.373);
    k.strake(5, 3, |i, j| {
        let t = i as f32 * 0.2;
        let across = j as f32 - 1.;
        let width = [0.015, 0.034, 0.052, 0.064, 0.067, 0.043][i];
        let rib = 0.014 * (1. - across.abs());
        (throat.lerp(spoon, t) + p(-0.174 * across * width, rib, across * width), CUT * (0.87 + 0.13 * t))
    });
    k
}
