//! Private WebView presentation, requested when the book opens, not on every HUD tick.
//! Use the same TechDef and local PlayerView as the command card. No action ids are issued here.
use empire_contracts::generated::{
    EntityActionState, EntityKind, ProductionQueueItemViewKind as QueueKind,
};
use empire_host::runner::WorldView;
use serde_json::{Value, json};

pub(super) fn index(frame: &WorldView) -> Value {
    let Some(view) = frame.player_view.as_deref() else {
        return json!({ "type": "research_index", "unavailable": true });
    };
    let civ = frame.local_civilization.as_deref();
    let mut rows = Vec::new();
    let buildings = view
        .resolved_defs
        .values()
        .filter(|d| {
            d.kind == EntityKind::Building
                && !civ.is_some_and(|c| c.disabled_entity_ids.contains(&d.id))
                && !frame.civilization_defs.iter().any(|other| {
                    civ.is_none_or(|c| c.id != other.id)
                        && (other.unique_building_id.as_ref() == Some(&d.id)
                            || other
                                .extra_unique_building_ids
                                .as_ref()
                                .is_some_and(|ids| ids.contains(&d.id)))
                })
        })
        .collect::<Vec<_>>();
    let mut facilities = serde_json::Map::new();
    let display_name = |id: &str| view.resolved_defs.get(id).map(|d| d.display_name.as_str());
    for tech in frame.tech_defs.iter() {
        let unique = civ.is_some_and(|c| c.unique_tech_ids.contains(&tech.id));
        if civ.is_some_and(|c| c.disabled_tech_ids.contains(&tech.id))
            || (!unique
                && frame
                    .civilization_defs
                    .iter()
                    .any(|c| c.unique_tech_ids.contains(&tech.id)))
        {
            continue;
        }
        let sites = buildings
            .iter()
            .filter(|b| {
                tech.researched_at_ids.contains(&b.id)
                    || b.production
                        .as_ref()
                        .is_some_and(|p| p.researchable_ids.contains(&tech.id))
                    || unique && b.tags.iter().any(|t| t == "castle")
            })
            .copied()
            .collect::<Vec<_>>();
        if sites.is_empty() && !view.researched_tech_ids.contains(&tech.id) {
            continue;
        }
        for building in &sites {
            facilities.entry(building.id.clone()).or_insert_with(|| {
                let active = view
                    .own_entities
                    .iter()
                    .filter(|e| {
                        e.owner_id == view.player_id
                            && e.def_id == building.id
                            && e.hp > 0
                            && e.action != EntityActionState::Dead
                    })
                    .max_by_key(|e| {
                        (
                            e.is_complete,
                            e.production_queue.is_empty(),
                            e.construction_work_done,
                        )
                    });
                json!({
                    "name": building.display_name, "age": building.age,
                    "at": active.map(|e| [e.x, e.y]),
                    "complete": active.is_some_and(|e| e.is_complete),
                })
            });
        }
        let replaces = tech
            .replaces_entity
            .as_ref()
            .and_then(|rule| Some([display_name(&rule.from_id)?, display_name(&rule.to_id)?]));
        rows.push(json!({
            "id": tech.id, "displayName": tech.display_name, "age": tech.age,
            "description": tech.description, "cost": tech.cost, "researchTicks": tech.research_ticks,
            "requiresTechIds": tech.requires_tech_ids, "exclusiveGroup": tech.exclusive_group,
            "sites": sites.iter().map(|b| &b.display_name).collect::<Vec<_>>(),
            "siteIds": sites.iter().map(|b| &b.id).collect::<Vec<_>>(),
            "replaces": replaces, "unique": unique, "blocked": frame.mechanic_blocked_technologies.contains(&tech.id),
        }));
    }
    let queued = view
        .own_entities
        .iter()
        .flat_map(|e| &e.production_queue)
        .filter(|item| item.kind == QueueKind::Tech)
        .map(|item| &item.id)
        .collect::<Vec<_>>();
    let replacements = civ
        .into_iter()
        .flat_map(|c| &c.replaces_entities)
        .filter_map(|(from, to)| Some([display_name(from)?, display_name(to)?]))
        .collect::<Vec<_>>();
    json!({
        "type": "research_index", "tick": frame.tick, "playerId": view.player_id,
        "techs": rows, "researchedTechIds": view.researched_tech_ids, "queued": queued,
        "facilities": facilities, "replacements": replacements,
    })
}

#[test]
fn never_serve_another_seat_when_there_is_no_local_view() {
    let message = index(&WorldView::default());
    assert_eq!(message["unavailable"], true);
    assert!(message.get("techs").is_none());
}
