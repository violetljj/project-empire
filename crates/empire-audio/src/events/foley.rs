//! Correlate local weapon cycles and *observed* flight with damage. A shot vanishing
//! into fog is not a hit. No deadlines or targets are read from the simulation.
use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::generated::ProjectileRenderStateKind as Kind;

use super::{EntityDef, EntityKind, EntityView, Signal, WorldView, definition, ground};

#[derive(Default)]
pub(super) struct Contacts {
    melee: BTreeSet<u32>,
    landings: BTreeMap<(i32, i32), Vec<Landing>>,
}

struct Landing {
    kind: Kind,
    owner: i32,
    at: bevy::math::Vec2,
}

impl Contacts {
    pub(super) fn observe(&mut self, before: &WorldView, now: &WorldView, shots: &mut Vec<Signal>) {
        let (Some(old), Some(seat)) = (&before.player_view, &now.player_view) else {
            return;
        };
        if old.player_id != seat.player_id || now.tick <= before.tick {
            return;
        }
        // Only our own attack cooldowns and targets are published. Compare the two
        // ID-sorted lists; a new selection, a new unit or an idle pose isn't a shot.
        let mut prior = old.own_entities.iter().peekable();
        for actor in &seat.own_entities {
            if actor.attack_cooldown_ticks <= 0 || actor.hp <= 0 || actor.garrisoned_in_id.is_some()
            {
                continue;
            }
            while prior.next_if(|a| a.id < actor.id).is_some() {}
            let Some(last) = prior.next_if(|a| a.id == actor.id) else {
                continue;
            };
            if actor.attack_cooldown_ticks <= last.attack_cooldown_ticks
                || last.def_id != actor.def_id
            {
                continue;
            }
            let Some(def) = seat.resolved_defs.get(&actor.def_id) else {
                continue;
            };
            let tag = |s| def.tags.iter().any(|t| t == s);
            if tag("melee") && tag("military") {
                if let Some(target) = actor.target_entity_id {
                    self.melee.insert(target);
                }
            } else if tag("ranged") {
                let id = if tag("gunpowder") && tag("siege") {
                    "weapon.cannon"
                } else if tag("archer") && !tag("gunpowder") {
                    "weapon.bow"
                } else {
                    continue;
                };
                shots.push(Signal::world(id, actor.id, actor.x, actor.y));
            }
        }

        // No extrapolation over a missing publication. A last visible velocity
        // gives us one tick of travel, not permission to follow projectiles into fog.
        if now.tick - before.tick != 1 || before.projectiles.is_empty() {
            return;
        }
        let flying: BTreeSet<_> = now.projectiles.iter().map(|p| p.id).collect();
        for p in &before.projectiles {
            if !matches!(p.kind, Kind::Arrow | Kind::Bolt | Kind::Boulder) || flying.contains(&p.id)
            {
                continue;
            }
            let (x, y) = (p.x + p.vx, p.y + p.vy);
            let tile = (x.div_euclid(1000), y.div_euclid(1000));
            if seat.is_visible(tile.0, tile.1) {
                self.landings.entry(tile).or_default().push(Landing {
                    kind: p.kind,
                    owner: p.owner_id,
                    at: ground(x, y),
                });
            }
        }
    }

    pub(super) fn damage(&mut self, view: &WorldView, actor: &EntityView) -> Option<&'static str> {
        let def = definition(view, actor.id)?;
        let building = def.kind == EntityKind::Building;
        let tag = |s| def.tags.iter().any(|t| t == s);
        let armed = def.kind == EntityKind::Unit && tag("military") && !tag("villager");
        if (armed || building) && !self.landings.is_empty() {
            let tile = (actor.x.div_euclid(1000), actor.y.div_euclid(1000));
            let at = ground(actor.x, actor.y);
            // Multiple units can share a tile. One spent arrow can explain only one sound.
            for x in tile.0 - 1..=tile.0 + 1 {
                for y in tile.1 - 1..=tile.1 + 1 {
                    let Some(group) = self.landings.get_mut(&(x, y)) else {
                        continue;
                    };
                    if let Some(i) = group.iter().position(|p| {
                        p.owner != actor.owner_id
                            && (building || p.kind != Kind::Boulder)
                            && p.at.distance_squared(at) <= 0.55 * 0.55
                    }) {
                        return Some(if group.swap_remove(i).kind == Kind::Boulder {
                            "impact.stone"
                        } else {
                            "impact.arrow"
                        });
                    }
                }
            }
        }
        if armed && (tag("infantry") || tag("cavalry")) && self.melee.contains(&actor.id) {
            return Some("impact.blade");
        }
        (def.kind == EntityKind::Unit).then_some("unit.hit")
    }
}

pub(super) fn completion(def: Option<&EntityDef>) -> &'static str {
    if def
        .and_then(|d| d.cost.as_ref())
        .is_some_and(|c| c.stone > 0)
    {
        "building.masonry"
    } else {
        "building.complete"
    }
}
