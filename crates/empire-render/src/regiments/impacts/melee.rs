//! Combat reports do not expose an unseen attacker. Pair a *local* weapon
//! reset with a contemporaneous HP drop on its visible, adjacent target.
//! Anything ambiguous keeps the defender's neutral guard recoil.
use super::{EntityView, Frame, WorldView};
use bevy::prelude::*;
use std::collections::HashMap;

fn seen(view: &WorldView, id: u32) -> Option<&EntityView> {
    let i = view.entities.binary_search_by_key(&id, |e| e.id).ok()?;
    let unit = &view.entities[i];
    view.player_view
        .as_deref()?
        .is_visible(unit.x.div_euclid(1000), unit.y.div_euclid(1000))
        .then_some(unit)
}

fn impulse(source: &EntityView, target: &EntityView, reach: i32) -> Option<Vec2> {
    let from = Vec2::new(source.x as f32, source.y as f32);
    let to = Vec2::new(target.x as f32, target.y as f32);
    let d = to - from;
    let range = reach as f32 + source.radius_milli as f32 + target.radius_milli as f32;
    if d.length() > range.min(3000.) {
        return None;
    }
    d.try_normalize()
}

#[derive(Default)]
pub(super) struct Contacts(HashMap<u32, Vec2>);

impl Contacts {
    pub(super) fn clear(&mut self) {
        self.0.clear();
    }

    pub(super) fn observe(&mut self, frame: &Frame, before: &WorldView) {
        let view = frame.view;
        if view.observing || view.tick.checked_sub(before.tick) != Some(1) {
            return;
        }
        let (Some(player), Some(prior)) =
            (view.player_view.as_deref(), before.player_view.as_deref())
        else {
            return;
        };
        if player.player_id != prior.player_id {
            return;
        }
        for unit in &player.own_entities {
            let Some(target_id) = unit.target_entity_id else {
                continue;
            };
            if unit.attack_cooldown_ticks <= 0 {
                continue;
            }
            let Ok(i) = prior.own_entities.binary_search_by_key(&unit.id, |u| u.id) else {
                continue;
            };
            let previous = &prior.own_entities[i];
            if previous.attack_cooldown_ticks >= unit.attack_cooldown_ticks
                || previous.target_entity_id != Some(target_id)
            {
                continue;
            }
            let Some(loadout) = player
                .resolved_defs
                .get(unit.def_id.as_str())
                .and_then(|def| def.combat.as_ref())
            else {
                continue;
            };
            let [weapon] = loadout.weapons.as_slice() else {
                continue;
            };
            if weapon.projectile_speed_milli_per_tick > 0 || weapon.splash_radius_milli > 0 {
                continue;
            }
            let (Some(source), Some(old), Some(target)) = (
                seen(view, unit.id),
                seen(before, target_id),
                seen(view, target_id),
            ) else {
                continue;
            };
            if target.hp_permille < old.hp_permille
                && let Some(push) = impulse(source, target, weapon.max_range_milli)
            {
                *self.0.entry(target.id).or_default() += push;
            }
        }
    }

    pub(super) fn push(&self, id: u32) -> Option<Vec2> {
        let push = *self.0.get(&id)?;
        // Simultaneous strikes on opposite flanks cancel one another.
        if push.length_squared() < 0.20 {
            None
        } else {
            push.try_normalize()
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn no_ranged_guess_and_no_preferred_flank_when_surrounded() {
        let target = EntityView::default();
        let source = EntityView { x: -800, ..target };
        assert_eq!(impulse(&source, &target, 800), Some(Vec2::X));
        assert_eq!(impulse(&source, &target, 700), None);
        assert_eq!(impulse(&target, &target, 1000), None);
        let mut contacts = Contacts::default();
        contacts.0.insert(9, Vec2::X + Vec2::NEG_X);
        assert_eq!(contacts.push(9), None);
    }
}
