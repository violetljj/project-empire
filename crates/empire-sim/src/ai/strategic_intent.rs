#[path = "strategic_objectives.rs"]
mod objectives;

use super::battlefield::{distance_sq, square};
use super::scout_memory::position;
use super::{
    FieldDirective, TacticalFrame, hostile_countdown, primary_weapon, sacred_interception,
    victory_building,
};
use crate::engine::VisibleEntityView as Unit;
use empire_contracts::generated::{
    CampaignDirective, CampaignDirectiveKind as Directive, DiplomaticStance, EntityActionState,
    EntityKind, SIM_TPS, StrategicIntent, StrategicIntentGoal as Goal, Vec2i, VictoryCountdownKind,
};
use objectives::ordinary;

#[derive(Clone, Debug, serde::Deserialize, serde::Serialize)]
pub struct StrategicOperation {
    pub intent: StrategicIntent,
    pub site: Option<Unit>,
    pub breach_target: Option<Unit>,
    pub field_kind: Option<Directive>,
    pub recall: bool,
    pub winter: Option<FieldDirective>,
}

#[derive(Default, Clone, serde::Deserialize, serde::Serialize)]
pub struct StrategicIntentPlanner {
    current: Option<StrategicOperation>,
    mandate: Option<(i32, Directive, i32, i32, i32)>,
    clock: Option<(VictoryCountdownKind, i32)>,
    safe_since: Option<u32>,
    next_survey: u32,
}

