use super::scout_memory::position;
use super::{OrderBudget, ScoutMemory, TacticalFrame};
use crate::engine::PlayerView;
use crate::math::{MILLI_TILE, dist_milli, normalize_milli};
use empire_contracts::generated::{EntityActionState, FormationType, SIM_TPS, SimCommand, Vec2i};

const PREPARATION_TICKS: i32 = 30 * SIM_TPS as i32;

pub fn treaty_active(view: &PlayerView) -> bool {
    view.treaty_remaining_ticks > 0
}

pub fn next_treaty_decision(view: &PlayerView) -> Option<u32> {
    let remaining = view.treaty_remaining_ticks;
    (remaining > 0).then(|| {
        let until = if remaining > PREPARATION_TICKS {
            remaining - PREPARATION_TICKS
        } else {
            remaining
        };
        view.tick + until as u32
    })
}

#[derive(Default, Clone, serde::Deserialize, serde::Serialize)]
pub struct TreatyMuster {
    next_order: u32,
    rally: Option<Vec2i>,
}

impl TreatyMuster {
    pub fn stage(
        &mut self,
        frame: &TacticalFrame<'_>,
        memory: &ScoutMemory,
        budget: &mut OrderBudget<'_>,
    ) {
        let tick = frame.view.tick;
        if frame.view.treaty_remaining_ticks > PREPARATION_TICKS || tick < self.next_order {
            return;
        }
        let Some(home) = frame.home else { return };
        self.next_order = tick + 60.max(frame.rules.cadence) as u32;
        let home = position(home);
        let enemy = memory
            .objective
            .as_ref()
            .or_else(|| memory.campaign_contacts().find(|e| !e.vacated));
        if self
            .rally
            .as_ref()
            .is_none_or(|rally| !frame.safe_leg(&home, rally))
        {
            let toward = enemy.map_or_else(
                || Vec2i {
                    x: frame.view.map_width * 500,
                    y: frame.view.map_height * 500,
                },
                |enemy| position(&enemy.entity),
            );
            let direction = normalize_milli(toward.x - home.x, toward.y - home.y);
            let stride = (if enemy.is_some() { 12_000 } else { 6300 })
                .min(dist_milli(home.x, home.y, toward.x, toward.y) / 3)
                as i32;
            let point = Vec2i {
                x: home.x + direction.0 * stride / MILLI_TILE,
                y: home.y + direction.1 * stride / MILLI_TILE,
            };
            self.rally = Some(if frame.safe_leg(&home, &point) {
                point
            } else {
                home
            });
        }
        let Some(target) = &self.rally else { return };
        let entity_ids: Vec<_> = frame
            .army
            .iter()
            .filter(|unit| {
                unit.action != EntityActionState::Building
                    && budget.available(unit.id)
                    && frame
                        .definition(unit)
                        .is_some_and(|d| d.locomotion.is_some())
                    && dist_milli(unit.x, unit.y, target.x, target.y) > 2100
                    && frame.safe_leg(&position(unit), target)
            })
            .map(|unit| unit.id)
            .collect();
        if !entity_ids.is_empty() {
            budget.issue(
                SimCommand::Move {
                    player_id: frame.view.player_id,
                    queued: None,
                    entity_ids,
                    target: target.clone(),
                    formation: Some(FormationType::Box),
                    line_end: None,
                    facing_milli_deg: None,
                },
                None,
            );
        }
    }
}
