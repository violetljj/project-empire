use std::collections::{BTreeMap, BTreeSet};

use crate::{engine::World, math::StateHasher};
use empire_contracts::generated::{
    AdvancingAge, AgeId, AgeProgressSource, DesktopHudPatents, ProductionQueueItemView,
    ProductionQueueItemViewKind,
};

#[derive(Clone, Default, serde::Serialize, serde::Deserialize)]
struct Account {
    earned: i32,
    balance: i32,
    credited: BTreeSet<String>,
}

#[derive(Clone, Default, serde::Serialize, serde::Deserialize)]
pub(super) struct State(BTreeMap<i32, Account>);

pub(crate) fn complete(w: &mut World, owner: i32, tech: &str) {
    let Some(rule) = super::rules(w, owner).and_then(|s| s.mechanics.patent.as_ref()) else {
        return;
    };
    let (base, bonus) = (rule.points_per_tech, rule.bonus_per_prior_tech);
    let a = w
        .mechanics
        .as_mut()
        .expect("patent rules")
        .patent
        .0
        .entry(owner)
        .or_default();
    let points = base.saturating_add(bonus.saturating_mul(a.credited.len() as i32));
    if a.credited.insert(tech.into()) {
        a.earned = a.earned.saturating_add(points);
        a.balance = a.balance.saturating_add(points);
    }
}

pub(crate) fn balance(w: &World, owner: i32) -> i32 {
    w.mechanics
        .as_ref()
        .and_then(|m| m.patent.0.get(&owner))
        .map_or(0, |a| a.balance)
}

fn price(w: &World, owner: i32, age: AdvancingAge) -> i32 {
    super::rules(w, owner)
        .and_then(|s| s.mechanics.age_progress.as_ref())
        .and_then(|r| r.transitions.iter().find(|s| s.target_age == age))
        .filter(|s| {
            s.sources
                .iter()
                .any(|e| e.kind == AgeProgressSource::Patent)
        })
        .map_or(0, |s| s.threshold)
}

pub(crate) fn pay_age(w: &mut World, owner: i32, target: AgeId) -> bool {
    let stage = match target {
        AgeId::Feudal => AdvancingAge::Feudal,
        AgeId::Castle => AdvancingAge::Castle,
        AgeId::Imperial => AdvancingAge::Imperial,
        AgeId::Dark => return true,
    };
    let amount = price(w, owner, stage);
    if amount == 0 {
        return true;
    }
    let Some(a) = w
        .mechanics
        .as_mut()
        .and_then(|m| m.patent.0.get_mut(&owner))
        .filter(|a| a.balance >= amount)
    else {
        return false;
    };
    a.balance -= amount;
    true
}

pub(crate) fn refund_age(w: &mut World, owner: i32, item: &ProductionQueueItemView) {
    if item.kind != ProductionQueueItemViewKind::Age {
        return;
    }
    let stage = match item.id.as_str() {
        "feudal" => AdvancingAge::Feudal,
        "castle" => AdvancingAge::Castle,
        "imperial" => AdvancingAge::Imperial,
        _ => return,
    };
    let amount = price(w, owner, stage);
    if amount > 0
        && let Some(a) = w
            .mechanics
            .as_mut()
            .and_then(|m| m.patent.0.get_mut(&owner))
    {
        a.balance = a.balance.saturating_add(amount);
    }
}

pub(super) fn hud(w: &World, owner: i32) -> Option<DesktopHudPatents> {
    super::rules(w, owner)?.mechanics.patent.as_ref()?;
    let a = w.mechanics.as_ref()?.patent.0.get(&owner);
    Some(DesktopHudPatents {
        earned: a.map_or(0, |a| a.earned),
        balance: balance(w, owner),
        researched: a.map_or(0, |a| a.credited.len() as i32),
    })
}

impl State {
    pub(super) fn write_hash(&self, h: &mut StateHasher) {
        if self.0.is_empty() {
            return;
        }
        h.write_string("patents");
        h.write_int(self.0.len() as i32);
        for (&o, a) in &self.0 {
            h.write_int(o);
            h.write_int(a.earned);
            h.write_int(a.balance);
            h.write_int(a.credited.len() as i32);
            for tech in &a.credited {
                h.write_string(tech);
            }
        }
    }
}
