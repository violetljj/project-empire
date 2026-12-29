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
            let subject = if offer.subject_id == player_id {
                "我方"
            } else {
                "对方"
            };
            let kind = match offer.kind {
                TermsKind::Peace => "双方议和".to_owned(),
                TermsKind::Vassalage => format!("{subject}称臣"),
                TermsKind::Surrender => format!("{subject}投降"),
            };
            let sender = self.seat_label(offer.from_player_id);
            let terms = regional_terms(self.frame, offer);
            for (accept, verb) in [(true, "接受"), (false, "拒绝")] {
                self.offer(
                    format!("terms/{}/{accept}", offer.id),
                    Kind::Terms,
                    format!("{verb}{sender}的条款（{kind}{terms}）"),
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
            self.alliances();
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

    /// Set only our side of the relationship. A shared opening team is a
    /// victory condition, not a temporary pact that this button can dissolve.
    fn alliances(&mut self) {
        let view = self.view;
        for rival in view
            .other_players
            .iter()
            .filter(|r| !r.defeated && r.overlord_id.is_none() && r.team != view.team)
        {
            let target = rival.player_id;
            let (verb, label, stance) = if rival.our_stance == DiplomaticStance::Ally {
                let label = if view.mutually_allied(target) {
                    "解除同盟"
                } else {
                    "撤回示好"
                };
                ("neutral", label, DiplomaticStance::Neutral)
            } else {
                let label = if rival.their_stance == DiplomaticStance::Ally {
                    "接受结盟"
                } else {
                    "提议结盟"
                };
                ("ally", label, DiplomaticStance::Ally)
            };
            self.offer(
                format!("terms/{target}/{verb}"),
                Kind::Terms,
                format!("{}・{label}", self.seat_label(target)),
                true,
                None,
                HudAction::Command(SimCommand::SetDiplomacy {
                    player_id: view.player_id,
                    target_player_id: target,
                    stance,
                    queued: None,
                }),
            );
        }
    }

    /// Expiry removes the protection; it does not itself start another war.
    /// A neutral seat may also return fire after a one-sided declaration.
    fn declarations(&mut self) {
        use empire_contracts::generated::SIM_TPS;

        let view = self.view;
        for rival in view.other_players.iter().filter(|r| {
            r.player_id != view.player_id
                && !r.defeated
                && r.overlord_id.is_none()
                && r.our_stance == DiplomaticStance::Neutral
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
    // A peace can transfer land both ways. The subject pays tribute but
    // is not necessarily the one giving away each occupied province.
    let regions = frame.regions.as_deref().unwrap_or_default();
    let find = |id: &str| regions.iter().find(|region| region.id == id);
    let name = |id: &str| find(id).map_or_else(|| format!("地区（{id}）"), |r| r.name.clone());
    let us = offer.to_player_id;
    let them = offer.from_player_id;
    let mut label = String::new();
    if let Some(ids) = &regional.cede_region_ids {
        let mut groups: [Vec<String>; 3] = Default::default();
        for id in ids {
            let direction = find(id).filter(|r| r.capture.is_some()).and_then(|r| {
                let owner = r.owner_player_id?;
                if owner != us && owner != them {
                    return None;
                }
                if offer.kind != TermsKind::Peace && owner != offer.subject_id {
                    return None;
                }
                let recipient = if owner == us { them } else { us };
                // Surrender hands over even unoccupied provinces.
                (offer.kind == TermsKind::Surrender || r.controller_player_id == Some(recipient))
                    .then_some(usize::from(owner != us))
            });
            groups[direction.unwrap_or(2)].push(name(id));
        }
        for (group, prefix) in groups.iter().zip(["我方割让", "对方割让", "归属待核："])
        {
            if !group.is_empty() {
                label.push_str(&format!("，{prefix}{}", group.join("、")));
            }
        }
    }
    if let Some(payments) = &regional.tribute_by_region
        && !payments.is_empty()
    {
        let payer = if offer.subject_id == us {
            "我方"
        } else {
            "对方"
        };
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
        label.push_str(&format!("，{payer}纳贡{}", summaries.join("、")));
    }
    label
}

#[cfg(test)]
#[test]
fn transfers_use_current_title_and_control_not_the_tribute_payer() {
    let mut offer: DiplomaticOffer = serde_json::from_value(serde_json::json!({
        "id":1, "fromPlayerId":1, "toPlayerId":0, "subjectId":0,
        "kind":"peace", "expiresTick":200, "regionalTerms":{
            "cedeRegionIds":["west","east","ford","third","fog","lost"],
            "tributeByRegion":[{"regionId":"home","gold":11,"intervalTicks":40}]
        }
    }))
    .unwrap();
    let region = |id: &str, name: &str, owner: i32, controller: i32, visible: bool| {
        serde_json::from_value(serde_json::json!({
            "id":id, "name":name, "captureTile":{"x":2,"y":2}, "values":[],
            "ownerPlayerId":owner, "controllerPlayerId":controller,
            "capture":visible.then(|| serde_json::json!({"progressPermille":0, "contested":false}))
        }))
        .unwrap()
    };
    let frame = WorldView {
        regions: Some(vec![
            region("west", "西岸", 0, 1, true),
            region("east", "东岸", 1, 0, true),
            region("ford", "古渡", 0, 1, true),
            region("third", "北林", 2, 0, true),
            region("fog", "南山", 0, 1, false),
            region("lost", "旧港", 1, 1, true),
            region("home", "本土", 0, 0, true),
        ]),
        ..WorldView::default()
    };
    for (from, to) in [(0, 1), (1, 0)] {
        offer.from_player_id = from;
        offer.to_player_id = to;
        for subject in [0, 1] {
            offer.subject_id = subject;
            let side = if subject == to { "我方" } else { "对方" };
            let transfer = if to == 0 {
                "，我方割让西岸、古渡，对方割让东岸"
            } else {
                "，我方割让东岸，对方割让西岸、古渡"
            };
            assert_eq!(
                regional_terms(&frame, &offer),
                format!("{transfer}，归属待核：北林、南山、旧港，{side}纳贡本土每2秒11金")
            );
        }
    }
    offer.kind = TermsKind::Vassalage;
    assert!(
        regional_terms(&frame, &offer)
            .starts_with("，对方割让东岸，归属待核：西岸、古渡、北林、南山、旧港")
    );
    offer.kind = TermsKind::Surrender;
    assert!(
        regional_terms(&frame, &offer)
            .starts_with("，对方割让东岸、旧港，归属待核：西岸、古渡、北林、南山")
    );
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
