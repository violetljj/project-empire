//! NoAttack means "pass through" on an assigned survey, not "go home".
//! Resolve that ambiguity before the field army and the raid claim units.
use super::super::guard;
use super::{AgeId, BTreeSet, OpeningRaid, PlayerView, SimCommand};
use crate::{desktop_ai::military, regiments::config::RegimentRules};

impl OpeningRaid {
    pub(in crate::desktop_ai::coordinator::hegemony) fn withdrawals(
        &self,
        view: &PlayerView,
        economy_beat: bool,
        deputy: &mut military::Controller,
        rules: &RegimentRules,
        orders: &mut Vec<SimCommand>,
    ) -> BTreeSet<u32> {
        let mut reserved = guard::withdrawals(view, orders);
        // Only a survey already under way can decline a proposed recall.
        // Never borrow an ordinary retreating unit to start a patrol.
        if self.dispatched
            && self.members.len() == 1
            && view.age == AgeId::Dark
            && view.military_delegated
            && view.overlord_id.is_none()
            && view.hegemony_countdowns.is_empty()
            && (!economy_beat
                || view
                    .desktop_city
                    .as_ref()
                    .is_some_and(|city| city.plunder_gap().is_some()))
            && let Some(&scout) = self.members.first()
            && !reserved.contains(&scout)
        {
            deputy.defer_scout_recall(view, scout, orders);
        }
        deputy.reserve_withdrawals(view, rules, &mut reserved);
        reserved
    }
}
