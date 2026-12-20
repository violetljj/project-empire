//! Extra readouts for the lobby's guided opening only. Like the minimap these
//! are local presentation data, not simulation milestones or new commands.
use empire_client_core::{InputPresentation, OrderEchoKind};
use empire_contracts::generated::{EntityActionState, ProductionQueueItemViewKind};
use empire_host::runner::WorldView;
use serde_json::{Value, json};

fn percent(done: i32, total: i32) -> i64 {
    (i64::from(done) * 100 / i64::from(total.max(1))).clamp(0, 99)
}

pub(super) fn snapshot(frame: &WorldView, input: Option<&InputPresentation>) -> Option<Value> {
    let view = frame.player_view.as_ref()?;
    if frame.observing || frame.city_player.is_none() || view.civ_id != "aegis_kingdom" {
        return None;
    }
    let mut sites = serde_json::Map::new();
    let living = view.own_entities.iter().filter(|e| {
        e.owner_id == view.player_id && e.hp > 0 && e.action != EntityActionState::Dead
    });
    // A second foundation must not obscure a working building. Prefer the
    // training queue even if the player has already selected something else.
    for id in ["farm", "lumber_camp", "house", "barracks"] {
        let Some(site) = living.clone().filter(|e| e.def_id == id).max_by_key(|e| {
            (
                e.is_complete,
                !e.production_queue.is_empty(),
                e.construction_work_done,
            )
        }) else {
            continue;
        };
        let crew = frame
            .city_entities
            .get(&site.id)
            .and_then(|c| c.workers.as_ref());
        let train = site
            .production_queue
            .iter()
            .find(|item| item.kind == ProductionQueueItemViewKind::Unit);
        sites.insert(id.into(), json!({
            "id": site.id, "x": site.x, "y": site.y, "workers": crew,
            "built": if site.is_complete { 100 } else { percent(site.construction_work_done, site.construction_work_total) },
            "training": train.map(|item| percent(item.progress_ticks, item.total_ticks)),
        }));
    }

    // Match the barracks roster rather than a population delta or the starting scout.
    let roster = view.resolved_defs.get("barracks")?.production.as_ref()?;
    let selected = input.map_or(&[][..], InputPresentation::selected_ids);
    let order = input.and_then(|p| {
        p.order_echoes()
            .last()
            .filter(|e| e.kind == OrderEchoKind::Move)
            .map(|e| (e.seq, p.latest_order_recipients()))
    });
    let addressed = |id| {
        order
            .filter(|(_, ids)| ids.contains(&id))
            .map(|(seq, _)| seq)
    };
    let soldier = living
        .filter(|e| e.is_complete && roster.trainable_ids.contains(&e.def_id))
        .max_by_key(|e| (selected.contains(&e.id), addressed(e.id).is_some()))
        .map(|e| {
            json!({
                "id": e.id, "x": e.x, "y": e.y, "move": addressed(e.id),
                "name": view.resolved_defs.get(&e.def_id).map(|def| &def.display_name),
            })
        });
    Some(
        json!({ "type": "lesson", "tick": frame.tick, "playerId": view.player_id, "sites": sites, "soldier": soldier }),
    )
}

#[cfg(test)]
mod tests {
    #[test]
    fn a_foundation_is_never_a_completed_building() {
        assert_eq!(super::percent(0, 0), 0);
        assert_eq!(super::percent(1, 4), 25);
        assert_eq!(super::percent(i32::MAX, i32::MAX), 99);
    }
}
