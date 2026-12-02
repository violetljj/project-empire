use super::has_tag;
use super::scout_memory::{Definitions, Sighting};
use crate::engine::{PlayerView, VisibleEntityView};
use crate::math::{MILLI_TILE, dist_sq_big_int, milli_to_tile};
use empire_contracts::generated::{
    EntityActionState, EntityDef, EntityKind, VictoryCountdown, VictoryCountdownKind,
};
use std::cmp::Reverse;
use std::collections::{BTreeMap, BTreeSet};

pub struct CampaignFront {
    pub owner_id: i32,
    pub objective: Option<Sighting>,
}

struct RatedFront<'a> {
    owner_id: i32,
    objective: &'a VisibleEntityView,
    tick: u32,
    priority: u8,
    cost: i64,
}

impl RatedFront<'_> {
    fn better_than(&self, other: Option<&Self>) -> bool {
        other.is_none_or(|other| {
            (
                Reverse(self.priority),
                self.cost,
                self.owner_id,
                self.objective.id,
            ) < (
                Reverse(other.priority),
                other.cost,
                other.owner_id,
                other.objective.id,
            )
        })
    }
}

fn march(a: &VisibleEntityView, b: &VisibleEntityView) -> i64 {
    let dx = i64::from(a.x.abs_diff(b.x));
    let dy = i64::from(a.y.abs_diff(b.y));
    dx.max(dy) + 414 * dx.min(dy) / 1000
}

pub fn hostile_countdown(view: &PlayerView) -> Option<&VictoryCountdown> {
    view.victory_countdown
        .as_ref()
        .filter(|clock| clock.owner_player_id != view.player_id && clock.owner_team != view.team)
}

pub fn victory_building(kind: VictoryCountdownKind, definition: Option<&EntityDef>) -> bool {
    definition.is_some_and(|d| {
        d.kind == EntityKind::Building
            && match kind {
                VictoryCountdownKind::Wonder => has_tag(d, "wonder"),
                VictoryCountdownKind::Relics => has_tag(d, "religious"),
                VictoryCountdownKind::SacredSites => false,
            }
    })
}

pub fn sacred_interception(view: &PlayerView) -> Option<&VisibleEntityView> {
    sacred_interception_from(view, view.visible_objectives.iter())
}

pub(super) fn sacred_interception_from<'a>(
    view: &PlayerView,
    sites: impl Iterator<Item = &'a VisibleEntityView>,
) -> Option<&'a VisibleEntityView> {
    if hostile_countdown(view)?.kind != VictoryCountdownKind::SacredSites {
        return None;
    }
    let own = &view.resolved_defs;
    let mut origins: Vec<_> = view
        .own_entities
        .iter()
        .filter(|e| own.get(&e.def_id).is_some_and(|d| has_tag(d, "monk")))
        .collect();
    if origins.is_empty() {
        origins.extend(view.own_entities.iter().filter(|e| {
            own.get(&e.def_id)
                .is_some_and(|d| d.production.as_ref().is_some_and(|p| p.can_advance_age))
        }));
    }
    if origins.is_empty() {
        origins.extend(view.own_entities.first());
    }
    sites
        .filter(|site| {
            site.sacred_owner_id
                .is_some_and(|owner| owner != view.player_id)
                && own
                    .get(&site.def_id)
                    .is_some_and(|d| has_tag(d, "sacred_site"))
        })
        .min_by_key(|site| {
            let defended = view
                .visible_enemies
                .iter()
                .filter(|enemy| {
                    own.get(&enemy.def_id).is_some_and(|d| {
                        d.gatherer.is_none()
                            && (d.combat.is_some() || has_tag(d, "monk"))
                            && march(site, enemy) < 6000
                    })
                })
                .count() as i64;
            let distance = origins.iter().map(|u| march(u, site)).min();
            (
                distance.map_or(i64::MAX, |d| d + 20_000.min(defended * 6500)),
                site.id,
            )
        })
}

