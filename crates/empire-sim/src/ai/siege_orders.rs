use super::{IssuedOrder, MarchOrder, UnitMicro};
use crate::ai::battlefield::{distance_sq, square};
use crate::ai::scout_memory::position;
use crate::ai::{OrderBudget, TacticalFrame, clear_siege_shot, has_tag};
use crate::engine::VisibleEntityView as Unit;
use empire_contracts::generated::{
    CombatStance, EntityActionState as Action, FormationType, SimCommand,
};

pub(in crate::ai) fn has_escort(frame: &TacticalFrame<'_>, gun: &Unit) -> bool {
    frame
        .army
        .iter()
        .filter(|u| {
            frame.definition(u).is_some_and(|d| !has_tag(d, "siege"))
                && distance_sq(u, gun) <= square(6500)
        })
        .take(2)
        .count()
        == 2
}

impl UnitMicro {
    pub(in crate::ai) fn has_focus(&self, id: u32) -> bool {
        self.orders.get(&id).is_some_and(|o| o.focus.is_some())
    }

    pub(in crate::ai) fn halt(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        guns: &[u32],
    ) {
        if !guns.is_empty()
            && budget.issue(
                SimCommand::Stop {
                    player_id: frame.view.player_id,
                    queued: None,
                    entity_ids: guns.to_vec(),
                },
                None,
            )
        {
            for id in guns {
                self.orders.remove(id);
            }
        }
    }

    pub(in crate::ai) fn siege_discipline(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
    ) {
        let mut unarmed = Vec::new();
        let mut halt = Vec::new();
        for &gun in &frame.army {
            if !frame.definition(gun).is_some_and(|d| has_tag(d, "siege")) {
                continue;
            }
            if !self.manual_siege.contains(&gun.id) {
                if gun.action == Action::Attacking {
                    let target = position(frame.home.unwrap_or(gun));
                    self.move_units(
                        frame,
                        budget,
                        &[gun],
                        MarchOrder {
                            key: "cease-fire",
                            target: &target,
                            assault: false,
                            formation: FormationType::Line,
                            interval: 0,
                        },
                    );
                } else {
                    unarmed.push(gun.id);
                }
                continue;
            }
            let Some(order) = self.orders.get(&gun.id) else {
                continue;
            };
            if order.key == "enter-manual-fire" {
                halt.push(gun.id);
            } else if let Some((target, _)) = &order.focus {
                let clear = frame
                    .enemies
                    .items()
                    .iter()
                    .copied()
                    .find(|e| e.id == *target)
                    .is_some_and(|e| has_escort(frame, gun) && clear_siege_shot(frame, gun, e));
                if !clear {
                    halt.push(gun.id);
                }
            }
        }
        self.halt(frame, budget, &halt);
        if !unarmed.is_empty()
            && budget.issue(
                SimCommand::SetStance {
                    player_id: frame.view.player_id,
                    queued: None,
                    entity_ids: unarmed.clone(),
                    stance: CombatStance::NoAttack,
                },
                None,
            )
        {
            for id in unarmed {
                self.manual_siege.insert(id);
                self.orders.insert(
                    id,
                    IssuedOrder {
                        key: "enter-manual-fire".into(),
                        tick: frame.view.tick,
                        focus: None,
                        march: None,
                    },
                );
            }
        }
    }

    pub(in crate::ai) fn finish_tactical(&mut self, frame: &TacticalFrame<'_>) {
        let living = |id: &u32| frame.own.items().binary_search_by_key(id, |u| u.id).is_ok();
        self.manual_siege.retain(living);
        self.orders.retain(|id, _| living(id));
        self.next_ability.retain(|id, _| living(id));
    }
}
