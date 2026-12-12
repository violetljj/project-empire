use std::collections::BTreeMap;

use empire_contracts::generated::{DiplomaticStance, EntityKind, ResourceType};
use serde_json::Value;

use crate::engine::{Entity, Player, World};

use super::{
    EntityAreaIndex,
    building_auras::{AuraEffect, AuraFrame},
    gathering::{distance_sq, has_tag, is_farm},
    world_helpers::{civ, hooks, point, present},
};

#[derive(Default)]
pub struct InfluenceFrame {
    pub bonuses: BTreeMap<u32, i32>,
    food: EntityAreaIndex,
    tech: EntityAreaIndex,
    houses: EntityAreaIndex,
    military: EntityAreaIndex,
}

fn nearby(a: &Entity, b: &Entity, radius: i32) -> bool {
    distance_sq(&point(a), &point(b)) <= u128::from(radius.unsigned_abs()).pow(2)
}

fn active(entity: &Entity) -> bool {
    entity.is_complete && present(entity)
}

fn count_friendly(
    world: &World,
    area: &mut EntityAreaIndex,
    building: &Entity,
    radius: i32,
    limit: usize,
) -> i32 {
    area.around(building.x, building.y, radius)
        .iter()
        .filter_map(|id| world.entities.get(*id))
        .filter(|other| {
            other.id != building.id
                && other.owner_id == building.owner_id
                && active(other)
                && nearby(other, building, radius)
        })
        .take(limit)
        .count() as i32
}

fn decimal_percent(value: &Value) -> Option<i32> {
    let text = value.as_number()?.to_string();
    let digits = text.trim_start_matches('-');
    let negative = text.starts_with('-');
    let (whole, rest) = digits.split_once('.').unwrap_or((digits, ""));
    let mut frac = rest.bytes().chain([b'0'; 3]);
    let hundred = frac.next()? - b'0';
    let ten = frac.next()? - b'0';
    let rem = frac.next()? - b'0';
    let pct = whole.parse::<i32>().ok()? * 100 + i32::from(hundred) * 10 + i32::from(ten);
    Some(if negative {
        -pct - i32::from(rem > 5 || (rem == 5 && frac.any(|d| d != b'0')))
    } else {
        pct + i32::from(rem >= 5)
    })
}

fn influence_multiplier(world: &World, owner: &Player) -> i32 {
    let base = hooks(civ(world, owner))
        .filter(|hook| hook["event"].as_str() == Some("onMatchStart"))
        .find_map(|hook| decimal_percent(&hook["params"]["influenceMultiplier"]))
        .unwrap_or(100);
    base + owner
        .researched_tech_ids
        .iter()
        .filter_map(|id| world.table_row("techs", id))
        .flat_map(hooks)
        .filter(|hook| hook["event"].as_str() == Some("onMatchStart"))
        .filter_map(|hook| decimal_percent(&hook["params"]["influenceMultiplierAdd"]))
        .sum::<i32>()
}

impl InfluenceFrame {
    pub fn refresh(&mut self, world: &World, auras: &AuraFrame) {
        let mut food = Vec::new();
        let mut tech = Vec::new();
        let mut houses = Vec::new();
        let mut military = Vec::new();
        let mut buildings = Vec::new();
        for entity in world
            .entities
            .roster(crate::engine::Roster::Owned)
            .filter(|entity| entity.owner_id >= 0 && active(entity))
        {
            let def = world.get_def_for_entity(entity);
            let position = (entity.id, entity.x, entity.y);
            let defender = def.kind == EntityKind::Unit && has_tag(def, "military");
            if def.kind == EntityKind::Building || defender {
                if def.building_aura.is_none() {
                    if def
                        .drop_off_resources
                        .as_ref()
                        .is_some_and(|items| items.contains(&ResourceType::Food))
                    {
                        food.push(position);
                    }
                    if has_tag(def, "tech") {
                        tech.push(position);
                    }
                }
                if has_tag(def, "house") {
                    houses.push(position);
                }
            }
            if defender {
                military.push(position);
            }
            if def.kind == EntityKind::Building && world.players.contains_key(&entity.owner_id) {
                buildings.push((entity, def));
            }
        }
        self.food.sync(food);
        self.tech.sync(tech);
        self.houses.sync(houses);
        self.military.sync(military);
        self.bonuses.clear();
        let multipliers: BTreeMap<_, _> = world
            .players
            .values()
            .map(|player| (player.player_id, influence_multiplier(world, player)))
            .collect();
        for (building, def) in buildings {
            let pct = multipliers[&building.owner_id];
            let bonus = if is_farm(def) {
                let base = if count_friendly(world, &mut self.food, building, 4500, 1) != 0 {
                    15
                } else {
                    0
                };
                base.max(auras.bonus(building, AuraEffect::FarmYield))
            } else if has_tag(def, "military")
                && def
                    .production
                    .as_ref()
                    .is_some_and(|p| !p.trainable_ids.is_empty())
            {
                let base = if count_friendly(world, &mut self.tech, building, 4500, 1) != 0 {
                    (20 * pct + 50).div_euclid(100)
                } else {
                    0
                };
                base.max(auras.bonus(building, AuraEffect::MilitaryTraining))
            } else if has_tag(def, "market") {
                4 * count_friendly(world, &mut self.houses, building, 5000, 6)
            } else {
                0
            };
            if bonus != 0 {
                self.bonuses.insert(building.id, bonus);
            }
            if def
                .tags
                .iter()
                .any(|tag| matches!(tag.as_str(), "castle" | "tower" | "town_center"))
            {
                self.defend(world, building, (15 * pct + 50).div_euclid(100));
            }
        }
    }

    fn defend(&mut self, world: &World, building: &Entity, bonus: i32) {
        let radius = 7000;
        let owner = &world.players[&building.owner_id];
        let units = self.military.around(building.x, building.y, radius);
        if !units
            .iter()
            .filter_map(|id| world.entities.get(*id))
            .any(|unit| {
                unit.owner_id != owner.player_id
                    && nearby(unit, building, radius)
                    && world.players.contains_key(&unit.owner_id)
                    && owner.stance(unit.owner_id) == DiplomaticStance::Enemy
            })
        {
            return;
        }
        for unit in units.iter().filter_map(|id| world.entities.get(*id)) {
            if unit.owner_id == owner.player_id && nearby(unit, building, radius) {
                self.bonuses.insert(unit.id, bonus);
            }
        }
    }
}
