use super::battlefield::{distance_to_point, movement_speed, square};
use super::scout_memory::position;
use super::{OrderBudget, TacticalFrame, can_storm, has_tag};
use crate::engine::VisibleEntityView as Unit;
use empire_contracts::generated::{
    CampaignDirective, CampaignDirectiveKind, EntityActionState, SimCommand, Vec2i,
};
use std::cmp::Reverse;
use std::collections::{BTreeMap, BTreeSet};

#[path = "campaign_orders.rs"]
mod orders;
use orders::{FieldOrder, center, detour, field_order, objective};

#[cfg(test)]
#[path = "fixtures/campaign_test.rs"]
mod tests;

#[derive(Clone, Debug, serde::Deserialize, serde::Serialize)]
pub struct FieldDirective {
    pub order: CampaignDirective,
    pub winter_raid: Option<WinterRaid>,
    pub returning_members: Option<BTreeSet<u32>>,
    pub breach_target: Option<Unit>,
}

impl From<CampaignDirective> for FieldDirective {
    fn from(order: CampaignDirective) -> Self {
        Self {
            order,
            winter_raid: None,
            returning_members: None,
            breach_target: None,
        }
    }
}

#[derive(Clone, Debug, serde::Deserialize, serde::Serialize)]
pub struct WinterRaid {
    pub members: BTreeSet<u32>,
    pub target_id: u32,
    pub rally: Vec2i,
    pub returning: bool,
    pub return_deadline: Option<u32>,
}

pub struct CampaignCommandInput<'a> {
    pub explicit: bool,
    pub screen_ids: &'a [u32],
}

impl Default for CampaignCommandInput<'_> {
    fn default() -> Self {
        Self {
            explicit: true,
            screen_ids: &[],
        }
    }
}

/// Keeps the original roster and order discipline until the mission changes.
#[derive(Default, Clone, serde::Deserialize, serde::Serialize)]
pub struct CampaignCommander {
    mission: Option<(CampaignDirective, bool)>,
    withdrawing: bool,
    members: BTreeSet<u32>,
    initial_count: usize,
    lost_count: usize,
    last: BTreeMap<u32, (FieldOrder, u32)>,
}

impl CampaignCommander {
    pub fn reset(&mut self) {
        *self = Self::default();
    }

    pub fn run(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        directive: &mut FieldDirective,
        input: CampaignCommandInput<'_>,
    ) {
        let mut mission = directive.order.clone();
        if !input.explicit {
            // An autonomous expedition may switch from seizing to holding mid-mission.
            mission.kind = CampaignDirectiveKind::SeizeHold;
        }
        let mission = (mission, input.explicit);
        if self.mission.as_ref() != Some(&mission) {
            self.reset();
            self.mission = Some(mission);
        }
        if self.initial_count == 0 {
            self.enlist(frame, budget, directive, &input);
        }
        let field: Vec<_> = frame
            .army
            .iter()
            .copied()
            .filter(|unit| {
                unit.hp > 0
                    && unit.action != EntityActionState::Dead
                    && self.members.contains(&unit.id)
            })
            .collect();
        if self.initial_count.saturating_sub(field.len()) > self.lost_count {
            // PlayerView carries the seat-local liveness observer, including passengers.
            let previous = self.members.len();
            self.members
                .retain(|id| frame.view.living_campaign_member(*id));
            self.lost_count += previous - self.members.len();
        }
        if directive
            .winter_raid
            .as_ref()
            .is_some_and(|raid| raid.returning)
            || directive.returning_members.is_some()
            || self.lost_count > 0
                && 100 * self.lost_count as i128
                    >= self.initial_count as i128 * i128::from(directive.order.retreat_loss_pct)
        {
            self.withdrawing = true;
            if let Some(raid) = &mut directive.winter_raid {
                raid.returning = true;
            } else if !input.explicit {
                directive
                    .returning_members
                    .get_or_insert_with(|| self.members.clone());
            }
        }
        let troops: Vec<_> = field
            .into_iter()
            .filter(|u| budget.available(u.id))
            .collect();
        if troops.is_empty() {
            return;
        }
        let siege = directive
            .breach_target
            .as_ref()
            .filter(|_| !self.withdrawing)
            .and_then(|target| {
                let contact = frame
                    .view
                    .visible_enemies
                    .iter()
                    .find(|u| u.id == target.id);
                can_storm(frame, &troops, contact.unwrap_or(target)).then_some((target, contact))
            });
        let command = if self.withdrawing {
            let rally = directive
                .winter_raid
                .as_ref()
                .map(|raid| raid.rally.clone())
                .or_else(|| frame.home.map(position))
                .unwrap_or_else(|| center(&troops));
            FieldOrder::march(rally, 2500, false)
        } else if let Some((target, contact)) = siege {
            contact.map_or_else(
                || FieldOrder::march(position(target), 1600, true),
                FieldOrder::attack,
            )
        } else {
            field_order(frame, directive, &troops)
        };
        let breach_id = siege.map(|(target, _)| target.id);
        let avoid = directive.order.avoid_castles;
        let defended = avoid
            && !frame
                .forts
                .safe_leg(&command.goal, &command.goal, breach_id);
        let (blocked, direct): (Vec<_>, Vec<_>) = troops.iter().copied().partition(|u| {
            defended || avoid && !frame.forts.safe_leg(&position(u), &command.goal, breach_id)
        });
        if self.withdrawing {
            budget.spend_emergency_reserve(true);
        }
        self.send(frame, budget, &direct, &command);
        if !blocked.is_empty() {
            let post = detour(frame, &center(&blocked), &command.goal);
            let (routed, stranded): (Vec<_>, Vec<_>) = blocked.into_iter().partition(|u| {
                post.as_ref()
                    .is_some_and(|p| frame.safe_leg(&position(u), p))
            });
            if let Some(post) = post {
                self.send(frame, budget, &routed, &FieldOrder::march(post, 850, false));
            }
            self.halt(frame, budget, &stranded);
        }
        budget.hold(&troops.iter().map(|u| u.id).collect::<Vec<_>>());
        if self.withdrawing {
            budget.spend_emergency_reserve(false);
        }
    }

