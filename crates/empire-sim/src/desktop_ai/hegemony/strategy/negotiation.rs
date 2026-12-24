//! Compare only fronts and strength bands this seat can observe. A ceasefire
//! closes the old negotiation; a later war can start with the same terms.
use super::{
    Deserialize, PlayerView, Serialize, SimCommand, SimCommandProposeTermsKind, Strategy, hostile,
    own_power, rival_seat,
};
use empire_contracts::generated::TermsKind;

pub(in super::super) fn intercept_terms(
    view: &PlayerView,
    rival: i32,
    order: &mut SimCommand,
) -> bool {
    match order {
        SimCommand::ProposeTerms {
            target_player_id, ..
        } => *target_player_id != rival,
        SimCommand::RespondTerms {
            offer_id, accept, ..
        } => {
            // Refuse the truce explicitly instead of leaving it outstanding
            // until expiration. The rival giving up its crown can end the race.
            if view.incoming_offers.iter().any(|o| {
                o.id == *offer_id
                    && o.from_player_id == rival
                    && (o.kind == TermsKind::Peace || o.subject_id != rival)
                    && !crate::desktop_ai::diplomacy::recovery_offer(view, o)
            }) {
                *accept = false;
            }
            true
        }
        _ => true,
    }
}

#[derive(Clone, Debug, Eq, PartialEq, Deserialize, Serialize)]
pub(super) struct Proposal {
    kind: SimCommandProposeTermsKind,
    subject: i32,
    cessions: Vec<String>,
    #[serde(default)]
    counter_cessions: Vec<String>,
    #[serde(default)]
    taxable: Vec<String>,
    power_band: i32,
    weariness_bands: [i32; 2],
    #[serde(default)]
    sent: u32,
    #[serde(default)]
    reminders: u8,
}

impl Proposal {
    fn same_terms(&self, other: &Self) -> bool {
        self.kind == other.kind
            && self.subject == other.subject
            && self.cessions == other.cessions
            && self.counter_cessions == other.counter_cessions
            && self.taxable == other.taxable
    }

    // A newly occupied enemy flag changes the price automatically. It isn't a
    // concession by the sender. Count only land we give up, in either direction
    // of a two-sided peace, or an actual shift to paying / submitting ourselves.
    fn yields_more_than(&self, old: &Self, sender: i32) -> bool {
        let giving = |p: &Self| {
            if p.subject == sender {
                p.cessions.len()
            } else {
                p.counter_cessions.len()
            }
        };
        giving(self) > giving(old)
            || self.subject == sender
                && (old.subject != sender
                    || self.kind == SimCommandProposeTermsKind::Vassalage && old.kind != self.kind)
    }

    fn revisit(&mut self, old: &Self, sender: i32) -> bool {
        if self.yields_more_than(old, sender) {
            return true;
        }
        if self.same_terms(old)
            && self.power_band.abs_diff(old.power_band) < 2
            && self
                .weariness_bands
                .iter()
                .zip(old.weariness_bands)
                .all(|(new, prev)| new.abs_diff(prev) < 2)
        {
            return false;
        }
        // One negotiating thread per pair per war. Don't bypass its backoff
        // by alternating tribute and vassalage or repeatedly flipping a flag.
        let pause = 150 + 60 * u32::from(old.reminders.min(3));
        if self.sent.saturating_sub(old.sent) < pause * super::SIM_TPS {
            return false;
        }
        self.reminders = old.reminders.saturating_add(1);
        true
    }
}

impl Strategy {
    pub(super) fn close_negotiations(&mut self, view: &PlayerView) {
        self.last_proposal.retain(|id, _| {
            view.other_players
                .iter()
                .any(|seat| seat.player_id == *id && rival_seat(view, seat) && hostile(seat))
        });
    }

    pub(in super::super) fn worth_retrying(
        &mut self,
        view: &PlayerView,
        order: &SimCommand,
    ) -> bool {
        let SimCommand::ProposeTerms {
            target_player_id,
            subject_id,
            kind,
            ..
        } = order
        else {
            return true;
        };
        if *kind == SimCommandProposeTermsKind::Surrender {
            return true;
        }
        let Some(rival) = view
            .other_players
            .iter()
            .find(|r| r.player_id == *target_player_id)
        else {
            return true;
        };
        if !rival_seat(view, rival) || !hostile(rival) {
            return false;
        }
        let beneficiary = if *subject_id == view.player_id {
            *target_player_id
        } else {
            view.player_id
        };
        let own = i64::from(own_power(view));
        let their = i64::from(rival.power);
        let mut proposal = Proposal {
            kind: *kind,
            subject: *subject_id,
            cessions: Vec::new(),
            counter_cessions: Vec::new(),
            taxable: Vec::new(),
            sent: view.tick,
            reminders: 0,
            power_band: ((own * 10) / (own + their).max(1)) as i32,
            weariness_bands: [view.war_weariness / 20, rival.war_weariness / 20],
        };
        // Peace recognises occupations in both directions. Held home
        // districts can also support tribute without any cessions.
        for r in view.regions.iter().flatten() {
            match (r.owner_player_id, r.controller_player_id) {
                (Some(a), Some(b)) if a == *subject_id && b == beneficiary => {
                    proposal.cessions.push(r.id.clone())
                }
                (Some(a), Some(b))
                    if a == beneficiary
                        && b == *subject_id
                        && *kind == SimCommandProposeTermsKind::Peace =>
                {
                    proposal.counter_cessions.push(r.id.clone())
                }
                (Some(a), Some(b)) if a == *subject_id && b == a => {
                    proposal.taxable.push(r.id.clone())
                }
                _ => {}
            }
        }
        // Public flag order can change on exploration even if the price hasn't.
        proposal.cessions.sort();
        proposal.counter_cessions.sort();
        proposal.taxable.sort();
        if let Some(old) = self.last_proposal.get(target_player_id)
            && !proposal.revisit(old, view.player_id)
        {
            return false;
        }
        self.last_proposal.insert(*target_player_id, proposal);
        true
    }
}

#[cfg(test)]
mod tests {
    use super::super::super::objective_tests::{district_scene, enemy};
    use super::*;
    use empire_contracts::generated::{SIM_TPS, SimCommandProposeTermsKind::*};

    #[test]
    fn a_fighting_front_does_not_turn_every_flag_change_into_an_ultimatum() {
        let mut view = district_scene().world().player_view(0).unwrap();
        view.other_players = vec![enemy(1, None)];
        let mut plan = Strategy::default();
        let order = |subject_id, kind| SimCommand::ProposeTerms {
            player_id: 0,
            target_player_id: 1,
            subject_id,
            kind,
            queued: None,
        };
        // The offer times in Blackwood #641263. Model a contested enemy
        // district changing from taxable to ceded while demands keep coming.
        let mut sent = vec![];
        for (second, controller) in [
            (435, 1),
            (560, 1),
            (602, 0),
            (643, 1),
            (685, 0),
            (810, 1),
            (893, 0),
            (934, 0),
        ] {
            view.tick = second * SIM_TPS;
            let flag = &mut view.regions.as_mut().unwrap()[1];
            flag.owner_player_id = Some(1);
            flag.controller_player_id = Some(controller);
            let kind = if second == 934 { Vassalage } else { Peace };
            if plan.worth_retrying(&view, &order(1, kind)) {
                sent.push(second);
            }
        }
        assert_eq!(sent, [435, 602, 934]);
        assert!(plan.worth_retrying(&view, &order(0, Peace)));
        assert!(plan.worth_retrying(&view, &order(0, Vassalage)));
        assert!(plan.worth_retrying(&view, &order(0, Surrender)));
    }
}
