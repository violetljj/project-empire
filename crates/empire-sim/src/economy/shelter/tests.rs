mod door_tests;

use std::sync::Arc;

use empire_contracts::generated::{
    RevealMode, RulesetId, TerrainType, WorkplaceOutput, WorkplaceStopReason,
};

use super::*;
use crate::{
    content::ContentRegistry,
    economy::{residents, world_helpers::placement},
    engine::{Engine, MatchConfig},
};

fn settlement() -> Engine {
    facing(None)
}

fn facing(opponent: Option<&str>) -> Engine {
    let mut fixture: serde_json::Value =
        serde_json::from_str(include_str!("../fixtures/settlement.json")).unwrap();
    let mut config: MatchConfig = serde_json::from_value(fixture["config"].take()).unwrap();
    config.ruleset = Some(RulesetId::DesktopV1);
    config.reveal_mode = Some(RevealMode::Visible);
    config.map.terrain.fill(TerrainType::Grass);
    config.map.elevation.fill(0);
    config.map.placements.clear();
    config.map.player_starts.clear();
    let mut other = config.players[0].clone();
    if let Some(opponent) = opponent {
        other.civ_id = opponent.to_owned();
    }
    other.player_id = 1;
    other.team = 1;
    config.players.push(other);
    let registry = ContentRegistry::from_json(include_bytes!(
        "../../../../empire-client/src/host/registry.generated.json"
    ))
    .unwrap();
    Engine::new(Arc::new(registry), config).unwrap()
}

fn place(w: &mut World, def: &str, owner: i32, x: i32, y: i32) -> u32 {
    w.spawn_entity_at_tile(&placement(def.into(), owner, x, y), true)
        .unwrap()
}

fn shelter(w: &mut World, host: u32, members: &[u32]) {
    let at = point(w.entities.get(host).unwrap());
    for (n, &id) in members.iter().enumerate() {
        let worker = w.entities.get_mut(id).unwrap();
        worker.garrisoned_in_id = Some(host);
        worker.action = Action::Idle;
        worker.x = at.x - 2500;
        worker.y = at.y + 1000 * n as i32;
    }
    w.entities
        .get_mut(host)
        .unwrap()
        .garrisoned_ids
        .extend_from_slice(members);
    w.shelter_watches.entry(0).or_default().refuges.push((
        host,
        Refuge {
            members: members.to_vec(),
            safe_since: None,
            gate: None,
        },
    ));
    residents::after_shelter(w);
    w.update_fog();
}

fn review(w: &mut World, tick: u32) {
    w.tick = tick;
    step(w, &mut Workers::default(), &mut Vec::new());
    residents::after_shelter(w);
}

#[test]
fn a_distant_sentry_keeps_the_exposed_post_inside_not_the_whole_town() {
    let mut engine = settlement();
    let w = engine.world_mut();
    let town = place(w, "town_center", 0, 4, 8);
    let back = place(w, "farm", 0, 2, 17);
    let front = place(w, "farm", 0, 13, 9);
    let safe = place(w, "villager", 0, 2, 16);
    let exposed = place(w, "villager", 0, 12, 9);
    residents::step(w);
    let city = w.residents.as_ref().unwrap();
    let settings = city.shelter_settings();
    assert_eq!(
        (settings.danger, settings.release, settings.search),
        (9000, 11000, 18000)
    );
    assert_eq!(city.reserved_workplace(safe), Some(back));
    assert_eq!(city.reserved_workplace(exposed), Some(front));

    let guard = place(w, "knight", 1, 19, 10);
    shelter(w, town, &[safe, exposed]);
    review(w, 20);
    review(w, 20 + settings.calm - 1);
    assert_eq!(
        w.entities.get(town).unwrap().garrisoned_ids,
        [safe, exposed]
    );
    review(w, 20 + settings.calm);
    assert_eq!(w.entities.get(town).unwrap().garrisoned_ids, [exposed]);
    assert_eq!(w.shelter_watches[&0].refuges[0].1.members, [exposed]);
    residents::step(w);
    let city = w.residents.as_ref().unwrap();
    assert_eq!(city.reserved_workplace(safe), Some(back));
    assert_ne!(
        city.entity_view(back).output,
        Some(WorkplaceOutput::Stopped)
    );
    assert_eq!(
        city.entity_view(front).stop_reason,
        Some(WorkplaceStopReason::Sheltered)
    );

    w.kill_entity(guard);
    review(w, 20 + 2 * settings.calm);
    assert!(w.entities.get(town).unwrap().garrisoned_ids.is_empty());
    assert!(w.shelter_watches[&0].refuges.is_empty());
    residents::step(w);
    let city = w.residents.as_ref().unwrap();
    assert_eq!(city.reserved_workplace(exposed), Some(front));
    assert_ne!(
        city.entity_view(front).output,
        Some(WorkplaceOutput::Stopped)
    );
}

#[test]
fn a_new_threat_resets_the_calm_window_and_the_manual_bell_wins() {
    let mut engine = settlement();
    let w = engine.world_mut();
    let town = place(w, "town_center", 0, 4, 8);
    let worker = place(w, "villager", 0, 3, 9);
    residents::step(w);
    shelter(w, town, &[worker]);
    let calm = w.residents.as_ref().unwrap().shelter_settings().calm;
    review(w, 10);
    let threat = place(w, "knight", 1, 16, 10);
    w.update_fog();
    review(w, 10 + calm);
    assert_eq!(w.shelter_watches[&0].refuges[0].1.safe_since, None);
    w.kill_entity(threat);
    review(w, 20 + calm);
    review(w, 20 + 2 * calm - 1);
    assert_eq!(w.entities.get(worker).unwrap().garrisoned_in_id, Some(town));
    let mut workers = Workers::default();
    town_bell(w, &mut workers, 0, town, true);
    review(w, 20 + 3 * calm);
    assert_eq!(w.entities.get(worker).unwrap().garrisoned_in_id, Some(town));
    town_bell(w, &mut workers, 0, town, false);
    assert_eq!(w.entities.get(worker).unwrap().garrisoned_in_id, None);
}
