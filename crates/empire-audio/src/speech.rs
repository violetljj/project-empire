//! Short local barks, never simulation events. The UI click is immediate; speech is expendable.
use std::collections::BTreeMap;

use empire_client_core::{OrderEcho, OrderEchoKind};
use empire_contracts::generated::{EntityDef, EntityKind, ResourceType, SIM_TPS};
use empire_host::runner::WorldView;

use crate::events::{Signal, definition};

#[derive(Clone, Copy, Eq, Ord, PartialEq, PartialOrd)]
enum Role {
    Artisan,
    Farmer,
    Foot,
    Horse,
    Bow,
    Siege,
    Ship,
}

fn role(def: &EntityDef, id: u32) -> Option<Role> {
    let tag = |name| def.tags.iter().any(|t| t == name);
    if def.kind != EntityKind::Unit {
        return None;
    }
    if tag("villager") {
        // Cast a consistent voice per resident, including after the player changes jobs.
        return Some(if id.is_multiple_of(2) {
            Role::Artisan
        } else {
            Role::Farmer
        });
    }
    if tag("ship") {
        return Some(Role::Ship);
    }
    if !tag("military") || tag("demolisher") {
        return None;
    }
    if tag("cavalry") || tag("camel") || tag("mounted") {
        Some(Role::Horse)
    } else if tag("siege") {
        (!tag("gunpowder")).then_some(Role::Siege)
    } else if tag("archer") && !tag("gunpowder") {
        Some(Role::Bow)
    } else {
        Some(Role::Foot)
    }
}

pub(crate) fn reply(
    view: &WorldView,
    ids: &[u32],
    order: Option<&OrderEcho>,
) -> Option<&'static str> {
    let seat = view.player_view.as_deref()?;
    if view.observing || seat.defeated || seat.match_ended || view.outcome.is_some() {
        return None;
    }
    // Count only live units of the local seat, never the order's target.
    let mut counts = BTreeMap::new();
    for id in ids {
        let Ok(i) = seat.own_entities.binary_search_by_key(id, |a| a.id) else {
            continue;
        };
        let a = &seat.own_entities[i];
        if a.hp <= 0 || a.garrisoned_in_id.is_some() {
            continue;
        }
        let Some(def) = seat.resolved_defs.get(&a.def_id) else {
            continue;
        };
        if let Some(role) = role(def, *id) {
            *counts.entry(role).or_insert(0usize) += 1;
        }
    }
    let (speaker, _) = counts.into_iter().max_by_key(|&(_, count)| count)?;
    use OrderEchoKind::*;
    use Role::*;
    Some(match (speaker, order.map(|o| o.kind)) {
        (Artisan, None) => "say.select.artisan",
        (Farmer, None) => "say.select.farmer",
        (Foot, None) => "say.select.foot",
        (Horse, None) => "say.select.horse",
        (Bow, None) => "say.select.bow",
        (Siege, None) => "say.select.siege",
        (Artisan, Some(Build)) => "say.build.artisan",
        (Farmer, Some(Build)) => "say.build.farmer",
        (Farmer, Some(Gather))
            if order
                .and_then(|o| o.target)
                .and_then(|id| definition(view, id))
                .and_then(|d| d.resource_node.as_ref())
                .is_some_and(|node| node.resource_type == ResourceType::Wood) =>
        {
            "say.chop.farmer"
        }
        (Artisan, Some(Move | Gather)) => "say.work.artisan",
        (Farmer, Some(Move | Gather)) => "say.work.farmer",
        (Foot, Some(Move)) => "say.move.foot",
        (Horse, Some(Move)) => "say.move.horse",
        (Bow, Some(Move)) => "say.move.bow",
        (Siege, Some(Move)) => "say.move.siege",
        (Ship, Some(Move)) => "say.move.ship",
        (Foot, Some(Attack)) if order?.target.is_none() => "say.advance.foot",
        (Foot, Some(Attack)) => "say.attack.foot",
        (Horse, Some(Attack)) => "say.attack.horse",
        (Bow, Some(Attack)) => "say.attack.bow",
        (Siege, Some(Attack)) => "say.attack.siege",
        (Foot, Some(Patrol)) => "say.patrol.foot",
        (Horse, Some(Patrol)) => "say.patrol.horse",
        _ => return None,
    })
}

