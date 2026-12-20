//! A trade vignette lives inside a known model socket. Never stand a figure
//! in front of the collision box: the street and the bridge must stay clear.
use super::{Fixture, Piece, Stock, Street};
use bevy::prelude::*;
use empire_contracts::generated::ResidentCounts;

const LIMIT: usize = 24;

#[derive(Clone, Copy, Debug, PartialEq)]
pub(super) enum Trade {
    Cloth,
    Fruit,
    Porter,
    Herbalist,
}

impl Trade {
    // Coordinates are AFTER the fair's two fit transforms in ford_square.py.
    // On the granary the shop fills the whole lower arcade: work instead
    // happens beside the suspended crate or in front of the drying rail.
    pub(super) fn socket(self) -> Transform {
        let (x, y, z, yaw) = match self {
            Self::Cloth => (-0.945, 0.092, 0.828, 0.),
            Self::Fruit => (0.471, 0.092, 0.843, 0.),
            Self::Porter => (-0.107, 2.417, 0.593, -std::f32::consts::FRAC_PI_2),
            Self::Herbalist => (0.056, 2.417, 0.211, 0.),
        };
        Transform::from_xyz(x, y, z).with_rotation(Quat::from_rotation_y(yaw))
    }
}

#[derive(Default)]
pub(super) struct Roster {
    limit: usize,
    pub(super) active: usize,
    candidates: Vec<((bool, u32), Fixture)>,
}

impl Roster {
    // Markets and storage have no individual workplace slots in desktop_v1.
    // Show trades, not invented selectable workers or another army of people.
    pub(super) fn begin(&mut self, counts: Option<&ResidentCounts>) {
        self.candidates.clear();
        self.limit = counts
            .map_or(0, |n| (n.working + n.hauling + n.idle) as usize)
            .min(LIMIT);
    }

    pub(super) fn at(&mut self, id: u32, frame: Transform, job: Trade, extra: bool) {
        if self.limit > 0 {
            self.candidates.push(((extra, id), Fixture { frame, piece: Piece::Merchant(job) }));
        }
    }

    pub(super) fn offer(
        &mut self,
        id: u32,
        root: &Transform,
        market: bool,
        lot: u32,
        stock: Stock,
    ) {
        if self.limit == 0 || stock == Stock::Closed {
            return;
        }
        let mut add = |job: Trade, extra: bool| {
            let frame = root.mul_transform(job.socket());
            self.at(id, frame, job, extra);
        };
        if market {
            let (main, other) = if lot.is_multiple_of(2) {
                (Trade::Cloth, Trade::Fruit)
            } else {
                (Trade::Fruit, Trade::Cloth)
            };
            add(main, false);
            if stock == Stock::Abundant {
                add(other, true);
            }
        } else {
            // Missing shop meshes fall back to plain grain storage, which
            // has no such sockets. Don't leave a porter on the fallback roof.
            let exists = crate::actors::v2_exists;
            match crate::houses::store_kind(lot) {
                "tally" if exists("patina/assets/models/lot-tally.glb") => {
                    add(Trade::Porter, false)
                }
                "herbal" if exists("patina/assets/models/lot-herbal.glb") => {
                    add(Trade::Herbalist, false)
                }
                _ => {}
            }
        }
    }

    pub(super) fn fill(&mut self, street: &mut Street) {
        // An ECS archetype move must not pull a busy seller across the town.
        self.candidates.sort_unstable_by_key(|&(key, _)| key);
        let count = self.limit.min(self.candidates.len());
        if self.active != count {
            debug!(target:"empire_client::render::battlefield",
                "market: {count} assistants among {} pitches, cap {}", self.candidates.len(), self.limit);
            self.active = count;
        }
        street
            .next
            .extend(self.candidates.iter().take(self.limit).map(|&(_, f)| f));
    }
}

#[test]
fn one_counter_before_a_second_seller_and_nobody_in_a_deserted_market() {
    let mut people = ResidentCounts {
        idle: 2,
        working: 0,
        hauling: 0,
        sheltered: 12,
        drafted: 7,
    };
    let mut roster = Roster::default();
    let mut show = |people: Option<&ResidentCounts>| {
        roster.begin(people);
        let mut street = Street::default();
        for id in (1..50).rev() {
            let stock = if id == 1 {
                Stock::Closed
            } else {
                Stock::Abundant
            };
            roster.offer(
                id,
                &Transform::from_xyz(id as f32 * 4., 0., 0.),
                true,
                0,
                stock,
            );
        }
        roster.fill(&mut street);
        street
            .next
            .into_iter()
            .map(|f| (f.frame.translation.x / 4.).round() as u32)
            .collect::<Vec<_>>()
    };
    assert_eq!(show(Some(&people)), [2, 3]);
    people.idle = 0;
    assert!(show(Some(&people)).is_empty());
    people.hauling = 50;
    assert_eq!(show(Some(&people)).len(), LIMIT);
    assert!(show(None).is_empty());
}
