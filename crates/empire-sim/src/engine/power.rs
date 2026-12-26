use super::{Roster, World};
use empire_contracts::generated::*;
use serde::Deserialize;
use std::collections::BTreeMap;
fn total(c: &ResourceBundle) -> i32 {
    c.food + c.wood + c.gold + c.stone
}

fn empty() -> PlayerPowerBreakdown {
    PlayerPowerBreakdown {
        total: 0,
        economy: 0,
        technology: 0,
        military: 0,
        expansion: 0,
    }
}

/// Only prices and tags are common to actors with the same resolved
/// definition. Injuries, relics, turret upgrades and rank remain per actor.
#[derive(Clone, Copy)]
pub(super) enum Weight {
    Building {
        economy: i32,
        expansion: i32,
        defense: Option<i32>,
    },
    Worker(i32),
    Soldier(i32),
    Other,
}

impl Weight {
    pub(super) fn of(d: &EntityDef) -> Self {
        let has = |tag: &str| d.tags.iter().any(|t| t == tag);
        let cost = || d.cost.as_ref().map_or(0, total);
        match d.kind {
            EntityKind::Building => Self::Building {
                economy: if has("town_center") {
                    160
                } else if has("market") || has("dock") || has("economic") && has("unique_building")
                {
                    65
                } else if has("drop_off") {
                    35
                } else if has("house") || has("farm") {
                    20
                } else {
                    0
                },
                expansion: 25 + 800 * i32::from(has("wonder")),
                defense: (has("tower") || has("outpost") || has("castle"))
                    .then(|| cost() * 35 / 100),
            },
            EntityKind::Unit if has("villager") => Self::Worker(35),
            EntityKind::Unit if has("trade") || has("fishing_boat") => Self::Worker(40),
            EntityKind::Unit
                if ["military", "naval", "siege", "monk"]
                    .iter()
                    .any(|t| has(t)) =>
            {
                Self::Soldier(cost() * 45 / 100)
            }
            _ => Self::Other,
        }
    }
}

pub fn ratings(w: &World) -> BTreeMap<i32, PlayerPowerBreakdown> {
    let mut all: BTreeMap<_, _> = w
        .players
        .iter()
        .filter(|(_, p)| !p.defeated)
        .map(|(&id, p)| {
            let mut r = empty();
            r.economy = total(&p.resources) / 25 + p.prosperity_score * 8;
            r.technology =
                [0, 280, 760, 1500][p.age as usize] + 180 * i32::from(p.doctrine_id.is_some());
            for id in &p.researched_tech_ids {
                let cost = w
                    .table_row("techs", id)
                    .and_then(|t| ResourceBundle::deserialize(&t["cost"]).ok())
                    .map_or(0, |v| total(&v));
                r.technology += 45 + cost / 4;
            }
            r.expansion =
                w.fog.explored_tiles(id).len() as i32 * 400 / (w.map.width * w.map.height);
            (id, r)
        })
        .collect();
    // Captured sites keep their neutral entity owner. Count their control
    // independently of the army and city roster, without scanning scenery.
    for e in w.entities.roster(Roster::ControlPoints) {
        if e.hp > 0 && e.is_complete {
            for (owner, points) in [(e.sacred_owner_id, 220), (e.waystation_owner_id, 140)] {
                if let Some(id) = owner
                    && let Some(r) = all.get_mut(&id)
                {
                    r.expansion += points;
                }
            }
        }
    }
    for e in w.entities.owned().filter(|e| e.hp > 0 && e.is_complete) {
        let Some(r) = all.get_mut(&e.owner_id) else {
            continue;
        };
        r.technology += (e.relic_count + i32::from(e.carrying_relic_id.is_some())) * 160;
        match w.actor_profile(e).power {
            Weight::Building {
                economy,
                expansion,
                defense,
            } => {
                r.economy += economy;
                r.expansion += expansion;
                if let Some(defense) = defense {
                    r.military += defense + 90 * i32::from(e.turret_upgrade.is_some());
                }
            }
            Weight::Worker(economy) => r.economy += economy,
            Weight::Soldier(base) => {
                r.military +=
                    base * (100 + e.veteran_rank * 12) * (e.hp * 100 / e.max_hp).max(25) / 10000
            }
            Weight::Other => {}
        }
    }
    for r in all.values_mut() {
        r.total = r.economy + r.military + r.technology + r.expansion;
    }
    for (&id, _) in w.players.iter().filter(|(_, p)| p.defeated) {
        all.insert(id, empty());
    }
    all
}