pub fn select_front<'a>(
    view: &'a PlayerView,
    enemies: &Definitions,
    contacts: impl IntoIterator<Item = &'a Sighting>,
    incumbent: Option<i32>,
) -> Option<CampaignFront> {
    let own = &view.resolved_defs;
    let clock = hostile_countdown(view);
    let mut groups: BTreeMap<i32, Vec<(&Sighting, &EntityDef)>> = BTreeMap::new();
    let mut attacking = false;
    for contact in contacts {
        let e = &contact.entity;
        let Some(def) = enemies.get(&e.def_id) else {
            continue;
        };
        if contact.vacated
            || e.hp <= 0
            || e.owner_id == view.player_id
            || def.kind != EntityKind::Building && view.tick - contact.last_seen_tick > 360
        {
            continue;
        }
        if contact.last_seen_tick == view.tick
            && e.action == EntityActionState::Attacking
            && war_unit(def)
        {
            attacking = true;
        }
        groups.entry(e.owner_id).or_default().push((contact, def));
    }
    let relief_only = groups.len() < 2 && clock.is_none();
    if relief_only && !attacking {
        return None;
    }
    let mut bases: Vec<_> = view
        .own_entities
        .iter()
        .filter(|e| {
            e.is_complete
                && own
                    .get(&e.def_id)
                    .is_some_and(|d| d.production.as_ref().is_some_and(|p| p.can_advance_age))
        })
        .collect();
    if bases.is_empty() {
        bases.extend(view.own_entities.first());
    }
    if bases.is_empty() {
        return None;
    }
    let rescue_range = 48_000.max(i64::from(view.map_width.max(view.map_height)) * 700);
    let mut best = sacred_interception(view)
        .zip(clock)
        .map(|(site, clock)| RatedFront {
            owner_id: clock.owner_player_id,
            objective: site,
            tick: view.tick,
            priority: 6,
            cost: 0,
        });
    let sacred: Vec<_> = view
        .visible_objectives
        .iter()
        .filter(|e| {
            enemies
                .get(&e.def_id)
                .is_some_and(|d| has_tag(d, "sacred_site"))
        })
        .collect();
    for (owner_id, group) in groups {
        let assault: BTreeSet<_> = group
            .iter()
            .filter_map(|(s, d)| {
                let e = &s.entity;
                (war_unit(d)
                    && s.last_seen_tick == view.tick
                    && bases.iter().any(|base| march(base, e) <= 11000))
                .then_some(e.id)
            })
            .collect();
        let mut front = None;
        for &(sighting, def) in &group {
            let e = &sighting.entity;
            let distance = bases.iter().map(|base| march(base, e)).min().unwrap_or(0);
            let mut cost = distance;
            let mut priority = 0;
            if assault.contains(&e.id)
                && (e.action == EntityActionState::Attacking
                    || assault.len() >= 2
                    || has_tag(def, "siege") && distance <= 9000)
            {
                priority = 7;
            } else if has_tag(def, "wonder") && e.is_complete {
                priority = 3;
            } else if war_unit(def)
                && sighting.last_seen_tick == view.tick
                && e.action == EntityActionState::Attacking
                && distance <= rescue_range
                && !personal_sight(view, e)
            {
                priority = 2;
            } else if def.kind == EntityKind::Building
                || def.gatherer.is_some()
                || has_tag(def, "trade")
            {
                priority = 1;
                if def.production.as_ref().is_some_and(|p| p.can_advance_age) {
                    cost -= 7000;
                }
                if has_tag(def, "wall") {
                    cost += 14000;
                }
                if def.kind == EntityKind::Building {
                    cost -=
                        4500 * (i64::from(e.max_hp) - i64::from(e.hp)) / i64::from(e.max_hp.max(1));
                }
            } else if has_tag(def, "monk")
                && sighting.last_seen_tick == view.tick
                && (matches!(
                    e.action,
                    EntityActionState::Returning | EntityActionState::Gathering
                ) || sacred.iter().any(|site| march(site, e) <= 3000))
            {
                priority = 1;
                cost -= 6000;
            }
            if let Some(clock) =
                clock.filter(|clock| priority < 7 && owner_id == clock.owner_player_id)
            {
                if victory_building(clock.kind, Some(def)) && e.is_complete {
                    priority = 6;
                } else {
                    cost += if def.kind == EntityKind::Building {
                        0
                    } else if def.gatherer.is_some() {
                        12000
                    } else {
                        30000
                    };
                    priority = 5;
                }
            }
            if relief_only && priority != 2 {
                continue;
            }
            let candidate = RatedFront {
                owner_id,
                objective: e,
                tick: sighting.last_seen_tick,
                priority,
                cost,
            };
            if candidate.better_than(front.as_ref()) {
                front = Some(candidate);
            }
        }
        if let Some(mut front) = front {
            if front.priority <= 1 {
                let resistance: i64 = group
                    .iter()
                    .filter(|(s, d)| armed(d) && march(&s.entity, front.objective) <= 12000)
                    .map(|(s, d)| {
                        let weight = if d.kind == EntityKind::Building {
                            4500
                        } else {
                            1300
                        };
                        weight * i64::from(s.entity.hp) / i64::from(s.entity.max_hp.max(1))
                    })
                    .sum();
                front.cost += resistance.min(20_000);
            }
            if Some(owner_id) == incumbent {
                front.cost -= 1800;
            }
            if front.better_than(best.as_ref()) {
                best = Some(front);
            }
        }
    }
    if let Some(clock) = clock.filter(|_| best.as_ref().is_none_or(|best| best.priority < 5)) {
        return Some(CampaignFront {
            owner_id: clock.owner_player_id,
            objective: None,
        });
    }
    best.map(|best| CampaignFront {
        owner_id: best.owner_id,
        objective: Some(Sighting {
            entity: best.objective.clone(),
            last_seen_tick: best.tick,
            vacated: false,
        }),
    })
}

fn war_unit(def: &EntityDef) -> bool {
    def.kind == EntityKind::Unit && armed(def)
}

fn armed(def: &EntityDef) -> bool {
    def.gatherer.is_none() && def.combat.as_ref().is_some_and(|c| !c.weapons.is_empty())
}

fn personal_sight(view: &PlayerView, contact: &VisibleEntityView) -> bool {
    let point_x = milli_to_tile(contact.x) * MILLI_TILE;
    let point_y = milli_to_tile(contact.y) * MILLI_TILE;
    view.own_entities
        .iter()
        .chain(
            view.visible_objectives
                .iter()
                .filter(|o| o.waystation_owner_id == Some(view.player_id)),
        )
        .any(|eye| {
            let radius = (view
                .resolved_defs
                .get(&eye.def_id)
                .map_or(0, |def| def.vision_radius_tiles)
                + 1)
                * MILLI_TILE;
            dist_sq_big_int(
                point_x,
                point_y,
                milli_to_tile(eye.x) * MILLI_TILE,
                milli_to_tile(eye.y) * MILLI_TILE,
            ) <= i128::from(radius).pow(2)
        })
}
