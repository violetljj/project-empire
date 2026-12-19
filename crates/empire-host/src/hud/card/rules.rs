use empire_contracts::generated::{
    CivilizationDef, DesktopHudActionKind as Kind, DiplomaticOffer, DiplomaticStance,
    EffectHookEvent, EntityDef, ResourceBundle, SimCommand, SimCommandProposeTermsKind, TermsKind,
};
use empire_sim::engine::PlayerView;
use serde_json::Value;

use super::{CommandCard, HudAction};
use crate::{hud::age_key, runner::WorldView};

impl CommandCard<'_> {
    pub(super) fn terms(&mut self) {
        let view = self.view;
        let player_id = view.player_id;
        let active = |offer: &&DiplomaticOffer| {
            offer.to_player_id == player_id && i64::from(offer.expires_tick) > i64::from(view.tick)
        };
        for offer in view.incoming_offers.iter().filter(active) {
            let kind = match offer.kind {
                TermsKind::Peace => "议和",
                TermsKind::Vassalage => "称臣",
                TermsKind::Surrender => "投降",
            };
            let sender = self.seat_label(offer.from_player_id);
            let subject = if offer.subject_id == player_id {
                "我方"
            } else {
                "对方"
            };
            let terms = regional_terms(self.frame, offer);
            for (accept, verb) in [(true, "接受"), (false, "拒绝")] {
                self.offer(
                    format!("terms/{}/{accept}", offer.id),
                    Kind::Terms,
                    format!("{verb}{sender}的条款（{subject}{kind}{terms}）"),
                    true,
                    None,
                    HudAction::Command(SimCommand::RespondTerms {
                        player_id,
                        offer_id: offer.id,
                        accept,
                        queued: None,
                    }),
                );
            }
        }
        if !view.diplomacy_locked && view.overlord_id.is_none() {
            self.declarations();
        }
        for rival in view.other_players.iter().filter(|r| {
            !r.defeated
                && r.player_id != player_id
                && (r.our_stance == DiplomaticStance::Enemy
                    || r.their_stance == DiplomaticStance::Enemy)
                && !view
                    .incoming_offers
                    .iter()
                    .filter(active)
                    .any(|offer| offer.from_player_id == r.player_id)
        }) {
            let target = rival.player_id;
            let label = self.seat_label(target);
            use SimCommandProposeTermsKind as Proposal;
            for (id, text, kind, subject_id) in [
                ("peace", "向其议和", Proposal::Peace, player_id),
                ("vassal", "要求称臣", Proposal::Vassalage, target),
                ("demand", "劝降", Proposal::Surrender, target),
                ("yield", "我方请降", Proposal::Surrender, player_id),
            ] {
                let enabled = kind == Proposal::Surrender
                    || (!view.diplomacy_locked
                        && view.overlord_id.is_none()
                        && rival.overlord_id.is_none());
                self.offer(
                    format!("terms/{target}/{id}"),
                    Kind::Terms,
                    format!("{label}・{text}"),
                    enabled,
                    None,
                    HudAction::Command(SimCommand::ProposeTerms {
                        player_id,
                        target_player_id: target,
                        subject_id,
                        kind,
                        queued: None,
                    }),
                );
            }
        }
    }

    /// Expiry removes the protection; it does not itself start another war.
    /// Only offer war against an independent, peaceful rival, never an ally.
    fn declarations(&mut self) {
        use empire_contracts::generated::SIM_TPS;

        let view = self.view;
        for rival in view.other_players.iter().filter(|r| {
            r.player_id != view.player_id
                && !r.defeated
                && r.overlord_id.is_none()
                && r.our_stance == DiplomaticStance::Neutral
                && r.their_stance != DiplomaticStance::Enemy
                && !view.allied_player_ids.contains(&r.player_id)
        }) {
            let target = rival.player_id;
            let active = rival.has_truce || view.treaty_remaining_ticks > 0;
            let label = if active {
                let until = self
                    .frame
                    .truce_ends
                    .get(&target)
                    .copied()
                    .unwrap_or(0)
                    .max(view.tick as i32 + view.treaty_remaining_ticks);
                let seconds = (until as u32).div_ceil(SIM_TPS);
                format!("停战至 {:02}:{:02}", seconds / 60, seconds % 60)
            } else {
                format!("向{}宣战", self.seat_label(target))
            };
            self.offer(
                format!("terms/{target}/declare"),
                Kind::Terms,
                label,
                !active,
                None,
                HudAction::Command(SimCommand::SetDiplomacy {
                    player_id: view.player_id,
                    target_player_id: target,
                    stance: DiplomaticStance::Enemy,
                    queued: None,
                }),
            );
        }
    }

    fn seat_label(&self, id: i32) -> String {
        self.view
            .other_players
            .iter()
            .find(|seat| seat.player_id == id)
            .and_then(|seat| {
                self.frame
                    .civilization_defs
                    .iter()
                    .find(|civ| civ.id == seat.civ_id)
            })
            .map_or_else(|| format!("席位 {id}"), |civ| civ.display_name.clone())
    }
}

