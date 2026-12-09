use crate::ai::{
    OrderBudget, TacticalFrame,
    battlefield::{distance_sq, distance_to_point, square},
    civic_herding::{move_to, threatened},
    has_tag, hostile_countdown,
    scout_memory::position,
    targeting::sacred_interception_from,
};
use crate::engine::VisibleEntityView as Unit;
use crate::math::normalize_milli;
use empire_contracts::generated::{
    AIDifficulty, EntityActionState as Action, EntityKind, SimCommand, Vec2i, VictoryCountdownKind,
};
use std::cmp::Reverse;
use std::collections::BTreeMap;

#[cfg(test)]
#[path = "tests/civic_monks.rs"]
mod tests;

#[derive(Clone, Copy, serde::Deserialize, serde::Serialize)]
struct Assignment {
    target: u32,
    until: u32,
}

#[derive(Default, Clone, serde::Deserialize, serde::Serialize)]
pub(super) struct CivicMonks {
    orders: BTreeMap<u32, Assignment>,
    captures: BTreeMap<u32, Assignment>,
    guarded: BTreeMap<u32, u32>,
    convert_after: BTreeMap<u32, u32>,
    escort_after: BTreeMap<u32, u32>,
}

#[derive(Clone, Copy, PartialEq)]
enum Interaction {
    Move,
    Attack,
    Gather,
}

fn tagged(frame: &TacticalFrame<'_>, unit: &Unit, tags: &[&str]) -> bool {
    let def = if unit.owner_id == frame.view.player_id {
        frame.definition(unit)
    } else {
        frame.enemy_definition(unit)
    };
    def.is_some_and(|d| tags.iter().any(|tag| has_tag(d, tag)))
}

fn ready(unit: &Unit) -> bool {
    matches!(unit.action, Action::Idle | Action::Moving)
}

fn friendly_sacred_countdown(frame: &TacticalFrame<'_>) -> bool {
    frame
        .view
        .victory_countdown
        .as_ref()
        .is_some_and(|c| c.kind == VictoryCountdownKind::SacredSites)
        && hostile_countdown(frame.view).is_none()
}

fn friendly_sacred_owner(frame: &TacticalFrame<'_>, site: &Unit) -> bool {
    site.sacred_owner_id.is_some_and(|owner| {
        owner == frame.view.player_id
            || frame.view.allied_player_ids.contains(&owner)
                && frame
                    .view
                    .other_players
                    .iter()
                    .any(|seat| seat.player_id == owner && seat.team == frame.view.team)
    })
}

fn needs_stop(monk: &Unit) -> bool {
    monk.action != Action::Idle || monk.queued_waypoints || monk.target_entity_id.is_some()
}

impl CivicMonks {
    pub(super) fn reserve_sacred_guard(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        difficulty: AIDifficulty,
    ) {
        if difficulty != AIDifficulty::Grandmaster || !friendly_sacred_countdown(frame) {
            return;
        }
        // Reserve one monk already on a friendly site. Prefer one that needn't
        // break an active order, then the one furthest inside the capture circle.
        let Some((_, _, _, guard)) = frame
            .view
            .visible_objectives
            .iter()
            .filter(|site| friendly_sacred_owner(frame, site))
            .flat_map(|site| {
                frame
                    .own
                    .near(&position(site), 3000)
                    .into_iter()
                    .copied()
                    .filter(|monk| {
                        monk.is_complete
                            && monk.hp > 0
                            && monk.garrisoned_in_id.is_none()
                            && tagged(frame, monk, &["monk"])
                    })
                    .map(move |monk| (needs_stop(monk), distance_sq(monk, site), monk.id, monk))
            })
            .min_by_key(|(stop, distance, id, _)| (*stop, *distance, *id))
        else {
            return;
        };
        if !needs_stop(guard)
            || budget.issue(
                SimCommand::Stop {
                    player_id: frame.view.player_id,
                    queued: None,
                    entity_ids: vec![guard.id],
                },
                None,
            )
        {
            self.orders.remove(&guard.id);
            self.captures.remove(&guard.id);
        }
        budget.hold(&[guard.id]);
    }

