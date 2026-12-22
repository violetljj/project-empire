//! Read orders and offers from the arena, not from an AI controller. A
//! pending proposal remains distinct from an expired or declined proposal.
use super::{Ledger, Observer, Offer, World};
use empire_contracts::generated::{
    DiplomaticStance, PlunderMechanicRewardsTrigger, SIM_TPS, SimCommand, SimEvent,
};
impl Ledger {
    pub(super) fn events(&mut self, world: &World) {
        // Fast matches clear this tick's buffer after ObserveTick; replay-recording matches append.
        let start = if world.config.retain_history == Some(false) {
            0
        } else {
            self.cursor
        };
        for event in &world.events[start..] {
            self.track(world, event);
            self.entry(world, event);
            match event {
                SimEvent::PlunderAwarded {
                    tick,
                    player_id,
                    target_id,
                    ..
                } if let Some(seat) = self.report.seats.get_mut(*player_id as usize) => {
                    if seat.first_plunder_tick.is_some() {
                        seat.second_plunder_tick.get_or_insert(*tick);
                    } else {
                        seat.first_plunder_tick = Some(*tick);
                        seat.first_plunder_target = world
                            .entities
                            .get(*target_id as u32)
                            .map(|target| target.def_id.clone());
                    }
                }
                SimEvent::DiplomacyChanged {
                    tick,
                    player_id,
                    target_player_id,
                    stance: DiplomaticStance::Enemy,
                } => {
                    for id in [*player_id, *target_player_id] {
                        if let Some(seat) = self.report.seats.get_mut(id as usize) {
                            seat.first_hostile_tick.get_or_insert(*tick);
                        }
                    }
                }
                SimEvent::TermsOffered { tick, offer } => {
                    let beneficiary = if offer.subject_id == offer.from_player_id {
                        offer.to_player_id
                    } else {
                        offer.from_player_id
                    };
                    self.report.offers.insert(
                        offer.id,
                        Offer {
                            kind: offer.kind,
                            from: Some(offer.from_player_id),
                            subject: offer.subject_id,
                            beneficiary,
                            offered_tick: *tick,
                            receipt: None,
                            cession_owners: None,
                            cessions: offer
                                .regional_terms
                                .iter()
                                .flat_map(|terms| terms.cede_region_ids.iter().flatten().cloned())
                                .collect(),
                            payments: offer
                                .regional_terms
                                .as_ref()
                                .and_then(|o| o.tribute_by_region.clone()),
                            tribute: offer.tribute.clone(),
                            tribute_rate_pct: offer.tribute_rate_pct,
                            expires_tick: Some(offer.expires_tick),
                            offered_weariness: Some([
                                world.players[&offer.from_player_id].war_weariness,
                                world.players[&offer.to_player_id].war_weariness,
                            ]),
                            proposer_clock: world
                                .hegemony_countdowns()
                                .find(|c| c.player_id == offer.from_player_id)
                                .map(|c| [c.economy, c.diplomacy]),
                            recipient_clock: world
                                .hegemony_countdowns()
                                .find(|c| c.player_id == offer.to_player_id)
                                .map(|c| [c.economy, c.diplomacy]),
                            accepted: None,
                            resolved_tick: None,
                        },
                    );
                }
                SimEvent::TermsResolved {
                    tick,
                    offer_id,
                    accepted,
                    ..
                } => {
                    let offer = self
                        .report
                        .offers
                        .get_mut(offer_id)
                        .expect("a resolution follows its offer in the same match");
                    offer.accepted = Some(*accepted);
                    offer.resolved_tick = Some(*tick);
                    // Read back the signatory's actual decision (including
                    // stale or expired terms), not the previous order.
                    offer.receipt = world
                        .treaty_brief(offer.subject)
                        .receipt(*offer_id)
                        .and_then(|r| serde_json::to_value(r).ok());
                    if *accepted && !offer.cessions.is_empty() {
                        let flags = world.region_views(-1).unwrap_or_default();
                        offer.cession_owners = Some(
                            offer
                                .cessions
                                .iter()
                                .map(|id| {
                                    flags
                                        .iter()
                                        .find(|r| r.id == *id)
                                        .and_then(|r| r.owner_player_id)
                                })
                                .collect(),
                        );
                    }
                }
                _ => {}
            }
        }
        self.cursor = world.events.len();
    }
}
impl Observer {
    /// Lab tapes retain orders but discard events after every tick. Drain
    /// anything added by Terms and restart the cursor before that clear.
    pub(crate) fn drain(&self, world: &World) {
        let mut ledger = self.0.lock().expect("arena observer");
        ledger.events(world);
        ledger.cursor = 0;
    }

    pub(crate) fn orders(&self, world: &World, commands: &[SimCommand]) {
        if commands.is_empty() {
            return;
        }
        let tick = world.tick.saturating_sub(1);
        let mut ledger = self.0.lock().expect("arena observer");
        ledger.orders(world, commands);
        if tick >= 5 * 60 * SIM_TPS {
            return;
        }
        for command in commands {
            let SimCommand::AttackTarget {
                player_id,
                entity_ids,
                target_entity_id,
                ..
            } = command
            else {
                continue;
            };
            let Some(seat) = ledger.report.seats.get_mut(*player_id as usize) else {
                continue;
            };
            let Some(target) = world.entities.get(*target_entity_id) else {
                continue;
            };
            if seat.first_opening_raid_order_tick.is_some()
                || target.owner_id < 0
                || target.owner_id == *player_id
                || !entity_ids.iter().any(|&id| {
                    world.entities.get(id).is_some_and(|unit| {
                        world
                            .get_def_for_entity(unit)
                            .tags
                            .iter()
                            .any(|tag| tag == "cavalry")
                    })
                })
            {
                continue;
            }
            if empire_sim::mechanics::civilization_mechanics(world, *player_id)
                .and_then(|mechanics| mechanics.plunder)
                .is_some_and(|plunder| {
                    plunder.rewards.iter().any(|reward| {
                        reward.trigger == PlunderMechanicRewardsTrigger::RaidResource
                            && reward.target_def_ids.contains(&target.def_id)
                    })
                })
            {
                seat.first_opening_raid_order_tick = Some(tick);
                seat.fleet.raid_gap(world, entity_ids, target.x, target.y);
            }
        }
    }
}
