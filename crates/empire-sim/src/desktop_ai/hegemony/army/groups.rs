use super::super::{
    field_soldier,
    objectives::{capture, realm_holds},
    soldier,
};
use super::{BTreeSet, CombatStance, EntityActionState, Group, distance, point, tagged};
use crate::engine::PlayerView;

impl Group<'_> {
    pub(super) fn mobility(&self, view: &PlayerView) -> Option<(i64, i64)> {
        if self
            .regiment
            .is_some_and(|r| r.stance == CombatStance::NoAttack)
        {
            return None;
        }
        // Keep regiments intact. A single horse in a foot column doesn't
        // make it cavalry; a bow can still open fire from a standstill.
        let mut speed = i64::MAX;
        let mut reach = 0;
        for id in &self.members {
            let index = view.own_entities.binary_search_by_key(id, |e| e.id).ok()?;
            let unit = &view.own_entities[index];
            if unit.stance == CombatStance::NoAttack {
                return None;
            }
            let def = view.resolved_defs.get(&unit.def_id)?;
            speed = speed.min(i64::from(def.locomotion.as_ref()?.speed_milli_per_tick));
            let weapons = &def.combat.as_ref()?.weapons;
            reach = reach.max(weapons.iter().map(|w| i64::from(w.max_range_milli)).max()?);
        }
        (speed > 0 && !self.members.is_empty()).then_some((speed, reach))
    }

    pub(super) fn siege(&self, view: &PlayerView) -> bool {
        view.own_entities
            .binary_search_by_key(&self.members[0], |e| e.id)
            .is_ok_and(|i| tagged(view, &view.own_entities[i].def_id, "siege"))
    }
}

pub(super) fn collect<'a>(
    view: &'a PlayerView,
    split_for_trade: bool,
    reserved: &BTreeSet<u32>,
) -> Vec<Group<'a>> {
    let own = |id: u32| {
        view.own_entities
            .binary_search_by_key(&id, |actor| actor.id)
            .is_ok_and(|i| soldier(view, &view.own_entities[i]))
    };
    let mut groups: Vec<_> = view
        .regiments
        .iter()
        .filter_map(|regiment| {
            let members: Vec<_> = regiment
                .members
                .iter()
                .filter_map(|&id| u32::try_from(id).ok())
                .filter(|&id| own(id))
                .collect();
            (!members.is_empty() && !members.iter().any(|id| reserved.contains(id))).then(|| {
                Group {
                    members,
                    at: regiment.center.clone(),
                    formation: Some(regiment.formation),
                    regiment: Some(regiment),
                }
            })
        })
        .collect();
    // Collect sentries before forming loose bands as before, but classify
    // each unattached unit just once. Keep the original order within each.
    let mut resolve = crate::desktop_ai::observed_def(view);
    let spare = view.own_entities.iter().filter_map(|actor| {
        if actor.regiment_id.is_some()
            || actor.hp <= 0
            || !actor.is_complete
            || actor.garrisoned_in_id.is_some()
            || reserved.contains(&actor.id)
        {
            return None;
        }
        let def = resolve(&actor.def_id)?;
        field_soldier(def).then(|| (actor, def.tags.iter().any(|tag| tag == "siege")))
    });
    // Keep one stationary loose sentry per held flag out of passing bands.
    // Never split a real regiment, even if only one member is on the marker.
    let mut posts = BTreeSet::new();
    let mut roaming = Vec::new();
    for (actor, siege) in spare {
        let at = point(actor);
        if split_for_trade
            && !siege
            && actor.action != EntityActionState::Moving
            && let Some(region) = view.regions.iter().flatten().find(|r| {
                !posts.contains(r.id.as_str())
                    && realm_holds(view, r)
                    && distance(&at, &capture(r)) <= 5500_i64.pow(2)
                    && view.known_region_id_at(at.x.div_euclid(1000), at.y.div_euclid(1000))
                        == Some(r.id.as_str())
            })
        {
            posts.insert(region.id.as_str());
            groups.push(Group {
                members: vec![actor.id],
                at,
                formation: None,
                regiment: None,
            });
            continue;
        }
        roaming.push((actor.id, at, siege));
    }
    let regiments = groups.len();
    let mut engines = Vec::new();
    for (id, at, siege) in roaming {
        if let Some((group, _)) =
            groups[regiments..]
                .iter_mut()
                .zip(&engines)
                .find(|(group, engine)| {
                    // A levy on the other bank is not a reinforcement already here.
                    // Keep real regiments intact and form local bands only for loose troops.
                    let limit = if split_for_trade { 4 } else { 10 };
                    group.members.len() < limit
                        && distance(&group.at, &at) <= 7_000_i64.pow(2)
                        && **engine == siege
                })
        {
            group.members.push(id);
        } else {
            engines.push(siege);
            groups.push(Group {
                members: vec![id],
                at,
                formation: None,
                regiment: None,
            });
        }
    }
    groups
}
