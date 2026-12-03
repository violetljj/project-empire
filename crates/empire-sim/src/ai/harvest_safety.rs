use super::battlefield::square;
use super::{SpatialBuckets, TacticalFrame, primary_weapon};
use crate::engine::VisibleEntityView as Unit;
use empire_contracts::generated::{EntityKind, Vec2i};
use std::collections::BTreeMap;

#[derive(Clone, Copy, serde::Deserialize, serde::Serialize)]
struct RaidSighting {
    x: i32,
    y: i32,
    reach: i32,
    until: u32,
}

#[derive(serde::Deserialize, serde::Serialize)]
pub struct HarvestSafety {
    raiders: BTreeMap<u32, RaidSighting>,
    #[serde(skip, default = "empty_positions")]
    positions: SpatialBuckets<RaidSighting>,
    #[serde(skip)]
    max_reach: i32,
}

fn empty_positions() -> SpatialBuckets<RaidSighting> {
    SpatialBuckets::new(Vec::new(), |r: &RaidSighting| (r.x, r.y))
}

impl Default for HarvestSafety {
    fn default() -> Self {
        Self {
            raiders: BTreeMap::new(),
            positions: empty_positions(),
            max_reach: 0,
        }
    }
}

impl HarvestSafety {
    pub(super) fn capture_save(&self) -> Self {
        Self {
            raiders: self.raiders.clone(),
            ..Self::default()
        }
    }

    /// Keep a brief memory of a raider disappearing between rounds of sight.
    /// A covered workface is checked locally. An open workface also checks the
    /// loaded part of the trip toward its friendly drop-off.
    pub fn observe(&mut self, frame: &TacticalFrame<'_>) {
        let tick = frame.view.tick;
        self.raiders.retain(|_, r| r.until > tick);
        for &enemy in frame.enemies.items() {
            let Some(def) = frame
                .enemy_definition(enemy)
                .filter(|def| def.kind == EntityKind::Unit && def.gatherer.is_none())
            else {
                continue;
            };
            let Some(weapon) = primary_weapon(def) else {
                continue;
            };
            self.raiders.insert(
                enemy.id,
                RaidSighting {
                    x: enemy.x,
                    y: enemy.y,
                    reach: weapon.max_range_milli + 1200,
                    until: tick + 140,
                },
            );
        }
        let contacts: Vec<_> = self.raiders.values().copied().collect();
        self.max_reach = contacts
            .iter()
            .map(|r| (r.reach + 2200).max(5900))
            .max()
            .unwrap_or(0);
        self.positions = SpatialBuckets::new(contacts, |r| (r.x, r.y));
    }

    pub fn exposed(&self, node: &Unit, depot: &Unit, guard_range: i32) -> bool {
        if self.raiders.is_empty() {
            return false;
        }
        let (dx, dy) = (
            i128::from(node.x) - i128::from(depot.x),
            i128::from(node.y) - i128::from(depot.y),
        );
        let length = dx * dx + dy * dy;
        let covered = guard_range > 0 && length <= square(guard_range);
        let mid = if covered {
            Vec2i {
                x: node.x,
                y: node.y,
            }
        } else {
            Vec2i {
                x: (i128::from(depot.x) + dx / 2) as i32,
                y: (i128::from(depot.y) + dy / 2) as i32,
            }
        };
        let extent = if covered {
            0
        } else {
            (dx.abs() + dy.abs() + 1) / 2
        };
        let reach = (extent + i128::from(self.max_reach)).min(i128::from(i32::MAX)) as i32;
        self.positions.any(&mid, reach, |raider| {
            let radius = if covered {
                raider.reach.max(2350)
            } else {
                (raider.reach + 2200).max(5900)
            };
            let (rx, ry) = (
                i128::from(raider.x) - i128::from(depot.x),
                i128::from(raider.y) - i128::from(depot.y),
            );
            let fraction = if covered {
                1000
            } else {
                (1000 * (rx * dx + ry * dy) / length.max(1)).clamp(350, 1000)
            };
            let (x, y) = (dx * fraction / 1000 - rx, dy * fraction / 1000 - ry);
            x * x + y * y < square(radius)
        })
    }
}
