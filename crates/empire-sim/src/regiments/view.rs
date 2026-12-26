use super::{Regiment, Regiments, center};
use crate::engine::{Entity, World};
use empire_contracts::generated::{
    CombatStance, EntityActionState as Action, RegimentArchetype, RegimentState, RegimentView,
};
use std::collections::{BTreeMap, BTreeSet};

pub(super) fn state<'a>(
    r: &Regiment,
    w: &World,
    members: impl Iterator<Item = &'a Entity>,
) -> RegimentState {
    let mut moving = false;
    let mut engaging = false;
    let mut charging = false;
    let mut braced = false;
    for e in members {
        engaging |= e.action == Action::Attacking
            || e.target_entity_id.is_some() && e.explicit_attack_target_id.is_some();
        moving |= e.action == Action::Moving;
        charging |= e.action == Action::Moving
            && (e.charge_ready || e.charge_dist_milli > 0)
            && (e.attack_move_target.is_some() || e.target_entity_id.is_some());
        braced |= e.bracing;
    }
    if w.tick < r.blocked_until {
        RegimentState::ChargeBlocked
    } else if let Some(state) = r.cohesion.state(r.size) {
        state
    } else if charging
        && matches!(
            r.archetype,
            RegimentArchetype::LightCavalry | RegimentArchetype::HeavyCavalry
        )
    {
        RegimentState::Charging
    } else if r.archetype == RegimentArchetype::Spear
        && !moving
        && (braced
            || matches!(
                r.stance,
                CombatStance::Defensive | CombatStance::StandGround
            ))
    {
        RegimentState::Braced
    } else if engaging {
        RegimentState::Engaged
    } else if moving {
        RegimentState::Moving
    } else {
        RegimentState::Idle
    }
}

impl Regiments {
    /// One pass over living members. A rider in a transport is absent from
    /// the map view but does not create a recruitable vacancy. Neither this
    /// nor the stock check probes hidden units or the actual spawn tiles.
    pub(crate) fn views_for(
        &self,
        w: &World,
        owner: i32,
        visible: impl Fn(u32) -> bool,
        mut troops: Vec<RegimentView>,
    ) -> (Vec<RegimentView>, BTreeSet<i32>) {
        use crate::mechanics::{chain, herd};
        let mut holds = BTreeSet::new();
        let mut herds = BTreeMap::new();
        let mut supplied = |g: &Regiment| {
            if chain::unit_cost(w, owner, &g.def_id) > chain::balance(w, owner) {
                return false;
            }
            // A seat may need mounts even when the base definition does not.
            if let Some(def) = w.definition(owner, &g.def_id)
                && let Some(cost) = herd::livestock_cost(w, owner, def)
                && cost.count > 0
            {
                let kind = cost.livestock_def_id.as_str();
                return *herds
                    .entry((kind, cost.count))
                    .or_insert_with(|| herd::can_reserve(w, owner, kind, cost.count as usize));
            }
            true
        };
        let mut seen = Vec::new();
        let mut count = 0;
        for group in self.groups.values() {
            if !group.members.iter().copied().any(&visible) {
                continue;
            }
            let mut detached = false;
            seen.clear();
            for e in group.living(w) {
                detached |= e.garrisoned_in_id.is_some();
                if visible(e.id) {
                    seen.push(e);
                }
            }
            let Some(first) = seen.first() else { continue };
            if group.owner == owner
                && (detached
                    || group.refit_pending(w.tick)
                    || seen.len() < group.size as usize && !supplied(group))
            {
                holds.insert(group.id as i32);
            }
            // The visible row at this position may represent a different
            // group than last time. Reuse buffers, never a previous sighting.
            let (mut def_id, mut members) =
                troops.get_mut(count).map_or_else(Default::default, |old| {
                    (
                        std::mem::take(&mut old.def_id),
                        std::mem::take(&mut old.members),
                    )
                });
            if def_id != group.def_id {
                def_id.clone_from(&group.def_id);
            }
            members.clear();
            members.extend(seen.iter().map(|e| e.id as i32));
            let row = RegimentView {
                id: group.id as i32,
                def_id,
                archetype: group.archetype,
                size: group.size,
                formation: first.formation,
                stance: first.stance,
                state: state(group, w, seen.iter().copied()),
                center: center(seen.iter().copied()).expect("at least one observed member"),
                facing: first.facing_milli_deg,
                members,
            };
            if let Some(target) = troops.get_mut(count) {
                *target = row;
            } else {
                troops.push(row);
            }
            count += 1;
        }
        troops.truncate(count);
        (troops, holds)
    }
}

