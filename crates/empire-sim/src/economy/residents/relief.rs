//! Emergency procurement is a path back into the timber economy, not a
//! substitute market. A true workplace loss buys a chance to trade once;
//! only a paid fill spends it. Orders and prices use the existing exchange.
use super::{CityPlayerView, Residents, alive};
use crate::{economy::is_trade_origin, engine::World};
use empire_contracts::generated::{EntityKind, ResourceType, RulesetId};

#[derive(Default)]
struct Need {
    rebuild: bool,
    price: Option<i32>,
}

impl Residents {
    fn timber_need(&self, world: &World, owner: i32) -> Need {
        if !self.lost_timber.contains(&owner) || world.config.ruleset != Some(RulesetId::DesktopV1)
        {
            return Need::default();
        }
        let Some(player) = world.players.get(&owner).filter(|p| !p.defeated) else {
            return Need::default();
        };
        // Use this civilization's resolved timber workshops and costs,
        // including any cheaper way to restart production.
        let Some(cost) = self
            .workplace_kinds()
            .filter(|(_, ty)| *ty == ResourceType::Wood)
            .filter_map(|(id, _)| world.definition(owner, id))
            .filter_map(|def| def.cost.as_ref().map(|p| p.wood))
            .min()
        else {
            return Need::default();
        };
        if player.resources.wood >= cost {
            return Need::default();
        }
        let mut town = false;
        let mut market = false;
        for e in world
            .entities
            .owned()
            .filter(|e| e.owner_id == owner && alive(e))
        {
            let def = world.get_def_for_entity(e);
            if def.kind != EntityKind::Building {
                continue;
            }
            if self
                .rules
                .workplace(def)
                .is_some_and(|job| job.resource == ResourceType::Wood)
            {
                return Need::default();
            }
            if e.is_complete {
                town |= self.is_town_center(def);
                market |= is_trade_origin(def);
            }
        }
        let price = (town && !market && player.resources.wood + 100 >= cost)
            .then_some(world.market_prices.wood);
        Need {
            rebuild: true,
            price,
        }
    }

    pub(in crate::economy) fn can_buy_timber(&self, world: &World, owner: i32) -> bool {
        self.timber_need(world, owner).price.is_some()
    }

    pub(in crate::economy) fn bought_timber(&mut self, owner: i32) {
        self.lost_timber.remove(&owner);
    }

    pub fn local_view(&self, world: &World, owner: i32) -> CityPlayerView {
        let need = self.timber_need(world, owner);
        CityPlayerView {
            quarters: self.quarter_view(owner),
            wood_rebuild: need.rebuild,
            relief_wood_gold: need.price,
            ..self.player_view(owner)
        }
    }
}
