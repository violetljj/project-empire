use super::World;
use empire_contracts::generated::*;
pub(super) fn describe(cmds: &[SimCommand]) -> &'static str {
    let priority: &[(&[&str], &str)] = &[
        (&["use_ability"], "施展战技"),
        (&["enact_edict"], "颁布敕令"),
        (
            &["attack_move", "attack_target", "attack_ground"],
            "前线进攻",
        ),
        (&["advance_age", "research"], "攀升科技"),
        (&["market_trade", "trade"], "商贸调剂"),
        (&["repair"], "抢修城防"),
        (&["build"], "营建扩城"),
        (&["train"], "扩军备战"),
        (&["gather"], "统筹采掘"),
        (&["garrison", "ungarrison"], "进驻避险"),
        (&["move"], "行军侦察"),
    ];
    priority
        .iter()
        .find(|(types, _)| cmds.iter().any(|c| types.contains(&c.wire_type())))
        .map_or("调度部队", |(_, s)| *s)
}
fn tag(def: &EntityDef, t: &str) -> bool {
    def.tags.iter().any(|s| s == t)
}
fn military(d: &EntityDef) -> bool {
    d.kind == EntityKind::Unit
        && d.gatherer.is_none()
        && !tag(d, "trade")
        && (tag(d, "military") || tag(d, "monk") || d.combat.is_some())
}
pub(super) fn filter(w: &World, pid: i32, mut c: SimCommand) -> Option<SimCommand> {
    let p = &w.players[&pid];
    if p.is_ai
        || !p.autopilot_enabled
        || p.autopilot_mode.unwrap_or(AutopilotMode::Full) == AutopilotMode::Full
    {
        return Some(c);
    }
    let economy = p.autopilot_mode == Some(AutopilotMode::Economy);
    let selected = |ids: &mut Vec<u32>, accept: fn(&EntityDef) -> bool| {
        ids.retain(|&id| {
            w.entities.get(id).is_some_and(|e| {
                e.owner_id == pid
                    && e.action != EntityActionState::Dead
                    && accept(w.get_def_for_entity(e))
            })
        });
        !ids.is_empty()
    };
    let economic = |id: &str| p.resolved_defs.get(id).is_some_and(|d| tag(d, "economic"));
    let accepted = match &mut c {
        SimCommand::SetEconomicPolicy { .. }
        | SimCommand::AdoptDoctrine { .. }
        | SimCommand::SetTradeCargo { .. }
        | SimCommand::AdvanceAge { .. }
        | SimCommand::MarketTrade { .. }
        | SimCommand::Trade { .. } => economy,
        SimCommand::Repair { entity_ids, .. } => {
            economy && selected(entity_ids, |d| d.gatherer.is_some())
        }
        SimCommand::Gather { entity_ids, .. } => selected(
            entity_ids,
            if economy {
                |d| d.gatherer.is_some()
            } else {
                |d| tag(d, "monk")
            },
        ),
        SimCommand::Build {
            building_def_id,
            builder_ids,
            ..
        } => {
            let def = p.resolved_defs.get(building_def_id)?;
            economy
                && (tag(def, "economic")
                    || def.population_provided > 0 && def.combat.is_none() && !tag(def, "military")
                    || def.building_aura.as_ref().is_some_and(|a| {
                        a.farm_bonus_pct.unwrap_or(0) != 0
                            || a.passive_gold_per40_ticks.unwrap_or(0) != 0
                            || a.spawn_entity_def_id.is_some()
                            || a.is_domestic_trade_hub.unwrap_or(false)
                            || a.build_speed_pct.unwrap_or(0) != 0
                    }))
                && selected(builder_ids, |d| d.gatherer.is_some())
        }
        SimCommand::Train { unit_def_id, .. } => {
            let def = p.resolved_defs.get(unit_def_id)?;
            if economy {
                def.gatherer.is_some() || tag(def, "trade")
            } else {
                military(def)
            }
        }
        SimCommand::RedeemCaptive { .. } => economy,
        SimCommand::HireMercenaries { .. }
        | SimCommand::LevyDistrict { .. }
        | SimCommand::RefitUnit { .. }
        | SimCommand::Subvert { .. } => !economy,
        SimCommand::Research { tech_id, .. } => {
            let tech = w.table_row("techs", tech_id)?;
            let economic_tech = tech["modifiers"].as_array().into_iter().flatten().any(|m| {
                m["stat"]
                    .as_str()
                    .is_some_and(|s| s.starts_with("gatherer.") || s.starts_with("resourceNode."))
                    || m["target"]["tags"]
                        .as_array()
                        .into_iter()
                        .flatten()
                        .filter_map(|v| v.as_str())
                        .any(|v| matches!(v, "economic" | "villager" | "farm" | "trade"))
                    || m["target"]["defIds"]
                        .as_array()
                        .into_iter()
                        .flatten()
                        .filter_map(|v| v.as_str())
                        .any(economic)
            }) || tech["researchedAtIds"]
                .as_array()
                .into_iter()
                .flatten()
                .filter_map(|v| v.as_str())
                .any(economic);
            economy == economic_tech
        }
        SimCommand::EnactEdict { edict_id, .. } => {
            let e = w.table_row("edicts", edict_id)?;
            economy
                == ["gatherRatePct", "goldIncomeMultiplierPct", "buildSpeedPct"]
                    .iter()
                    .any(|&k| e["effects"][k].as_i64().unwrap_or(0) > 0)
        }
        SimCommand::Garrison { entity_ids, .. } => selected(
            entity_ids,
            if economy {
                |d| d.gatherer.is_some()
            } else {
                military
            },
        ),
        SimCommand::Ungarrison { building_id, .. } => w
            .entities
            .get(*building_id)
            .is_some_and(|e| e.owner_id == pid && tag(w.get_def_for_entity(e), "siege") != economy),
        SimCommand::Move { entity_ids, .. } => selected(
            entity_ids,
            if economy {
                |d| d.gatherer.is_some() || tag(d, "trade") || tag(d, "herdable")
            } else {
                military
            },
        ),
        SimCommand::Stop { entity_ids, .. }
        | SimCommand::SetStance { entity_ids, .. }
        | SimCommand::UseAbility { entity_ids, .. }
        | SimCommand::AttackMove { entity_ids, .. }
        | SimCommand::AttackTarget { entity_ids, .. }
        | SimCommand::AttackGround { entity_ids, .. } => !economy && selected(entity_ids, military),
        _ => false,
    };
    accepted.then_some(c)
}
