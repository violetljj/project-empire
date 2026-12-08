use crate::ai::{
    CampaignCommandInput, CampaignCommander, FieldDirective, OrderBudget, ScoutMemory, SightGrid,
    StrategicIntentPlanner, StrategicOperation, TacticalFrame,
    battlefield::{distance_sq, movement_speed, square},
    has_tag,
    resource_priorities::ceil_quotient,
    scout_memory::position,
};
use crate::engine::VisibleEntityView as Unit;
use empire_contracts::generated::{
    AgeId, CampaignDirective, CampaignDirectiveKind as Directive, EntityActionState as Action,
    SIM_TPS, StrategicIntent, Vec2i,
};
use std::collections::BTreeMap;

#[derive(Default, Clone, serde::Deserialize, serde::Serialize)]
pub(super) struct OpeningCampaign {
    intent: StrategicIntentPlanner,
    commander: CampaignCommander,
    last_intent: Option<StrategicIntent>,
    expedition: Option<Expedition>,
    next_survey: u32,
    rested: BTreeMap<u32, u32>,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct Expedition {
    site: Unit,
    field: FieldDirective,
    holding_since: Option<u32>,
    return_deadline: Option<u32>,
}

pub(super) struct Briefing {
    pub operation: StrategicOperation,
    pub explicit: bool,
}

impl OpeningCampaign {
    pub fn prepare(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        sight: &SightGrid,
        memory: &ScoutMemory,
        defer_directives: bool,
    ) -> Briefing {
        let view = frame.view;
        let mandate = (!defer_directives && view.military_delegated)
            .then(|| {
                if let Some(mut inherited) = view.overlord_campaign.clone() {
                    inherited.initial_army_count = 0;
                    Some(inherited)
                } else {
                    view.campaign_directive.clone()
                }
            })
            .flatten();
        if let Some(directive) = &mandate {
            budget.use_tactical_lane(0);
            budget.spend_emergency_reserve(true);
            self.commander.run(
                frame,
                budget,
                &mut directive.clone().into(),
                CampaignCommandInput::default(),
            );
            budget.spend_emergency_reserve(false);
            budget.use_economic_lane();
        }
        let operation = self.intent.decide(
            frame,
            |at| sight.sees(at),
            || None,
            mandate.as_ref(),
            memory
                .objective
                .as_ref()
                .filter(|mark| !mark.vacated)
                .map(|mark| &mark.entity),
        );
        Briefing {
            operation,
            explicit: mandate.is_some(),
        }
    }

    pub fn issue(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        sight: &SightGrid,
        briefing: &Briefing,
        treaty: bool,
    ) -> bool {
        if briefing.explicit {
            return true;
        }
        let full_recall = briefing.operation.recall
            && frame.home.is_some_and(|home| {
                let attackers = frame
                    .enemies
                    .near(&position(home), 9000)
                    .into_iter()
                    .filter(|u| {
                        frame.enemy_definition(u).is_some_and(|d| {
                            d.gatherer.is_none() && d.locomotion.is_some() && d.combat.is_some()
                        })
                    })
                    .count();
                attackers >= 4.max(frame.army.len() / 3)
            });
        if treaty
            || !frame.view.military_delegated
            || (frame.view.age != AgeId::Dark && !full_recall)
        {
            self.commander.reset();
            return false;
        }
        let Some(mut directive) = self.limited_war(frame, budget, sight, &briefing.operation)
        else {
            self.commander.reset();
            return false;
        };
        self.commander.run(
            frame,
            budget,
            &mut directive,
            CampaignCommandInput {
                explicit: false,
                screen_ids: &[],
            },
        );
        if let Some(expedition) = &mut self.expedition
            && expedition.field.order.issued_tick == directive.order.issued_tick
            && expedition.field.order.x == directive.order.x
            && expedition.field.order.y == directive.order.y
        {
            expedition.field = directive;
        }
        true
    }

