//! Only a real under-strength formation (not a wounded singleton) or a mercenary
//! can change sides. Quotes and execution use the same visibility and immunity checks.
use super::{State, enabled};
use crate::engine::{Entity, World};
use empire_contracts::generated::{
    DesktopHudSubvertQuote as Quote, DiplomaticStance as Stance, EntityKind, SubvertMechanic,
    SubvertMode as Mode,
};

pub(super) struct Target {
    pub members: Vec<u32>,
    pub regiment: Option<u32>,
    pub cost: i32,
    pub defects: bool,
    pub building: bool,
}

fn visible(w: &World, buyer: i32, e: &Entity) -> bool {
    e.hp > 0
        && e.is_complete
        && e.garrisoned_in_id.is_none()
        && e.garrisoned_ids.is_empty()
        && w.is_visible(buyer, e.x.div_euclid(1000), e.y.div_euclid(1000))
        && (!e.stealthed || crate::combat::is_entity_visible(w, buyer, e))
}

pub(super) fn protected(w: &World, e: &Entity) -> bool {
    e.veteran_rank > 0
        || e.kill_count >= 4
        || w.get_def_for_entity(e)
            .tags
            .iter()
            .any(|s| s == "hero" || s == "elite")
}

fn hostile(w: &World, buyer: i32, owner: i32) -> bool {
    owner != buyer
        && w.treaty_remaining_ticks <= 0
        && !crate::rules::has_truce(&w.players[&buyer], owner, w.tick)
        && w.players.get(&owner).is_some_and(|r| {
            !r.defeated
                && !w.mutually_allied(buyer, owner)
                && (r.stance(buyer) == Stance::Enemy
                    || w.players[&buyer].stance(owner) == Stance::Enemy)
        })
}

pub(super) fn target(w: &World, buyer: i32, id: u32, r: &SubvertMechanic) -> Option<Target> {
    let entity = w.entities.get(id)?;
    if !visible(w, buyer, entity) {
        return None;
    }
    let d = w.get_def_for_entity(entity);
    let building = d.kind == EntityKind::Building;
    let state = &w.mechanics.as_ref()?.subversion;
    let merc = |e: &Entity| {
        state.hired.contains(&e.id)
            || w.get_def_for_entity(e)
                .tags
                .iter()
                .any(|t| r.mercenary_tags.contains(t))
    };
    if building {
        if entity.owner_id != -1
            || entity.waystation_owner_id.is_some()
            || entity.sacred_owner_id.is_some()
            || !d.tags.iter().any(|t| r.neutral_building_tags.contains(t))
        {
            return None;
        }
    } else if d.kind != EntityKind::Unit
        || d.gatherer.is_some()
        || d.combat.as_ref().is_none_or(|c| c.weapons.is_empty())
        || !d
            .tags
            .iter()
            .any(|t| t == "military" || r.mercenary_tags.contains(t))
            && !merc(entity)
        || !(hostile(w, buyer, entity.owner_id) || entity.owner_id == -1 && merc(entity))
    {
        return None;
    }
    let regiment = w.regiments.as_ref().and_then(|a| a.id_for(id));
    let (members, original) =
        if let Some(group) = regiment.and_then(|g| w.regiments.as_ref()?.groups.get(&g)) {
            if group.owner != entity.owner_id || state.honored.contains(&group.id) {
                return None;
            }
            (
                group.living(w).map(|e| e.id).collect::<Vec<_>>(),
                group.size,
            )
        } else if let Some((standard, members, size)) = super::super::district::company(w, id) {
            if state.honored.contains(&standard) {
                return None;
            }
            (members, size)
        } else {
            (vec![id], 1)
        };
    let mut value = 0i128;
    for &member in &members {
        let e = w.entities.get(member)?;
        if !visible(w, buyer, e) || protected(w, e) || super::pacified(w, member) {
            return None;
        }
        if let Some(c) = &w.get_def_for_entity(e).cost {
            value +=
                i128::from(c.food) + i128::from(c.wood) + i128::from(c.gold) + i128::from(c.stone);
        }
    }
    let count = members.len();
    let defects = !building
        && (count * 2 < original as usize
            || members
                .iter()
                .all(|id| merc(w.entities.get(*id).expect("live member"))));
    let recruit_population: i64 = members
        .iter()
        .map(|&id| {
            let unit = w.entities.get(id).expect("quoted unit");
            i64::from(
                w.definition(buyer, &unit.def_id)
                    .expect("known definition")
                    .population_cost,
            )
        })
        .sum();
    let seat = &w.players[&buyer];
    let defects =
        defects && recruit_population <= i64::from((seat.population_cap - seat.population).max(0));
    let cost = (i128::from(r.base_gold)
        + i128::from(r.gold_per_unit) * count as i128
        + (value * i128::from(r.value_bps) + 9999) / 10000)
        .min(i128::from(i32::MAX)) as i32;
    Some(Target {
        members,
        regiment,
        cost,
        defects,
        building,
    })
}

