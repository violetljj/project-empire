use std::{
    collections::{BTreeMap, BTreeSet},
    sync::{Arc, Weak},
};

use empire_contracts::generated::DiplomaticStance;
use serde_json::Value;

use crate::{
    content::ContentRegistry,
    engine::{Entity, Player, Roster, World},
};

use super::{
    EntityAreaIndex,
    building_auras::{AuraEffect, AuraFrame},
    world_helpers::{civ, hooks, present},
};

#[derive(Default)]
pub struct InfluenceFrame {
    pub bonuses: BTreeMap<u32, i32>,
    food: Vec<Site>,
    tech: Vec<Site>,
    houses: Vec<Site>,
    military: EntityAreaIndex,
    soldiers: Vec<Site>,
    multipliers: Vec<Multiplier>,
}

// A city usually has only a few food depots or research buildings.
// Keep all the fields for a distance test adjacent. Large mobile armies
// still use the spatial index.
#[derive(Clone, Copy)]
struct Site {
    id: u32,
    owner: i32,
    x: i32,
    y: i32,
}

impl Site {
    fn of(e: &Entity) -> Self {
        Self {
            id: e.id,
            owner: e.owner_id,
            x: e.x,
            y: e.y,
        }
    }

    fn near(self, building: &Entity, radius: u32) -> bool {
        let dx = self.x.abs_diff(building.x);
        let dy = self.y.abs_diff(building.y);
        dx <= radius
            && dy <= radius
            && u64::from(dx).pow(2) + u64::from(dy).pow(2) <= u64::from(radius).pow(2)
    }
}

fn active(entity: &Entity) -> bool {
    entity.is_complete && present(entity)
}

fn count_friendly(area: &[Site], building: &Entity, radius: u32, limit: usize) -> i32 {
    area.iter()
        .filter(|other| {
            other.id != building.id
                && other.owner == building.owner_id
                && other.near(building, radius)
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

// Resolve JSON hooks only on a change. Re-check the actual inputs once per
// refresh, even if a caller replaced technology on the same tick or loaded
// a different world with the same seat IDs.
struct Multiplier {
    owner: i32,
    content: Weak<ContentRegistry>,
    civ: String,
    researched: BTreeSet<String>,
    pct: i32,
    current: bool,
}

fn multiplier(cache: &mut Vec<Multiplier>, world: &World, owner: i32) -> i32 {
    let player = &world.players[&owner];
    let mut previous = cache.iter_mut().find(|row| row.owner == owner);
    if let Some(row) = previous.as_deref_mut()
        && (row.current
            || (row.content.as_ptr() == Arc::as_ptr(&world.registry)
                && row.civ == player.civ_id
                && row.researched == player.researched_tech_ids))
    {
        row.current = true;
        return row.pct;
    }
    let pct = influence_multiplier(world, player);
    let next = Multiplier {
        owner,
        content: Arc::downgrade(&world.registry),
        civ: player.civ_id.clone(),
        researched: player.researched_tech_ids.clone(),
        pct,
        current: true,
    };
    match previous {
        Some(row) => *row = next,
        None => cache.push(next),
    }
    pct
}

impl InfluenceFrame {
    pub fn refresh(&mut self, world: &World, auras: &AuraFrame) {
        self.food.clear();
        self.tech.clear();
        self.houses.clear();
        for row in &mut self.multipliers {
            row.current = false;
        }
        self.bonuses.clear();
        let sites = |group| world.entities.roster(group).filter(|e| active(e));
        let buildings = |group| sites(group).filter(|b| world.players.contains_key(&b.owner_id));
        self.food.extend(sites(Roster::FoodSources).map(Site::of));
        self.tech.extend(sites(Roster::TechSources).map(Site::of));
        self.houses.extend(sites(Roster::Houses).map(Site::of));
        for farm in buildings(Roster::Farms) {
            let base = 15 * count_friendly(&self.food, farm, 4500, 1);
            let bonus = base.max(auras.bonus(farm, AuraEffect::FarmYield));
            if bonus != 0 {
                self.bonuses.insert(farm.id, bonus);
            }
        }
        for building in buildings(Roster::TrainingSites) {
            let base = if count_friendly(&self.tech, building, 4500, 1) != 0 {
                self.scaled(world, building.owner_id, 20)
            } else {
                0
            };
            let bonus = base.max(auras.bonus(building, AuraEffect::MilitaryTraining));
            if bonus != 0 {
                self.bonuses.insert(building.id, bonus);
            }
        }
        for market in buildings(Roster::Markets) {
            let bonus = 4 * count_friendly(&self.houses, market, 5000, 6);
            if bonus != 0 {
                self.bonuses.insert(market.id, bonus);
            }
        }
        let mut forts = buildings(Roster::Forts).peekable();
        if forts.peek().is_none() {
            return;
        }
        self.soldiers.clear();
        self.soldiers.extend(
            sites(Roster::Defenders)
                .filter(|e| e.owner_id >= 0)
                .map(Site::of),
        );
        // Building a spatial index costs more than scanning a few packed rows.
        // For large battles use the same exact test on the bounded candidate set.
        let indexed = self.soldiers.len() > 128;
        if indexed {
            self.military.sync(
                self.soldiers
                    .iter()
                    .enumerate()
                    .map(|(i, u)| (i as u32, u.x, u.y)),
            );
        }
        for fort in forts {
            let units = &self.soldiers;
            let nearby = if indexed {
                Some(self.military.around(fort.x, fort.y, 7000))
            } else {
                None
            };
            let owner = &world.players[&fort.owner_id];
            let enemy = |unit: &Site| {
                unit.owner != owner.player_id
                    && unit.near(fort, 7000)
                    && world.players.contains_key(&unit.owner)
                    && owner.stance(unit.owner) == DiplomaticStance::Enemy
            };
            if !nearby.map_or_else(
                || units.iter().any(enemy),
                |ids| ids.iter().any(|&i| enemy(&units[i as usize])),
            ) {
                continue;
            }
            let pct = multiplier(&mut self.multipliers, world, fort.owner_id);
            let bonus = (15 * pct + 50).div_euclid(100);
            let mut grant = |unit: &Site| {
                if unit.owner == owner.player_id && unit.near(fort, 7000) {
                    self.bonuses.insert(unit.id, bonus);
                }
            };
            if let Some(ids) = nearby {
                ids.iter().for_each(|&i| grant(&units[i as usize]));
            } else {
                units.iter().for_each(grant);
            }
        }
    }

    fn scaled(&mut self, world: &World, owner: i32, amount: i32) -> i32 {
        (amount * multiplier(&mut self.multipliers, world, owner) + 50).div_euclid(100)
    }
}