// Published countdowns are remaining sim ticks. Only call the most urgent rival.
fn deadline(view: &WorldView) -> Option<&'static str> {
    let seat = view.player_view.as_deref()?;
    seat.hegemony_countdowns
        .iter()
        .filter(|c| c.player_id != seat.player_id && !seat.allied_player_ids.contains(&c.player_id))
        .flat_map(|c| {
            [
                (c.economy, "say.warn.trade"),
                (c.diplomacy, "say.warn.diplomacy"),
            ]
        })
        .filter_map(|(ticks, name)| Some((ticks?, name)))
        .filter(|&(remaining, _)| (1..=30 * SIM_TPS as i32).contains(&remaining))
        .min()
        .map(|(_, name)| name)
}

fn raid(view: &WorldView, shots: &[Signal]) -> Option<&'static str> {
    // The same sample must contain both a local attack notice and witnessed HP loss.
    if !shots.iter().any(|s| s.id == "alert.under_attack") {
        return None;
    }
    let seat = view.player_view.as_deref()?;
    for hit in shots.iter().filter(|s| s.id == "unit.hit") {
        if seat
            .own_entities
            .binary_search_by_key(&hit.source, |a| a.id)
            .is_err()
        {
            continue;
        }
        if let Some(def) = definition(view, hit.source)
            && def.tags.iter().any(|t| t == "villager")
        {
            return Some("say.warn.workers");
        }
    }
    None
}

#[derive(Default)]
pub(crate) struct Speech {
    next_reply: f64,
    next_selection: f64,
    next_raid: f64,
    announced: Option<&'static str>,
    quiet_until: f64,
    last_input: Option<f64>,
    last_line: Option<(&'static str, f64)>,
}

impl Speech {
    /// Never replay stale clicks. The only warning allowed to wait for the floor is a
    /// public victory clock, and we re-check that it is still live before speaking.
    pub(crate) fn choose(
        &mut self,
        view: &WorldView,
        shots: &[Signal],
        input: Option<&'static str>,
        now: f64,
    ) -> Option<&'static str> {
        let seat = view.player_view.as_deref()?;
        if view.observing || seat.defeated || seat.match_ended || view.outcome.is_some() {
            return None;
        }
        if shots.iter().any(|s| s.id == "age.up") {
            self.quiet_until = now + 2.;
        }
        // Count even the clicks we drop while a previous line is playing.
        // Holding a high order rate earns a light confirmation, never a queue of barks.
        let rapid = input.is_some() && self.last_input.replace(now).is_some_and(|t| now - t < 1.15);
        if shots.iter().any(|s| s.id == "ui.reject") {
            self.next_reply = self.next_reply.max(now + 0.8);
        }
        let imminent = deadline(view);
        if imminent.is_none() {
            self.announced = None;
        }
        if now < self.quiet_until {
            return None;
        }
        let name = if imminent.is_some() && imminent != self.announced {
            self.announced = imminent;
            imminent?
        } else if now >= self.next_raid
            && let Some(warning) = raid(view, shots)
        {
            self.next_raid = now + 24.;
            warning
        } else {
            let line = input?;
            if rapid
                || self
                    .last_line
                    .is_some_and(|(said, at)| said == line && now - at < 6.)
                || now < self.next_reply
                || (line.starts_with("say.select.") && now < self.next_selection)
            {
                return None;
            }
            self.last_line = Some((line, now));
            line
        };
        let urgent = name.starts_with("say.warn.");
        self.quiet_until = now + if urgent { 2.8 } else { 1.55 };
        self.next_reply = now + if urgent { 4. } else { 2.4 };
        self.next_selection = now + 5.;
        Some(name)
    }
}

#[cfg(test)]
mod tests;
