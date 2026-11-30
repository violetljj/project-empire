use super::World;
use empire_contracts::generated::*;
use std::collections::BTreeMap;
fn total(c: &ResourceBundle) -> i32 {
    c.food + c.wood + c.gold + c.stone
}
pub fn ratings(w: &World) -> BTreeMap<i32, PlayerPowerBreakdown> {
    let mut all: BTreeMap<_, _> = w
        .players
        .iter()
        .map(|(&id, p)| {
            let mut r = PlayerPowerBreakdown {
                total: 0,
                economy: 0,
                technology: 0,
                military: 0,
                expansion: 0,
            };
            if !p.defeated {
                r.economy = total(&p.resources) / 25 + p.prosperity_score * 8;
                r.technology =
                    [0, 280, 760, 1500][p.age as usize] + 180 * i32::from(p.doctrine_id.is_some());
                for id in &p.researched_tech_ids {
                    let cost = w
                        .table_row("techs", id)
                        .and_then(|t| {
                            serde_json::from_value::<ResourceBundle>(t["cost"].clone()).ok()
                        })
                        .map_or(0, |v| total(&v));
                    r.technology += 45 + cost / 4;
                }
                r.expansion =
                    w.fog.explored_tiles(id).len() as i32 * 400 / (w.map.width * w.map.height);
            }
            (id, r)
        })
        .collect();
    for e in w
        .entities
        .iter()
        .filter(|e| e.hp > 0 && e.is_complete && e.action != EntityActionState::Dead)
    {
        for (owner, n) in [(e.sacred_owner_id, 220), (e.waystation_owner_id, 140)] {
            if let Some(id) = owner
                && w.players.get(&id).is_some_and(|p| !p.defeated)
                && let Some(r) = all.get_mut(&id)
            {
                r.expansion += n
            }
        }
        let Some(p) = w.players.get(&e.owner_id) else {
            continue;
        };
        if p.defeated {
            continue;
        }
        let r = all.get_mut(&e.owner_id).expect("seat initialized");
        let d = w.get_def_for_entity(e);
        let has = |tag: &str| d.tags.iter().any(|t| t == tag);
        let cost = d.cost.as_ref().map_or(0, total);
        r.technology += (e.relic_count + i32::from(e.carrying_relic_id.is_some())) * 160;
        if d.kind == EntityKind::Building {
            r.economy += if has("town_center") {
                160
            } else if has("market") || has("dock") || has("economic") && has("unique_building") {
                65
            } else if has("drop_off") {
                35
            } else if has("house") || has("farm") {
                20
            } else {
                0
            };
            r.expansion += 25 + 800 * i32::from(has("wonder"));
            if has("tower") || has("outpost") || has("castle") {
                r.military += cost * 35 / 100 + 90 * i32::from(e.turret_upgrade.is_some());
            }
        } else if d.kind == EntityKind::Unit {
            if has("villager") {
                r.economy += 35
            } else if has("trade") || has("fishing_boat") {
                r.economy += 40
            } else if ["military", "naval", "siege", "monk"]
                .iter()
                .any(|t| has(t))
            {
                r.military += (cost * 45 / 100)
                    * (100 + e.veteran_rank * 12)
                    * (e.hp * 100 / e.max_hp).max(25)
                    / 10000
            }
        }
    }
    for r in all.values_mut() {
        r.total = r.economy + r.military + r.technology + r.expansion;
    }
    all
}
