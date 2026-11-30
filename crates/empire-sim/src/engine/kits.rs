use super::{EngineError, World, setup::placement};
use empire_contracts::generated::*;
use std::collections::BTreeSet;

fn free_tile(
    w: &World,
    d: &EntityDef,
    cx: i32,
    cy: i32,
    occupied: &BTreeSet<(i32, i32)>,
) -> Option<(i32, i32)> {
    let (width, height) = (
        d.footprint.tiles_x.unwrap_or(1),
        d.footprint.tiles_y.unwrap_or(1),
    );
    let (x0, y0) = (cx - width / 2, cy - height / 2);
    for r in 0..w.map.width.max(w.map.height) {
        for y in (y0 - r).max(0)..=(y0 + r).min(w.map.height - height) {
            for x in (x0 - r).max(0)..=(x0 + r).min(w.map.width - width) {
                if (x - x0).abs().max((y - y0).abs()) != r
                    || !w
                        .nav
                        .can_place_building(x, y, width, height, d.footprint.placement_rule)
                {
                    continue;
                }
                if (y..y + height).all(|yy| (x..x + width).all(|xx| !occupied.contains(&(xx, yy))))
                {
                    return Some((x, y));
                }
            }
        }
    }
    None
}
fn occupied_tiles(w: &World) -> BTreeSet<(i32, i32)> {
    let mut cells = BTreeSet::new();
    for e in w.entities.iter() {
        let fp = &w.get_def_for_entity(e).footprint;
        let rad = fp.radius_milli.unwrap_or(0);
        let left = e.tile_x.unwrap_or((e.x - rad).div_euclid(1000));
        let top = e.tile_y.unwrap_or((e.y - rad).div_euclid(1000));
        let right = e.tile_x.map_or((e.x + rad).div_euclid(1000) + 1, |x| {
            x + fp.tiles_x.unwrap_or(1)
        });
        let bottom = e.tile_y.map_or((e.y + rad).div_euclid(1000) + 1, |y| {
            y + fp.tiles_y.unwrap_or(1)
        });
        for y in top..bottom {
            for x in left..right {
                cells.insert((x, y));
            }
        }
    }
    cells
}
pub(super) fn apply(w: &mut World) -> Result<(), EngineError> {
    let seats: Vec<_> = w.players.keys().copied().collect();
    if w.config.victory_mode == Some(VictoryMode::Regicide) && w.base_defs.contains_key("king") {
        for &seat in &seats {
            let owned: Vec<_> = w.entities.iter().filter(|e| e.owner_id == seat).collect();
            if owned.iter().any(|e| e.def_id == "king") {
                continue;
            }
            let Some(home) = owned.iter().find(|e| {
                w.get_def_for_entity(e)
                    .tags
                    .iter()
                    .any(|t| t == "town_center")
            }) else {
                continue;
            };
            let x = home.x / 1000;
            let y = home.tile_y.unwrap_or(home.y / 1000) - 1;
            let mask = w.base_defs["king"].footprint.passability_mask;
            let team = w.players[&seat].team;
            let center = (0..w.map.width.max(w.map.height)).find_map(|r| {
                ((y - r)..=(y + r)).find_map(|yy| {
                    ((x - r)..=(x + r))
                        .find(|&xx| {
                            (yy - y).abs().max((xx - x).abs()) == r
                                && w.nav.is_walkable(xx, yy, mask, Some(team), None)
                        })
                        .map(|xx| (xx, yy))
                })
            });
            if let Some((tx, ty)) = center {
                w.spawn_entity_at_tile(&placement("king", seat, tx, ty), true)?;
            }
        }
    }
    let (villagers, buildings): (usize, &[&str]) = match w.config.starting_age {
        Some(AgeId::Feudal) => (6, &["house", "house"]),
        Some(AgeId::Castle) => (9, &["house", "house", "barracks", "blacksmith"]),
        Some(AgeId::Imperial) => (
            12,
            &[
                "house",
                "house",
                "house",
                "barracks",
                "archery_range",
                "stable",
                "blacksmith",
                "siege_workshop",
            ],
        ),
        _ => return Ok(()),
    };
    const TECHS: &[&str] = &[
        "loom",
        "wheelbarrow",
        "double_bit_axe",
        "horse_collar",
        "gold_mining",
        "stone_mining",
        "man_at_arms",
        "hand_cart",
        "bow_saw",
        "heavy_plow",
        "gold_shaft_mining",
        "stone_shaft_mining",
        "long_swordsman",
        "pikeman",
        "crossbowman",
        "light_cavalry",
    ];
    for seat in seats {
        let civ = w
            .table_row("civilizations", &w.players[&seat].civ_id)
            .expect("validated civ")
            .clone();
        let disabled = |key: &str, id: &str| {
            civ[key]
                .as_array()
                .is_some_and(|ids| ids.iter().any(|i| i == id))
        };
        for &id in TECHS {
            let Some(t) = w.table_row("techs", id) else {
                continue;
            };
            let age = serde_json::from_value::<AgeId>(t["age"].clone())?;
            let p = &w.players[&seat];
            if t["exclusiveGroup"].is_string()
                || disabled("disabledTechIds", id)
                || age as u8 >= p.age as u8
                || t["researchedAtIds"]
                    .as_array()
                    .into_iter()
                    .flatten()
                    .all(|s| disabled("disabledEntityIds", s.as_str().unwrap_or("")))
                || t["requiresTechIds"]
                    .as_array()
                    .into_iter()
                    .flatten()
                    .any(|s| !p.researched_tech_ids.contains(s.as_str().unwrap_or("")))
            {
                continue;
            }
            w.players
                .get_mut(&seat)
                .expect("known seat")
                .researched_tech_ids
                .insert(id.into());
        }
        w.rebuild_resolved_defs(seat)?;
        let Some(home) = w.entities.iter().filter(|e| e.owner_id == seat).find(|e| {
            w.get_def_for_entity(e)
                .tags
                .iter()
                .any(|t| t == "town_center")
        }) else {
            continue;
        };
        let center = (home.x / 1000, home.y / 1000);
        let rally = home
            .rally_point
            .as_ref()
            .map_or(center, |p| (p.x / 1000, p.y / 1000));
        let villager = civ["startingUnits"]
            .as_array()
            .into_iter()
            .flatten()
            .filter_map(|s| s["defId"].as_str())
            .find(|id| w.base_defs[*id].tags.iter().any(|t| t == "villager"));
        let num = w
            .entities
            .iter()
            .filter(|e| {
                e.owner_id == seat && w.get_def_for_entity(e).tags.iter().any(|t| t == "villager")
            })
            .count();
        let mut kit = Vec::new();
        if let Some(id) = villager {
            for _ in num..villagers {
                kit.push((id, rally));
            }
        }
        kit.extend(buildings.iter().map(|&id| (id, center)));
        for (id, (cx, cy)) in kit {
            if disabled("disabledEntityIds", id) {
                continue;
            }
            let Some(def) = w.definition(seat, id) else {
                continue;
            };
            if def.age as u8 > w.players[&seat].age as u8 {
                continue;
            }
            if let Some((x, y)) = free_tile(w, def, cx, cy, &occupied_tiles(w)) {
                w.spawn_entity_at_tile(&placement(id, seat, x, y), true)?;
            }
        }
    }
    Ok(())
}