    pub fn manage(&mut self, frame: &TacticalFrame<'_>, budget: &mut OrderBudget<'_>) {
        if frame.rules.micro_depth == 0 {
            return;
        }
        let monks: Vec<_> = frame
            .own
            .items()
            .iter()
            .copied()
            .filter(|u| tagged(frame, u, &["monk", "healer"]))
            .collect();
        if monks.is_empty() {
            return;
        }
        let now = frame.view.tick;
        let player = frame.view.player_id;
        let friendly_clock = friendly_sacred_countdown(frame);
        let sites: Vec<_> = frame
            .view
            .visible_objectives
            .iter()
            .chain(frame.resources.sacred())
            .chain(&frame.view.visible_enemies)
            .filter(|site| {
                !friendly_clock
                    && site.owner_id != player
                    && !friendly_sacred_owner(frame, site)
                    && tagged(frame, site, &["sacred_site"])
                    && !frame
                        .enemies
                        .any(&position(site), 3000, |g| tagged(frame, g, &["monk"]))
            })
            .collect();
        let mut reserved: BTreeMap<_, _> = monks
            .iter()
            .filter_map(|u| {
                let order = self.orders.get(&u.id)?;
                (order.until > now || matches!(u.action, Action::Gathering | Action::Attacking))
                    .then_some((order.target, u.id))
            })
            .collect();
        let can_respond =
            |m: &&Unit| budget.available(m.id) && ready(m) && tagged(frame, m, &["monk"]);
        let interrupt = sacred_interception_from(
            frame.view,
            sites.iter().copied().filter(|s| {
                !threatened(frame, &position(s))
                    && monks
                        .iter()
                        .copied()
                        .filter(can_respond)
                        .any(|m| frame.safe_leg(&position(m), &position(s)))
            }),
        );
        let responder = interrupt
            .and_then(|s| {
                monks
                    .iter()
                    .copied()
                    .filter(can_respond)
                    .filter(|m| frame.safe_leg(&position(m), &position(s)))
                    .min_by_key(|m| (distance_sq(m, s), m.id))
            })
            .map(|m| m.id);
        for monk in monks {
            if !budget.available(monk.id) || !ready(monk) {
                continue;
            }
            if let Some(capture) = self.captures.get(&monk.id).copied()
                && (Some(monk.id) != responder || interrupt.is_some_and(|s| s.id == capture.target))
            {
                if let Some(site) = sites.iter().find(|s| {
                    s.id == capture.target
                        && distance_sq(monk, s) <= square(3000)
                        && !threatened(frame, &position(s))
                }) {
                    if now < capture.until {
                        reserved.insert(site.id, monk.id);
                        budget.hold(&[monk.id]);
                        continue;
                    }
                    self.guarded.insert(site.id, now + 1000);
                }
                self.captures.remove(&monk.id);
            }
            let free = |u: &Unit| reserved.get(&u.id).is_none_or(|id| *id == monk.id);
            let healthy = |u: &Unit| {
                free(u)
                    && frame.safe_leg(&position(monk), &position(u))
                    && !threatened(frame, &position(u))
            };
            let target = interrupt
                .filter(|_| Some(monk.id) == responder)
                .map(|u| (u, Interaction::Move))
                .or_else(|| wounded(frame, monk, free).map(|u| (u, Interaction::Attack)))
                .or_else(|| {
                    if !tagged(frame, monk, &["monk"]) {
                        return None;
                    }
                    if frame.view.treaty_remaining_ticks <= 0
                        && now >= *self.convert_after.get(&monk.id).unwrap_or(&0)
                    {
                        let enemies = frame.enemies.near(&position(monk), 7000);
                        let mut fighters = enemies.into_iter().copied().filter(|e| {
                            frame
                                .enemy_definition(e)
                                .is_some_and(|d| d.combat.is_some())
                        });
                        if let Some(first) = fighters.next()
                            && fighters.next().is_none()
                            && free(first)
                            && frame
                                .enemy_definition(first)
                                .is_some_and(|d| d.kind == EntityKind::Unit)
                            && !tagged(frame, first, &["king", "siege"])
                            && tagged(frame, first, &["cavalry", "heavy", "hero"])
                        {
                            return Some((first, Interaction::Attack));
                        }
                    }
                    frame
                        .resources
                        .sacred()
                        .filter(|e| {
                            e.owner_id == -1
                                && tagged(frame, e, &["relic"])
                                && healthy(e)
                                && frame.own.items().iter().any(|b| {
                                    b.is_complete
                                        && tagged(frame, b, &["religious"])
                                        && frame.safe_leg(&position(e), &position(b))
                                })
                        })
                        .min_by_key(|e| (distance_sq(monk, e), e.id))
                        .map(|e| (e, Interaction::Gather))
                        .or_else(|| {
                            sites
                                .iter()
                                .copied()
                                .filter(|s| {
                                    healthy(s) && now >= *self.guarded.get(&s.id).unwrap_or(&0)
                                })
                                .min_by_key(|e| (distance_sq(monk, e), e.id))
                                .map(|s| (s, Interaction::Move))
                        })
                });
            let Some((target, interaction)) = target else {
                if now >= *self.escort_after.get(&monk.id).unwrap_or(&0)
                    && escort(frame, budget, monk)
                {
                    self.escort_after.insert(monk.id, now + 120);
                }
                continue;
            };
            let next = Assignment {
                target: target.id,
                until: now + 100,
            };
            if interaction == Interaction::Move && distance_sq(monk, target) <= square(3000) {
                if monk.action == Action::Moving
                    && !budget.issue(
                        SimCommand::Stop {
                            player_id: player,
                            queued: None,
                            entity_ids: vec![monk.id],
                        },
                        None,
                    )
                {
                    continue;
                }
                self.captures.insert(monk.id, next);
                self.orders.insert(monk.id, next);
                reserved.insert(target.id, monk.id);
                budget.hold(&[monk.id]);
                continue;
            }
            if self
                .orders
                .get(&monk.id)
                .is_some_and(|o| o.target == target.id && o.until > now)
            {
                budget.hold(&[monk.id]);
                continue;
            }
            let issued = match interaction {
                Interaction::Move => move_to(frame, budget, monk, position(target)),
                Interaction::Attack => budget.issue(
                    SimCommand::AttackTarget {
                        player_id: player,
                        queued: None,
                        entity_ids: vec![monk.id],
                        target_entity_id: target.id,
                    },
                    None,
                ),
                Interaction::Gather => budget.issue(
                    SimCommand::Gather {
                        player_id: player,
                        queued: None,
                        entity_ids: vec![monk.id],
                        resource_entity_id: target.id,
                    },
                    None,
                ),
            };
            if issued {
                self.orders.insert(monk.id, next);
                reserved.insert(target.id, monk.id);
                if interaction == Interaction::Attack && target.owner_id != player {
                    self.convert_after.insert(monk.id, now + 330);
                }
            }
        }
    }
}

