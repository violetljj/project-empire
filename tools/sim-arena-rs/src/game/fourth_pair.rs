use crate::report::MechanicsUsage;
use empire_contracts::generated::DesktopHudMechanics;

pub(super) fn observe(
    world: &empire_sim::engine::World,
    owner: i32,
    hud: &DesktopHudMechanics,
    usage: &mut MechanicsUsage,
) {
    if let Some(ledger) = &hud.subvert {
        let home = usage.home_defense.get_or_insert_with(Default::default);
        home.subvert_purchases = ledger.uses;
        home.defections = ledger.defections;
        home.truces = ledger.truces;
        home.district_levies = hud.district_levies.unwrap_or_default();
        home.fortification_tier = hud.fortification_tier.unwrap_or_default();
        let local = hud
            .districts
            .iter()
            .flatten()
            .filter_map(|district| {
                let anchor = world.entities.get(district.entity_id)?;
                let radius_sq = (i64::from(district.radius_tiles) * 1000).pow(2);
                Some(
                    district
                        .entity_ids
                        .iter()
                        .filter_map(|&id| world.entities.get(id))
                        .filter(|u| {
                            u.hp > 0
                                && u.owner_id == owner
                                && i64::from(u.x - anchor.x).pow(2)
                                    + i64::from(u.y - anchor.y).pow(2)
                                    <= radius_sq
                        })
                        .count(),
                )
            })
            .sum::<usize>();
        home.peak_local_levies = home.peak_local_levies.max(local);
        if home.fortification_tier > 0
            && let Some(rule) = empire_sim::mechanics::civilization_mechanics(world, owner)
                .and_then(|r| r.fortification)
        {
            let completed = world
                .entities
                .iter()
                .filter(|e| {
                    e.owner_id == owner
                        && e.hp > 0
                        && e.is_complete
                        && world
                            .get_def_for_entity(e)
                            .tags
                            .iter()
                            .any(|t| rule.building_tags.contains(t))
                })
                .count();
            home.peak_upgraded_fortifications = home.peak_upgraded_fortifications.max(completed);
        }
    }
    if let Some(ledger) = &hud.chain {
        let forge = usage.industry.get_or_insert_with(Default::default);
        forge.arms_produced = ledger.produced;
        forge.arms_delivered = ledger.delivered;
        forge.arms_spent = ledger.spent;
        forge.refits = ledger.refitted;
        if let Some(patents) = &hud.patents {
            forge.patent_points_earned = patents.earned;
            forge.technologies_completed = patents.researched;
        }
        for rail in hud
            .rails
            .iter()
            .flatten()
            .filter(|r| r.target_entity_id.is_some())
        {
            forge.peak_connected_track_segments = forge
                .peak_connected_track_segments
                .max(rail.entity_ids.len());
        }
    }
}
