//! One observation per city sample. All private signals come from the owner's
//! census and unit orders. No inferred through-fog trade or distant enemy bells.
use bevy::prelude::*;
use empire_contracts::generated::{EntityActionState, MarketReceiptBenefit, SIM_TPS};
use empire_host::runner::{EntityView, WorldView};

use super::{
    Piece, Stock, Street,
    traders::{Roster, Trade},
};

#[derive(Default)]
pub(super) struct Day {
    repairs: Vec<(u32, Vec2)>,
    receipts: Vec<u32>,
    alarm: bool,
    owner: Option<i32>,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub(super) enum Sign {
    // Striking a brace means somebody has actually been assigned to repair.
    Boards,
    Gantry,
    Stores(MarketReceiptBenefit),
    Bunting(usize),
    Scales,
}

/// A receipt can stay in the ledger after the delivery crew has left.
/// The destination stores and the source counter keep the same hours.
fn unloading(now: u32, received: u32) -> bool {
    now.checked_sub(received).is_some_and(|age| age < 24 * SIM_TPS)
}

impl Day {
    pub(super) fn observe(&mut self, view: &WorldView) {
        self.repairs.clear();
        self.receipts.clear();
        self.alarm = false;
        self.owner = view.player_view.as_ref().map(|p| p.player_id);
        let Some(p) = view.player_view.as_deref() else {
            return;
        };
        for e in &p.own_entities {
            self.alarm |= e.town_bell_active;
            if e.action == EntityActionState::Repairing
                && let Some(target) = e.target_entity_id
            {
                self.repairs
                    .push((target, Vec2::new(e.x as f32, e.y as f32)));
            }
        }
        // The source market is busy only while a recent waybill can be
        // identified at a household. An assigned route alone earns nothing.
        for item in view.city_entities.values() {
            if let Some(r) = item.market_receipt.as_ref().filter(|r| unloading(view.tick, r.tick)) {
                self.receipts.push(r.building_id);
            }
        }
    }

    pub(super) fn paid(&self, id: u32) -> bool {
        self.receipts.contains(&id)
    }

    pub(super) fn crew(&self, e: &EntityView) -> Option<Vec2> {
        if e.hp_permille >= 1000 {
            return None;
        }
        let centre = Vec2::new(e.x as f32, e.y as f32);
        self.repairs
            .iter()
            .filter(|(target, _)| *target == e.id)
            .map(|(_, worker)| (*worker - centre) * 0.001)
            .min_by(|a, b| a.length_squared().total_cmp(&b.length_squared()))
    }

    pub(super) fn boarded(&self, e: &EntityView) -> bool {
        e.hp_permille < 600 || self.alarm && self.owner == Some(e.owner_id)
    }
}

impl Street {
    /// A ladder goes on the side being worked, not necessarily the door.
    /// Use fixed sockets so shifts of the worker don't rebuild the street.
    pub(super) fn repair(&mut self, root: &Transform, half: f32, crew: Vec2, passage: bool) {
        let (foot, normal, width) = if passage {
            let at = root.rotation.inverse() * Vec3::new(crew.x, 0., crew.y);
            let x = if at.x < 0. { -1. } else { 1. };
            let z = if at.z < 0. { -1. } else { 1. };
            // At the interior face, a standing ladder still belongs entirely
            // to the shop. Neither the floor nor the sky lane acquires a prop.
            let (foot, normal, span) = if at.x.abs() >= 2. && at.z.abs() <= 1.5 {
                (Vec3::new(1.92 * x, 0., 0.), Vec3::X * x, 1.17)
            } else if at.x.abs() <= 1. && at.z.abs() <= 1.5 {
                (Vec3::new(1.08 * x, 0., 0.), -Vec3::X * x, 1.16)
            } else {
                (Vec3::new(1.5 * x, 0., 1.42 * z), Vec3::Z * z, 0.76)
            };
            (root.rotation * foot, root.rotation * normal, span)
        } else {
            // Residential fronts can turn toward an alley. The legal ground
            // wall stays on the tile axes even if the art yaws slightly.
            let normal = if crew.x.abs() > crew.y.abs() {
                Vec3::X * crew.x.signum()
            } else if crew.y < 0. {
                -Vec3::Z
            } else {
                Vec3::Z
            };
            (
                normal * (half - 0.08),
                normal,
                (half * 0.96).clamp(0.58, 1.46),
            )
        };
        let frame = Transform::from_translation(root.translation + foot + Vec3::Y * 0.04)
            .with_rotation(Quat::from_rotation_y(normal.x.atan2(normal.z)))
            .with_scale(Vec3::new(width, if passage { 1.18 } else { 1.04 }, 1.));
        self.next.push(super::Fixture {
            frame,
            piece: Piece::Sign(Sign::Gantry),
        });
    }

