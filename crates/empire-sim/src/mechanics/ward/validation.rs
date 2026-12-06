use empire_contracts::generated::CivMechanics;
use std::collections::BTreeSet;

fn unique(values: &[String]) -> bool {
    !values.is_empty()
        && values.iter().all(|name| !name.is_empty())
        && values.iter().collect::<BTreeSet<_>>().len() == values.len()
}

/// Registry JSON can arrive without passing through the TypeScript content compiler.
pub(crate) fn validate(rules: &CivMechanics) -> Result<(), &'static str> {
    if let Some(rule) = &rules.ward {
        if rule.grid_size_tiles < 1
            || rule.snap_step_tiles < 1
            || rule.snap_step_tiles > rule.grid_size_tiles
            || rule.tax_interval_ticks < 1
            || rule.tax_per_building < 0
            || rule.tax_per_combination < 0
            || rule.combinations.is_empty()
            || rule.official_def_id.is_empty()
        {
            return Err("invalid ward grid, official or tax parameters");
        }
        let mut ids = BTreeSet::new();
        if rule.combinations.iter().any(|combo| {
            combo.id.is_empty()
                || !ids.insert(&combo.id)
                || !unique(&combo.required_tags)
                || combo.gather_bonus_bps < 0
                || combo.production_bonus_bps < 0
        }) {
            return Err("invalid ward combination or duplicate combination id/tag");
        }
    }
    if let Some(rule) = &rules.network
        && (rule.link_radius_tiles < 1
            || rule.vision_per_node_tiles < 0
            || rule.trade_bonus_per_node_bps < 0
            || !unique(&rule.building_tags))
    {
        return Err("invalid network tags, radius or per-node effect");
    }
    Ok(())
}