pub(super) fn quotes(w: &World, buyer: i32, r: &SubvertMechanic) -> Vec<Quote> {
    let mut result = Vec::new();
    let mut offered = std::collections::BTreeSet::<u32>::new();
    for e in w
        .entities
        .roster(crate::engine::Roster::UnitsAndBuildings)
        .filter(|e| e.owner_id != buyer)
    {
        if offered.contains(&e.id) {
            continue;
        }
        let Some(t) = target(w, buyer, e.id, r) else {
            continue;
        };
        offered.extend(&t.members);
        let mut quote = |mode| {
            result.push(Quote {
                mode,
                target_entity_id: Some(e.id),
                target_player_id: None,
                patron_player_id: None,
                gold_cost: t.cost,
            })
        };
        if t.building {
            quote(Mode::RecruitBuilding);
        } else {
            if e.owner_id >= 0 {
                quote(Mode::Truce);
            }
            if t.defects {
                quote(Mode::Defect);
            }
        }
    }
    result.extend(diplomacy(w, buyer, r));
    result
}

pub(super) fn diplomacy(w: &World, buyer: i32, r: &SubvertMechanic) -> Vec<Quote> {
    let mut rows = Vec::new();
    if w.config.diplomacy_locked == Some(true)
        || w.treaty_remaining_ticks > 0
        || w.players[&buyer].overlord_id.is_some()
    {
        return rows;
    }
    for (&patron, p) in &w.players {
        if !p.is_ai || !hostile(w, buyer, patron) || p.overlord_id.is_some() {
            continue;
        }
        for (&target, t) in &w.players {
            if target == buyer || target == patron || !t.is_ai || t.defeated || t.team == p.team {
                continue;
            }
            let mode = if t.overlord_id == Some(patron) {
                Mode::FreeVassal
            } else if t.overlord_id.is_none()
                && w.mutually_allied(target, patron)
                && !w.mutually_allied(buyer, target)
            {
                Mode::BuyAlly
            } else {
                continue;
            };
            rows.push(Quote {
                mode,
                target_entity_id: None,
                target_player_id: Some(target),
                patron_player_id: Some(patron),
                gold_cost: r.diplomatic_gold,
            });
        }
    }
    rows
}

/// Chronicle regiment honors are awarded at four kills or veteran rank two.
/// Remember the award on the formation even if its decorated member later dies.
pub(crate) fn remember_honors(w: &mut World) {
    if !enabled(w) {
        return;
    }
    let Some(army) = &w.regiments else {
        return;
    };
    let honors = army
        .groups
        .values()
        .filter(|g| {
            g.members.iter().any(|id| {
                w.entities
                    .get(*id)
                    .is_some_and(|e| e.kill_count >= 4 || e.veteran_rank >= 2)
            })
        })
        .map(|g| g.id);
    let state: &mut State = &mut w.mechanics.as_mut().expect("subversion rules").subversion;
    state.honored.extend(honors);
}
