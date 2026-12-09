//! Gold buys a specific, visible military or diplomatic opportunity, never a budget reservation.
mod targets;
#[cfg(test)]
mod tests;
use crate::{
    engine::{Entity, World},
    math::StateHasher,
};
use empire_contracts::generated::{
    CivMechanics, DesktopHudSubvert, DiplomaticStance, EntityActionState, SimEvent, SubvertMode,
};
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet};
pub(crate) use targets::remember_honors;

#[derive(Clone, Default, Serialize, Deserialize)]
struct Totals {
    uses: i32,
    defections: i32,
    truces: i32,
}
#[derive(Clone, Default, Serialize, Deserialize)]
pub(super) struct State {
    hired: BTreeSet<u32>,
    honored: BTreeSet<u32>,
    truces: BTreeMap<u32, (i32, u32)>,
    totals: BTreeMap<i32, Totals>,
}

impl State {
    pub(super) fn honor(&mut self, standard: u32) {
        self.honored.insert(standard);
    }
    pub(super) fn write_hash(&self, h: &mut StateHasher) {
        if self.hired.is_empty()
            && self.honored.is_empty()
            && self.truces.is_empty()
            && self.totals.is_empty()
        {
            return;
        }
        h.write_string("subversion-v1");
        for ids in [&self.hired, &self.honored] {
            h.write_int(ids.len() as i32);
            for &id in ids {
                h.write_int(id as i32);
            }
        }
        h.write_int(self.truces.len() as i32);
        for (&id, &(owner, end)) in &self.truces {
            h.write_int(id as i32);
            h.write_int(owner);
            h.write_int(end as i32);
        }
        h.write_int(self.totals.len() as i32);
        for (&owner, t) in &self.totals {
            h.write_int(owner);
            h.write_int(t.uses);
            h.write_int(t.defections);
            h.write_int(t.truces);
        }
    }
}

fn enabled(w: &World) -> bool {
    w.mechanics
        .as_ref()
        .is_some_and(|m| m.seats.values().any(|s| s.mechanics.subvert.is_some()))
}
pub(super) fn validate(m: &CivMechanics) -> Result<(), &'static str> {
    if m.subvert.as_ref().is_some_and(|r| {
        r.base_gold <= 0
            || r.gold_per_unit < 0
            || r.value_bps < 0
            || r.diplomatic_gold <= 0
            || r.truce_ticks <= 0
            || r.neutral_building_tags.is_empty()
            || r.mercenary_tags.is_empty()
    }) {
        return Err("invalid subversion targets, price or truce");
    }
    Ok(())
}
pub(crate) fn record_hires(w: &mut World, ids: &[u32]) {
    if enabled(w) {
        w.mechanics
            .as_mut()
            .expect("subversion rules")
            .subversion
            .hired
            .extend(ids);
    }
}
pub(super) fn step(w: &mut World) {
    if let Some(m) = &mut w.mechanics {
        m.subversion
            .truces
            .retain(|id, (_, end)| w.tick < *end && w.entities.get(*id).is_some_and(|e| e.hp > 0));
        if w.tick.is_multiple_of(20) {
            m.subversion
                .hired
                .retain(|id| w.entities.get(*id).is_some_and(|e| e.hp > 0));
        }
    }
}
fn truce(w: &World, id: u32) -> Option<i32> {
    let &(buyer, until) = w.mechanics.as_ref()?.subversion.truces.get(&id)?;
    (w.tick < until).then_some(buyer)
}
pub(crate) fn pacified(w: &World, id: u32) -> bool {
    truce(w, id).is_some()
}
pub(crate) fn prevents_hit(w: &World, source: Option<u32>, attacker: i32, target: u32) -> bool {
    source.is_some_and(|id| pacified(w, id))
        || truce(w, target)
            .is_some_and(|buyer| buyer == attacker || w.mutually_allied(buyer, attacker))
}
pub(super) fn hud(w: &World, owner: i32) -> Option<DesktopHudSubvert> {
    let r = super::rules(w, owner)?.mechanics.subvert.as_ref()?;
    let t = w.mechanics.as_ref()?.subversion.totals.get(&owner);
    Some(DesktopHudSubvert {
        quotes: targets::quotes(w, owner, r),
        uses: t.map_or(0, |t| t.uses),
        defections: t.map_or(0, |t| t.defections),
        truces: t.map_or(0, |t| t.truces),
    })
}
fn halt(e: &mut Entity) {
    e.cancel_march();
    e.replace_waypoints(Vec::new());
    e.command_queue.clear();
    e.action = EntityActionState::Idle;
    e.attack_move_target = None;
    e.attack_ground_target = None;
    e.target_entity_id = None;
    e.explicit_attack_target_id = None;
    e.convert_target_id = None;
    e.convert_progress_ticks = 0;
    e.saved_job = None;
    e.previous_velocity = None;
}

