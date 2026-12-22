use empire_contracts::generated::{
    DesktopCampStatePhase, DesktopHudActionKind, ResourceBundle, ResourceType, SimCommand,
    SimCommandMarketTradeAction,
};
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
        if entity.is_complete {
            self.timber_order(entity);
            self.exchange_offers(entity);
            self.mercenary_offers(entity);
            self.tribute_actions(entity);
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

    fn timber_order(&mut self, building: &VisibleEntityView) {
        let Some(city) = self.frame.city_player.as_ref() else {
            return;
        };
        let Some(price) = city.relief_wood_gold else {
            return;
        };
        let Some(def) = self.view.resolved_defs.get(&building.def_id) else {
            return;
        };
        if !def.tags.contains(&city.housing_tags.center) {
            return;
        }
        let cost = gold_price(price);
        self.offer(
            "relief/wood".into(),
            DesktopHudActionKind::Target,
            "应急购木 · 100 木",
            super::affordable(&self.view.resources, Some(&cost)),
            Some(&cost),
            HudAction::Command(SimCommand::MarketTrade {
                player_id: self.view.player_id,
                action: SimCommandMarketTradeAction::Buy,
                resource: ResourceType::Wood,
                amount: 100,
                queued: None,
            }),
        );
    }

    fn exchange_offers(&mut self, building: &VisibleEntityView) {
        let Some((ask, bid)) = self.frame.market_quotes.as_ref() else {
            return;
        };
        let Some(def) = self.view.resolved_defs.get(&building.def_id) else {
            return;
        };
        if !empire_sim::economy::is_trade_origin(def) {
            return;
        }
        use SimCommandMarketTradeAction::{Buy, Sell};
        let goods = [
            (ResourceType::Food, "food", "粮食", ask.food, bid.food),
            (ResourceType::Wood, "wood", "木材", ask.wood, bid.wood),
            (ResourceType::Stone, "stone", "石材", ask.stone, bid.stone),
        ];
        for action in [Buy, Sell] {
            for (resource, key, name, buy, sell) in goods {
                let (verb, label, cost) = match action {
                    Buy => ("buy", format!("买入 100 {name}"), gold_price(buy)),
                    Sell => {
                        let mut cost = gold_price(0);
                        match resource {
                            ResourceType::Food => cost.food = 100,
                            ResourceType::Wood => cost.wood = 100,
                            ResourceType::Stone => cost.stone = 100,
                            ResourceType::Gold => continue,
                        }
                        ("sell", format!("卖出 100 {name} · 净得 {sell} 金"), cost)
                    }
                };
                self.offer(
                    format!("exchange/{}/{verb}/{key}", building.id),
                    DesktopHudActionKind::Target,
                    label,
                    super::affordable(&self.view.resources, Some(&cost)),
                    Some(&cost),
                    HudAction::Command(SimCommand::MarketTrade {
                        player_id: self.view.player_id,
                        action,
                        resource,
                        amount: 100,
                        queued: None,
                    }),
                );
            }
        }
    }

    fn mercenary_offers(&mut self, building: &VisibleEntityView) {
        let rules = self
            .frame
            .local_civilization
            .as_deref()
            .and_then(|civ| civ.mechanics.as_ref())
            .and_then(|rules| rules.mercenary.as_ref());
        let Some(market) = self
            .frame
            .mechanics
            .as_ref()
            .and_then(|hud| hud.mercenary.as_ref())
            .filter(|_| rules.is_some_and(|rule| rule.market_def_id == building.def_id))
        else {
            return;
        };
        for offer in &market.offers {
            let mut names = Vec::new();
            let mut population = i64::from(self.view.population);
            for group in &offer.units {
                let def = &self.view.resolved_defs[&group.unit_def_id];
                names.push(format!("{}×{}", def.display_name, group.count));
                population += i64::from(def.population_cost) * i64::from(group.count);
            }
            let cost = gold_price(offer.gold_cost);
            self.offer(
                format!("hire/{}/{}/{}", building.id, market.round, offer.id),
                DesktopHudActionKind::Train,
                format!("雇佣{}", names.join("、")),
                self.view.resources.gold >= cost.gold
                    && population <= i64::from(self.view.population_cap),
                Some(&cost),
                HudAction::Command(SimCommand::HireMercenaries {
                    player_id: self.view.player_id,
                    building_id: building.id,
                    offer_id: offer.id.clone(),
                    round: market.round,
                    queued: None,
                }),
            );
        }
    }
}

pub(super) fn gold_price(gold: i32) -> ResourceBundle {
    ResourceBundle {
        food: 0,
        wood: 0,
        gold,
        stone: 0,
    }
}