impl StrategicIntentPlanner {
    pub fn decide(
        &mut self,
        frame: &TacticalFrame<'_>,
        sees: impl Fn(&Vec2i) -> bool,
        winter: impl FnOnce() -> Option<(Unit, FieldDirective)>,
        mandate: Option<&CampaignDirective>,
        known_stronghold: Option<&Unit>,
    ) -> StrategicOperation {
        let view = frame.view;
        let prior = self.current.as_ref();
        let target_gone = prior
            .and_then(|p| p.intent.target_player_id)
            .is_some_and(|id| {
                view.mutually_allied(id)
                    || unavailable_target(
                        frame,
                        id,
                        prior.is_some_and(|p| p.intent.goal == Goal::CoalitionStrike),
                    )
            });
        let mut active = prior.is_some_and(|p| {
            !target_gone
                && view.tick.saturating_sub(p.intent.since_tick as u32) < commitment(p.intent.goal)
        });
        if let Some(command) = mandate {
            self.safe_since = None;
            let key = (
                command.issued_tick,
                command.kind,
                command.x,
                command.y,
                command.retreat_loss_pct,
            );
            if active
                && self.mandate == Some(key)
                && let Some(prior) = prior
            {
                return prior.clone();
            }
            self.mandate = Some(key);
            let (goal, title) = match command.kind {
                Directive::DefendZone => (Goal::FortifyFrontier, "守住指定防区"),
                Directive::RaidEconomy => (Goal::RaidTrade, "袭扰指定经济区"),
                Directive::SeizeHold => (Goal::SeizeChoke, "夺取指定阵地"),
                Directive::FeintPressure => (Goal::SeizeChoke, "在指定前线佯攻"),
            };
            let next = operation(
                view.tick,
                goal,
                title,
                "按主帅划定的目标区调兵。",
                &format!("战损超过{}%时撤回集结。", command.retreat_loss_pct),
                Some(Vec2i {
                    x: command.x,
                    y: command.y,
                }),
                None,
            );
            return self.set(next);
        }
        let revoked = self.mandate.take().is_some();
        let intruders = frame
            .home
            .map_or_else(Vec::new, |home| soldiers(frame, home, 9000));
        let alarm = intruders.len() >= 2
            || intruders
                .iter()
                .any(|u| u.action == EntityActionState::Attacking);
        let overrun = prior
            .filter(|p| !p.recall && !target_gone && p.field_kind.is_some())
            .and_then(|p| p.site.as_ref())
            .is_some_and(|site| {
                soldiers(frame, site, 6500).len() >= 4.max((frame.army.len() * 3).div_ceil(4))
            });
        let thawed = prior.is_some_and(|p| p.winter.is_some()) && !view.water_frozen;
        if let Some(home) = frame.home
            && (alarm || overrun || thawed)
        {
            self.safe_since = None;
            if alarm
                && !revoked
                && let Some(prior) = prior.filter(|p| p.recall)
            {
                return prior.clone();
            }
            let reason = if alarm {
                "敌军已逼近主城，召回外线部队掩护城镇。"
            } else if overrun {
                "目标区出现重兵，放弃硬攻，撤回主城重整。"
            } else {
                "渡口已融冰，结束冬袭，收拢部队。"
            };
            let mut next = operation(
                view.tick,
                Goal::FortifyFrontier,
                "收兵回援主城",
                reason,
                "若主城外缘失守，收缩到城防火力内，等援军再出击。",
                Some(position(home)),
                intruders.first().filter(|_| alarm).map(|u| u.owner_id),
            );
            next.site = Some(home.clone());
            next.field_kind = Some(Directive::DefendZone);
            next.recall = true;
            return self.set(next);
        }
        if let (Some(prior), Some(home)) = (prior.filter(|p| p.recall && !revoked), frame.home) {
            if !intruders.is_empty() || !sees(&position(home)) {
                self.safe_since = None;
            } else {
                self.safe_since.get_or_insert(view.tick);
            }
            if self
                .safe_since
                .is_none_or(|since| view.tick - since < 16 * SIM_TPS)
            {
                return prior.clone();
            }
            active = false;
        }
        self.safe_since = None;
        if let Some(clock) = hostile_countdown(view)
            .filter(|c| c.remaining_ticks > 0 && !view.mutually_allied(c.owner_player_id))
        {
            let key = (clock.kind, clock.owner_player_id);
            let same = active && !revoked && self.clock == Some(key);
            if same
                && let Some(prior) =
                    prior.filter(|p| p.site.is_some() && p.intent.goal == Goal::CoalitionStrike)
            {
                return prior.clone();
            }
            let site = if clock.kind == VictoryCountdownKind::SacredSites {
                sacred_interception(view).filter(|site| sees(&position(site)))
            } else {
                view.visible_enemies.iter().find(|e| {
                    e.owner_id == clock.owner_player_id
                        && victory_building(clock.kind, frame.enemy_definition(e))
                })
            };
            if same
                && site.is_none()
                && let Some(prior) = prior.filter(|p| p.intent.goal == Goal::CoalitionStrike)
            {
                return prior.clone();
            }
            self.clock = Some(key);
            let name = match clock.kind {
                VictoryCountdownKind::Wonder => "奇观",
                VictoryCountdownKind::SacredSites => "圣地",
                VictoryCountdownKind::Relics => "圣物",
            };
            let reason = if site.is_some() {
                "公开倒计时已经启动。集中兵力争夺已知目标。"
            } else {
                "公开倒计时已经启动。先侦察目标位置，再集中兵力。"
            };
            let mut next = operation(
                view.tick,
                Goal::CoalitionStrike,
                &format!("阻断敌方{name}胜利"),
                reason,
                "正面遭重兵封锁时收拢主力，另择突破口。",
                site.map(position),
                Some(clock.owner_player_id),
            );
            if same && let Some(prior) = prior {
                next.intent.since_tick = prior.intent.since_tick;
            }
            next.site = site.cloned();
            next.field_kind = site.map(|_| Directive::SeizeHold);
            return self.set(next);
        }
        let clock_ended = self.clock.take().is_some();
        let continuing = !revoked && !clock_ended;
        if active && continuing && prior.is_some_and(|p| finished(frame, p, &sees)) {
            active = false;
        }
        let frontier = prior.is_some_and(|p| p.intent.goal == Goal::FortifyFrontier && !p.recall);
        let survey = frontier && view.tick >= self.next_survey;
        if active
            && continuing
            && !survey
            && let Some(prior) = prior.filter(|p| p.winter.is_some() || !view.water_frozen)
        {
            return prior.clone();
        }
        if view.water_frozen
            && let Some((site, order)) = winter()
        {
            let mut next = operation(
                view.tick,
                Goal::WinterStrike,
                "趁冰封突击对岸",
                "斥候已确认渡口结冰，对岸目标守备薄弱，机动队可往返。",
                "援兵逼近或冰期将尽时，沿已侦察的冰路撤回。",
                Some(position(&site)),
                Some(site.owner_id),
            );
            next.site = Some(site);
            next.field_kind = Some(order.order.kind);
            next.winter = Some(order);
            return self.set(next);
        }
        if active
            && continuing
            && !survey
            && let Some(prior) = prior
        {
            return prior.clone();
        }
        self.next_survey = view.tick + 12 * SIM_TPS;
        let next = ordinary(frame, &sees, known_stronghold);
        if active
            && frontier
            && !revoked
            && let Some(prior) = prior.filter(|p| p.intent.goal == next.intent.goal)
        {
            return prior.clone();
        }
        self.set(next)
    }