    pub(super) fn threshold(
        &mut self,
        root: &Transform,
        half: f32,
        jamb: f32,
        sign: Sign,
        passage: Option<&str>,
    ) {
        if let Some(style) = passage {
            // A 4×3 court has two one-tile shops, not a four-tile front.
            // Keep even the scaffold ladder inside the edge of the paving.
            for x in [1.5, -1.5] {
                if x < 0. && (sign != Sign::Boards || style == "ironforge_guild") {
                    break;
                }
                let frame = root.mul_transform(
                    Transform::from_xyz(x, 0.038, 1.475).with_scale(Vec3::new(0.73, 0.84, 0.28)),
                );
                self.next.push(super::Fixture {
                    frame,
                    piece: Piece::Sign(sign),
                });
            }
            return;
        }
        let width = (half * 0.672).clamp(0.48, 1.18);
        let frame = root.mul_transform(
            Transform::from_xyz(jamb, 0.046, half - 0.076).with_scale(Vec3::new(
                width,
                width.clamp(0.76, 1.),
                1.,
            )),
        );
        self.next.push(super::Fixture {
            frame,
            piece: Piece::Sign(sign),
        });
    }

    pub(super) fn delivery(&mut self, root: &Transform, front: Vec3, id: u32, view: &WorldView) {
        let Some(receipt) = view
            .city_entities
            .get(&id)
            .and_then(|h| h.market_receipt.as_ref())
        else {
            return;
        };
        if unloading(view.tick, receipt.tick) {
            self.put(root, front, Piece::Sign(Sign::Stores(receipt.benefit)));
        }
    }
}

// Measured sockets on the built-in mats, steps and loggias. No new traffic
// collider or traversable space: hands, feet and goods stay inside the lot.
// (local x, local z, sill height, yaw); the solar market has an upper landing.
type Pitch = (f32, f32, f32, f32);
fn counters(style: &str, passage: bool) -> Option<(Pitch, Option<Pitch>)> {
    if passage {
        // Cart decks, masonry sills and loading doors have different levels.
        // In the souk and solar court the front displays are full; tend the rear
        // stores instead. The guild's wheel occupies the entire left bay.
        return Some(match style {
            "west_europe" => ((1.624, 0.653, 0.186, 0.), Some((-1.624, 0.653, 0.186, 0.))),
            "east_asia" => ((-1.567, 0.653, 0.186, 0.), Some((1.495, 0.653, 0.186, 0.))),
            "steppe_nomad" => ((-1.501, 0.760, 0.552, 0.), Some((1.501, 0.564, 0.552, 0.))),
            "byzantine_med" => ((1.505, 0.870, 0.084, 0.), Some((-1.505, 0.870, 0.084, 0.))),
            "meso_sun" => (
                (-1.651, -1.313, 0.038, 0.),
                Some((1.382, -1.313, 0.038, 0.)),
            ),
            "desert_oasis" => (
                (1.735, -1.313, 0.038, 0.),
                Some((-1.735, -1.313, 0.038, 0.)),
            ),
            "nordic_viking" => ((-1.5, 0.804, 0.367, 0.), Some((1.5, 0.804, 0.367, 0.))),
            "ironforge_guild" => ((1.501, 0.804, 0.367, 0.), None),
            _ => return None,
        });
    }
    Some(match style {
        "west_europe" => ((0.138, 1.124, 0.038, -0.77), None),
        "steppe_nomad" => (
            (-1.296, 0.903, 0.038, 0.),
            Some((0.105, 1.129, 0.064, -0.77)),
        ),
        "east_asia" => (
            (0.244, 1.12, 0.059, -0.77),
            Some((-0.254, 1.13, 0.059, -0.77)),
        ),
        "desert_oasis" => (
            (-1.10, 0.55, 0.038, -0.77),
            Some((1.099, 0.893, 0.038, -1.45)),
        ),
        "nordic_viking" => ((0.848, 0.593, 0.038, -0.77), Some((-1.25, 1.11, 0.038, 0.))),
        "meso_sun" => ((-0.147, 0.462, 1.49, -0.56), None),
        "byzantine_med" => (
            (0.954, 1.145, 0.095, -0.77),
            Some((-0.45, 0.50, 0.038, -0.77)),
        ),
        "ironforge_guild" => (
            (-0.05, 1.134, 0.038, 0.),
            Some((-0.735, 0.848, 0.038, -0.77)),
        ),
        _ => return None,
    })
}

pub(super) fn assistants(
    roster: &mut Roster,
    root: &Transform,
    style: &str,
    id: u32,
    stock: Stock,
    passage: bool,
) {
    if stock == Stock::Closed {
        return;
    }
    let Some((one, two)) = counters(style, passage) else {
        return;
    };
    let offer = |roster: &mut Roster, (x, z, y, yaw): Pitch, extra| {
        // Different work rhythms read even when the team swatches are tiny.
        let job = match (style, extra) {
            ("steppe_nomad" | "nordic_viking" | "ironforge_guild", false) => Trade::Porter,
            ("meso_sun", false) | ("east_asia" | "desert_oasis", true) => Trade::Herbalist,
            (_, true) => Trade::Fruit,
            _ => Trade::Cloth,
        };
        let socket = Transform::from_xyz(x, y, z)
            .with_rotation(Quat::from_rotation_y(yaw))
            .with_scale(Vec3::splat(0.855));
        roster.at(id, root.mul_transform(socket), job, extra);
    };
    offer(roster, one, false);
    if stock == Stock::Abundant
        && let Some(pitch) = two
    {
        offer(roster, pitch, true);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use bevy::mesh::VertexAttributeValues;

    #[test]
    fn cross_street_pitches_allow_room_for_arms_in_each_shop() {
        for style in [
            "west_europe",
            "east_asia",
            "steppe_nomad",
            "byzantine_med",
            "desert_oasis",
            "meso_sun",
            "nordic_viking",
            "ironforge_guild",
        ] {
            let (one, two) = counters(style, true).expect("staffed court");
            assert_eq!(two.is_none(), style == "ironforge_guild");
            for (x, z, _, _) in [Some(one), two].into_iter().flatten() {
                assert!((1.18..1.82).contains(&x.abs()) && (-1.36..1.17).contains(&z));
            }
        }
        assert!(counters("missing", true).is_none());
    }

    #[test]
    fn signs_leave_both_lanes_clear_after_a_quarter_turn() {
        let root = Transform::from_rotation(Quat::from_rotation_y(std::f32::consts::FRAC_PI_2));
        let mut street = Street::default();
        for sign in [Sign::Boards, Sign::Bunting(0)] {
            street.threshold(&root, 2., 0., sign, Some("west_europe"));
        }
        for crew in [
            Vec2::new(-2., 1.),
            Vec2::new(0.7, -1.6),
            Vec2::new(0., 0.45),
            Vec2::new(0., -2.5),
        ] {
            street.repair(&root, 2., crew, true);
        }
        assert_eq!(street.next.len(), 7);
        let mut batch = crate::life::Batch::default();
        for fixture in street.next {
            batch.add(fixture);
        }
        let mesh = batch.finish();
        let Some(VertexAttributeValues::Float32x3(points)) =
            mesh.attribute(Mesh::ATTRIBUTE_POSITION)
        else {
            panic!("missing sign geometry");
        };
        for &[x, _, z] in points {
            assert!(x.abs() < 1.5 && (1.006..2.).contains(&z.abs()));
        }
    }

    #[test]
    fn a_saved_receipt_is_not_permanent_market_activity() {
        assert!(unloading(800, 800));
        assert!(unloading(800 + 24 * SIM_TPS - 1, 800));
        assert!(!unloading(800 + 24 * SIM_TPS, 800));
        assert!(!unloading(799, 800));
    }

    #[test]
    fn visible_damage_repairs_and_private_alarm_have_distinct_fronts() {
        let mut day = Day {
            alarm: true,
            owner: Some(1),
            ..Default::default()
        };
        let mut e = EntityView {
            id: 33,
            owner_id: 0,
            ..Default::default()
        };
        assert!(!day.boarded(&e));
        e.hp_permille = 599;
        assert!(day.boarded(&e));
        day.repairs
            .extend([(33, Vec2::new(4000., 0.)), (33, Vec2::new(-565., 2283.))]);
        let crew = day.crew(&e).unwrap();
        assert!(crew.y > 2. && crew.x < 0.);
        let root = Transform::from_rotation(Quat::from_rotation_y(3.0));
        let mut street = Street::default();
        street.repair(&root, 1., crew, false);
        assert!(street.next[0].frame.translation.z > 0.9);
        e.hp_permille = 1000;
        assert_eq!(day.crew(&e), None);
        assert!(!day.boarded(&e));
        e.owner_id = 1;
        assert!(day.boarded(&e));
        day.alarm = false;
        assert!(!day.boarded(&e));
    }
}
