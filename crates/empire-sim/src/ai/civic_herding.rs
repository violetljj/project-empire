use super::battlefield::{distance_sq, distance_to_point, square};
use super::scout_memory::position;
use super::{OrderBudget, SpatialBuckets, TacticalFrame, has_tag, primary_weapon};
use crate::engine::VisibleEntityView as Unit;
use crate::math::milli_to_tile;
use empire_contracts::generated::{EntityActionState as Action, EntityKind, SimCommand, Vec2i};
use std::collections::{BTreeMap, BTreeSet};

#[derive(Default, Clone, serde::Deserialize, serde::Serialize)]
pub struct CivicHerding {
    shepherd: Option<Shepherd>,
    pastures: BTreeMap<u32, (Vec2i, u32)>,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct Shepherd {
    scout: u32,
    sheep: u32,
    until: u32,
}

impl CivicHerding {
    pub fn manage(&mut self, frame: &TacticalFrame<'_>, budget: &mut OrderBudget<'_>) {
        if frame.rules.micro_depth == 0 {
            return;
        }
        let Some(&home) = frame.own.items().iter().find(|&&unit| {
            unit.is_complete
                && frame.definition(unit).is_some_and(|def| {
                    has_tag(def, "town_center")
                        || def.production.as_ref().is_some_and(|p| p.can_advance_age)
                })
        }) else {
            return;
        };
        let tick = frame.view.tick;
        let flock: Vec<_> = frame
            .own
            .items()
            .iter()
            .copied()
            .filter(|e| {
                frame
                    .definition(e)
                    .is_some_and(|def| has_tag(def, "herdable"))
                    && e.resource_remaining.unwrap_or(1) > 0
            })
            .collect();
        let present: BTreeSet<_> = flock.iter().map(|e| e.id).collect();
        self.pastures.retain(|id, _| present.contains(id));
        let stray = flock
            .iter()
            .copied()
            .filter(|e| {
                intact(frame, e)
                    && e.action == Action::Idle
                    && distance_sq(home, e) > square(4300)
                    && self
                        .pastures
                        .get(&e.id)
                        .is_none_or(|(_, until)| tick >= *until)
                    && budget.available(e.id)
                    && frame.safe_leg(&position(e), &position(home))
            })
            .min_by_key(|e| (distance_sq(home, e), e.id));

        if let Some(stray) = stray {
            let occupied: Vec<_> = flock
                .into_iter()
                .filter(|e| e.id != stray.id)
                .map(|e| {
                    if e.action == Action::Moving
                        && let Some((point, _)) = self.pastures.get(&e.id)
                    {
                        point.clone()
                    } else {
                        position(e)
                    }
                })
                .collect();
            if let Some(target) = pasture(frame, home, stray, &occupied)
                && move_to(frame, budget, stray, target.clone())
            {
                self.pastures.insert(stray.id, (target, tick + 120));
            }
        }

        let mut scouts = frame
            .own
            .items()
            .iter()
            .copied()
            .filter(|e| {
                matches!(e.action, Action::Idle | Action::Moving)
                    && budget.available(e.id)
                    && frame
                        .definition(e)
                        .is_some_and(|def| has_tag(def, "scout") || has_tag(def, "light_cavalry"))
                    && !threatened(frame, &position(e))
            })
            .peekable();
        if scouts.peek().is_none() {
            return;
        }
        let resources = SpatialBuckets::new(frame.resources.reports().collect(), |e| (e.x, e.y));
        let mut chosen = None;
        for scout in scouts {
            let vision = frame
                .definition(scout)
                .map_or(0, |def| def.vision_radius_tiles);
            let from = position(scout);
            for &sheep in resources.near(&from, (vision + 2) * 1000) {
                let dx = milli_to_tile(sheep.x) - milli_to_tile(scout.x);
                let dy = milli_to_tile(sheep.y) - milli_to_tile(scout.y);
                if sheep.owner_id != -1
                    || square(dx) + square(dy) > square(vision)
                    || !intact(frame, sheep)
                    || distance_sq(home, sheep) <= square(4500)
                    || !frame.safe_leg(&from, &position(sheep))
                    || threatened(frame, &position(sheep))
                {
                    continue;
                }
                let distance = distance_sq(scout, sheep);
                if chosen.is_none_or(|(_, _, best)| distance < best) {
                    chosen = Some((scout, sheep, distance));
                }
            }
        }
        let Some((scout, sheep, distance)) = chosen else {
            return;
        };
        if distance <= square(3000)
            || self.shepherd.as_ref().is_some_and(|order| {
                order.scout == scout.id
                    && order.sheep == sheep.id
                    && order.until > tick
                    && scout.action == Action::Moving
            })
        {
            budget.hold(&[scout.id]);
        } else if move_to(frame, budget, scout, position(sheep)) {
            self.shepherd = Some(Shepherd {
                scout: scout.id,
                sheep: sheep.id,
                until: tick + 100,
            });
        }
    }
}

fn intact(frame: &TacticalFrame<'_>, sheep: &Unit) -> bool {
    let definition = if sheep.owner_id == frame.view.player_id {
        frame.definition(sheep)
    } else {
        frame.enemy_definition(sheep)
    };
    definition.is_some_and(|def| has_tag(def, "herdable"))
        && sheep.resource_remaining.is_none_or(|amount| {
            amount
                >= frame
                    .definition(sheep)
                    .and_then(|def| def.resource_node.as_ref())
                    .map_or(1, |node| node.initial_amount)
        })
}

pub(super) fn threatened(frame: &TacticalFrame<'_>, at: &Vec2i) -> bool {
    frame
        .enemies
        .any(at, 5000.max(frame.ranges.reach + 1500), |enemy| {
            frame.enemy_definition(enemy).is_some_and(|def| {
                def.gatherer.is_none()
                    && primary_weapon(def).is_some_and(|weapon| {
                        distance_to_point(enemy, at)
                            <= square(5000.max(weapon.max_range_milli + 1500))
                    })
            })
        })
}

fn pasture(
    frame: &TacticalFrame<'_>,
    home: &Unit,
    sheep: &Unit,
    occupied: &[Vec2i],
) -> Option<Vec2i> {
    let footprint = &frame.definition(home)?.footprint;
    let half_x = footprint.tiles_x.unwrap_or(1) * 500;
    let half_y = footprint.tiles_y.unwrap_or(1) * 500;
    let blocks = |point: &Vec2i| {
        frame.own.items().iter().any(|e| {
            e.id != home.id
                && frame.definition(e).is_some_and(|def| {
                    def.kind == EntityKind::Building
                        && (point.x - e.x).abs() < def.footprint.tiles_x.unwrap_or(1) * 500 + 650
                        && (point.y - e.y).abs() < def.footprint.tiles_y.unwrap_or(1) * 500 + 650
                })
        })
    };
    let from = position(sheep);
    [-1, 1]
        .into_iter()
        .flat_map(|sign| {
            [0, -1, 1].into_iter().flat_map(move |offset| {
                [
                    Vec2i {
                        x: home.x + sign * (half_x + 850),
                        y: home.y + offset * 1000.max(half_y - 350),
                    },
                    Vec2i {
                        x: home.x + offset * 1000.max(half_x - 350),
                        y: home.y + sign * (half_y + 850),
                    },
                ]
            })
        })
        .filter(|p| {
            (500..=frame.view.map_width * 1000 - 500).contains(&p.x)
                && (500..=frame.view.map_height * 1000 - 500).contains(&p.y)
                && frame.safe_leg(&from, p)
                && occupied
                    .iter()
                    .all(|q| square(p.x - q.x) + square(p.y - q.y) >= square(1450))
                && !blocks(p)
        })
        .min_by_key(|p| distance_to_point(sheep, p))
}

pub(super) fn move_to(
    frame: &TacticalFrame<'_>,
    budget: &mut OrderBudget<'_>,
    unit: &Unit,
    target: Vec2i,
) -> bool {
    budget.issue(
        SimCommand::Move {
            player_id: frame.view.player_id,
            queued: None,
            entity_ids: vec![unit.id],
            target,
            formation: None,
            line_end: None,
            facing_milli_deg: None,
        },
        None,
    )
}
