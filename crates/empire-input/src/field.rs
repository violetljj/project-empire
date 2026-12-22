//! Information the player can act on while the pointer is outside the HUD.
//! An echo is a successful local send, not a simulation acknowledgement.

use bevy::prelude::Vec2;
use empire_contracts::generated::{DesktopHudNoticeKind, EntityActionState, SIM_TPS, SimCommand};
use empire_host::{input::routes::KnownGround, runner::WorldView};

use super::{BattlefieldInput, InputView, Selection, TargetOrder};

mod ranks;

pub(super) fn select_crisis(
    selection: &mut Selection,
    frame: &super::frame::Frame<'_>,
    id: i32,
) -> bool {
    if !frame.can_submit() || !frame.view.withdrawal.contains_key(&id) {
        return false;
    }
    // select_all filters to our living units and preserves numbered groups.
    // An empty match leaves the old selection in place; never centre on it.
    selection.select_all(frame, |a| a.view.regiment_id == Some(id));
    selection
        .actors(frame)
        .any(|a| a.view.regiment_id == Some(id))
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct FieldContext {
    pub tab: &'static str,
    pub wild_guard: bool,
    pub subgroup: bool,
    pub target: &'static str,
    pub can_return: bool,
    pub receipt: Option<Receipt>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Receipt {
    pub seq: u32,
    pub phase: &'static str,
    pub count: usize,
}

#[derive(Default)]
pub(super) struct Feedback {
    state: FieldContext,
    pending: Option<Watch>,
}

/// An early warning based on a player's own soldiers' actual positions.
/// It deliberately does not inspect an undiscovered obstacle or try to
/// infer an AI order, a command ID, or the reason for a server refusal.
struct Watch {
    issued: u32,
    notice: i32,
    targets: Targets,
}

enum Targets {
    Ground(Vec<(u32, Vec2)>),
    Ranks(ranks::RankWatch),
}

impl Feedback {
    pub(super) fn signal(&mut self, phase: &'static str, count: usize) {
        self.pending = None;
        self.state.receipt = Some(Receipt {
            seq: self
                .state
                .receipt
                .map_or(1, |last| last.seq.wrapping_add(1)),
            phase,
            count,
        });
    }

    pub(super) fn send(&mut self, frame: &WorldView, order: &SimCommand) {
        let (ids, target, queued) = match order {
            SimCommand::Move {
                entity_ids,
                target,
                queued,
                ..
            } => (entity_ids, Some(target), *queued),
            SimCommand::AttackMove {
                entity_ids, queued, ..
            }
            | SimCommand::AttackTarget {
                entity_ids, queued, ..
            }
            | SimCommand::Guard {
                entity_ids, queued, ..
            }
            | SimCommand::Trade {
                entity_ids, queued, ..
            }
            | SimCommand::Garrison {
                entity_ids, queued, ..
            }
            | SimCommand::Gather {
                entity_ids, queued, ..
            }
            | SimCommand::Repair {
                entity_ids, queued, ..
            }
            | SimCommand::AttackGround {
                entity_ids, queued, ..
            } => (entity_ids, None, *queued),
            SimCommand::Stop { entity_ids, .. } => {
                self.signal("stop", entity_ids.len());
                return;
            }
            _ => {
                // Construction or a change of formation may retask a unit
                // without generating another click on the ground.
                if matches!(
                    self.pending.as_ref().map(|w| &w.targets),
                    Some(Targets::Ranks(_))
                ) || matches!(
                    order,
                    SimCommand::Build { .. } | SimCommand::SetFormation { .. }
                ) {
                    self.pending = None;
                }
                return;
            }
        };
        self.signal(
            if queued == Some(true) {
                "append"
            } else {
                "sent"
            },
            ids.len(),
        );
        let Some(target) = target.filter(|_| queued != Some(true)) else {
            return;
        };
        let Some(seat) = frame.player_view.as_ref() else {
            return;
        };
        let line = matches!(
            order,
            SimCommand::Move {
                line_end: Some(_),
                ..
            }
        );
        let goal = Vec2::new(target.x as f32, target.y as f32) / 1000.;
        let origins: Vec<_> = ids
            .iter()
            .filter_map(|id| {
                let index = seat.own_entities.binary_search_by_key(id, |e| e.id).ok()?;
                let e = &seat.own_entities[index];
                let def = seat.resolved_defs.get(&e.def_id)?;
                let point = Vec2::new(e.x as f32, e.y as f32) / 1000.;
                (def.footprint.passability_mask & 1 != 0
                    && e.garrisoned_in_id.is_none()
                    && def.locomotion.is_some()
                    && (line || point.distance_squared(goal) > 4.))
                    .then_some((e.id, point))
            })
            .collect();
        if origins.is_empty() {
            return;
        }
        let targets = if line {
            Targets::Ranks(ranks::RankWatch::new(frame, origins))
        } else {
            if KnownGround::new(frame).is_some_and(|g| g.sealed_goal(goal, &origins)) {
                self.signal("obstacle", origins.len());
            }
            Targets::Ground(origins)
        };
        self.pending = Some(Watch {
            issued: frame.tick,
            notice: frame.notices.last().map_or(0, |n| n.id),
            targets,
        });
    }

    fn check(&mut self, frame: &WorldView) {
        let Some(watch) = self.pending.as_mut() else {
            return;
        };
        if frame.tick < watch.issued
            || frame
                .notices
                .iter()
                .any(|n| n.id > watch.notice && n.kind == DesktopHudNoticeKind::Rejected)
        {
            self.pending = None;
            return;
        }
        let elapsed = frame.tick - watch.issued;
        if let Targets::Ranks(ranks) = &mut watch.targets {
            let count = ranks.observe(frame, elapsed);
            if count == 0 || elapsed >= SIM_TPS * 3 {
                self.pending = None;
                if count > 0 {
                    self.signal("stationary", count);
                }
            }
            return;
        }
        if elapsed < SIM_TPS * 3 {
            return;
        }
        if let (
            Some(seat),
            Some(Watch {
                targets: Targets::Ground(origins),
                ..
            }),
        ) = (frame.player_view.as_ref(), self.pending.take())
        {
            let stalled = origins
                .iter()
                .filter(|(id, origin)| {
                    let Ok(index) = seat.own_entities.binary_search_by_key(id, |e| e.id) else {
                        return false;
                    };
                    let e = &seat.own_entities[index];
                    let now = Vec2::new(e.x as f32, e.y as f32) / 1000.;
                    e.hp > 0
                        && e.garrisoned_in_id.is_none()
                        && e.guard_target_id.is_none()
                        && e.target_entity_id.is_none()
                        && e.attack_cooldown_ticks == 0
                        && matches!(
                            e.action,
                            EntityActionState::Moving | EntityActionState::Idle
                        )
                        && now.distance_squared(*origin) < 0.0625
                })
                .count();
            if stalled != 0 {
                self.signal("stationary", stalled)
            }
        }
    }
}

impl BattlefieldInput {
    pub fn field_context(&self) -> FieldContext {
        self.feedback.state
    }

    pub(super) fn refresh_field(&mut self, selection: &Selection, view: &InputView<'_>) {
        self.feedback.check(view.frame.view);
        let hints = &mut self.feedback.state;
        hints.can_return = self.camera_motion.previous.is_some();
        hints.wild_guard = self.hovered.is_some_and(|id| view.frame.wild_guard(id))
            && selection
                .actors(&view.frame)
                .any(|actor| actor.tags("military"));
        hints.tab = if self.placement.can_rotate(&view.frame) {
            "rotate"
        } else if selection.can_cycle(&view.frame) {
            "cycle"
        } else {
            "alert"
        };
        hints.subgroup = selection.subgroup_model.is_some();
        hints.target = match self.target_order {
            TargetOrder::Context => "",
            TargetOrder::AttackMove => "attack_move",
            TargetOrder::AttackGround => "attack_ground",
            TargetOrder::Patrol => "patrol",
            TargetOrder::DeployLine if self.line_anchor.is_some() => "deploy_end",
            TargetOrder::DeployLine => "deploy_line",
            TargetOrder::Rally => "rally",
            TargetOrder::LandTransport => "land",
            TargetOrder::Flare => "flare",
        };
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn an_escort_replaces_a_ground_check_and_a_queued_repair_is_not_a_new_move() {
        let view = WorldView::default();
        let watch = || {
            Some(Watch {
                issued: 10,
                notice: 0,
                targets: Targets::Ground(vec![(1, Vec2::ZERO)]),
            })
        };
        let mut feedback = Feedback {
            pending: watch(),
            ..Default::default()
        };
        feedback.send(
            &view,
            &SimCommand::Guard {
                player_id: 0,
                entity_ids: vec![1],
                target_entity_id: 2,
                queued: None,
            },
        );
        assert!(feedback.pending.is_none());
        assert_eq!(feedback.state.receipt.unwrap().phase, "sent");
        feedback.pending = watch();
        feedback.send(
            &view,
            &SimCommand::Repair {
                player_id: 0,
                entity_ids: vec![1],
                target_entity_id: 3,
                queued: Some(true),
            },
        );
        assert!(feedback.pending.is_none());
        assert_eq!(feedback.state.receipt.unwrap().phase, "append");
    }
}
