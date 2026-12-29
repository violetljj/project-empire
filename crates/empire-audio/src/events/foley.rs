//! Correlate local weapon cycles and *observed* flight with damage. A shot vanishing
//! into fog is not a hit. No deadlines or targets are read from the simulation.
use std::collections::{BTreeMap, BTreeSet};

use empire_client_core::landings::Landings;
use empire_contracts::generated::ProjectileRenderStateKind as Kind;

use super::{EntityDef, EntityKind, EntityView, Signal, WorldView, definition};

#[derive(Default)]
pub(super) struct Contacts {
    melee: BTreeSet<u32>,
    rams: BTreeSet<u32>,
    landings: Landings,
}

impl Contacts {
    pub(super) fn observe(&mut self, before: &WorldView, now: &WorldView, shots: &mut Vec<Signal>) {
        let (Some(old), Some(seat)) = (&before.player_view, &now.player_view) else {
            return;
        };
        if old.player_id != seat.player_id || now.tick <= before.tick {
            return;
        }
        let heard = reports(before, now, shots);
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
                    if tag("siege") {
                        if now.tick - before.tick == 1 {
                            self.rams.insert(target);
                        }
                    } else {
                        self.melee.insert(target);
                    }
                }
            } else if tag("ranged") && !heard.contains(&actor.id) {
                // Fallback for an own release with no public missile. When
                // witnessed, wait for its first movement, not a second shot.
                let id = if hand_cast(def) {
                    "weapon.cast"
                } else if tag("gunpowder") && tag("siege") {
                    "weapon.cannon"
                } else if tag("archer") && !tag("gunpowder") {
                    "weapon.bow"
                } else {
                    continue;
                };
                shots.push(Signal::world(id, actor.id, actor.x, actor.y));
            }
        }

        self.landings = Landings::observed(before, now, |_| true);
    }

    pub(super) fn damage(&mut self, view: &WorldView, actor: &EntityView) -> Option<&'static str> {
        let def = definition(view, actor.id)?;
        let building = def.kind == EntityKind::Building;
        let tag = |s| def.tags.iter().any(|t| t == s);
        let hull = tag("ship");
        let timber = hull || tag("siege");
        let armed = def.kind == EntityKind::Unit && tag("military") && !tag("villager");
        // No guessed enemy reload or hammering loop. A ram must actually
        // reset its stroke *and* the observed structure must lose health.
        if building && self.rams.remove(&actor.id) {
            return Some("impact.ram");
        }
        if (armed || building || hull)
            && let Some(p) = self.landings.take(actor, building || timber)
        {
            return Some(match p.kind {
                Kind::Boulder | Kind::Cannonball if hull => "impact.gunwale",
                Kind::Boulder | Kind::Cannonball if timber => "impact.beam",
                Kind::Boulder | Kind::Cannonball => "impact.stone",
                Kind::FireStream => "impact.scorch",
                Kind::Axe | Kind::Spear => "impact.blade",
                Kind::Arrow | Kind::Bolt => "impact.arrow",
            });
        }
        if armed && (tag("infantry") || tag("cavalry")) && self.melee.contains(&actor.id) {
            return Some("impact.blade");
        }
        (def.kind == EntityKind::Unit).then_some(if timber { "impact.beam" } else { "unit.hit" })
    }
}

// The base pack carries a hand-thrown javelin in the generic arrow
// channel. Use the issued weapon, not the archer armour class or unit ID.
// A mixed battery is ambiguous, so never override its observed ammunition.
fn hand_cast(def: &EntityDef) -> bool {
    def.tags
        .iter()
        .any(|t| matches!(t.as_str(), "throws_spear" | "throws_axe"))
        || def
            .combat
            .as_ref()
            .is_some_and(|battery| matches!(battery.weapons.as_slice(), [w] if w.id == "javelin"))
}

// A launched missile has no kind in the seat's view until it moves. Wait
// that one step. At a fog boundary there is no launch, and three arrows
// sharing a release still produce only one bowstring. No target lookup.
fn reports(before: &WorldView, now: &WorldView, shots: &mut Vec<Signal>) -> BTreeSet<u32> {
    let mut observed = BTreeSet::new();
    if now.tick - before.tick > 4 || now.launches.is_empty() {
        return observed;
    }
    let mut pending = BTreeMap::new();
    for l in &now.launches {
        if (before.tick..=now.tick).contains(&l.tick) {
            observed.insert(l.source);
            if l.tick < now.tick {
                pending.insert(l.shot, l);
            }
        }
    }
    if pending.is_empty() {
        return observed;
    }
    let mut played = BTreeSet::new();
    for shot in &now.projectiles {
        let Some(&launch) = pending.get(&shot.id) else {
            continue;
        };
        if !played.insert((launch.source, launch.tick)) {
            continue;
        }
        let Some(def) = definition(now, launch.source) else {
            continue;
        };
        let has = |tag: &str| def.tags.iter().any(|t| t == tag);
        let cue = match shot.kind {
            Kind::FireStream => "weapon.siphon",
            Kind::Cannonball if has("ship") || has("siege") || def.kind == EntityKind::Building => {
                "weapon.cannon"
            }
            Kind::Cannonball if has("gunpowder") => "weapon.handgonne",
            Kind::Boulder | Kind::Bolt | Kind::Arrow if has("siege") => "weapon.torsion",
            Kind::Spear | Kind::Axe => "weapon.cast",
            Kind::Arrow if hand_cast(def) => "weapon.cast",
            Kind::Arrow | Kind::Bolt => "weapon.bow",
            _ => continue,
        };
        let [x, y, _] = launch.origin;
        shots.push(Signal::world(cue, launch.source, x, y));
    }
    observed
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
