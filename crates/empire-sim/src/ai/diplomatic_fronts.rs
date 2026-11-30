use super::*;
use empire_contracts::generated::EntityActionState;

impl DiplomacyAgent {
    pub(super) fn observe_fronts(&mut self, dip: &Diplomacy<'_>) {
        for &rival in &dip.rivals {
            if rival.our_stance != Stance::Enemy {
                self.fronts.remove(&rival.player_id);
                continue;
            }
            let rival_power = i64::from(rival.power);
            let margin =
                100 * (dip.own_power - rival_power) / (dip.own_power + rival_power).max(1000);
            if self
                .fronts
                .get(&rival.player_id)
                .is_none_or(|front| (margin - front.margin).abs() >= 20)
            {
                self.fronts.insert(
                    rival.player_id,
                    Front {
                        since: dip.view.tick,
                        margin,
                    },
                );
            }
        }
    }

    pub(super) fn truce<'a>(
        &self,
        frame: &TacticalFrame<'_>,
        dip: &Diplomacy<'a>,
    ) -> Option<&'a PublicSeat> {
        let view = dip.view;
        let ResourceBundle {
            food, wood, gold, ..
        } = view.resources;
        let strained = food <= 60 && (view.population <= 8 || wood < 120)
            || wood < 65 && gold < 65 && food < 180;
        let wounded = frame
            .army
            .iter()
            .filter(|u| i64::from(u.hp) * 2 <= i64::from(u.max_hp))
            .count();
        let regroup = wounded >= 2 && wounded * 4 >= frame.army.len();
        let multiple_attacks = view
            .visible_attackers
            .iter()
            .filter(|&id| {
                view.visible_enemies
                    .iter()
                    .any(|e| e.owner_id == *id && e.action == EntityActionState::Attacking)
            })
            .take(2)
            .count()
            >= 2;
        let pacified = dip
            .rivals
            .iter()
            .any(|r| r.our_stance == Stance::Neutral && r.their_stance != Stance::Ally);
        let w = dip.weights;
        let mut best: Option<(&PublicSeat, i64)> = None;
        for &rival in &dip.rivals {
            let power = i64::from(rival.power);
            if same_as(rival, dip.threat)
                || rival.our_stance != Stance::Enemy
                || dip.attacked_by(rival)
                || outmatches(dip.own_power, power)
                || view.tick < self.next_truce.get(&rival.player_id).copied().unwrap_or(0)
            {
                continue;
            }
            if !matches!(rival.their_stance, Stance::Neutral | Stance::Enemy) {
                continue;
            }
            let offer = rival.their_stance == Stance::Neutral;
            let age = view.tick - self.fronts[&rival.player_id].since;
            let stalled = age >= STALE_FRONT;
            let aid = dip.gift(rival);
            let common_threat = dip.threat.is_some_and(|threat| {
                threat.team != rival.team
                    && (view
                        .victory_countdown
                        .as_ref()
                        .is_some_and(|c| c.owner_player_id == threat.player_id)
                        || outmatches(i64::from(threat.power), power))
            });
            let losing = outmatches(power, dip.own_power);
            let crisis = common_threat
                || multiple_attacks
                || regroup && !view.visible_attackers.is_empty()
                || strained
                || losing;
            if (!crisis || pacified && !(multiple_attacks && regroup)) && aid < PEACE_GIFT {
                continue;
            }
            if !offer
                && (!dip
                    .rivals
                    .iter()
                    .any(|r| r.player_id != rival.player_id && r.our_stance == Stance::Enemy)
                    || age < 90 * SIM_TPS
                    || !stalled && !multiple_attacks && !common_threat && aid < PEACE_GIFT)
            {
                continue;
            }
            let value = w.balance / 6 + w.generosity / 8 - w.opportunism / 8
                + if offer { 12 } else { 0 }
                + if stalled { 8 } else { 0 }
                + if common_threat { 16 } else { 0 }
                + if multiple_attacks { 18 } else { 0 }
                + if strained { 15 } else { 0 }
                + if regroup { 12 } else { 0 }
                + if losing { 10 } else { 0 }
                + i64::from(aid.div_euclid(10).min(18));
            if value >= 32 && best.is_none_or(|(_, max)| value > max) {
                best = Some((rival, value));
            }
        }
        best.map(|(rival, _)| rival)
    }
}
