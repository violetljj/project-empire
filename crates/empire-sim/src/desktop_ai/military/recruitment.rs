use empire_contracts::generated::{AgeId, RegimentArchetype, ResourceBundle, SimCommand};

use crate::{
    economy::unit_available,
    engine::{PlayerView, World},
    regiments::{RegimentRules, regiment_cost},
};

use crate::desktop_ai::difficulty::Profile;

#[derive(Clone, Debug)]
pub(crate) struct Recruit {
    building: u32,
    unit: String,
    archetype: RegimentArchetype,
    population: i32,
    cost: ResourceBundle,
}

pub(in crate::desktop_ai) fn should_recruit(tick: u32, owner: i32, profile: Profile) -> bool {
    tick / profile.military_ticks % profile.recruit_cycles
        == (owner as u32 % profile.recruit_cycles) * 3 % profile.recruit_cycles
}

fn rank(age: AgeId) -> u8 {
    match age {
        AgeId::Dark => 0,
        AgeId::Feudal => 1,
        AgeId::Castle => 2,
        AgeId::Imperial => 3,
    }
}

/// Filter training options with the same content gates used by the command handler.
pub(crate) fn observe(world: &World, view: &PlayerView) -> Vec<Recruit> {
    let player = &world.players[&view.player_id];
    let mut options = Vec::new();
    for building in view
        .own_entities
        .iter()
        .filter(|actor| actor.is_complete && actor.hp > 0 && actor.production_queue.is_empty())
    {
        let Some(producer) = view.resolved_defs[&building.def_id].production.as_ref() else {
            continue;
        };
        for unit in &producer.trainable_ids {
            let Some(def) = view.resolved_defs.get(unit) else {
                continue;
            };
            let (Some(archetype), Some(regiment), Some(cost)) =
                (def.archetype, def.regiment.as_ref(), regiment_cost(def))
            else {
                continue;
            };
            if def.livestock_cost.is_some()
                || rank(def.age) > rank(view.age)
                || !unit_available(world, player, unit)
            {
                continue;
            }
            options.push(Recruit {
                building: building.id,
                unit: unit.clone(),
                archetype,
                population: def.population_cost * regiment.size,
                cost,
            });
        }
    }
    options
}

pub(in crate::desktop_ai) fn train(
    view: &PlayerView,
    rules: &RegimentRules,
    profile: Profile,
) -> Option<SimCommand> {
    let mut deployed = 0;
    let gaps = Gaps::survey(view, rules);
    for regiment in &view.regiments {
        let Some(id) = regiment
            .members
            .first()
            .and_then(|&id| u32::try_from(id).ok())
        else {
            continue;
        };
        if view
            .own_entities
            .binary_search_by_key(&id, |actor| actor.id)
            .is_ok()
        {
            deployed += regiment.members.len();
        }
    }
    if deployed >= profile.recruit_limit {
        return None;
    }
    let stock = &view.resources;

    let option = view
        .desktop_recruits
        .iter()
        .filter(|quote| {
            // Under a direct attack, release the discretionary reserve only
            // for the missing counter. The complete bill and beds still apply.
            let relief =
                !view.visible_attackers.is_empty() && gaps.priority(Some(quote.archetype)) > 0;
            let reserve = |amount| {
                if relief {
                    0
                } else {
                    amount * profile.recruit_reserve_percent / 100
                }
            };
            view.population + quote.population <= view.population_cap
                && stock.food >= quote.cost.food + reserve(110)
                && stock.wood >= quote.cost.wood + reserve(70)
                && stock.gold >= quote.cost.gold + reserve(60)
                && stock.stone >= quote.cost.stone
        })
        .max_by_key(|quote| {
            (
                gaps.priority(Some(quote.archetype)),
                std::cmp::Reverse(quote.building),
                std::cmp::Reverse(quote.unit.as_str()),
            )
        })?;
    Some(SimCommand::Train {
        player_id: view.player_id,
        queued: None,
        building_id: option.building,
        unit_def_id: option.unit.clone(),
        count: 1,
    })
}

/// Count *visible soldiers*, not the first company in entity order. A single
/// sighted scout should not consume the household budget every time a barracks
/// goes idle. Deduct the screen already in the field or in the muster queue.
#[derive(Default)]
pub(in crate::desktop_ai) struct Gaps([i64; 4]);

impl Gaps {
    pub(in crate::desktop_ai) fn survey(view: &PlayerView, rules: &RegimentRules) -> Self {
        use RegimentArchetype::*;
        let roles = [Spear, Archer, LightCavalry, HeavyCavalry];
        let mut resolve = crate::desktop_ai::observed_def(view);
        let mut enemies = [0_i64; 4];
        for e in view.visible_enemies.iter().filter(|e| e.hp > 0) {
            if let Some(role) = resolve(&e.def_id).and_then(|d| d.archetype) {
                enemies[role as usize] += 1;
            }
        }
        if enemies == [0; 4] {
            return Self::default();
        }
        let mut screen = [0_i64; 4];
        for e in view.own_entities.iter().filter(|e| e.hp > 0) {
            if let Some(role) = resolve(&e.def_id).and_then(|d| d.archetype) {
                screen[role as usize] += 1;
            }
            for order in &e.production_queue {
                if let Some(def) = view.resolved_defs.get(&order.id)
                    && let Some(role) = def.archetype
                {
                    screen[role as usize] += i64::from(def.regiment.as_ref().map_or(1, |r| r.size));
                }
            }
        }
        let mut gaps = Self::default();
        for ours in roles {
            let mut force = 0;
            let mut weight = 0;
            for theirs in roles {
                let benefit = (i64::from(rules.counter_permille(ours, theirs)) - 1000).max(0);
                if benefit != 0 {
                    force += enemies[theirs as usize];
                    weight += benefit * enemies[theirs as usize];
                }
            }
            let unmet = (force - screen[ours as usize]).max(0);
            if unmet > 0 {
                gaps.0[ours as usize] = weight * unmet / force;
            }
        }
        gaps
    }

    pub(in crate::desktop_ai) fn priority(&self, role: Option<RegimentArchetype>) -> i64 {
        role.map_or(0, |r| self.0[r as usize])
    }
}
