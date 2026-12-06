use empire_contracts::generated::{
    AdvancingAge, AgeId, DesktopHudActionKind, DesktopHudCaptiveStatus, SimCommand,
    SimCommandRedeemCaptiveMode as RedeemMode,
};
use empire_sim::engine::VisibleEntityView;

use super::{CommandCard, HudAction, rules::affordable};

impl CommandCard<'_> {
    pub(super) fn hero_price(&self, id: &str) -> Option<(i32, i32)> {
        let rule = self
            .frame
            .local_civilization
            .as_deref()?
            .mechanics
            .as_ref()?
            .fame
            .as_ref()?;
        let fame = self.frame.mechanics.as_ref()?.fame.as_ref()?;
        (id == rule.hero_def_id).then_some((rule.hero_fame_cost, fame.balance))
    }

    pub(super) fn tribute_actions(&mut self, altar: &VisibleEntityView) {
        let Some(hud) = &self.frame.mechanics else {
            return;
        };
        let Some(rules) = self
            .frame
            .local_civilization
            .as_deref()
            .and_then(|c| c.mechanics.as_ref())
        else {
            return;
        };
        let labor_room = rules.capture.as_ref().is_some_and(|c| {
            let laborer = &self.view.resolved_defs[&c.laborer_def_id];
            self.view.population_cap - self.view.population >= laborer.population_cost
        });
        let mut held = 0;
        for captive in
            hud.captives.iter().flatten().filter(|c| {
                c.status == DesktopHudCaptiveStatus::Held && c.building_id == Some(altar.id)
            })
        {
            held += 1;
            for (key, mode, label) in [
                ("resources", RedeemMode::Resources, "换取物资"),
                ("labor", RedeemMode::Labor, "编入劳役"),
            ] {
                self.offer(
                    format!("redeem/{}/{}/{key}", altar.id, captive.entity_id),
                    DesktopHudActionKind::Target,
                    format!("俘虏 #{} · {label}", captive.entity_id),
                    mode == RedeemMode::Resources || labor_room,
                    None,
                    HudAction::Command(SimCommand::RedeemCaptive {
                        player_id: self.view.player_id,
                        entity_id: captive.entity_id,
                        mode,
                        queued: None,
                    }),
                );
            }
        }
        let Some(temples) = hud.temples.as_ref() else {
            return;
        };
        let Some(temple) = temples.iter().find(|t| t.entity_id == altar.id) else {
            return;
        };
        let Some(stage) = rules
            .staged_building
            .as_ref()
            .and_then(|rule| rule.stages.get(temple.level as usize))
        else {
            return;
        };
        let target_age = match stage.target_age {
            AdvancingAge::Feudal => AgeId::Feudal,
            AdvancingAge::Castle => AgeId::Castle,
            AdvancingAge::Imperial => AgeId::Imperial,
        };
        let ready = temples.iter().all(|t| t.target_age.is_none())
            && altar.production_queue.is_empty()
            && target_age as u8 <= self.view.age as u8 + 1
            && held >= stage.captives
            && affordable(&self.view.resources, Some(&stage.resources));
        self.offer(
            format!("advance/{}/{target_age:?}/temple", altar.id),
            DesktopHudActionKind::AdvanceAge,
            format!(
                "加建第 {} 层 · 俘虏 {held}/{}",
                temple.level + 1,
                stage.captives
            ),
            ready,
            Some(&stage.resources),
            HudAction::Command(SimCommand::AdvanceAge {
                player_id: self.view.player_id,
                building_id: altar.id,
                target_age,
                branch_id: None,
                landmark_tile: None,
                builder_ids: None,
                queued: None,
            }),
        );
    }
}