    fn enlist(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &OrderBudget<'_>,
        directive: &FieldDirective,
        input: &CampaignCommandInput<'_>,
    ) {
        let assigned = directive
            .returning_members
            .as_ref()
            .or(directive.winter_raid.as_ref().map(|raid| &raid.members));
        if let Some(assigned) = assigned {
            self.members.clone_from(assigned);
        } else {
            let mut field: Vec<_> = frame
                .army
                .iter()
                .copied()
                .filter_map(|unit| {
                    let def = frame.definition(unit)?;
                    (unit.hp > 0 && def.locomotion.is_some()).then_some((unit, def))
                })
                .collect();
            if !input.explicit {
                let count = field.len();
                field.retain(|(unit, _)| budget.available(unit.id));
                if matches!(
                    directive.order.kind,
                    CampaignDirectiveKind::RaidEconomy | CampaignDirectiveKind::FeintPressure
                ) {
                    let target = objective(&directive.order);
                    field.retain(|(unit, def)| {
                        !input.screen_ids.contains(&unit.id)
                            && 2 * i64::from(unit.hp) >= i64::from(unit.max_hp)
                            && !has_tag(def, "siege")
                    });
                    field.sort_by_key(|(unit, def)| {
                        (
                            Reverse(movement_speed(def)),
                            distance_to_point(unit, &target),
                            unit.id,
                        )
                    });
                    field.truncate(8.min(count.div_ceil(3)).min(count.saturating_sub(1)));
                }
            }
            self.members = field.into_iter().map(|(unit, _)| unit.id).collect();
        }
        self.lost_count = if input.explicit {
            frame.view.campaign_army_count.map_or(0, |count| {
                (directive.order.initial_army_count.max(0) as usize).saturating_sub(count)
            })
        } else {
            0
        };
        self.initial_count = self.members.len() + self.lost_count;
    }

    fn send(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        troops: &[&Unit],
        order: &FieldOrder,
    ) {
        let now = frame.view.tick;
        let mut march = Vec::new();
        let mut arrived = Vec::new();
        for &unit in troops {
            let previous = self
                .last
                .get(&unit.id)
                .filter(|(last, _)| order.same_order(last));
            if !order.is_attack_target()
                && distance_to_point(unit, &order.goal) <= square(order.tolerance)
            {
                if unit.action == EntityActionState::Attacking
                    || unit.action == EntityActionState::Moving && previous.is_none()
                {
                    arrived.push(unit);
                }
                continue;
            }
            if previous.is_none_or(|(_, tick)| !is_moving(unit) && now.saturating_sub(*tick) >= 40)
            {
                march.push(unit.id);
            }
        }
        if !march.is_empty()
            && budget.issue(order.command(frame.view.player_id, march.clone()), None)
        {
            for id in march {
                self.last.insert(id, (order.clone(), now));
            }
        }
        self.halt(frame, budget, &arrived);
    }

    fn halt(&mut self, frame: &TacticalFrame<'_>, budget: &mut OrderBudget<'_>, troops: &[&Unit]) {
        let entity_ids: Vec<_> = troops
            .iter()
            .filter(|u| is_moving(u))
            .map(|u| u.id)
            .collect();
        if !entity_ids.is_empty()
            && budget.issue(
                SimCommand::Stop {
                    player_id: frame.view.player_id,
                    entity_ids: entity_ids.clone(),
                    queued: None,
                },
                None,
            )
        {
            for id in entity_ids {
                self.last.remove(&id);
            }
        }
    }
}

fn is_moving(unit: &Unit) -> bool {
    matches!(
        unit.action,
        EntityActionState::Moving | EntityActionState::Attacking
    )
}
