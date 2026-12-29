//! A compact with an independent peer is not membership of its victory team.
//! Only public bilateral stances and our own fronts inform this decision.
use super::{DiplomaticStance as Stance, Front, PlayerView, PublicSeat, SimCommand};

pub(in crate::desktop_ai) fn answer_alliance(view: &PlayerView, orders: &mut Vec<SimCommand>) {
    if view.diplomacy_locked || view.overlord_id.is_some() || view.defeated || view.match_ended {
        return;
    }
    let peers = || {
        view.other_players
            .iter()
            .filter(|p| !p.defeated && p.overlord_id.is_none() && p.team != view.team)
    };
    let busy = |p: &PublicSeat| {
        view.incoming_offers
            .iter()
            .any(|o| o.from_player_id == p.player_id)
            || orders.iter().any(|order| {
                matches!(order,
                SimCommand::ProposeTerms { target_player_id, .. }
                | SimCommand::SetDiplomacy { target_player_id, .. }
                    if *target_player_id == p.player_id)
            })
    };
    let stance = |to, stance| SimCommand::SetDiplomacy {
        player_id: view.player_id,
        target_player_id: to,
        stance,
        queued: None,
    };
    // Repudiated pacts and pacts between the last two remaining crowns
    // end without an automatic declaration of war.
    if let Some(peer) = peers().find(|p| p.our_stance == Stance::Ally) {
        if (peer.their_stance != Stance::Ally || !peers().any(|p| p.team != peer.team))
            && !busy(peer)
        {
            orders.push(stance(peer.player_id, Stance::Neutral));
        }
        return;
    }

    // Accept at most one overture, preferring the weaker counterweight.
    // Friendship cannot buy off an invasion or settle occupied territory.
    let partner = peers()
        .filter(|p| p.their_stance == Stance::Ally)
        .filter(|p| {
            !busy(p)
                && !view.visible_attackers.contains(&p.player_id)
                && !view.hegemony_countdowns.iter().any(|c| {
                    c.player_id == p.player_id && (c.diplomacy.is_some() || c.economy.is_some())
                })
                && peers().any(|other| {
                    other.team != p.team
                        && other.our_stance == Stance::Enemy
                        && i64::from(other.power) * 5 >= i64::from(p.power) * 4
                })
        })
        .filter(|p| {
            let front = Front::observe(view, p);
            front.lost == 0 && front.occupied == 0
        })
        .min_by_key(|p| (p.power, p.player_id));
    if let Some(partner) = partner {
        orders.push(stance(partner.player_id, Stance::Ally));
    }
}