    fn set(&mut self, next: StrategicOperation) -> StrategicOperation {
        self.current = Some(next.clone());
        next
    }
}

fn commitment(goal: Goal) -> u32 {
    SIM_TPS
        * match goal {
            Goal::SecureGold | Goal::CoalitionStrike => 150,
            Goal::SeizeChoke | Goal::FortifyFrontier => 120,
            Goal::RaidTrade | Goal::WinterStrike => 90,
            Goal::ImperialPush => 180,
        }
}

fn operation(
    tick: u32,
    goal: Goal,
    title: &str,
    reason: &str,
    fallback: &str,
    point: Option<Vec2i>,
    owner: Option<i32>,
) -> StrategicOperation {
    StrategicOperation {
        intent: StrategicIntent {
            goal,
            headline: title.to_owned(),
            rationale: reason.to_owned(),
            fallback: fallback.to_owned(),
            since_tick: tick as i32,
            x: point.as_ref().map(|p| p.x),
            y: point.as_ref().map(|p| p.y),
            target_player_id: owner.filter(|id| *id >= 0),
        },
        site: None,
        breach_target: None,
        field_kind: None,
        recall: false,
        winter: None,
    }
}

fn unavailable_target(frame: &TacticalFrame<'_>, id: i32, coalition: bool) -> bool {
    frame.view.other_players.iter().any(|r| {
        r.player_id == id && (r.defeated || !coalition && r.our_stance != DiplomaticStance::Enemy)
    })
}

fn soldiers<'a>(frame: &TacticalFrame<'a>, at: &Unit, radius: i32) -> Vec<&'a Unit> {
    frame
        .enemies
        .near(&position(at), radius)
        .into_iter()
        .copied()
        .filter(|e| {
            e.owner_id >= 0
                && frame.enemy_definition(e).is_some_and(|def| {
                    def.kind == EntityKind::Unit
                        && def.gatherer.is_none()
                        && primary_weapon(def).is_some()
                })
        })
        .collect()
}

fn finished(
    frame: &TacticalFrame<'_>,
    prior: &StrategicOperation,
    sees: &impl Fn(&Vec2i) -> bool,
) -> bool {
    let view = frame.view;
    let site = prior.site.as_ref();
    if prior.intent.goal == Goal::SecureGold {
        let Some(site) = site else {
            return view.resources.gold >= 240;
        };
        if !sees(&position(site)) {
            return false;
        }
        let mine = frame
            .resources
            .reports()
            .find(|r| r.id == site.id)
            .and_then(|r| r.resource_remaining)
            .filter(|n| *n != 0);
        return mine.is_none_or(|remaining| {
            site.resource_remaining.unwrap_or(0) - remaining >= 15
                && view.resources.gold >= 240
                && frame.workers.iter().any(|w| {
                    w.action == EntityActionState::Gathering && w.work_target_id == Some(site.id)
                })
                && soldiers(frame, site, 6500).is_empty()
        });
    }
    let Some(site) = site.filter(|site| sees(&position(site))) else {
        return false;
    };
    let enemy = view.visible_enemies.iter().find(|e| e.id == site.id);
    match prior.intent.goal {
        Goal::SeizeChoke => {
            let objective = view.visible_objectives.iter().find(|e| e.id == site.id);
            let owner = objective.and_then(|e| e.waystation_owner_id.or(e.sacred_owner_id));
            owner.is_some_and(|id| view.mutually_allied(id))
                || objective.is_none() && enemy.is_none()
        }
        Goal::RaidTrade | Goal::ImperialPush => {
            enemy.is_none_or(|e| distance_sq(e, site) > square(6000))
        }
        _ => false,
    }
}