    fn limited_war(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        sight: &SightGrid,
        purpose: &StrategicOperation,
    ) -> Option<FieldDirective> {
        let now = frame.view.tick;
        let opening_raid =
            frame.rules.micro_depth == 0 && now < 10 * 60 * SIM_TPS && !purpose.recall;
        if opening_raid {
            let raiders: Vec<_> = frame
                .army
                .iter()
                .filter(|u| !frame.definition(u).is_some_and(|d| has_tag(d, "siege")))
                .take(3)
                .map(|u| u.id)
                .collect();
            budget.hold(
                &frame
                    .army
                    .iter()
                    .filter(|u| !raiders.contains(&u.id))
                    .map(|u| u.id)
                    .collect::<Vec<_>>(),
            );
        }
        if let Some(expedition) = &mut self.expedition
            && let Some(units) = expedition.field.returning_members.as_ref()
        {
            if let Some(home) = frame.home {
                let survivors = || {
                    frame
                        .army
                        .iter()
                        .copied()
                        .filter(|u| u.hp > 0 && units.contains(&u.id))
                };
                let max_travel = survivors()
                    .map(|u| travel_ticks(frame, u, home))
                    .max()
                    .unwrap_or(0);
                let deadline = *expedition
                    .return_deadline
                    .get_or_insert(now + 20 * SIM_TPS + max_travel);
                if now < deadline
                    && survivors().any(|u| {
                        distance_sq(u, home) > square(2750)
                            || matches!(u.action, Action::Moving | Action::Attacking)
                    })
                {
                    return Some(expedition.field.clone());
                }
            }
            self.rested.insert(expedition.site.id, now + 120 * SIM_TPS);
            self.expedition = None;
            self.next_survey = now + 4 * SIM_TPS;
            return None;
        }
        if self.last_intent.as_ref() != Some(&purpose.intent) {
            self.last_intent = Some(purpose.intent.clone());
            self.expedition = None;
            self.next_survey = now;
        }
        if purpose.recall
            && let Some(home) = frame.home
        {
            return Some(order(
                Directive::DefendZone,
                home,
                purpose.intent.since_tick,
                0,
                8,
                35,
            ));
        }
        if let Some(expedition) = &mut self.expedition {
            let expired = expedition.holding_since.map_or_else(
                || now - expedition.field.order.issued_tick as u32 >= 90 * SIM_TPS,
                |start| now - start >= 30 * SIM_TPS,
            );
            if expired || frame.army.is_empty() {
                self.rested.insert(expedition.site.id, now + 120 * SIM_TPS);
                self.expedition = None;
                self.next_survey = now + 10 * SIM_TPS;
                return None;
            }
            if expedition.field.order.kind == Directive::SeizeHold
                && sight.sees(&position(&expedition.site))
            {
                let nearby = frame
                    .army
                    .iter()
                    .filter(|u| distance_sq(u, &expedition.site) <= square(4200))
                    .take(2)
                    .count();
                let contested = frame
                    .enemies
                    .any(&position(&expedition.site), 6500, |e| e.owner_id >= 0);
                if nearby >= 2 && !contested {
                    expedition.field.order.kind = Directive::DefendZone;
                    expedition.holding_since = Some(now);
                }
            }
            return Some(expedition.field.clone());
        }
        let home = frame.home?;
        if frame.army.len() < (frame.rules.attack_size + 1).max(4) as usize
            || now < self.next_survey
        {
            return None;
        }
        self.next_survey = now + 4 * SIM_TPS;
        self.rested.retain(|_, until| *until > now);
        if let (Some(kind), Some(site)) = (purpose.field_kind, purpose.site.as_ref()) {
            let breach = purpose.breach_target.as_ref().map(|target| target.id);
            if purpose.winter.is_some()
                || self.rested.contains_key(&site.id)
                || !frame
                    .forts
                    .safe_leg(&position(home), &position(site), breach)
            {
                return None;
            }
            let mut field = order(kind, site, now as i32, frame.army.len() as i32, 6, 35);
            field.breach_target.clone_from(&purpose.breach_target);
            return Some(self.begin(site, field));
        }
        if !opening_raid {
            return None;
        }
        let site = frame
            .enemies
            .items()
            .iter()
            .copied()
            .filter(|enemy| {
                enemy.owner_id >= 0
                    && frame
                        .enemy_definition(enemy)
                        .is_some_and(|d| d.gatherer.is_some() || has_tag(d, "trade"))
                    && estimated_distance(home, &position(enemy)) >= 9500
                    && !self.rested.contains_key(&enemy.id)
                    && sight.sees(&position(enemy))
                    && frame.safe_leg(&position(home), &position(enemy))
            })
            .min_by_key(|enemy| (estimated_distance(home, &position(enemy)), enemy.id))?;
        let field = order(
            Directive::RaidEconomy,
            site,
            now as i32,
            frame.army.len().min(3) as i32,
            5,
            30,
        );
        Some(self.begin(site, field))
    }

    fn begin(&mut self, site: &Unit, field: FieldDirective) -> FieldDirective {
        self.expedition = Some(Expedition {
            site: site.clone(),
            field: field.clone(),
            holding_since: None,
            return_deadline: None,
        });
        field
    }
}

fn order(
    kind: Directive,
    point: &Unit,
    issued_tick: i32,
    initial_army_count: i32,
    radius_tiles: i32,
    retreat_loss_pct: i32,
) -> FieldDirective {
    CampaignDirective {
        kind,
        x: point.x,
        y: point.y,
        radius_tiles,
        retreat_loss_pct,
        avoid_castles: true,
        issued_tick,
        initial_army_count,
    }
    .into()
}

fn estimated_distance(unit: &Unit, point: &Vec2i) -> i64 {
    let (dx, dy) = (
        i64::from(unit.x.abs_diff(point.x)),
        i64::from(unit.y.abs_diff(point.y)),
    );
    dx.max(dy) + 2 * dx.min(dy) / 5
}

fn travel_ticks(frame: &TacticalFrame<'_>, unit: &Unit, to: &Unit) -> u32 {
    let speed = frame.definition(unit).map_or(1, movement_speed).max(1);
    ceil_quotient(
        2 * estimated_distance(unit, &position(to)),
        i64::from(speed),
    ) as u32
}