#[test]
fn recycled_groups_cross_word_boundaries_and_never_retain_a_detached_or_hidden_member() {
    use crate::engine::PlannerCache;
    use empire_contracts::map::MapEntityPlacement;

    let (mut engine, camp) = super::tests::barracks_fixture_for(|_| {});
    let w = engine.world_mut();
    let padding = 63 - w.entities.next_id() % 64;
    let mut spawn = |def: &str, tile_x| {
        w.spawn_entity_at_tile(
            &MapEntityPlacement {
                def_id: def.into(),
                owner_id: 0,
                tile_x,
                tile_y: 15,
                facing_milli_deg: 0,
                footprint_tiles_x: None,
                footprint_tiles_y: None,
            },
            true,
        )
        .unwrap()
    };
    for _ in 0..padding {
        spawn("villager", 2);
    }
    let [a, b, c, d, e] = [4, 5, 6, 14, 15].map(|x| spawn("spearman", x));
    assert_eq!((a % 64, b % 64), (63, 0));
    let mut regiments = w.regiments.take().unwrap();
    regiments.register(w, 0, "spearman", vec![a, b, c]);
    regiments.register(w, 0, "spearman", vec![d, e]);
    w.regiments = Some(regiments);
    let mut cache = PlannerCache::default();
    let observe = |world: &World, scratch: &mut PlannerCache| {
        world
            .planner_view_cached(0, &world.power_ratings(), scratch)
            .unwrap()
    };
    let mut full = observe(w, &mut cache);
    assert_eq!(full.regiments.len(), 2);
    assert_eq!(full.regiments[0].members, [a as i32, b as i32, c as i32]);
    let buffer = full.regiments[0].members.as_ptr();
    full.regiments[0].def_id = "stale".into();
    cache.recycle(full);

    w.entities.get_mut(a).unwrap().garrisoned_in_id = Some(camp);
    w.entities.get_mut(b).unwrap().facing_milli_deg = 17_000;
    w.entities.get_mut(c).unwrap().action = Action::Moving;
    let partial = observe(w, &mut cache);
    let group = &partial.regiments[0];
    assert_eq!(group.members.as_ptr(), buffer);
    assert_eq!(group.members, [b as i32, c as i32]);
    assert_eq!(group.id, a as i32);
    assert_eq!(group.def_id, "spearman");
    assert_eq!(group.facing, 17_000);
    assert_eq!(group.state, RegimentState::Moving);
    assert_eq!(
        group.center,
        center([b, c].into_iter().map(|id| w.entities.get(id).unwrap())).unwrap()
    );
    assert!(partial.refill_holds.contains(&(a as i32)));
    cache.recycle(partial);

    for id in [b, c] {
        w.entities.get_mut(id).unwrap().garrisoned_in_id = Some(camp);
    }
    w.entities.get_mut(d).unwrap().hp = 0;
    let last = observe(w, &mut cache);
    assert_eq!(last.regiments.len(), 1);
    assert_eq!(last.regiments[0].id, d as i32);
    assert_eq!(last.regiments[0].members, [e as i32]);
    assert!(!last.refill_holds.contains(&(a as i32)));
    cache.recycle(last);
    w.entities.get_mut(d).unwrap().garrisoned_in_id = Some(camp);
    w.entities.get_mut(e).unwrap().garrisoned_in_id = Some(camp);
    let hidden = observe(w, &mut cache);
    assert!(hidden.regiments.is_empty() && hidden.refill_holds.is_empty());
}
