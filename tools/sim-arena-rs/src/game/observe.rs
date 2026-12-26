use super::{AgeId, Sample, SeatResult, World, fourth_pair};

pub(super) fn water_anchor_defs(world: &World, owner: i32) -> Vec<String> {
    let Some(influence) = empire_sim::mechanics::civilization_mechanics(world, owner)
        .and_then(|rules| rules.influence)
        .filter(|rule| {
            rule.terrain_anchors
                .as_ref()
                .is_some_and(|anchors| !anchors.is_empty())
        })
    else {
        return Vec::new();
    };
    influence
        .anchors
        .into_iter()
        .map(|anchor| anchor.building_def_id)
        .collect()
}

pub(super) fn observe(
    world: &World,
    seats: &mut [SeatResult; 2],
    water_anchors: &[Vec<String>; 2],
    sample: bool,
) {
    for (id, result) in seats.iter_mut().enumerate() {
        let seat = &world.players[&(id as i32)];
        let age = match seat.age {
            AgeId::Dark => "dark",
            AgeId::Feudal => "feudal",
            AgeId::Castle => "castle",
            AgeId::Imperial => "imperial",
        };
        if !result.age_ticks.contains_key(age) {
            result.age_ticks.insert(age.to_owned(), world.tick);
        }
        if sample {
            if let Some(hud) = empire_sim::mechanics::hud(world, id as i32)
                && (hud.wards.is_some()
                    || hud.networks.is_some()
                    || hud.mercenary.is_some()
                    || hud.fame.is_some()
                    || hud.capture_totals.is_some()
                    || hud.temples.is_some()
                    || hud.landing_count.is_some()
                    || hud.subvert.is_some()
                    || hud.chain.is_some()
                    || !water_anchors[id].is_empty())
            {
                let usage = result.mechanics.get_or_insert_with(Default::default);
                fourth_pair::observe(world, id as i32, &hud, usage);
                if let Some(fame) = &hud.fame {
                    usage.fame_earned = fame.earned;
                    usage.raids = fame.raid_count;
                    usage.hero_deeds = fame.hero_deeds;
                }
                if let Some(total) = &hud.capture_totals {
                    usage.captured = total.captured;
                    usage.delivered = total.delivered;
                    usage.rescued = total.rescued;
                    usage.redeemed = total.redeemed;
                    usage.laborers = total.laborers;
                }
                if let Some(count) = hud.landing_count {
                    usage.successful_landings = count;
                }
                if let Some(rank) = hud.veterans.iter().flatten().map(|v| v.rank).max() {
                    usage.peak_veteran_rank = usage.peak_veteran_rank.max(rank);
                }
                if let Some(level) = hud.temples.iter().flatten().map(|t| t.level).max() {
                    usage.peak_temple_level = usage.peak_temple_level.max(level);
                }
                if !water_anchors[id].is_empty() {
                    let count = world
                        .entities
                        .iter()
                        .filter(|e| {
                            e.owner_id == id as i32
                                && e.hp > 0
                                && e.is_complete
                                && water_anchors[id].contains(&e.def_id)
                        })
                        .count();
                    usage.peak_completed_water_anchors =
                        usage.peak_completed_water_anchors.max(count);
                }
                let complete = hud
                    .wards
                    .iter()
                    .flatten()
                    .flat_map(|ward| &ward.combinations)
                    .filter(|combo| combo.required_tags.len() == combo.matched_tags.len())
                    .count();
                usage.peak_ward_combinations = usage.peak_ward_combinations.max(complete);
                if let Some(tax) = hud
                    .officials
                    .iter()
                    .flatten()
                    .map(|o| o.tax_collected)
                    .max()
                {
                    usage.peak_official_tax_collected = usage.peak_official_tax_collected.max(tax);
                }
                if let Some(nodes) = hud
                    .networks
                    .iter()
                    .flatten()
                    .map(|net| net.entity_ids.len())
                    .max()
                {
                    usage.peak_connected_nodes = usage.peak_connected_nodes.max(nodes);
                }
            }
            result.samples.push(Sample {
                tick: world.tick,
                population: seat.population,
                resources: seat.resources.clone(),
            });
        }
    }
}
