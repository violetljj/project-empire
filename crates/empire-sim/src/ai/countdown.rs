use super::battlefield::{distance_sq, distance_to_point, square};
use super::scout_memory::position;
use super::{
    ScoutMemory, ScoutingDestination, TacticalFrame, has_tag, hostile_countdown,
    sacred_interception, victory_building,
};
use crate::engine::{PlayerView, VisibleEntityView};
use empire_contracts::generated::{
    EntityKind, SIM_TPS, Vec2i, VictoryCountdown, VictoryCountdownKind,
};
use std::cmp::Reverse;

const WARNING: i32 = 180 * SIM_TPS as i32;
const ASSAULT: i32 = 75 * SIM_TPS as i32;
const HOLD: i32 = 150 * SIM_TPS as i32;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CountdownMode {
    Prepare,
    Assault,
    Hold,
}

#[derive(Debug)]
pub struct CountdownPlan<'a> {
    pub mode: CountdownMode,
    pub kind: VictoryCountdownKind,
    pub anchor: Option<&'a VisibleEntityView>,
    pub target: Option<Vec2i>,
    pub visible_target: Option<&'a VisibleEntityView>,
    /// The owning seat records a newly selected exploration sector before its
    /// next planner asks for a recon route.
    pub search_destination: Option<ScoutingDestination>,
}

fn friendly(view: &PlayerView, clock: &VictoryCountdown) -> bool {
    view.player_id == clock.owner_player_id || view.team == clock.owner_team
}

pub fn countdown_mode(view: &PlayerView) -> Option<CountdownMode> {
    let clock = view
        .victory_countdown
        .as_ref()
        .filter(|c| c.remaining_ticks > 0)?;
    if friendly(view, clock) {
        return (clock.remaining_ticks <= HOLD).then_some(CountdownMode::Hold);
    }
    if hostile_countdown(view).is_none() || clock.remaining_ticks > WARNING {
        return None;
    }
    Some(if clock.remaining_ticks <= ASSAULT {
        CountdownMode::Assault
    } else {
        CountdownMode::Prepare
    })
}

pub fn next_countdown_decision(view: &PlayerView) -> Option<u32> {
    let clock = view.victory_countdown.as_ref()?;
    let next = if friendly(view, clock) {
        HOLD
    } else if hostile_countdown(view)?.remaining_ticks > WARNING {
        WARNING
    } else {
        ASSAULT
    };
    (clock.remaining_ticks > next).then(|| view.tick + (clock.remaining_ticks - next) as u32)
}

#[derive(Default)]
pub struct CountdownStrategy {
    search: Option<Search>,
}

struct Search {
    owner: i32,
    kind: VictoryCountdownKind,
    point: Vec2i,
    until: u32,
}

