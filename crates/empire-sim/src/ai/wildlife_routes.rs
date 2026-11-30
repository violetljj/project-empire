use super::battlefield::square;
use super::{SpatialBuckets, TacticalFrame, has_tag, primary_weapon};
use crate::engine::VisibleEntityView as Unit;
use empire_contracts::generated::{
    EntityActionState, EntityDef, Vec2i, WildlifeBehaviorDefTemperament,
};
use std::collections::BTreeSet;

pub fn carcass(animal: &Unit) -> bool {
    animal.hp == 0 && animal.resource_remaining.unwrap_or(0) > 0
}

pub fn can_harvest_on_land(def: &EntityDef, node: &Unit, player_id: i32) -> bool {
    (!has_tag(def, "fish") || has_tag(def, "shore_fish"))
        && (def
            .wildlife_behavior
            .as_ref()
            .is_none_or(|b| b.temperament != WildlifeBehaviorDefTemperament::Retaliatory)
            || carcass(node))
        && (!def.resource_node.as_ref().is_some_and(|res| res.is_farm)
            || node.owner_id == player_id)
}

struct Predator {
    x: i32,
    y: i32,
    aggression: i32,
}

pub struct WildlifeRoutes {
    guards: SpatialBuckets<Predator>,
    max_aggro: i32,
}

impl WildlifeRoutes {
    pub fn observe(frame: &TacticalFrame<'_>) -> Self {
        let mut seen = BTreeSet::new();
        let mut predators = Vec::new();
        let mut max_aggro = 0;
        for animal in frame
            .resources
            .animals()
            .chain(frame.enemies.items().iter().copied())
            .chain(&frame.view.visible_objectives)
        {
            if animal.owner_id != -1 || animal.action == EntityActionState::Dead || carcass(animal)
            {
                continue;
            }
            let Some(def) = frame
                .definition(animal)
                .filter(|d| d.health.is_some() && primary_weapon(d).is_some())
            else {
                continue;
            };
            let Some(wildlife) = &def.wildlife_behavior else {
                continue;
            };
            if !seen.insert(animal.id)
                || wildlife.temperament != WildlifeBehaviorDefTemperament::Aggressive
            {
                continue;
            }
            let aggression = wildlife.aggro_radius_milli;
            predators.push(Predator {
                x: animal.x,
                y: animal.y,
                aggression,
            });
            max_aggro = max_aggro.max(aggression);
        }
        Self {
            guards: SpatialBuckets::new(predators, |p| (p.x, p.y)),
            max_aggro,
        }
    }

    pub fn has_predators(&self) -> bool {
        !self.guards.items().is_empty()
    }

    pub fn lane_open(&self, from: &Vec2i, to: &Vec2i, clearance: i32) -> bool {
        if !self.has_predators() {
            return true;
        }
        let dx = i128::from(to.x) - i128::from(from.x);
        let dy = i128::from(to.y) - i128::from(from.y);
        let length = (dx * dx + dy * dy).max(1);
        let mid = Vec2i {
            x: (i128::from(from.x) + dx / 2) as i32,
            y: (i128::from(from.y) + dy / 2) as i32,
        };
        let reach =
            (dx.abs() + dy.abs() + 1) / 2 + i128::from(self.max_aggro) + i128::from(clearance) + 2;
        !self
            .guards
            .any(&mid, reach.min(i128::from(i32::MAX)) as i32, |animal| {
                let range = square(animal.aggression + clearance);
                let x = i128::from(animal.x) - i128::from(from.x);
                let y = i128::from(animal.y) - i128::from(from.y);
                let dot = x * dx + y * dy;
                if x * x + y * y < range && dot <= 0 && (x - dx).pow(2) + (y - dy).pow(2) >= range {
                    return false;
                }
                let along = (dot * 1000 / length).clamp(0, 1000);
                (x - dx * along / 1000).pow(2) + (y - dy * along / 1000).pow(2) < range
            })
    }
}
