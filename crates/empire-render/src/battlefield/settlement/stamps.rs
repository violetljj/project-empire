//! Keep the nonzero texels of frequently reused street brushes for one redraw.
//! The source mask is still cleared on every redraw, so removing a plot cannot
//! leave behind a stale footprint. Never memoize a brush that reads other paint.
use super::{Lot, Paint, Street};
use bevy::prelude::*;
use std::collections::BTreeMap;

#[derive(PartialEq, Eq, PartialOrd, Ord)]
pub(super) enum Key {
    Yard(Entity, bool, i16),
    Weather(Entity, i16),
    Lane([u32; 4], Street, super::Paving),
}

impl Key {
    pub(super) fn yard(lot: Lot) -> Self {
        // Upgrades may move a door without changing the root or its yaw.
        Self::Yard(lot.root, lot.complete, lot.door_milli)
    }

    pub(super) fn lane(a: Vec2, b: Vec2, street: Street, paving: super::Paving) -> Self {
        Self::Lane(
            [a.x.to_bits(), a.y.to_bits(), b.x.to_bits(), b.y.to_bits()],
            street,
            paving,
        )
    }
}

type Ink = (u32, [u8; 4]);
const LIMIT: usize = 6 * 1024 * 1024 / size_of::<Ink>();

#[derive(Default)]
pub(in crate::battlefield) struct Stamps {
    tiles: BTreeMap<Key, (bool, Box<[Ink]>)>,
    capacity: usize,
}

impl Stamps {
    pub(super) fn turn(&mut self, root: Entity) {
        // Only the centre-entrance granary can turn after its first survey.
        for key in [
            Key::Weather(root, 0),
            Key::Yard(root, false, 0),
            Key::Yard(root, true, 0),
        ] {
            if let Some((_, ink)) = self.tiles.remove(&key) {
                self.capacity -= ink.len();
            }
        }
    }

    pub(super) fn begin(&mut self, changed: bool) {
        if changed {
            *self = Self::default();
        }
        self.tiles.retain(|_, (used, ink)| {
            if !*used {
                self.capacity -= ink.len();
                return false;
            }
            *used = false;
            true
        });
    }
}

impl Paint<'_> {
    pub(super) fn stamp(
        &mut self,
        key: Key,
        a: Vec2,
        b: Vec2,
        radius: f32,
        paint: impl Fn(Vec2) -> Vec4,
    ) {
        let Some(cache) = self.cache.take() else {
            return self.brush(a, b, radius, paint);
        };
        if let Some((used, ink)) = cache.tiles.get_mut(&key) {
            *used = true;
            for &(offset, rgba) in ink.iter() {
                blend(self.pixels, offset as usize, rgba);
            }
        } else if cache.capacity < LIMIT {
            let mut ink = Vec::new();
            self.raster(a, b, radius, paint, |i, c| ink.push((i as u32, c)));
            if cache.capacity + ink.len() <= LIMIT {
                cache.capacity += ink.len();
                cache.tiles.insert(key, (true, ink.into_boxed_slice()));
            }
        } else {
            self.brush(a, b, radius, paint);
        }
        self.cache = Some(cache);
    }
}

#[inline]
pub(super) fn blend(pixels: &mut [u8], offset: usize, rgba: [u8; 4]) {
    for (dst, src) in pixels[offset..offset + 4].iter_mut().zip(rgba) {
        *dst = (*dst).max(src);
    }
}

#[cfg(test)]
#[test]
fn repeated_redraw_does_not_keep_a_demolished_yard() {
    use super::{Plot, blank, tests::valley};
    let map = valley();
    let mut mask = blank(&map);
    let mut cache = Stamps::default();
    let mut plot = Plot::new("market", 0, 1, 1.);
    plot.ward = true;
    let site = Transform::from_xyz(5., 0., 4.);
    let mut redraw = |cached: bool, phase: Option<bool>| {
        cache.begin(false);
        let pixels = mask.data.as_mut().unwrap();
        pixels.fill(0);
        let mut paint = Paint {
            map: &map,
            pixels,
            cache: cached.then_some(&mut cache),
        };
        if let Some(complete) = phase {
            let lot = Lot::new(Entity::PLACEHOLDER, &plot, &site, complete);
            paint.yard(lot);
            paint.lane(lot.door(), Vec2::new(11., 6.), complete);
            super::thresholds::weather(&mut paint, &[lot]);
        }
        paint.pixels.to_vec()
    };
    for phase in [Some(false), Some(true), None, Some(true)] {
        let reference = redraw(false, phase);
        assert_eq!(redraw(true, phase), reference);
        assert_eq!(redraw(true, phase), reference);
    }
}

#[test]
fn upgrading_on_the_same_root_moves_the_real_threshold_and_cached_walk() {
    use super::{HouseLook, Plot, blank, tests::valley};
    let map = valley();
    let mut mask = blank(&map);
    let mut cache = Stamps::default();
    let mut plot = Plot::new("house", 0, 1, 1.);
    plot.ward = true;
    let mut home = HouseLook {
        style: "west_europe".into(),
        tier: Some(2),
        lot: 2,
        path: "patina/assets/models/lot-grower.glb".into(),
    };
    for turn in 0..4 {
        let at = Transform::from_xyz(7., 0., 6.).with_rotation(Quat::from_rotation_y(
            turn as f32 * std::f32::consts::FRAC_PI_2,
        ));
        let mut lot = Lot::new(Entity::PLACEHOLDER, &plot, &at, true);
        cache.begin(true);
        for (kind, x) in [("grower", -0.518), ("baker", 0.098)] {
            home.path = format!("patina/assets/models/lot-{kind}.glb");
            lot.door_milli = home.door_milli();
            let expected = at.transform_point(Vec3::new(x, 0., 1.26)).xz();
            assert!(lot.door().distance(expected) < 0.0001);
            assert_eq!(lot.entry(lot.centre + lot.front * 4.), lot.door());
            let mut paint_yard = |cached: bool| {
                let pixels = mask.data.as_mut().unwrap();
                pixels.fill(0);
                let mut paint = Paint {
                    map: &map,
                    pixels,
                    cache: cached.then_some(&mut cache),
                };
                paint.yard(lot);
                super::thresholds::weather(&mut paint, &[lot]);
                paint.pixels.to_vec()
            };
            assert_eq!(paint_yard(true), paint_yard(false));
        }
    }
}

#[test]
fn turning_a_store_drops_old_thresholds_without_flushing_neighbouring_streets() {
    let root = Entity::PLACEHOLDER;
    let mut stamps = Stamps::default();
    let lane = |kind| Key::lane(Vec2::X, Vec2::Y, kind, super::Paving::Common);
    for key in [
        Key::Weather(root, 0),
        Key::Yard(root, true, 0),
        lane(Street::Paved),
    ] {
        stamps.tiles.insert(key, (true, Box::new([(0, [255; 4])])));
        stamps.capacity += 1;
    }
    stamps.turn(root);
    assert_eq!(stamps.capacity, 1);
    assert_eq!(stamps.tiles.len(), 1);
    assert!(stamps.tiles.contains_key(&lane(Street::Paved)));
    assert!(!stamps.tiles.contains_key(&lane(Street::Foot)));
}
