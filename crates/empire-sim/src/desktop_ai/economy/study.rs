//! Public research offers projected from the seat's own producers and the content catalogue.
use std::collections::BTreeSet;

use empire_contracts::generated::{
    AgeId, CivMechanics, ProductionQueueItemViewKind as Kind, ResourceBundle, SimCommand,
};
use serde::Deserialize;
use serde_json::Value;

use super::placement::Sites;
use crate::engine::{PlayerView, World};

#[derive(Debug, Clone)]
pub(super) struct Study {
    producer: u32,
    id: String,
    cost: ResourceBundle,
    arms: i32,
    ticks: i32,
}

impl Study {
    pub(super) fn quote(&self, id: &str) -> Option<ResourceBundle> {
        (self.id == id).then(|| self.cost.clone())
    }
}

pub(super) fn standard_age(world: &World, view: &PlayerView) -> Option<(AgeId, ResourceBundle)> {
    let (age, key) = match view.age {
        AgeId::Dark => (AgeId::Feudal, "feudal"),
        AgeId::Feudal => (AgeId::Castle, "castle"),
        AgeId::Castle => (AgeId::Imperial, "imperial"),
        AgeId::Imperial => return None,
    };
    let row = world.table_row("ages", key)?;
    Some((
        age,
        ResourceBundle::deserialize(&row["advanceCost"]).expect("validated age cost"),
    ))
}

pub(super) fn offers(world: &World, view: &PlayerView, rules: &CivMechanics) -> Vec<Study> {
    let Some(chain) = &rules.chain else {
        return Vec::new();
    };
    let Some(techs) = world.registry.table("techs") else {
        return Vec::new();
    };
    let Some(civ) = world.table_row("civilizations", &view.civ_id) else {
        return Vec::new();
    };
    let ids = |row: &Value, key: &str, id: &str| {
        row[key]
            .as_array()
            .is_some_and(|v| v.iter().any(|i| i == id))
    };
    let applied: BTreeSet<&str> = view
        .researched_tech_ids
        .iter()
        .map(String::as_str)
        .chain(
            view.own_entities
                .iter()
                .filter(|e| e.hp > 0)
                .flat_map(|e| &e.production_queue)
                .filter(|item| item.kind == Kind::Tech)
                .map(|item| item.id.as_str()),
        )
        .collect();
    let locked: BTreeSet<&str> = techs
        .iter()
        .filter(|t| t["id"].as_str().is_some_and(|id| applied.contains(id)))
        .filter_map(|t| t["exclusiveGroup"].as_str())
        .collect();
    let hosts: Vec<_> = view
        .own_entities
        .iter()
        .filter(|e| e.hp > 0 && e.is_complete && e.production_queue.is_empty())
        .filter_map(|e| {
            let def = view.resolved_defs.get(&e.def_id)?;
            Some((e, def, def.production.as_ref()?))
        })
        .collect();
    let mut output = Vec::new();
    for tech in techs {
        let id = tech["id"].as_str().expect("validated technology id");
        if applied.contains(id)
            || ids(civ, "disabledTechIds", id)
            || tech["exclusiveGroup"]
                .as_str()
                .is_some_and(|g| locked.contains(g))
            || tech["requiresTechIds"].as_array().is_some_and(|list| {
                list.iter().any(|v| {
                    !view
                        .researched_tech_ids
                        .contains(v.as_str().expect("validated prerequisite"))
                })
            })
            || AgeId::deserialize(&tech["age"]).expect("validated tech age") as u8 > view.age as u8
            || !crate::mechanics::unlocked(world, view.player_id, id, true)
        {
            continue;
        }
        let unique = ids(civ, "uniqueTechIds", id);
        if !unique
            && world
                .registry
                .table("civilizations")
                .into_iter()
                .flatten()
                .any(|c| ids(c, "uniqueTechIds", id))
        {
            continue;
        }
        let Some((host, _, _)) = hosts.iter().find(|(_, def, p)| {
            ids(tech, "researchedAtIds", &def.id)
                || p.researchable_ids.iter().any(|t| t == id)
                || unique && def.tags.iter().any(|t| t == "castle")
        }) else {
            continue;
        };
        let base = ResourceBundle::deserialize(&tech["cost"]).expect("validated tech cost");
        output.push(Study {
            producer: host.id,
            id: id.to_owned(),
            cost: crate::rules::research_cost(world, view.player_id, &base),
            arms: chain
                .tech_costs
                .iter()
                .find(|c| c.id == id)
                .map_or(0, |c| c.arms),
            ticks: tech["researchTicks"]
                .as_i64()
                .expect("validated research time") as i32,
        });
    }
    output
}

pub(super) fn order(sites: &Sites) -> Option<SimCommand> {
    let hud = sites.city.mechanics.as_ref()?;
    let stock = hud.chain.as_ref()?.arms;
    let progress = hud.age_progress.as_ref();
    let needs_patents = progress.is_some_and(|age| age.current < age.threshold);
    let tech = sites
        .city
        .studies
        .iter()
        .filter(|s| {
            (needs_patents || s.arms > 0)
                && s.arms <= stock
                && crate::economy::contains(&sites.view.resources, &s.cost)
        })
        .min_by_key(|s| {
            (
                s.cost.food + s.cost.wood + s.cost.gold + s.cost.stone + s.arms,
                s.ticks,
                &s.id,
                s.producer,
            )
        })?;
    Some(SimCommand::Research {
        player_id: sites.view.player_id,
        queued: None,
        building_id: tech.producer,
        tech_id: tech.id.clone(),
    })
}
