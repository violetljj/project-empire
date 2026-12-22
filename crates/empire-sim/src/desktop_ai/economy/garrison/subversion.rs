//! Local truces buy time for an exposed settlement, not peace with every soldier in sight.
use super::{distance, live, soldier};
use crate::engine::{PlayerView, VisibleEntityView};
use empire_contracts::generated::{
    DesktopHudSubvert, DesktopHudSubvertQuote, EntityActionState, EntityKind, SimCommand,
    SubvertMechanic, SubvertMode,
};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

#[derive(Clone, Debug, Default, Serialize, Deserialize)]
pub(super) struct Treasury {
    next_purchase: u32,
    next_truce: u32,
    reconsider: BTreeMap<i64, u32>,
}

fn company(e: &VisibleEntityView) -> i64 {
    e.regiment_id.map_or(i64::from(e.id), |r| -1 - i64::from(r))
}

fn reach(view: &PlayerView, e: &VisibleEntityView) -> Option<i64> {
    view.resolved_defs
        .get(&e.def_id)?
        .combat
        .as_ref()?
        .weapons
        .iter()
        .map(|w| i64::from(w.max_range_milli))
        .max()
}

/// The view does not disclose an enemy's orders. Use visible weapon reach and action
/// instead of guessing its target from simulation state.
fn exposed_asset(view: &PlayerView, raider: &VisibleEntityView) -> bool {
    let Some(range) = reach(view, raider) else {
        return false;
    };
    view.own_entities.iter().filter(|e| live(e)).any(|e| {
        let Some(def) = view.resolved_defs.get(&e.def_id) else {
            return false;
        };
        let worker = def.gatherer.is_some();
        if !worker
            && (def.kind != EntityKind::Building || raider.action != EntityActionState::Attacking)
        {
            return false;
        }
        let padding = if worker {
            1500
        } else {
            500 * i64::from(
                e.footprint_tiles_x
                    .unwrap_or(1)
                    .max(e.footprint_tiles_y.unwrap_or(1)),
            )
        };
        distance(e, raider) <= (range + padding).pow(2)
    })
}

fn needs_relief(view: &PlayerView, representative: &VisibleEntityView) -> bool {
    let rivals = || {
        view.visible_enemies
            .iter()
            .chain(&view.neutral_entities)
            .filter(|e| e.owner_id == representative.owner_id && soldier(view, e))
    };
    rivals()
        .filter(|e| company(e) == company(representative))
        .any(|raider| {
            if !exposed_asset(view, raider) {
                return false;
            }
            let attackers = rivals()
                .filter(|e| distance(e, raider) <= 6_000_i64.pow(2))
                .count();
            let defenders = view
                .own_entities
                .iter()
                .filter(|e| live(e))
                .map(|e| {
                    let Some(range) = reach(view, e) else {
                        return 0;
                    };
                    if soldier(view, e) && distance(e, raider) <= (range + 4_000).pow(2) {
                        1
                    } else if view.resolved_defs[&e.def_id].kind == EntityKind::Building
                        && distance(e, raider) <= range.pow(2)
                    {
                        2
                    } else {
                        0
                    }
                })
                .sum::<usize>();
            attackers > defenders
        })
}

fn command(player_id: i32, q: &DesktopHudSubvertQuote) -> SimCommand {
    SimCommand::Subvert {
        player_id,
        queued: None,
        mode: q.mode,
        target_entity_id: q.target_entity_id,
        target_player_id: q.target_player_id,
        patron_player_id: q.patron_player_id,
    }
}