impl CountdownStrategy {
    pub fn plan<'a>(
        &mut self,
        frame: &TacticalFrame<'a>,
        memory: &ScoutMemory,
    ) -> Option<CountdownPlan<'a>> {
        let mode = countdown_mode(frame.view);
        let Some((clock, mode)) = frame.view.victory_countdown.as_ref().zip(mode) else {
            self.search = None;
            return None;
        };
        let kind = clock.kind;
        let mut plan = CountdownPlan {
            mode,
            kind,
            anchor: None,
            target: None,
            visible_target: None,
            search_destination: None,
        };
        if mode == CountdownMode::Hold {
            self.search = None;
            plan.anchor = defense_anchor(frame, clock);
            plan.target = plan.anchor.map(position);
            return Some(plan);
        }
        if kind == VictoryCountdownKind::SacredSites
            && let Some(anchor) = sacred_interception(frame.view)
        {
            self.search = None;
            plan.anchor = Some(anchor);
            plan.target = Some(position(anchor));
            return Some(plan);
        }
        let origin = frame
            .home
            .or_else(|| frame.army.first().copied())
            .or_else(|| frame.own.items().first().copied());
        let seen = memory
            .contacts()
            .filter(|s| s.entity.owner_id == clock.owner_player_id && !s.vacated)
            .filter_map(|s| {
                let def = frame
                    .enemy_definition(&s.entity)
                    .filter(|d| d.kind == EntityKind::Building)?;
                let priority = if victory_building(kind, Some(def)) && s.entity.is_complete {
                    3
                } else if def.production.as_ref().is_some_and(|p| p.can_advance_age) {
                    2
                } else {
                    1
                };
                Some((s, priority))
            })
            .min_by_key(|(s, priority)| {
                (
                    Reverse(*priority),
                    origin.map_or(0, |from| distance_sq(from, &s.entity)),
                    s.entity.id,
                )
            });
        if let Some((seen, _)) = seen {
            self.search = None;
            plan.target = Some(position(&seen.entity));
            plan.visible_target = frame
                .view
                .visible_enemies
                .iter()
                .find(|e| e.id == seen.entity.id);
            return Some(plan);
        }
        let Some(origin) = origin else {
            return Some(plan);
        };
        let lead = frame
            .army
            .iter()
            .copied()
            .min_by_key(|u| {
                (
                    Reverse(frame.definition(u).map_or(0, |d| d.vision_radius_tiles)),
                    u.id,
                )
            })
            .unwrap_or(origin);
        let tick = frame.view.tick;
        let replace = self.search.as_ref().is_none_or(|search| {
            search.owner != clock.owner_player_id
                || search.kind != kind
                || tick >= search.until
                || distance_to_point(lead, &search.point) <= square(3000)
        });
        if replace {
            plan.search_destination = memory.frontier(tick, &position(lead), &position(origin));
            self.search = plan.search_destination.as_ref().map(|sector| Search {
                owner: clock.owner_player_id,
                kind,
                point: sector.point.clone(),
                until: tick + 360,
            });
        }
        plan.target = self.search.as_ref().map(|search| search.point.clone());
        Some(plan)
    }
}

fn defense_anchor<'a>(
    frame: &TacticalFrame<'a>,
    clock: &VictoryCountdown,
) -> Option<&'a VisibleEntityView> {
    let sites = clock.kind == VictoryCountdownKind::SacredSites;
    let candidates: Vec<_> = if sites {
        frame
            .view
            .visible_objectives
            .iter()
            .filter(|site| {
                site.sacred_owner_id.is_some()
                    && frame
                        .definition(site)
                        .is_some_and(|d| has_tag(d, "sacred_site"))
            })
            .collect()
    } else {
        frame
            .own
            .items()
            .iter()
            .copied()
            .filter(|e| {
                e.is_complete
                    && victory_building(clock.kind, frame.definition(e))
                    && (clock.kind != VictoryCountdownKind::Wonder
                        || clock.owner_player_id == frame.view.player_id)
            })
            .collect()
    };
    let Some(&first) = candidates.first() else {
        return frame.home;
    };
    let threats: Vec<_> = frame
        .enemies
        .items()
        .iter()
        .copied()
        .filter(|enemy| {
            frame.enemy_definition(enemy).is_some_and(|d| {
                d.kind == EntityKind::Unit
                    && d.gatherer.is_none()
                    && (d.combat.is_some() || has_tag(d, "monk"))
            })
        })
        .collect();
    let from = frame
        .home
        .or_else(|| frame.army.first().copied())
        .unwrap_or(first);
    let strength = |e| {
        threats
            .iter()
            .filter(|enemy| distance_sq(enemy, e) <= square(12_000))
            .count()
    };
    let capture = |e: &VisibleEntityView| {
        if sites {
            e.sacred_capture_progress
                .filter(|n| (1..100).contains(n))
                .unwrap_or(0)
        } else {
            0
        }
    };
    candidates.into_iter().min_by(|a, b| {
        capture(b)
            .cmp(&capture(a))
            .then_with(|| strength(b).cmp(&strength(a)))
            .then_with(|| {
                (i64::from(a.hp) * i64::from(b.max_hp))
                    .cmp(&(i64::from(b.hp) * i64::from(a.max_hp)))
            })
            .then_with(|| distance_sq(from, a).cmp(&distance_sq(from, b)))
            .then_with(|| a.id.cmp(&b.id))
    })
}
