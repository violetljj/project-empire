use empire_contracts::generated::{
    DiplomaticOffer, DiplomaticRegionalTerms, DiplomaticRegionalTermsTributeByRegion, ResourceType,
    SimEvent, TermsKind,
};

use crate::{engine::World, math::StateHasher};

use super::diplomacy::has_truce;

#[cfg(test)]
mod tests;

#[derive(Clone, Debug, serde::Deserialize, serde::Serialize)]
struct Installment {
    payment: DiplomaticRegionalTermsTributeByRegion,
    subject: i32,
    other: i32,
    next_tick: u32,
    peace: bool,
    #[serde(default)]
    arrears: i32,
}

#[derive(Clone, Debug, Default, serde::Deserialize, serde::Serialize)]
pub(crate) struct RegionalTreaties {
    installments: Vec<Installment>,
}

impl RegionalTreaties {
    pub(crate) fn hash(&self, h: &mut StateHasher) {
        h.write_int(self.installments.len() as i32);
        for installment in &self.installments {
            hash_payment(&installment.payment, h);
            h.write_int(installment.subject);
            h.write_int(installment.other);
            h.write_int(installment.next_tick as i32);
            h.write_byte(u8::from(installment.peace));
            if installment.arrears != 0 {
                h.write_string("regional-tribute-arrears");
                h.write_int(installment.arrears);
            }
        }
    }
}

fn hash_payment(payment: &DiplomaticRegionalTermsTributeByRegion, h: &mut StateHasher) {
    h.write_string(&payment.region_id);
    h.write_int(payment.gold);
    h.write_int(payment.interval_ticks);
}

pub(crate) fn hash_offer(offer: &DiplomaticOffer, h: &mut StateHasher) {
    h.write_byte(u8::from(offer.regional_terms.is_some()));
    let Some(terms) = &offer.regional_terms else {
        return;
    };
    let cessions = terms.cede_region_ids.as_deref().unwrap_or_default();
    h.write_int(cessions.len() as i32);
    for id in cessions {
        h.write_string(id);
    }
    let payments = terms.tribute_by_region.as_deref().unwrap_or_default();
    h.write_int(payments.len() as i32);
    for payment in payments {
        hash_payment(payment, h);
    }
}

pub(super) fn propose(
    world: &World,
    subject: i32,
    other: i32,
    kind: TermsKind,
) -> Option<DiplomaticRegionalTerms> {
    let territory = world.territory.as_ref()?;
    let mut cessions = Vec::new();
    let mut payments = Vec::new();
    for region in territory.regions() {
        let reverse = kind == TermsKind::Peace
            && region.owner == Some(other)
            && region.controller == Some(subject);
        let forward = region.owner == Some(subject);
        if reverse || forward && (kind == TermsKind::Surrender || region.controller == Some(other))
        {
            cessions.push(region.id.clone());
        } else if forward && region.controller == Some(subject) && territory.config.tribute_gold > 0
        {
            payments.push(DiplomaticRegionalTermsTributeByRegion {
                region_id: region.id.clone(),
                gold: territory.config.tribute_gold,
                interval_ticks: territory.config.tribute_interval_ticks as i32,
            });
        }
    }
    (!cessions.is_empty() || !payments.is_empty()).then_some(DiplomaticRegionalTerms {
        cede_region_ids: (!cessions.is_empty()).then_some(cessions),
        tribute_by_region: (!payments.is_empty()).then_some(payments),
    })
}

pub(super) fn valid(world: &World, offer: &DiplomaticOffer, other: i32) -> bool {
    let Some(territory) = &world.territory else {
        return offer.regional_terms.is_none();
    };
    let terms = offer.regional_terms.as_ref();
    let cessions = terms
        .and_then(|terms| terms.cede_region_ids.as_deref())
        .unwrap_or_default();
    let payments = terms
        .and_then(|terms| terms.tribute_by_region.as_deref())
        .unwrap_or_default();
    let subject = Some(offer.subject_id);
    if offer.kind == TermsKind::Surrender
        && territory
            .regions()
            .iter()
            .filter(|region| region.owner == subject)
            .count()
            != cessions.len()
    {
        return false;
    }
    let find = |id: &str| {
        territory
            .regions()
            .iter()
            .find(|region| region.id == id && region.owner == subject)
    };
    cessions.iter().all(|id| {
        find(id).is_some_and(|region| {
            offer.kind == TermsKind::Surrender || region.controller == Some(other)
        }) || offer.kind == TermsKind::Peace
            && territory.regions().iter().any(|region| {
                region.id == *id && region.owner == Some(other) && region.controller == subject
            })
    }) && payments
        .iter()
        .all(|payment| find(&payment.region_id).is_some_and(|region| region.controller == subject))
}

pub(super) fn accept(world: &mut World, offer: &DiplomaticOffer, other: i32) {
    let Some(territory) = &mut world.territory else {
        return;
    };
    let Some(terms) = &offer.regional_terms else {
        return;
    };
    for id in terms.cede_region_ids.iter().flatten() {
        let receiving_seat = if offer.kind == TermsKind::Peace
            && territory
                .regions()
                .iter()
                .any(|region| region.id == *id && region.owner == Some(other))
        {
            offer.subject_id
        } else {
            other
        };
        territory.cede(id, receiving_seat);
    }
    for payment in terms.tribute_by_region.iter().flatten() {
        territory.treaties.installments.push(Installment {
            payment: payment.clone(),
            subject: offer.subject_id,
            other,
            next_tick: world.tick.saturating_add(payment.interval_ticks as u32),
            peace: offer.kind == TermsKind::Peace,
            arrears: 0,
        });
    }
}

pub(super) fn step(world: &mut World) {
    if world.game_over.is_some() {
        return;
    }
    let Some(territory) = &mut world.territory else {
        return;
    };
    let mut installments = std::mem::take(&mut territory.treaties.installments);
    installments.retain_mut(|due| {
        let subject = &world.players[&due.subject];
        let other = &world.players[&due.other];
        let agreement_active = if due.peace {
            has_truce(subject, due.other, world.tick)
        } else {
            subject.overlord_id == Some(due.other)
        };
        if subject.defeated || other.defeated || !agreement_active {
            return false;
        }
        let Some(region) = territory
            .regions()
            .iter()
            .find(|region| region.id == due.payment.region_id && region.owner == Some(due.subject))
        else {
            return false;
        };
        let controls_region = region.controller == Some(due.subject);
        if world.tick >= due.next_tick {
            due.next_tick = world.tick.saturating_add(due.payment.interval_ticks as u32);
            if controls_region {
                due.arrears = due.arrears.saturating_add(due.payment.gold);
            }
        }
        let amount = due.arrears.min(subject.resources.gold.max(0));
        if controls_region && amount > 0 {
            due.arrears -= amount;
            world
                .players
                .get_mut(&due.subject)
                .expect("active subject")
                .resources
                .gold -= amount;
            let stock = &mut world
                .players
                .get_mut(&due.other)
                .expect("active recipient")
                .resources
                .gold;
            *stock = stock.saturating_add(amount);
            world.events.push(SimEvent::TributeSent {
                tick: world.tick,
                from_player_id: due.subject,
                to_player_id: due.other,
                resource: ResourceType::Gold,
                amount,
                net_amount: amount,
            });
        }
        true
    });
    territory.treaties.installments = installments;
}
