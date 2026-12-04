use empire_contracts::generated::{DesktopCampStatePhase, DesktopHudActionKind, SimCommand};
use empire_sim::engine::VisibleEntityView;

use super::{CommandCard, HudAction};

impl CommandCard<'_> {
    pub(super) fn mechanics(&mut self, selected: &[&VisibleEntityView]) {
        let player_id = self.view.player_id;
        let mut pack: Vec<_> = selected
            .iter()
            .filter(|e| {
                e.owner_id == player_id
                    && e.is_complete
                    && e.hp > 0
                    && !self.frame.camps.contains_key(&e.id)
                    && self.frame.packable_building_ids.contains(&e.def_id)
            })
            .map(|e| e.id)
            .collect();
        pack.sort_unstable();
        if !pack.is_empty() {
            self.offer(
                "target/pack".into(),
                DesktopHudActionKind::Target,
                "收拢成车队",
                true,
                None,
                HudAction::Commands(
                    pack.into_iter()
                        .map(|entity_id| SimCommand::PackBuilding {
                            player_id,
                            entity_id,
                            queued: None,
                        })
                        .collect(),
                ),
            );
        }
        let [entity] = selected else { return };
        if entity.owner_id != player_id || entity.hp <= 0 {
            return;
        }
        if let Some(camp) = self.frame.camps.get(&entity.id)
            && camp.phase == DesktopCampStatePhase::Packed
        {
            self.offer(
                "target/unpack".into(),
                DesktopHudActionKind::Target,
                "展开",
                true,
                None,
                HudAction::UnpackCamp {
                    entity_id: entity.id,
                    building_def_id: camp.building_def_id.clone(),
                },
            );
        }
        if let Some(choices) = self.frame.slaughter_choices.get(&entity.id) {
            for (count, label) in [(1, "宰杀一头"), (5, "宰杀五头")] {
                self.offer(
                    format!("target/slaughter_{count}"),
                    DesktopHudActionKind::Target,
                    label,
                    choices.len() >= count,
                    None,
                    HudAction::Command(SimCommand::SlaughterHerd {
                        player_id,
                        building_id: entity.id,
                        livestock_ids: choices.iter().take(count).copied().collect(),
                        queued: None,
                    }),
                );
            }
        }
    }
}
