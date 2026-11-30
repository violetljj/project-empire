use super::battlefield::{distance_sq, footprint_radius, square};
use super::scout_memory::position;
use super::{OrderBudget, TacticalFrame, UnitMicro, has_tag, primary_weapon};
use crate::engine::VisibleEntityView;
use empire_contracts::generated::{
    AbilityDef, EntityActionState, EntityDef, EntityKind, SimCommand,
};
use std::collections::{BTreeMap, BTreeSet};

const ARMOR: u8 = 1;
const VOLLEY: u8 = 2;
const RUSH: u8 = 4;

impl UnitMicro {
    pub fn activate_abilities(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        abilities: &[AbilityDef],
    ) {
        let previous = std::mem::replace(
            &mut self.previous_opponents,
            frame.enemies.items().iter().map(|e| e.id).collect(),
        );
        if frame.rules.micro_depth == 0 || frame.enemies.items().is_empty() {
            return;
        }
        let mut sorted: Vec<_> = abilities.iter().collect();
        sorted.sort_by(|a, b| a.id.encode_utf16().cmp(b.id.encode_utf16()));
        let mut contacts = BTreeMap::new();
        for ability in sorted {
            let effects = &ability.effects;
            let mut wants = 0;
            if effects.melee_armor_add > 0 || effects.pierce_armor_add > 0 {
                wants |= ARMOR;
            }
            if effects.attack_cooldown_pct > 0 {
                wants |= VOLLEY;
            }
            if effects.charge_instant || effects.speed_pct > 0 {
                wants |= RUSH;
            }
            let ready: Vec<_> = frame
                .army
                .iter()
                .filter_map(|unit| {
                    if !budget.available(unit.id)
                        || self
                            .next_ability
                            .get(&unit.id)
                            .is_some_and(|&tick| tick > frame.view.tick)
                        || Some(unit.id) == self.scout_id && effects.speed_pct > 0
                    {
                        return None;
                    }
                    let def = frame.definition(unit)?;
                    if !ability_matches(ability, def) {
                        return None;
                    }
                    let available = *contacts
                        .entry(unit.id)
                        .or_insert_with(|| abilities_available(frame, unit, def, &previous));
                    (wants & available != 0).then_some(unit.id)
                })
                .collect();
            if !ready.is_empty()
                && budget.issue(
                    SimCommand::UseAbility {
                        player_id: frame.view.player_id,
                        queued: None,
                        entity_ids: ready.clone(),
                        ability_id: ability.id.clone(),
                    },
                    None,
                )
            {
                for id in ready {
                    self.next_ability
                        .insert(id, frame.view.tick + ability.cooldown_ticks as u32);
                }
            }
        }
    }
}

pub(super) fn ability_matches(ability: &AbilityDef, def: &EntityDef) -> bool {
    ability.applies_to_def_ids.contains(&def.id)
        || ability.applies_to_tags.iter().any(|tag| has_tag(def, tag))
}

fn abilities_available(
    frame: &TacticalFrame<'_>,
    unit: &VisibleEntityView,
    def: &EntityDef,
    previous: &BTreeSet<u32>,
) -> u8 {
    let range = primary_weapon(def).map_or(0, |w| w.max_range_milli);
    let hull = def.footprint.radius_milli.unwrap_or(300);
    let raid = has_tag(def, "cavalry") && frame.profile.is_some_and(|p| p.raid_harass_weight >= 70);
    let known = frame.rules.micro_depth == 1;
    let radius = hull + frame.ranges.footprint + range.max((frame.ranges.reach + 300).max(7000));
    let mut possible = 0;
    frame.enemies.any(&position(unit), radius, |enemy| {
        if known && !previous.contains(&enemy.id) {
            return false;
        }
        let Some(mark) = frame.enemy_definition(enemy) else {
            return false;
        };
        if raid
            && mark.kind == EntityKind::Building
            && (mark.combat.is_some() || has_tag(mark, "wall"))
        {
            return false;
        }
        let edge = hull + footprint_radius(mark);
        let distance = distance_sq(unit, enemy);
        if primary_weapon(mark).is_some_and(|threat| {
            distance <= square(edge + (threat.max_range_milli + 300).max(1700))
        }) {
            possible |= ARMOR;
        }
        if range != 0 && distance <= square(edge + range) {
            possible |= VOLLEY;
        }
        if mark.kind == EntityKind::Unit
            && i64::from(unit.hp) * 4 >= i64::from(unit.max_hp)
            && distance <= square(edge + 7000)
            && (distance > square(edge + range) || unit.action == EntityActionState::Attacking)
        {
            possible |= RUSH;
        }
        possible == ARMOR | VOLLEY | RUSH
    });
    possible
}