fn wounded<'a>(
    frame: &TacticalFrame<'a>,
    monk: &Unit,
    free: impl Fn(&Unit) -> bool,
) -> Option<&'a Unit> {
    let priority = |u: &Unit| {
        2 * i32::from(tagged(frame, u, &["hero", "heavy_cavalry", "cavalry"]))
            + i32::from(tagged(frame, u, &["infantry", "melee"]))
    };
    frame
        .own
        .near(&position(monk), 12000)
        .into_iter()
        .copied()
        .filter(|e| {
            e.id != monk.id
                && frame.definition(e).is_some_and(|d| {
                    d.kind == EntityKind::Unit
                        && (d.combat.is_some() || has_tag(d, "hero"))
                        && d.health.is_some()
                        && d.gatherer.is_none()
                        && !has_tag(d, "siege")
                        && !has_tag(d, "ship")
                })
                && i64::from(e.hp) * 100 < i64::from(e.max_hp) * 85
                && free(e)
                && frame.safe_leg(&position(monk), &position(e))
                && (distance_sq(monk, e) <= square(4000) || !threatened(frame, &position(e)))
        })
        .min_by(|a, b| {
            Reverse(priority(a))
                .cmp(&Reverse(priority(b)))
                .then_with(|| {
                    (i64::from(a.hp) * i64::from(b.max_hp))
                        .cmp(&(i64::from(b.hp) * i64::from(a.max_hp)))
                })
                .then_with(|| (distance_sq(monk, a), a.id).cmp(&(distance_sq(monk, b), b.id)))
        })
}

fn escort(frame: &TacticalFrame<'_>, budget: &mut OrderBudget<'_>, monk: &Unit) -> bool {
    let Some(home) = frame.home else { return false };
    let outside = || {
        frame
            .army
            .iter()
            .copied()
            .filter(|u| distance_sq(u, home) > square(10000))
    };
    if outside().take(2).count() < 2 {
        return false;
    }
    let Some(lead) = outside().min_by_key(|u| (distance_sq(monk, u), u.id)) else {
        return false;
    };
    let rear = normalize_milli(home.x - lead.x, home.y - lead.y);
    let target = Vec2i {
        x: lead.x + 4 * rear.0,
        y: lead.y + 4 * rear.1,
    };
    distance_to_point(monk, &target) > square(2500)
        && !threatened(frame, &target)
        && frame.safe_leg(&position(monk), &target)
        && move_to(frame, budget, monk, target)
}
