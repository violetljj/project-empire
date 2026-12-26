//! Bounded age and capture milestones. Like the other endgame reports
//! this is an after-action observer; nothing is sent back to any seat.
use super::{Evidence, SimCommand, World, gap};
use empire_contracts::generated::{AdvancingAge, AgeId, CaptureMechanic};
use serde::{Deserialize, Serialize};

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct Choices {
    first_tick: Option<u32>,
    last_tick: Option<u32>,
    buildings: u32,
    training: u32,
    research: u32,
    age: u32,
    policy: u32,
    terms: u32,
    exchange: u32,
    battlefield: u32,
}

impl Choices {
    // Attribute the command to the age observed at the end of its tick.
    // Count commands (not recipients) and ignore formation/micro orders.
    pub(super) fn record(&mut self, command: &SimCommand, tick: u32) {
        use SimCommand::*;
        match command {
            Build { .. } => self.buildings += 1,
            Train { .. } | HireMercenaries { .. } | Draft { .. } => self.training += 1,
            Research { .. } | UpgradeTurret { .. } => self.research += 1,
            AdvanceAge { .. } | SelectAgeBranch { .. } => self.age += 1,
            EnactEdict { .. } | SetEconomicPolicy { .. } | AdoptDoctrine { .. } => self.policy += 1,
            ProposeTerms { .. } | RespondTerms { .. } | SetDiplomacy { .. } => self.terms += 1,
            Trade { .. } | MarketTrade { .. } | SetTradeCargo { .. } => self.exchange += 1,
            AttackTarget { .. } | AttackMove { .. } | AttackGround { .. } | Guard { .. } => {
                self.battlefield += 1
            }
            _ => return,
        }
        self.first_tick.get_or_insert(tick);
        self.last_tick = Some(tick);
    }
}

impl Evidence {
    pub(super) fn tribute(&mut self, world: &World, command: &SimCommand, tick: u32) {
        let SimCommand::AdvanceAge {
            player_id,
            building_id,
            target_age: AgeId::Feudal,
            ..
        } = command
        else {
            return;
        };
        self.first_tribute_order.get_or_insert(tick);
        // A real temple project is inserted only after spending resources
        // and the required captives. A rejected order is not a tribute.
        if self.first_tribute_paid.is_none()
            && empire_sim::mechanics::hud(world, *player_id)
                .and_then(|hud| hud.temples)
                .is_some_and(|projects| {
                    projects.iter().any(|p| {
                        p.entity_id == *building_id && p.target_age == Some(AdvancingAge::Feudal)
                    })
                })
        {
            self.first_tribute_paid = Some(tick);
        }
    }

    pub(super) fn observe_hunt(
        &mut self,
        world: &World,
        owner: i32,
        rules: &CaptureMechanic,
        home: Option<(i32, i32)>,
    ) {
        // Distinguish a recruitment or scouting order from a real hunter
        // leaving a ten-tile radius around the original town center.
        if self.first_hunter_away_sample.is_none()
            && let Some(origin) = home
            && world.entities.owned().any(|e| {
                e.owner_id == owner
                    && e.hp > 0
                    && e.garrisoned_in_id.is_none()
                    && rules.captor_def_ids.contains(&e.def_id)
                    && gap(origin, (e.x, e.y)) >= 10_000_i64.pow(2)
            })
        {
            self.first_hunter_away_sample = Some(world.tick);
        }
        if let Some(totals) =
            empire_sim::mechanics::hud(world, owner).and_then(|h| h.capture_totals)
        {
            for (counter, first) in [
                (totals.captured, &mut self.first_capture_sample),
                (totals.delivered, &mut self.first_delivery_sample),
                (totals.rescued, &mut self.first_rescue_sample),
                (totals.redeemed, &mut self.first_redemption_sample),
            ] {
                if counter > 0 {
                    first.get_or_insert(world.tick);
                }
            }
        }
    }
}
