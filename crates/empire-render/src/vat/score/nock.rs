//! Match the last solid shaft, not the first already collapsed VAT key.
//! Work in the same local units as the authored weapon tracks. This is a
//! cast property: no shot id, target or hidden equipment is consulted.
use super::Point;
use crate::vat::clock::strike_style;
use bevy::prelude::*;
use empire_contracts::generated::ProjectileRenderStateKind as Kind;

#[derive(Clone, Copy)]
pub(crate) struct Nock {
    pub tip: Vec3,
    pub shaft: Vec3,
    pub mounted: bool,
    pub delay: f32,
    pub kind: Kind,
}

pub(super) struct Rack(Nock, f32);

impl Rack {
    pub(super) fn take(&self, lane: f32) -> Nock {
        let mut nock = self.0;
        nock.tip.x += self.1 * lane.clamp(-1., 1.);
        nock
    }

    pub(super) fn read(asset: &str, [head, axis]: [Point; 2], mounted: bool) -> Option<Self> {
        let local = |p: Point| Vec3::from_array(p.map(f32::from)) * 0.001;
        let mut tip = local(head);
        let mut spacing = 0.;
        let mut delay = 0.;
        let kind = match strike_style(asset) {
            10 => {
                if !mounted {
                    // Keys 28–30 carry the arrow through the first 15 ms.
                    delay = 0.015;
                }
                Kind::Arrow
            }
            11 => {
                if asset.starts_with("v2_repeater_crossbowman_") {
                    // The disappearing shaft sits on the left rail.
                    spacing = 0.0115;
                    tip.x += spacing;
                }
                Kind::Bolt
            }
            12 => Kind::Cannonball,
            13 if asset.starts_with("v2_fjord_axe_") => Kind::Axe,
            13 => Kind::Spear,
            _ => return None,
        };
        Some(Self(
            Nock {
                tip,
                shaft: local(axis),
                mounted,
                delay,
                kind,
            },
            spacing,
        ))
    }
}

impl Nock {
    // Several issued weapons share the generic arrow in the public
    // snapshot. Preserve explicit ammunition and all combat timing.
    pub(crate) fn appearance(self, seen: Kind) -> Kind {
        if seen == Kind::Arrow && matches!(self.kind, Kind::Spear | Kind::Bolt) {
            self.kind
        } else {
            seen
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn take(id: &str, lane: f32) -> Nock {
        super::super::guide(id)
            .expect("issued cast")
            .4
            .as_ref()
            .expect("track")
            .take(lane)
    }

    #[test]
    fn real_shafts_keep_their_material_and_three_rails_keep_their_spacing() {
        let id = "v2_repeater_crossbowman_east_asia";
        let bolts = [-1., 0., 1.].map(|lane| take(id, lane));
        for (bolt, x) in bolts.iter().zip([-0.083, -0.0715, -0.060]) {
            assert_eq!(bolt.appearance(Kind::Arrow), Kind::Bolt);
            assert!(bolt.tip.distance(Vec3::new(x, 0.759, 0.692)) < 0.001);
            assert!(((bolt.tip - bolt.shaft).z - 0.409).abs() < 0.001);
        }
        let spear = take("v2_skirmisher_desert_oasis", 0.);
        assert_eq!(spear.appearance(Kind::Arrow), Kind::Spear);
        assert_eq!(spear.appearance(Kind::Axe), Kind::Axe);
        assert!(spear.shaft.length() > 0.74);
        let bow = take("v2_archer_west_europe", 0.);
        assert!(!bow.mounted && bow.delay == 0.015);
        assert!((bow.tip - bow.shaft).distance(Vec3::new(-0.070, 0.711, 0.257)) < 0.003);
    }

    #[test]
    fn the_pan_flash_is_centred_in_the_bore_not_on_the_bottom_of_the_rim() {
        let guard = take("v2_hand_cannoneer_guard_ironforge_guild", 0.);
        let foot = take("v2_hand_cannoneer_ironforge_guild", 0.);
        let saddle = take("v2_carbine_dragoon_east_asia", 0.);
        assert!(guard.tip.distance(Vec3::new(-0.0727, 0.7535, 0.6164)) < 0.001);
        assert!(foot.tip.distance(Vec3::new(-0.0727, 0.7536, 0.6930)) < 0.001);
        assert!(saddle.tip.distance(Vec3::new(-0.1174, 1.084, 0.6357)) < 0.001);
        assert!(saddle.mounted && !guard.mounted && !foot.mounted);
        for pan in [guard, foot, saddle] {
            assert_eq!(pan.kind, Kind::Cannonball);
            assert_eq!(pan.shaft, Vec3::ZERO);
        }
    }

    #[test]
    fn a_rider_releases_from_the_last_whole_dart_not_the_empty_palm() {
        let dart = take("v2_herd_outrider_steppe_nomad", 0.);
        assert!(dart.mounted);
        assert!(dart.tip.distance(Vec3::new(-0.228, 1.203, 0.809)) < 0.001);
        assert!((dart.tip - dart.shaft).distance(Vec3::new(-0.192, 1.031, 0.067)) < 0.001);
        let bow = take("v2_steppe_mangudai_steppe_nomad", 0.);
        assert!(bow.mounted && bow.delay == 0.);
        assert!((bow.tip - bow.shaft).distance(Vec3::new(-0.116, 1.14, 0.127)) < 0.001);
    }
}
