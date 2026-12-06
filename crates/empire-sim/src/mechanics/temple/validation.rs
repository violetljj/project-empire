use crate::content::ContentRegistry;
use empire_contracts::generated::{CivMechanics, ResourceBundle};
use std::collections::BTreeSet;

fn nonnegative(resources: &ResourceBundle) -> bool {
    [
        resources.food,
        resources.wood,
        resources.gold,
        resources.stone,
    ]
    .iter()
    .all(|v| *v >= 0)
}

pub(in crate::mechanics) fn validate(rules: &CivMechanics) -> Result<(), String> {
    if let Some(rule) = &rules.capture
        && (!(1..=10_000).contains(&rule.hp_threshold_bps)
            || rule.rescue_radius_milli <= 0
            || rule.captor_def_ids.is_empty()
            || rule.altar_def_ids.is_empty()
            || !nonnegative(&rule.resource_reward))
    {
        return Err("invalid capture rule".into());
    }
    if let Some(rule) = &rules.staged_building {
        if rule.stages.is_empty()
            || !rule
                .stages
                .windows(2)
                .all(|w| (w[0].target_age as u8) < (w[1].target_age as u8))
        {
            return Err("temple stages must list increasing, distinct target ages".into());
        }
        if rule
            .stages
            .iter()
            .any(|s| s.base_ticks <= 0 || s.captives < 0 || !nonnegative(&s.resources))
        {
            return Err("invalid temple tribute or duration".into());
        }
        if rule.stages.iter().any(|s| s.captives > 0)
            && rules
                .capture
                .as_ref()
                .is_none_or(|r| !r.altar_def_ids.contains(&rule.building_def_id))
        {
            return Err("a shrine requiring prisoners must be a capture altar".into());
        }
    }
    if let Some(rule) = &rules.solar_cycle {
        let mut ids = BTreeSet::new();
        if rule.phases.is_empty()
            || rule
                .phases
                .iter()
                .any(|p| p.duration_ticks <= 0 || p.tribute_duration_bps <= 0 || !ids.insert(&p.id))
        {
            return Err("solar phases require distinct names and positive durations".into());
        }
    }
    if rules
        .terrace
        .as_ref()
        .is_some_and(|r| r.building_def_ids.is_empty() || r.slope_bonus_bps < 0)
    {
        return Err("invalid terrace production rule".into());
    }
    Ok(())
}

pub(in crate::mechanics) fn validate_references(
    reg: &ContentRegistry,
    rules: &CivMechanics,
) -> Result<(), String> {
    let kind = |id: &str, expected: &str| -> Result<(), String> {
        if reg
            .raw_entity(id)
            .is_some_and(|row| row["kind"] == expected)
        {
            Ok(())
        } else {
            Err(format!("expected {expected} definition for {id}"))
        }
    };
    if let Some(cap) = &rules.capture {
        for id in &cap.captor_def_ids {
            kind(id, "unit")?;
        }
        for id in &cap.altar_def_ids {
            kind(id, "building")?;
        }
        kind(&cap.laborer_def_id, "unit")?;
    }
    if let Some(rule) = &rules.staged_building {
        kind(&rule.building_def_id, "building")?;
        for stage in &rule.stages {
            for id in &stage.unlock_entity_def_ids {
                if reg.raw_entity(id).is_none() {
                    return Err(format!("missing temple unlock {id}"));
                }
            }
            for id in &stage.unlock_tech_ids {
                if !reg
                    .table("techs")
                    .into_iter()
                    .flatten()
                    .any(|row| row["id"] == id.as_str())
                {
                    return Err(format!("missing temple technology {id}"));
                }
            }
        }
    }
    if let Some(rule) = &rules.terrace {
        for id in &rule.building_def_ids {
            kind(id, "building")?;
        }
    }
    Ok(())
}
