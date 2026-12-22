//! A private receipt for each signatory and public rules for interpreting the letter.
//! The authoritative TermsResolved event and the command tape remain unchanged.
use empire_contracts::generated::{DiplomaticOffer, SIM_TPS, TermsKind};
use serde::Serialize;

use super::{OFFER_DURATION_TICKS, PEACE_TRUCE_TICKS};
use crate::engine::World;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub(super) enum Decision {
    Accepted,
    Rejected,
    Expired,
    Changed,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct TreatyReceipt {
    id: i32,
    tick: u32,
    rival: i32,
    incoming: bool,
    kind: TermsKind,
    decision: Decision,
}

impl TreatyReceipt {
    pub(super) fn record(world: &mut World, offer: &DiplomaticOffer, decision: Decision) {
        let a = offer.from_player_id;
        let b = offer.to_player_id;
        for (seat, rival) in [(a, b), (b, a)] {
            let receipts = world.treaty_receipts.entry(seat).or_default();
            if receipts.len() == 8 {
                receipts.remove(0);
            }
            receipts.push(Self {
                id: offer.id,
                tick: world.tick,
                rival,
                incoming: seat == b,
                kind: offer.kind,
                decision,
            });
        }
    }
}

pub(super) fn peace_gold(balance: i32) -> i32 {
    (i64::from(balance) * 25).div_euclid(100).min(200) as i32
}

#[derive(Clone, Debug, Default, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct TreatyBrief {
    tps: u32,
    truce_ticks: i32,
    offer_ticks: i32,
    #[serde(skip_serializing_if = "Option::is_none")]
    peace_gold: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    tribute_gold: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    tribute_ticks: Option<u32>,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    receipts: Vec<TreatyReceipt>,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    unite_if_accepted: Vec<i32>,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    concede_if_accepted: Vec<i32>,
}

impl TreatyBrief {
    /// A recent outcome visible to this signatory. Absence is not a rejection.
    pub fn receipt(&self, offer_id: i32) -> Option<TreatyReceipt> {
        self.receipts.iter().find(|r| r.id == offer_id).copied()
    }
}

impl World {
    /// No rival treasury, hidden ownership or remote offers are part of this brief.
    pub fn treaty_brief(&self, viewer: i32) -> TreatyBrief {
        let rules = self.territory.as_ref().map(|t| &t.config);
        let mut unite_if_accepted = Vec::new();
        let mut concede_if_accepted = Vec::new();
        if rules.is_some() {
            for &other in self.players.keys() {
                if !super::eligible(self, viewer, other, TermsKind::Vassalage) {
                    continue;
                }
                if crate::rules::victory::unites(self, other, viewer) {
                    unite_if_accepted.push(other);
                }
                if crate::rules::victory::unites(self, viewer, other) {
                    concede_if_accepted.push(other);
                }
            }
        }
        TreatyBrief {
            unite_if_accepted,
            concede_if_accepted,
            tps: SIM_TPS,
            truce_ticks: PEACE_TRUCE_TICKS,
            offer_ticks: OFFER_DURATION_TICKS,
            peace_gold: self
                .players
                .get(&viewer)
                .filter(|_| rules.is_none())
                .map(|me| peace_gold(me.resources.gold)),
            tribute_gold: rules.map(|r| r.tribute_gold),
            tribute_ticks: rules.map(|r| r.tribute_interval_ticks),
            receipts: self
                .treaty_receipts
                .get(&viewer)
                .cloned()
                .unwrap_or_default(),
        }
    }
}
