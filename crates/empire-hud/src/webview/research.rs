//! Private WebView presentation, requested when the book opens, not on every HUD tick.
//! Use the same TechDef and local PlayerView as the command card. No action ids are issued here.
use empire_contracts::generated::{EntityKind, ProductionQueueItemViewKind as QueueKind};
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
            .map(|b| b.display_name.as_str())
            .collect::<Vec<_>>();
        if sites.is_empty() && !view.researched_tech_ids.contains(&tech.id) {
            continue;
        }
        rows.push(json!({
            "id": tech.id, "displayName": tech.display_name, "age": tech.age,
            "description": tech.description, "cost": tech.cost, "researchTicks": tech.research_ticks,
            "requiresTechIds": tech.requires_tech_ids, "exclusiveGroup": tech.exclusive_group,
            "sites": sites, "unique": unique, "blocked": frame.mechanic_blocked_technologies.contains(&tech.id),
        }));
    }
    let queued = view
        .own_entities
        .iter()
        .flat_map(|e| &e.production_queue)
        .filter(|item| item.kind == QueueKind::Tech)
        .map(|item| &item.id)
        .collect::<Vec<_>>();
    json!({
        "type": "research_index", "tick": frame.tick, "playerId": view.player_id,
        "techs": rows, "researchedTechIds": view.researched_tech_ids, "queued": queued,
    })
}

#[test]
fn never_serve_another_seat_when_there_is_no_local_view() {
    let message = index(&WorldView::default());
    assert_eq!(message["unavailable"], true);
    assert!(message.get("techs").is_none());
}