#[test]
fn saved_control_still_scores_after_a_pack_retires_the_capture_role() {
    use super::{audit::desktop, setup::placement};
    let mut engine = desktop(&["aegis_kingdom"]);
    let w = engine.world_mut();
    let id = w
        .spawn_entity_at_tile(&placement("sacred_site", -1, 4, 4), true)
        .unwrap();
    let base = ratings(w)[&0].expansion;
    let e = w.entities.get_mut(id).unwrap();
    e.sacred_owner_id = Some(0);
    let index = e.definition_index as usize;
    let mut def = w.indexed_definitions[index].clone();
    def.tags.retain(|tag| tag != "sacred_site");
    w.indexed_definitions.replace(index, def);
    w.entities.rebuild_rosters(&w.indexed_definitions);
    assert!(!w.entities.roster(Roster::Sites).any(|e| e.id == id));
    assert_eq!(ratings(w)[&0].expansion, base + 220);
}

#[test]
fn ratings_follow_replaced_costs_and_tags_at_the_same_definition_index() {
    use super::{audit::desktop, setup::placement};
    let mut engine = desktop(&["aegis_kingdom"]);
    let w = engine.world_mut();
    let id = w
        .spawn_entity_at_tile(&placement("archer", 0, 2, 3), true)
        .unwrap();
    let index = w.entities.get(id).unwrap().definition_index as usize;
    let mut def = w.indexed_definitions[index].clone();
    let before = ratings(w);
    def.cost.as_mut().unwrap().food += 100;
    w.indexed_definitions.replace(index, def.clone());
    assert_eq!(ratings(w)[&0].military, before[&0].military + 45);
    def.tags = vec!["villager".into()];
    w.indexed_definitions.replace(index, def);
    let after = ratings(w);
    assert_eq!(after[&0].economy, before[&0].economy + 35);
    assert!(after[&0].military < before[&0].military);
}

#[test]
fn matching_definitions_do_not_share_damage_rank_relics_or_turrets() {
    use super::{audit::desktop, setup::placement};
    let mut engine = desktop(&["aegis_kingdom"]);
    let w = engine.world_mut();
    let mut place = |kind, x| {
        w.spawn_entity_at_tile(&placement(kind, 0, x, 3), true)
            .unwrap()
    };
    place("archer", 2);
    let archer = place("archer", 4);
    place("outpost", 8);
    let tower = place("outpost", 12);
    let before = ratings(w);
    let def = w.get_def_for_entity(w.entities.get(archer).unwrap());
    let normal = total(def.cost.as_ref().unwrap()) * 45 / 100;
    let actor = w.entities.get_mut(archer).unwrap();
    actor.hp = 1;
    actor.max_hp = 100;
    actor.veteran_rank = 2;
    actor.carrying_relic_id = Some(7);
    w.entities.get_mut(tower).unwrap().turret_upgrade = Some(TurretUpgradeId::Cannon);
    let after = ratings(w);
    assert_eq!(
        after[&0].military,
        before[&0].military - normal + normal * 124 * 25 / 10000 + 90
    );
    assert_eq!(after[&0].technology, before[&0].technology + 160);
    w.players.get_mut(&0).unwrap().defeated = true;
    assert_eq!(ratings(w)[&0], empty());
}