impl Treasury {
    pub(super) fn order(
        &mut self,
        view: &PlayerView,
        offers: &DesktopHudSubvert,
        rule: &SubvertMechanic,
        prior: &[SimCommand],
    ) -> Option<SimCommand> {
        // Quotes precede this seat's diplomatic reply. Accepting terms ends
        // hostilities before a purchase executes, including with vassals.
        let settled: Vec<_> = prior
            .iter()
            .filter_map(|order| {
                let SimCommand::RespondTerms {
                    offer_id,
                    accept: true,
                    ..
                } = order
                else {
                    return None;
                };
                view.incoming_offers
                    .iter()
                    .find(|o| o.id == *offer_id)
                    .map(|o| o.from_player_id)
            })
            .collect();
        let superseded = |q: &DesktopHudSubvertQuote| {
            !settled.is_empty()
                && matches!(q.mode, SubvertMode::Defect | SubvertMode::Truce)
                && view
                    .visible_enemies
                    .iter()
                    .chain(&view.neutral_entities)
                    .find(|e| Some(e.id) == q.target_entity_id)
                    .is_some_and(|e| {
                        settled.contains(&e.owner_id)
                            || view.other_players.iter().any(|p| {
                                p.player_id == e.owner_id
                                    && p.overlord_id.is_some_and(|lord| settled.contains(&lord))
                            })
                    })
        };
        let affordable = || {
            offers
                .quotes
                .iter()
                .filter(|q| q.gold_cost <= view.resources.gold && !superseded(q))
        };
        // Each diplomacy beat may be the last chance to buy a surviving company.
        // Only the simulator's current legal offer can identify a remnant or a mercenary.
        if let Some(offer) = affordable()
            .filter(|q| q.mode == SubvertMode::Defect)
            .min_by_key(|q| (q.gold_cost, q.target_entity_id))
        {
            return Some(command(view.player_id, offer));
        }
        if view.tick < self.next_purchase {
            return None;
        }
        self.reconsider.retain(|_, until| *until > view.tick);
        let age_gold = view
            .desktop_city
            .as_ref()
            .and_then(|c| c.standard_age.as_ref())
            .map_or(0, |(_, cost)| cost.gold);
        let (_, chosen, group) = affordable()
            .filter_map(|q| {
                let mut key = None;
                let priority = match q.mode {
                    SubvertMode::Truce
                        if view.tick >= self.next_truce
                            && view.resources.gold - q.gold_cost >= age_gold.max(q.gold_cost) =>
                    {
                        let id = q.target_entity_id?;
                        let enemy = view
                            .visible_enemies
                            .iter()
                            .chain(&view.neutral_entities)
                            .find(|e| e.id == id)?;
                        let group = company(enemy);
                        if self.reconsider.contains_key(&group) || !needs_relief(view, enemy) {
                            return None;
                        }
                        key = Some(group);
                        0
                    }
                    SubvertMode::BuyAlly | SubvertMode::FreeVassal => 1,
                    SubvertMode::RecruitBuilding => 2,
                    _ => return None,
                };
                Some(((priority, q.gold_cost, q.target_entity_id), q, key))
            })
            .min_by_key(|(score, _, _)| *score)?;
        self.next_purchase = view.tick.saturating_add(120);
        if let Some(group) = group {
            let duration = rule.truce_ticks as u32;
            self.next_truce = view.tick.saturating_add(duration);
            // Give the relief force a real window to counterattack before buying the same unit again.
            self.reconsider
                .insert(group, view.tick.saturating_add(duration.saturating_mul(3)));
        }
        Some(command(view.player_id, chosen))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::desktop_ai::economy::signature_tests::{opening_with_rival, place_for};
    use crate::engine::Engine;
    use empire_contracts::generated::DiplomaticStance;

    fn decide(ai: &mut Treasury, engine: &Engine) -> Option<(SubvertMode, u32)> {
        let view = engine.world().desktop_player_view(0).unwrap();
        let city = view.desktop_city.as_ref().unwrap();
        let offers = city.mechanics.as_ref().unwrap().subvert.as_ref().unwrap();
        let rule = city.rules.as_ref().unwrap().subvert.as_ref().unwrap();
        match ai.order(&view, offers, rule, &[])? {
            SimCommand::Subvert {
                mode,
                target_entity_id: Some(id),
                ..
            } => Some((mode, id)),
            other => panic!("unexpected purchase: {other:?}"),
        }
    }

    #[test]
    fn accepting_terms_supersedes_a_hostile_purchase_but_rejecting_them_does_not() {
        use empire_contracts::generated::{DiplomaticOffer, TermsKind};
        let mut engine = opening_with_rival("subvert", true);
        let merc = place_for(&mut engine, "militia", 1, 20, 19);
        let w = engine.world_mut();
        crate::mechanics::subvert::record_hires(w, &[merc]);
        let p = w.players.get_mut(&0).unwrap();
        p.diplomacy.insert(1, DiplomaticStance::Enemy);
        p.resources.gold = 1_000;
        w.update_fog();
        let mut view = w.desktop_player_view(0).unwrap();
        let city = view.desktop_city.as_ref().unwrap();
        let quotes = &city
            .mechanics
            .as_ref()
            .unwrap()
            .subvert
            .as_ref()
            .unwrap()
            .quotes;
        let quote = quotes
            .iter()
            .find(|q| q.mode == SubvertMode::Defect && q.target_entity_id == Some(merc))
            .unwrap();
        assert_eq!(
            city.order_cost(&command(0, quote)).unwrap().gold,
            quote.gold_cost
        );
        let mut stale = quote.clone();
        stale.target_entity_id = Some(u32::MAX);
        assert!(city.order_cost(&command(0, &stale)).is_none());
        view.incoming_offers.push(DiplomaticOffer {
            id: 7,
            from_player_id: 1,
            to_player_id: 0,
            subject_id: 1,
            kind: TermsKind::Peace,
            tribute: None,
            tribute_rate_pct: None,
            regional_terms: None,
            expires_tick: 600,
        });
        let mut defense = super::super::Defense::default();
        for accept in [true, false] {
            let mut orders = vec![SimCommand::RespondTerms {
                player_id: 0,
                queued: None,
                offer_id: 7,
                accept,
            }];
            defense.orders(&view, false, true, &mut orders);
            let bought = orders.iter().any(|c| {
                matches!(c, SimCommand::Subvert {
                mode: SubvertMode::Defect, target_entity_id: Some(id), ..
            } if *id == merc)
            });
            assert_eq!(bought, !accept);
        }
    }

    #[test]
    fn a_threat_to_workers_buys_time_not_an_indefinite_truce() {
        let mut engine = opening_with_rival("subvert", true);
        let raider = place_for(&mut engine, "militia", 1, 19, 18);
        let w = engine.world_mut();
        let p = w.players.get_mut(&0).unwrap();
        p.diplomacy.insert(1, DiplomaticStance::Enemy);
        p.resources.gold = 1_000;
        w.update_fog();
        let mut ai = Treasury::default();
        assert_eq!(decide(&mut ai, &engine), None); // visible, near town, but no asset threatened
        place_for(&mut engine, "villager", 0, 18, 18);
        let guard = place_for(&mut engine, "militia", 0, 18, 19);
        assert_eq!(decide(&mut ai, &engine), None); // let the local guard counterattack
        engine.world_mut().entities.get_mut(guard).unwrap().hp = 0;
        assert_eq!(decide(&mut ai, &engine), Some((SubvertMode::Truce, raider)));

        let merc = place_for(&mut engine, "militia", 1, 20, 19);
        crate::mechanics::subvert::record_hires(engine.world_mut(), &[merc]);
        engine.world_mut().tick += 1;
        assert_eq!(decide(&mut ai, &engine), Some((SubvertMode::Defect, merc)));
        engine.world_mut().entities.get_mut(merc).unwrap().hp = 0;
        engine.world_mut().tick = ai.next_truce;
        assert_eq!(decide(&mut ai, &engine), None); // expiry is not an automatic renewal
        engine.world_mut().tick = *ai.reconsider.values().next().unwrap();
        assert_eq!(decide(&mut ai, &engine), Some((SubvertMode::Truce, raider)));
    }
}