fn execute(
    w: &mut World,
    buyer: i32,
    mode: SubvertMode,
    id: Option<u32>,
    target: Option<i32>,
    patron: Option<i32>,
) -> Result<(), &'static str> {
    use SubvertMode::*;
    let r = super::rules(w, buyer)
        .and_then(|s| s.mechanics.subvert.as_ref())
        .ok_or("subvert_unavailable")?;
    let duration = r.truce_ticks as u32;
    let cost = match mode {
        Truce | Defect | RecruitBuilding => {
            if target.is_some() || patron.is_some() {
                return Err("invalid_subvert_target");
            }
            let id = id.ok_or("invalid_subvert_target")?;
            let t = targets::target(w, buyer, id, r)
                .filter(|t| match mode {
                    Truce => !t.building && w.entities.get(id).is_some_and(|e| e.owner_id >= 0),
                    Defect => t.defects,
                    RecruitBuilding => t.building,
                    _ => false,
                })
                .ok_or("invalid_subvert_target")?;
            if w.players[&buyer].resources.gold < t.cost {
                return Err("insufficient_resources");
            }
            if mode == Truce {
                let until = w.tick.saturating_add(duration);
                for soldier in t.members {
                    halt(w.entities.get_mut(soldier).expect("truce soldier"));
                    w.mechanics
                        .as_mut()
                        .expect("rules")
                        .subversion
                        .truces
                        .insert(soldier, (buyer, until));
                }
            } else {
                for soldier in t.members {
                    w.change_entity_owner(soldier, buyer);
                    let changed = w.entities.get(soldier).expect("transferred entity");
                    let (old_max, old_hp) = (changed.max_hp, changed.hp);
                    let new_max = w
                        .get_def_for_entity(changed)
                        .health
                        .as_ref()
                        .map_or(old_max, |h| h.max_hp);
                    let e = w.entities.get_mut(soldier).expect("transferred entity");
                    e.max_hp = new_max;
                    e.hp = (i64::from(old_hp) * i64::from(new_max) / i64::from(old_max.max(1)))
                        .clamp(1, i64::from(new_max)) as i32;
                    halt(e);
                    e.gather_target_id = None;
                    e.drop_off_target_id = None;
                    e.rally_target_entity_id = None;
                    e.trade_home_market_id = None;
                    e.trade_remote_market_id = None;
                    e.trade_leg = None;
                    e.trade_gold_carried = 0;
                    e.trade_cargo_resource = None;
                }
                if let Some(group) = t
                    .regiment
                    .and_then(|id| w.regiments.as_mut()?.groups.get_mut(&id))
                {
                    group.owner = buyer;
                }
                w.recompute_populations();
            }
            t.cost
        }
        BuyAlly | FreeVassal => {
            if id.is_some() {
                return Err("invalid_subvert_target");
            }
            let price = targets::diplomacy(w, buyer, r)
                .into_iter()
                .find(|q| {
                    q.mode == mode && q.target_player_id == target && q.patron_player_id == patron
                })
                .ok_or("invalid_subvert_diplomacy")?
                .gold_cost;
            if w.players[&buyer].resources.gold < price {
                return Err("insufficient_resources");
            }
            let (target, patron) = (target.expect("quoted seat"), patron.expect("quoted patron"));
            if mode == FreeVassal {
                crate::rules::release_vassal(w, target, patron, DiplomaticStance::Enemy);
            } else {
                crate::rules::set_realm_stance(
                    w,
                    target,
                    patron,
                    DiplomaticStance::Neutral,
                    true,
                    0,
                );
                crate::rules::set_realm_stance(w, buyer, target, DiplomaticStance::Ally, true, 0);
            }
            price
        }
    };
    w.players
        .get_mut(&buyer)
        .expect("subversion buyer")
        .resources
        .gold -= cost;
    let t = w
        .mechanics
        .as_mut()
        .expect("rules")
        .subversion
        .totals
        .entry(buyer)
        .or_default();
    t.uses = t.uses.saturating_add(1);
    if mode == Defect {
        t.defections = t.defections.saturating_add(1);
    }
    if mode == Truce {
        t.truces = t.truces.saturating_add(1);
    }
    Ok(())
}

pub(super) fn order(
    w: &mut World,
    buyer: i32,
    mode: SubvertMode,
    id: Option<u32>,
    target: Option<i32>,
    patron: Option<i32>,
) {
    if let Err(reason) = execute(w, buyer, mode, id, target, patron) {
        w.events.push(SimEvent::CommandRejected {
            tick: w.tick,
            player_id: buyer,
            reason: reason.into(),
        });
    }
}
