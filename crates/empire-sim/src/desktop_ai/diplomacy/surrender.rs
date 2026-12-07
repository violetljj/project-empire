use empire_contracts::generated::{
    DiplomaticOffer, EntityDef, EntityKind, SimCommand, SimCommandProposeTermsKind,
};
use serde::{Deserialize, Serialize};

use crate::engine::PlayerView;

use super::is_warring;

pub(in crate::desktop_ai) const MIN_WEARINESS: i32 = 90;
const COLLAPSE_TICKS: u32 = 1200;

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
pub(in crate::desktop_ai) struct Surrender {
    since: Option<u32>,
    offered: bool,
}

pub(in crate::desktop_ai) fn military(def: &EntityDef) -> bool {
    def.kind == EntityKind::Unit && def.tags.iter().any(|tag| tag == "military")
}

impl Surrender {
    pub(in crate::desktop_ai) fn observe(&mut self, tick: u32, collapsed: bool) {
        if collapsed {
            self.since.get_or_insert(tick);
        } else {
            *self = Self::default();
        }
    }

    fn ready(&self, tick: u32) -> bool {
        !self.offered
            && self
                .since
                .is_some_and(|since| tick - since >= COLLAPSE_TICKS)
    }

    pub(in crate::desktop_ai) fn plan<'a>(
        &mut self,
        view: &PlayerView,
        own_offers: impl Iterator<Item = &'a DiplomaticOffer>,
        commands: &mut Vec<SimCommand>,
    ) {
        if !self.ready(view.tick) || view.diplomacy_locked || view.overlord_id.is_some() {
            return;
        }
        let player_id = view.player_id;
        let own_power = view.power_ratings.get(&player_id).map_or(0, |p| p.total);
        let Some(rival) = view
            .other_players
            .iter()
            .filter(|rival| rival.power > own_power && is_warring(view, rival))
            .max_by_key(|rival| (rival.power, std::cmp::Reverse(rival.player_id)))
        else {
            return;
        };
        let target = rival.player_id;
        // The terms system allows only one open proposal per pair. Preserve
        // responses but don't start another round of peace/vassalage first.
        commands.retain(|command| {
            !matches!(command, SimCommand::ProposeTerms { target_player_id, .. }
                if *target_player_id == target)
        });
        if own_offers.into_iter().any(|offer| {
            (offer.from_player_id == target && offer.to_player_id == player_id)
                || (offer.from_player_id == player_id && offer.to_player_id == target)
        }) {
            return;
        }
        commands.push(SimCommand::ProposeTerms {
            player_id,
            queued: None,
            target_player_id: target,
            kind: SimCommandProposeTermsKind::Surrender,
            subject_id: player_id,
        });
        self.offered = true;
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_short_recovery_restarts_the_full_wait_and_an_offer_is_not_repeated() {
        let mut surrender = Surrender::default();
        surrender.observe(100, true);
        surrender.observe(1299, true);
        assert!(!surrender.ready(1299));
        surrender.observe(1300, false);
        surrender.observe(1301, true);
        assert!(!surrender.ready(2500));
        assert!(surrender.ready(2501));
        surrender.offered = true;
        surrender.observe(4000, true);
        assert!(!surrender.ready(4000));
    }
}
