//! Chiselled stone, chased metal and lacquer share the building atlas.
//! Specify the stock *before* tint and occlusion, including dark rebates
//! and gilded edges. This is a cutting list, not a material per piece.
use crate::architecture::{Kit, Stock};
use bevy::prelude::*;

type Point = [f32; 3];

#[derive(Clone, Copy)]
pub(super) struct Dye([f32; 3], Option<Stock>);

pub(super) const ASH: Dye = Dye([0.229, 0.201, 0.166], Some(Stock::Limestone));
pub(super) const MARBLE: Dye = Dye([0.523, 0.418, 0.303], Some(Stock::Limestone));
pub(super) const SLATE: Dye = Dye([0.138, 0.173, 0.176], Some(Stock::Limestone));
pub(super) const GOLD: Dye = Dye([0.714, 0.382, 0.113], Some(Stock::Brass));
pub(super) const BRONZE: Dye = Dye([0.309, 0.129, 0.046], Some(Stock::Brass));
pub(super) const PATINA: Dye = Dye([0.054, 0.176, 0.128], Some(Stock::Brass));
pub(super) const IRON: Dye = Dye([0.066, 0.079, 0.097], Some(Stock::Steel));
pub(super) const BARK: Dye = Dye([0.094, 0.044, 0.021], None);
pub(super) const JADE: Dye = Dye([0.036, 0.204, 0.172], Some(Stock::Glaze));
pub(super) const RED: Dye = Dye([0.348, 0.045, 0.019], Some(Stock::Glaze));
pub(super) const BLUE: Dye = Dye([0.051, 0.115, 0.206], Some(Stock::Glaze));
pub(super) const POOL: Dye = Dye([0.073, 0.231, 0.242], Some(Stock::Glaze));
pub(super) const WATER: Dye = Dye([0.366, 0.547, 0.603], Some(Stock::Glaze));

impl Dye {
    pub(super) fn tint(self, gain: f32) -> Self {
        Self(self.0.map(|v| v * gain), self.1)
    }
}

#[derive(Default)]
pub(super) struct Casting(Kit);

impl Casting {
    pub(super) fn finish(self) -> Mesh {
        self.0.finish()
    }

    pub(super) fn cut(&mut self, dye: Dye, build: impl FnOnce(&mut Kit, [f32; 3])) {
        if let Some(stock) = dye.1 {
            self.0.inlay(stock, |k| build(k, dye.0));
        } else {
            build(&mut self.0, dye.0);
        }
    }

    pub(super) fn face(&mut self, shape: &[Point], dye: Dye) {
        self.cut(dye, |k, pigment| {
            if matches!(dye.1, Some(Stock::Limestone)) {
                k.hewn(shape, pigment);
            } else {
                k.face(shape, pigment);
            }
        });
    }

    pub(super) fn boxed(&mut self, at: Point, size: Point, dye: Dye) {
        self.cut(dye, |k, pigment| k.boxed(at, size, pigment));
    }

    pub(super) fn beam(&mut self, a: Point, b: Point, w: f32, d: f32, dye: Dye) {
        self.cut(dye, |k, pigment| k.beam(a, b, w, d, pigment));
    }

    pub(super) fn taper(&mut self, at: Point, a: [f32; 2], b: [f32; 2], h: f32, dye: Dye) {
        self.cut(dye, |k, pigment| k.taper(at, a, b, h, pigment));
    }

    pub(super) fn drum(&mut self, at: Point, r: f32, s: f32, h: f32, n: usize, dye: Dye) {
        // Large mouldings need more than the polygon budget of a rivet.
        // A continuous ring needs only two vertices per station per side.
        let n = n.max(if r.max(s) > 0.17 {
            20
        } else if r.max(s) > 0.076 {
            14
        } else {
            10
        });
        self.cut(dye, |k, pigment| {
            if r <= 0. || s <= 0. {
                k.drum(at, r, s, h, n, pigment);
            } else {
                k.turned(at.into(), n, &[(0., r, pigment), (h, s, pigment)]);
            }
        });
    }

    pub(super) fn dome(&mut self, at: Point, r: f32, h: f32, n: usize, dye: Dye) {
        self.cut(dye, |k, pigment| k.dome(at, r, h, n, pigment));
    }

    pub(super) fn pin(&mut self, at: Point, radii: Point, dye: Dye) {
        self.cut(dye, |k, pigment| {
            k.cabochon(at.into(), radii.into(), pigment.into())
        });
    }
}
