use empire_contracts::generated::{
    DesktopHudActionKind as Kind, ResourceBundle, SimCommand, SubvertMode,
};
use empire_sim::engine::VisibleEntityView;

use super::{CommandCard, HudAction, rules::affordable};

impl CommandCard<'_> {
    /// Training a regiment buys all members; research buys exactly one technology.
    pub(super) fn arms_price(&self, id: &str, tech: bool, label: String) -> (String, bool) {
        let Some(chain) = self
            .frame
            .local_civilization
            .as_deref()
            .and_then(|c| c.mechanics.as_ref())
            .and_then(|m| m.chain.as_ref())
        else {
            return (label, true);
        };
        let price = if tech {
            chain.tech_costs.iter().find(|p| p.id == id).map(|p| p.arms)
        } else {
            let size = self
                .frame
                .regiment_rules
                .as_ref()
                .and_then(|_| self.view.resolved_defs.get(id)?.regiment.as_ref())
                .map_or(1, |regiment| regiment.size);
            chain
                .unit_costs
                .iter()
                .find(|p| p.id == id)
                .map(|p| p.arms.saturating_mul(size))
        };
        let Some(price) = price else {
            return (label, true);
        };
        let stocked = self
            .frame
            .mechanics
            .as_ref()
            .and_then(|m| m.chain.as_ref())
            .is_some_and(|stock| stock.arms >= price);
        (format!("{label}（{price} 甲械）"), stocked)
    }

    pub(super) fn fourth_pair(
        &mut self,
        selected: &[&VisibleEntityView],
        foreign: &[&VisibleEntityView],
    ) {
        let [selected] = (if selected.is_empty() { foreign } else { selected }) else {
            return;
        };
        let Some(hud) = self.frame.mechanics.as_ref() else {
            return;
        };
        let player_id = self.view.player_id;
        if let Some(d) = hud
            .districts
            .iter()
            .flatten()
            .find(|d| d.entity_id == selected.id)
        {
            let room = self
                .frame
                .local_civilization
                .as_deref()
                .and_then(|c| c.mechanics.as_ref())
                .and_then(|m| m.district.as_ref())
                .and_then(|rule| {
                    let unit = self.view.resolved_defs.get(&d.unit_def_id)?;
                    Some(
                        self.view.population + unit.population_cost * rule.unit_count
                            <= self.view.population_cap,
                    )
                })
                .unwrap_or(false);
            self.offer(
                format!("district/{}", d.entity_id),
                Kind::Train,
                "征召本地兵",
                d.entity_ids.is_empty() && room && affordable(&self.view.resources, Some(&d.cost)),
                Some(&d.cost),
                HudAction::Command(SimCommand::LevyDistrict {
                    player_id,
                    queued: None,
                    building_id: d.entity_id,
                }),
            );
        }
        for q in hud
            .refits
            .iter()
            .flatten()
            .filter(|q| q.entity_id == selected.id || q.building_id == selected.id)
        {
            let stocked = hud.chain.as_ref().is_some_and(|c| c.arms >= q.arms);
            let unit = &self.view.resolved_defs[&q.to_def_id];
            self.offer(
                format!("refit/{}/{}/{}", q.building_id, q.entity_id, q.to_def_id),
                Kind::Train,
                format!(
                    "#{} 换装{}（{} 甲械）",
                    q.entity_id, unit.display_name, q.arms
                ),
                stocked && affordable(&self.view.resources, Some(&q.resources)),
                Some(&q.resources),
                HudAction::Command(SimCommand::RefitUnit {
                    player_id,
                    queued: None,
                    building_id: q.building_id,
                    entity_id: q.entity_id,
                    to_def_id: q.to_def_id.clone(),
                }),
            );
        }
        // Selecting a target shows its own offers; the command centre keeps only the offers that name a
        // seat, not an entity (buying an ally, freeing a vassal), so they do not push out its production.
        let command_center = selected.owner_id == player_id
            && selected.is_complete
            && self
                .view
                .resolved_defs
                .get(&selected.def_id)
                .and_then(|d| d.production.as_ref())
                .is_some_and(|p| p.can_advance_age);
        for q in hud
            .subvert
            .iter()
            .flat_map(|s| &s.quotes)
            .filter(|q| {
                q.target_entity_id == Some(selected.id)
                    || command_center && q.target_entity_id.is_none()
            })
        {
            let (key, action) = match q.mode {
                SubvertMode::Truce => ("truce", "停战"),
                SubvertMode::Defect => ("defect", "策反"),
                SubvertMode::RecruitBuilding => ("recruit", "招降建筑"),
                SubvertMode::BuyAlly => ("ally", "收买盟友"),
                SubvertMode::FreeVassal => ("free", "策反藩属自立"),
            };
            let (target_key, target) = if let Some(entity) = q.target_entity_id {
                (format!("entity/{entity}"), format!("#{entity}"))
            } else {
                let seat = q
                    .target_player_id
                    .expect("diplomatic quote identifies a seat");
                let patron = q
                    .patron_player_id
                    .expect("diplomatic quote identifies its patron");
                (
                    format!("seat/{seat}/{patron}"),
                    format!("席位 {seat}（原盟主或宗主 {patron}）"),
                )
            };
            let cost = ResourceBundle {
                food: 0,
                wood: 0,
                gold: q.gold_cost,
                stone: 0,
            };
            self.offer(
                format!("subvert/{key}/{target_key}"),
                Kind::Target,
                format!("{action} · {target}"),
                self.view.resources.gold >= cost.gold,
                Some(&cost),
                HudAction::Command(SimCommand::Subvert {
                    player_id,
                    queued: None,
                    mode: q.mode,
                    target_entity_id: q.target_entity_id,
                    target_player_id: q.target_player_id,
                    patron_player_id: q.patron_player_id,
                }),
            );
        }
    }
}