fn regional_terms(frame: &WorldView, offer: &DiplomaticOffer) -> String {
    let Some(regional) = &offer.regional_terms else {
        return String::new();
    };
    let regions = frame
        .native_map
        .as_ref()
        .and_then(|map| map.territory.as_ref());
    let name = |id: &str| {
        regions
            .and_then(|territory| territory.regions.iter().find(|region| region.id == id))
            .map_or("地区", |region| region.name.as_str())
    };
    let mut label = String::new();
    if let Some(ids) = &regional.cede_region_ids {
        let names = ids.iter().map(|id| name(id)).collect::<Vec<_>>();
        label.push_str(&format!("，割让{}", names.join("、")));
    }
    if let Some(payments) = &regional.tribute_by_region {
        let summaries = payments
            .iter()
            .map(|payment| {
                format!(
                    "{}每{}秒{}金",
                    name(&payment.region_id),
                    f64::from(payment.interval_ticks)
                        / f64::from(empire_contracts::generated::SIM_TPS),
                    payment.gold
                )
            })
            .collect::<Vec<_>>();
        label.push_str(&format!("，纳贡{}", summaries.join("、")));
    }
    label
}

pub(super) fn research_factor(frame: &WorldView, view: &PlayerView) -> i64 {
    let age = age_key(view.age);
    frame
        .local_civilization
        .iter()
        .flat_map(|civ| &civ.hooks)
        .chain(
            frame
                .tech_defs
                .iter()
                .filter(|tech| view.researched_tech_ids.contains(&tech.id))
                .flat_map(|tech| &tech.hooks),
        )
        .filter(|hook| hook.event == EffectHookEvent::OnAgeUp)
        .filter_map(|hook| decimal_milli(hook.params.get(age)?))
        .fold(1_000, |factor, modifier| factor * modifier / 1_000)
}

pub(super) fn adjusted_research_cost(base: &ResourceBundle, factor: i64) -> ResourceBundle {
    let scale = |amount| (i64::from(amount) * factor).div_euclid(1_000) as i32;
    ResourceBundle {
        food: scale(base.food),
        wood: scale(base.wood),
        gold: scale(base.gold),
        stone: scale(base.stone),
    }
}

// Mirror the simulation's decimal rounding using only content and the local seat's view.
fn decimal_milli(value: &Value) -> Option<i64> {
    let decimal = value.as_number()?.to_string();
    let (mantissa, exponent) = decimal.split_once(['e', 'E']).unwrap_or((&decimal, "0"));
    let digits: i128 = mantissa.replace('.', "").parse().ok()?;
    let places = mantissa
        .split_once('.')
        .map_or(0, |(_, fraction)| fraction.len() as i32);
    let scale = exponent.parse::<i32>().ok()? - places + 3;
    let rounded = if scale >= 0 {
        digits.checked_mul(10_i128.checked_pow(scale as u32)?)?
    } else {
        let divisor = 10_i128.checked_pow(scale.unsigned_abs())?;
        digits.div_euclid(divisor) + i128::from(digits.rem_euclid(divisor) >= divisor / 2)
    };
    i64::try_from(rounded).ok()
}

pub(super) fn affordable(stock: &ResourceBundle, cost: Option<&ResourceBundle>) -> bool {
    cost.is_some_and(|cost| {
        stock.food >= cost.food
            && stock.wood >= cost.wood
            && stock.gold >= cost.gold
            && stock.stone >= cost.stone
    })
}

pub(super) fn allowed(
    civ: Option<&CivilizationDef>,
    all: &[CivilizationDef],
    id: &str,
    unique: impl Fn(&CivilizationDef, &str) -> bool,
) -> bool {
    civ.is_none_or(|ours| !ours.disabled_entity_ids.iter().any(|blocked| blocked == id))
        && (civ.is_some_and(|ours| unique(ours, id)) || !all.iter().any(|other| unique(other, id)))
}

pub(super) fn listed(list: Option<&[String]>, id: &str) -> bool {
    list.is_some_and(|choices| choices.iter().any(|choice| choice == id))
}

pub(super) fn tagged(def: &EntityDef, tag: &str) -> bool {
    def.tags.iter().any(|candidate| candidate == tag)
}

pub(super) fn capable(unit: &EntityDef, site: &EntityDef, civ: Option<&CivilizationDef>) -> bool {
    (tagged(unit, "villager") && unit.gatherer.is_some())
        || (tagged(unit, "infantry") && tagged(site, "stakes"))
        || unit
            .can_build_tags
            .as_ref()
            .is_some_and(|tags| tags.iter().any(|tag| tagged(site, tag)))
        || civ.is_some_and(|civ| {
            civ.hooks.iter().any(|hook| {
                hook.event == EffectHookEvent::OnMatchStart
                    && hook
                        .params
                        .get("fieldBuilderTag")
                        .and_then(Value::as_str)
                        .is_some_and(|tag| tagged(unit, tag))
                    && hook
                        .params
                        .get("fieldBuildableTags")
                        .and_then(Value::as_array)
                        .is_some_and(|tags| {
                            tags.iter()
                                .filter_map(Value::as_str)
                                .any(|tag| tagged(site, tag))
                        })
            })
        })
}
