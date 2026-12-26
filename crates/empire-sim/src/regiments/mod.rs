//! Desktop regiments preserve their identity when their standard bearer's entity dies.
pub(crate) mod battle;
pub(crate) mod cohesion;
pub mod config;
mod contact;
pub mod forecast;
#[cfg(test)]
mod membership;
mod orders;
mod outlets;
pub(crate) use outlets::{ROOM as OUTLET_ROOM, prefer_room_by};
#[cfg(test)]
mod tests;
mod training;
mod view;

use crate::{
    content::ContentRegistry,
    engine::{EngineError, Entity, Phase, TickSystem, World},
    math::StateHasher,
};
pub use cohesion::Withdrawal;
pub use config::RegimentRules;
pub(crate) use contact::{clear_order_contact, shared_target};
use empire_contracts::generated::{
    CombatStance, EntityActionState as Action, FormationType, RegimentArchetype, RegimentState,
    Vec2i,
};
pub use orders::expand_orders;
use std::{
    collections::{BTreeMap, BTreeSet},
    sync::Arc,
};
pub use training::{
    RefillBlock, ReinforcementHint, regiment_cost, spawn_trained, training_cost,
    training_population,
};
pub(crate) use training::{refill_site, reinforce_price, spawn as spawn_recruits, spawn_tiles};

pub struct Regiments {
    pub rules: Arc<RegimentRules>,
    pub(crate) groups: crate::engine::ByEntity<Regiment>,
    pub(crate) membership: crate::engine::ByEntity<u32>,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
pub(crate) struct Regiment {
    pub id: u32,
    pub owner: i32,
    pub def_id: String,
    pub archetype: RegimentArchetype,
    pub members: Vec<u32>,
    pub size: i32,
    pub formation: FormationType,
    pub stance: CombatStance,
    pub state: RegimentState,
    pub blocked_until: u32,
    #[serde(default, skip_serializing_if = "cohesion::Cohesion::clear")]
    cohesion: cohesion::Cohesion,
    #[serde(default)]
    refill_after_refit: u32,
    contact: Option<u32>,
}

#[derive(serde::Deserialize, serde::Serialize)]
pub(crate) struct SavedRegiments {
    groups: BTreeMap<u32, Regiment>,
    membership: BTreeMap<u32, u32>,
}

impl Regiments {
    pub(crate) fn save(&self) -> SavedRegiments {
        SavedRegiments {
            groups: self.groups.save(),
            membership: self.membership.save(),
        }
    }

    pub(crate) fn restore(&mut self, state: SavedRegiments) {
        self.groups = crate::engine::ByEntity::from_map(state.groups);
        self.membership = crate::engine::ByEntity::from_map(state.membership);
    }
}

fn living(e: &Entity) -> bool {
    e.hp > 0 && e.action != Action::Dead
}

impl Regiment {
    fn refit_pending(&self, tick: u32) -> bool {
        self.refill_after_refit > tick
    }

    pub(crate) fn living<'a>(&'a self, w: &'a World) -> impl Iterator<Item = &'a Entity> {
        self.members
            .iter()
            .filter_map(|&id| w.entities.get(id))
            .filter(move |e| living(e) && e.owner_id == self.owner && e.def_id == self.def_id)
    }
    pub fn center(&self, w: &World) -> Option<Vec2i> {
        center(self.living(w))
    }
}

fn center<'a>(units: impl Iterator<Item = &'a Entity>) -> Option<Vec2i> {
    let (x, y, n) = units.fold((0_i64, 0_i64, 0_i64), |(x, y, n), e| {
        (x + i64::from(e.x), y + i64::from(e.y), n + 1)
    });
    (n > 0).then(|| Vec2i {
        x: (x / n) as i32,
        y: (y / n) as i32,
    })
}

