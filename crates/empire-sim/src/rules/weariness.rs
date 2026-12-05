use empire_contracts::generated::{EntityDef, EntityKind, ResourceBundle, ResourceType};
use std::collections::BTreeMap;

use crate::engine::{Player, World};

use super::diplomacy::{has_truce, hostile, stock_mut};

pub const VASSAL_TAX_PCT: i32 = 15;
const WEARINESS_INTERVAL: u32 = 200;
const EXPEDITION_INTERVAL: u32 = 600;

impl World {
    /// Weariness that fielded regiments would add in this tick's WarWeariness phase.
    /// Read-only so match reports can count this source separately from casualties.
    pub fn expedition_weariness_due(&self) -> BTreeMap<i32, i32> {
        let mut due = BTreeMap::new();
        if !(self.tick + 1).is_multiple_of(EXPEDITION_INTERVAL) || self.treaty_remaining_ticks > 0 {
            return due;
        }
        let (Some(territory), Some(regiments)) = (&self.territory, &self.regiments) else {
            return due;
        };
        let policy = territory.occupation_rules();
        if policy.expedition_weariness_per_pop == 0 || policy.expedition_weariness_cap == 0 {
            return due;
        }
        for group in regiments.groups.values() {
            let seat = &self.players[&group.owner];
            let cap = policy
                .expedition_weariness_cap
                .min(100 - seat.war_weariness);
            if seat.defeated || cap == 0 || due.get(&group.owner) == Some(&cap) {
                continue;
            }
            for member in group.living(self).filter(|e| e.garrisoned_in_id.is_none()) {
                let Some(owner) = territory.owner_at_position(&self.map, member.x, member.y) else {
                    continue;
                };
                let defender = &self.players[&owner];
                if defender.defeated
                    || !hostile(seat, defender)
                    || has_truce(seat, owner, self.tick)
                {
                    continue;
                }
                let pop = self.get_def_for_entity(member).population_cost;
                if pop > 0 {
                    let pending = due.entry(group.owner).or_insert(0_i32);
                    *pending = pending
                        .saturating_add(pop.saturating_mul(policy.expedition_weariness_per_pop))
                        .min(cap);
                    if *pending == cap {
                        break;
                    }
                }
            }
        }
        due
    }
}

pub fn record_war_loss(owner: &mut Player, def: &EntityDef) {
    let loss = if owner.regional_war {
        if def.kind == EntityKind::Unit && def.tags.iter().any(|tag| tag == "military") {
            def.population_cost
        } else {
            0
        }
    } else {
        match def.kind {
            EntityKind::Unit => def.population_cost,
            EntityKind::Building if def.tags.iter().any(|tag| tag == "town_center") => 20,
            EntityKind::Building => 4,
            _ => 0,
        }
    };
    add_loss(owner, loss);
}

pub(super) fn add_loss(owner: &mut Player, loss: i32) {
    owner.war_weariness = (owner.war_weariness + loss).min(100);
}

pub fn note_war_contact(world: &mut World, attacker: i32, defender: i32) {
    let (Some(a), Some(b)) = (world.players.get(&attacker), world.players.get(&defender)) else {
        return;
    };
    if a.regional_war || a.defeated || b.defeated || !hostile(a, b) {
        return;
    }
    world
        .players
        .get_mut(&attacker)
        .expect("attacker exists")
        .last_war_contact
        .insert(defender, world.tick as i32);
    world
        .players
        .get_mut(&defender)
        .expect("defender exists")
        .last_war_contact
        .insert(attacker, world.tick as i32);
}

pub(super) fn step(world: &mut World) {
    if !(world.tick + 1).is_multiple_of(WEARINESS_INTERVAL) {
        return;
    }
    for (id, loss) in world.expedition_weariness_due() {
        add_loss(world.players.get_mut(&id).expect("expedition seat"), loss);
    }
    let mut ratings = None;
    let changes: Vec<_> = world
        .players
        .values()
        .filter(|p| !p.defeated && (p.war_weariness != 0 || !p.last_war_contact.is_empty()))
        .map(|player| {
            let mut at_war = false;
            let mut under_pressure = false;
            for rival in world
                .players
                .values()
                .filter(|rival| !rival.defeated && hostile(player, rival))
            {
                at_war = true;
                if player
                    .last_war_contact
                    .get(&rival.player_id)
                    .is_some_and(|&tick| world.tick as i32 - tick < WEARINESS_INTERVAL as i32)
                {
                    let rating = ratings.get_or_insert_with(|| world.power_ratings());
                    under_pressure |=
                        rating[&rival.player_id].total > rating[&player.player_id].total;
                }
            }
            let value = if under_pressure {
                (player.war_weariness + 1).min(100)
            } else if !at_war {
                (player.war_weariness - 1).max(0)
            } else {
                player.war_weariness
            };
            (player.player_id, value)
        })
        .collect();
    for (id, value) in changes {
        let p = world.players.get_mut(&id).expect("seat exists");
        p.war_weariness = value;
        p.last_war_contact.clear();
    }
}

/// Tribute shares keep each resource's fractional remainder between deposits.
pub fn credit_harvest(world: &mut World, owner: i32, resource: ResourceType, amount: i32) {
    if amount == 0 {
        return;
    }
    let Some(player) = world.players.get(&owner) else {
        return;
    };
    let lord = if player.regional_war {
        None
    } else {
        player
            .overlord_id
            .filter(|id| world.players.get(id).is_some_and(|p| !p.defeated))
    };
    let player = world.players.get_mut(&owner).expect("owner owns a seat");
    let mut tax = 0;
    if lord.is_some() {
        let remainders = player.vassal_tax_remainders.get_or_insert(ResourceBundle {
            food: 0,
            wood: 0,
            gold: 0,
            stone: 0,
        });
        let remainder = stock_mut(remainders, resource);
        let share = i64::from(amount) * i64::from(VASSAL_TAX_PCT) + i64::from(*remainder);
        tax = share.div_euclid(100) as i32;
        *remainder = (share % 100) as i32;
    }
    *stock_mut(&mut player.resources, resource) += amount - tax;
    if let Some(lord) = lord {
        *stock_mut(
            &mut world
                .players
                .get_mut(&lord)
                .expect("living lord owns a seat")
                .resources,
            resource,
        ) += tax;
    }
}
