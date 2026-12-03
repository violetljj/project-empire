use std::collections::BTreeMap;

use empire_contracts::generated::{AgeId, EntityDef, ResourceBundle, SimCommand};

use crate::ai::{
    OrderBudget, TacticalFrame, has_tag, opening_plan::OpeningCatalog,
    resource_priorities::resource_parts,
};

#[derive(Default, Clone, serde::Deserialize, serde::Serialize)]
pub(super) struct MilitaryOrders {
    /// Costs use the seat's resolved unit definition when it paid for the order.
    pending: BTreeMap<u32, (i64, Option<ResourceBundle>)>,
}

impl MilitaryOrders {
    pub(super) fn observe(&mut self, frame: &TacticalFrame<'_>, orders: &[SimCommand]) {
        let tick = i64::from(frame.view.tick);
        self.pending.retain(|_, (end, _)| *end > tick);
        for order in orders {
            if let SimCommand::Train {
                building_id,
                unit_def_id,
                count,
                ..
            } = order
                && let Some(unit) = frame.view.resolved_defs.get(unit_def_id)
                && unit.combat.is_some()
                && unit.gatherer.is_none()
            {
                let end = tick + i64::from(unit.train_ticks) * i64::from(*count);
                self.pending.insert(*building_id, (end, unit.cost.clone()));
            }
        }
    }

    pub(in crate::ai) fn expansion<'a>(
        &self,
        frame: &'a TacticalFrame<'_>,
        budget: &OrderBudget<'_>,
        config: &OpeningCatalog<'_>,
    ) -> Option<&'a EntityDef> {
        let view = frame.view;
        let funds = resource_parts(budget.funds());
        if frame.rules.micro_depth == 0
            || !matches!(view.age, AgeId::Castle | AgeId::Imperial)
            || frame.workers.len() < 16
            || view.population + 2 >= view.population_cap
            || funds.iter().all(|&amount| amount < 900)
        {
            return None;
        }
        let yards: Vec<_> = frame
            .own
            .items()
            .iter()
            .copied()
            .filter(|site| {
                frame
                    .definition(site)
                    .and_then(|d| d.production.as_ref())
                    .is_some_and(|p| {
                        p.trainable_ids.iter().any(|id| {
                            view.resolved_defs
                                .get(id)
                                .is_some_and(|u| has_tag(u, "military"))
                        })
                    })
            })
            .collect();
        if yards.len() >= 16.min(3 + frame.workers.len() / 4)
            || yards.iter().any(|e| !e.is_complete)
        {
            return None;
        }
        for site in &yards {
            let Some((_, Some(unit_cost))) = self.pending.get(&site.id) else {
                continue;
            };
            let def = &view.resolved_defs[&site.def_id];
            let Some(cost) = &def.cost else { continue };
            if config.disabled.contains(def.id.as_str())
                || config
                    .nation
                    .is_some_and(|n| n.unique_buildings.contains(&def.id))
                || has_tag(def, "castle")
                || def.production.as_ref().is_some_and(|p| p.can_advance_age)
            {
                continue;
            }
            let siblings = || yards.iter().filter(|e| e.def_id == def.id);
            if siblings().count() >= 4 || siblings().any(|e| !self.pending.contains_key(&e.id)) {
                continue;
            }
            if funds
                .into_iter()
                .zip(resource_parts(cost))
                .zip(resource_parts(unit_cost))
                .all(|((stock, site_price), unit_price)| stock >= site_price + 2 * unit_price)
            {
                return Some(def);
            }
        }
        None
    }
}