impl Regiments {
    pub fn new(registry: &ContentRegistry) -> Result<Self, EngineError> {
        Ok(Self {
            rules: Arc::new(RegimentRules::from_registry(registry)?),
            groups: crate::engine::ByEntity::default(),
            membership: crate::engine::ByEntity::default(),
        })
    }
    pub fn id_for(&self, member: u32) -> Option<u32> {
        self.membership.get(&member).copied()
    }
    pub fn regiment_id(&self, member: u32) -> Option<i32> {
        self.id_for(member).map(|id| id as i32)
    }
    pub fn spacing_for(&self, members: &[u32]) -> Option<i32> {
        members
            .iter()
            .filter_map(|id| self.groups.get(self.membership.get(id)?))
            .map(|r| self.rules.profile(r.archetype).spacing_milli)
            .max()
    }
    fn register(&mut self, w: &mut World, owner: i32, def_id: &str, mut members: Vec<u32>) -> u32 {
        members.sort_unstable();
        let id = members[0];
        let def = w
            .definition(owner, def_id)
            .expect("registered unit definition");
        let blueprint = def.regiment.as_ref().expect("registered regiment");
        let (size, formation, archetype) = (
            blueprint.size,
            blueprint.formation,
            def.archetype.expect("registered archetype"),
        );
        let stance = w.entities.get(id).expect("registered leader").stance;
        for &member in &members {
            self.membership.insert(member, id);
            let e = w.entities.get_mut(member).expect("registered member");
            e.formation = formation;
            e.tactical_formation = Some(formation);
        }
        self.groups.insert(
            id,
            Regiment {
                id,
                owner,
                def_id: def_id.into(),
                archetype,
                members,
                size,
                formation,
                stance,
                state: RegimentState::Idle,
                blocked_until: 0,
                cohesion: cohesion::Cohesion::default(),
                refill_after_refit: 0,
                contact: None,
            },
        );
        id
    }
    pub(crate) fn refit_member(&mut self, member: u32, until: u32) {
        if let Some(group) = self
            .membership
            .get(&member)
            .and_then(|id| self.groups.get_mut(id))
        {
            group.refill_after_refit = group.refill_after_refit.max(until);
        }
    }
    fn refresh(&mut self, w: &World) {
        self.groups.retain(|_, group| {
            if group.refill_after_refit <= w.tick {
                group.refill_after_refit = 0;
            }
            group.members.retain(|member| {
                let keep = w.entities.get(*member).is_some_and(|e| {
                    living(e) && e.owner_id == group.owner && e.def_id == group.def_id
                });
                if !keep {
                    self.membership.remove(member);
                }
                keep
            });
            if let Some(first) = group.members.first().and_then(|&id| w.entities.get(id)) {
                group.formation = first.formation;
                group.stance = first.stance;
                if !group.cohesion.clear()
                    && let Some(rule) = &self.rules.cohesion
                {
                    group.recover(w, rule);
                }
                group.state = view::state(group, w, group.living(w));
                true
            } else {
                false
            }
        });
    }
    pub fn write_hash(&self, h: &mut StateHasher) {
        h.write_string("desktop_v1/regiments");
        h.write_int(self.groups.len() as i32);
        for (&id, r) in &self.groups {
            h.write_int(id as i32);
            h.write_int(r.owner);
            h.write_string(&r.def_id);
            h.write_int(r.archetype as i32);
            h.write_int(r.size);
            h.write_int(r.formation as i32);
            h.write_int(r.stance as i32);
            h.write_int(r.state as i32);
            h.write_int(r.blocked_until as i32);
            r.cohesion.write_hash(h);
            h.write_int(r.contact.map_or(-1, |id| id as i32));
            h.write_int(r.members.len() as i32);
            for &member in &r.members {
                h.write_int(member as i32);
            }
            if r.refill_after_refit > 0 {
                h.write_string("reinforcement-after-refit");
                h.write_int(r.refill_after_refit as i32);
            }
        }
    }
}

/// Map-authored troops use the same roster as troops trained during a match. Opening
/// rosters are rebuilt solely from the map and rules when a replay is opened.
pub fn register_opening(w: &mut World) {
    let Some(mut regiments) = w.regiments.take() else {
        return;
    };
    let mut pools = BTreeMap::<(i32, String), BTreeSet<u32>>::new();
    for e in w
        .entities
        .iter()
        .filter(|e| living(e) && w.players.contains_key(&e.owner_id))
    {
        let d = w.get_def_for_entity(e);
        if d.regiment.is_some() && d.archetype.is_some() && regiments.id_for(e.id).is_none() {
            pools
                .entry((e.owner_id, e.def_id.clone()))
                .or_default()
                .insert(e.id);
        }
    }
    for ((owner, def), mut pool) in pools {
        let size = w
            .definition(owner, &def)
            .and_then(|d| d.regiment.as_ref())
            .expect("opening regiment")
            .size
            .max(1) as usize;
        while let Some(lead) = pool.pop_first() {
            let first = w.entities.get(lead).expect("opening member");
            let mut near: Vec<_> = pool
                .iter()
                .map(|&id| {
                    let e = w.entities.get(id).expect("opening member");
                    (crate::math::dist_sq_big_int(first.x, first.y, e.x, e.y), id)
                })
                .collect();
            near.sort_unstable();
            let mut group = vec![lead];
            for (_, id) in near.into_iter().take(size - 1) {
                pool.remove(&id);
                group.push(id);
            }
            regiments.register(w, owner, &def, group);
        }
    }
    regiments.refresh(w);
    w.regiments = Some(regiments);
}

pub struct RegimentSystem;
impl TickSystem for RegimentSystem {
    fn save_state(&self) -> Option<crate::engine::SystemSave> {
        Some(crate::engine::SystemSave::regiments())
    }

    fn run(&mut self, phase: Phase, w: &mut World) {
        if phase != Phase::Regiments {
            return;
        }
        crate::mechanics::subvert::remember_honors(w);
        if let Some(mut r) = w.regiments.take() {
            r.observe_contacts(w);
            r.refresh(w);
            w.regiments = Some(r);
        }
    }
    fn command(&mut self, c: &empire_contracts::generated::SimCommand, w: &mut World) -> bool {
        command(w, c)
    }
}

pub fn command(w: &mut World, c: &empire_contracts::generated::SimCommand) -> bool {
    if let empire_contracts::generated::SimCommand::Reinforce {
        player_id,
        regiment_id,
        ..
    } = c
    {
        if let Some(mut regiments) = w.regiments.take() {
            let accepted = u32::try_from(*regiment_id)
                .ok()
                .is_some_and(|id| regiments.reinforce(w, *player_id, id));
            w.regiments = Some(regiments);
            if accepted {
                return true;
            }
        }
        w.events
            .push(empire_contracts::generated::SimEvent::CommandRejected {
                tick: w.tick,
                player_id: *player_id,
                reason: "Reinforcement unavailable".into(),
            });
        return true;
    }
    false
}
