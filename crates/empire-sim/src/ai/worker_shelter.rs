#[path = "worker_resume.rs"]
mod resume;

use super::battlefield::{distance_sq, square};
use super::scout_memory::position;
use super::{OrderBudget, TacticalFrame, has_tag, primary_weapon};
use crate::engine::VisibleEntityView as Unit;
use empire_contracts::generated::{
    EntityActionState as Action, EntityDef, EntityKind, FormationType, ResourceType, SimCommand,
};
use std::cmp::Reverse;
use std::collections::{BTreeMap, BTreeSet};

pub trait KnownHarvestJobs {
    fn job(&self, worker: u32) -> Option<ResourceType>;
    fn node(&self, worker: u32) -> Option<u32>;
}

#[derive(Default, Clone, serde::Deserialize, serde::Serialize)]
pub struct WorkerShelter {
    hp: BTreeMap<u32, i32>,
    next_hp: BTreeMap<u32, i32>,
    parties: Vec<(u32, ShelterParty)>,
    released: BTreeMap<u32, u32>,
    wake_tick: Option<u32>,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct ShelterParty {
    jobs: Vec<(u32, Option<ResourceType>)>,
    until: u32,
    released: Option<u32>,
    next_retry: u32,
}

struct Risk<'a> {
    worker: &'a Unit,
    host: Option<&'a Unit>,
    threat: Option<&'a Unit>,
    distance: i128,
}

impl WorkerShelter {
    pub fn urgent_decision(&self, tick: u32) -> bool {
        self.wake_tick == Some(tick)
    }

    pub fn update(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        jobs: &impl KnownHarvestJobs,
    ) {
        let Some(home) = frame.home else { return };
        let now = frame.view.tick;
        let mut injured = BTreeSet::new();
        self.next_hp.clear();
        for &worker in &frame.workers {
            if self.hp.get(&worker.id).is_some_and(|&hp| worker.hp < hp) {
                injured.insert(worker.id);
            }
            self.next_hp.insert(worker.id, worker.hp);
        }
        std::mem::swap(&mut self.hp, &mut self.next_hp);
        self.released.retain(|_, until| now < *until);
        let ranges: BTreeMap<_, _> = frame
            .enemies
            .items()
            .iter()
            .filter_map(|e| {
                let def = frame.enemy_definition(e).filter(|d| {
                    d.kind == EntityKind::Unit
                        && (d.gatherer.is_none() || e.action == Action::Attacking)
                })?;
                let _ = primary_weapon(def)?;
                let reach = def
                    .combat
                    .as_ref()?
                    .weapons
                    .iter()
                    .map(|w| w.max_range_milli)
                    .max()?;
                Some((
                    e.id,
                    square((reach + def.footprint.radius_milli.unwrap_or(300) + 650).min(5000)),
                ))
            })
            .collect();
        if ranges.is_empty() && injured.is_empty() && self.parties.is_empty() {
            return;
        }
        let mut members = BTreeSet::new();
        let mut parties = std::mem::take(&mut self.parties);
        parties.retain_mut(|(id, party)| {
            let Some(host) = frame
                .own
                .items()
                .iter()
                .copied()
                .find(|e| e.id == *id && shelter(frame, e).is_some())
            else {
                return false;
            };
            let close = |site| {
                frame
                    .enemies
                    .any(&position(site), 5000, |e| ranges.contains_key(&e.id))
            };
            let release = |budget: &mut OrderBudget<'_>| {
                budget.issue(
                    SimCommand::Ungarrison {
                        player_id: frame.view.player_id,
                        queued: None,
                        building_id: *id,
                        target: None,
                    },
                    None,
                )
            };
            if let Some(released) = party.released {
                resume::resume(frame, budget, host, party, &ranges, jobs);
                if party.jobs.is_empty() || now - released >= 120 {
                    return false;
                }
                if now >= party.next_retry && release(budget) {
                    self.wake_tick = Some(now + 1);
                    party.next_retry = now + 30;
                }
                return true;
            }
            if (!close(host) || now >= party.until) && release(budget) {
                for &(id, _) in &party.jobs {
                    self.released.insert(id, now + 35);
                }
                resume::resume(frame, budget, host, party, &ranges, jobs);
                if party.jobs.is_empty() {
                    return false;
                }
                party.released = Some(now);
                party.next_retry = now + 30;
                self.wake_tick = Some(now + 1);
                return true;
            }
            let assigned: Vec<_> = party.jobs.iter().map(|&(id, _)| id).collect();
            budget.hold(&assigned);
            members.extend(assigned);
            true
        });
        self.parties = parties;
        let mut risks: Vec<_> = frame
            .workers
            .iter()
            .copied()
            .filter_map(|worker| {
                let hurt = injured.contains(&worker.id);
                if members.contains(&worker.id)
                    || !budget.available(worker.id)
                    || !hurt && self.released.contains_key(&worker.id)
                {
                    return None;
                }
                risk(frame, worker, &ranges, hurt)
            })
            .collect();
        risks.sort_by_key(|risk| {
            (
                Reverse(injured.contains(&risk.worker.id)),
                risk.distance,
                risk.worker.id,
            )
        });
        let mut boarding: Vec<(&Unit, Vec<u32>)> = Vec::new();
        for Risk {
            worker,
            host,
            threat,
            ..
        } in risks.into_iter().take(3)
        {
            let Some(host) = host.filter(|host| distance_sq(host, worker) <= square(8500)) else {
                if threat
                    .is_some_and(|threat| distance_sq(home, threat) > distance_sq(worker, threat))
                    && frame.safe_leg(&position(worker), &position(home))
                    && budget.issue(
                        SimCommand::Move {
                            player_id: frame.view.player_id,
                            queued: None,
                            entity_ids: vec![worker.id],
                            target: position(home),
                            formation: Some(FormationType::Line),
                            line_end: None,
                            facing_milli_deg: None,
                        },
                        None,
                    )
                {
                    self.released.insert(worker.id, now + 30);
                }
                continue;
            };
            if self.parties.iter().any(|(id, _)| *id == host.id) {
                continue;
            }
            if let Some((_, group)) = boarding
                .iter_mut()
                .find(|(previous, _)| previous.id == host.id)
            {
                group.push(worker.id);
            } else {
                boarding.push((host, vec![worker.id]));
            }
        }
        for (host, mut group) in boarding {
            let Some(capacity) = frame
                .definition(host)
                .and_then(|d| d.garrison.as_ref())
                .map(|g| g.capacity)
            else {
                continue;
            };
            group.truncate(capacity as usize);
            if budget.issue(
                SimCommand::Garrison {
                    player_id: frame.view.player_id,
                    queued: None,
                    entity_ids: group.clone(),
                    building_id: host.id,
                },
                None,
            ) {
                self.parties.push((
                    host.id,
                    ShelterParty {
                        jobs: group.into_iter().map(|id| (id, jobs.job(id))).collect(),
                        until: now + 30,
                        released: None,
                        next_retry: 0,
                    },
                ));
            }
        }
    }
}

fn shelter<'a>(
    frame: &'a TacticalFrame<'_>,
    host: &Unit,
) -> Option<&'a empire_contracts::generated::EntityDefGarrison> {
    let def = frame
        .definition(host)
        .filter(|d| d.kind == EntityKind::Building && host.is_complete)?;
    def.garrison.as_ref()
}

fn risk<'a>(
    frame: &TacticalFrame<'a>,
    worker: &'a Unit,
    ranges: &BTreeMap<u32, i128>,
    hurt: bool,
) -> Option<Risk<'a>> {
    let here = position(worker);
    let mut nearest = None;
    let mut count = 0;
    frame.enemies.any(&here, 5000, |&enemy| {
        let distance = distance_sq(enemy, worker);
        if ranges
            .get(&enemy.id)
            .is_some_and(|&radius| distance <= radius)
        {
            count += 1;
            if nearest.is_none_or(|(key, _)| (distance, enemy.id) < key) {
                nearest = Some(((distance, enemy.id), enemy));
            }
        }
        false
    });
    if nearest.is_none() && !hurt {
        return None;
    }
    let worker_def = frame.definition(worker)?;
    let host = frame
        .own
        .nearest(
            &here,
            None,
            |host| {
                shelter(frame, host)
                    .is_some_and(|g| g.allowed_tags.iter().any(|tag| has_tag(worker_def, tag)))
                    && frame.safe_leg(&here, &position(host))
            },
            |a, b| a.id < b.id,
        )
        .copied();
    let threat = nearest.map(|(_, unit)| unit);
    if count == 1
        && !hurt
        && i64::from(worker.hp) * 2 > i64::from(worker.max_hp)
        && let (Some(host), Some(foe)) = (host, threat.and_then(|e| frame.enemy_definition(e)))
        && covered_by_neighbors(frame, worker, host, foe)
    {
        return None;
    }
    Some(Risk {
        worker,
        host,
        threat,
        distance: nearest.map_or(0, |(key, _)| key.0),
    })
}

fn covered_by_neighbors(
    frame: &TacticalFrame<'_>,
    worker: &Unit,
    host: &Unit,
    foe: &EntityDef,
) -> bool {
    if !has_tag(foe, "light_cavalry")
        || !frame
            .definition(host)
            .and_then(|d| d.combat.as_ref())
            .is_some_and(|c| {
                c.weapons
                    .iter()
                    .any(|w| distance_sq(host, worker) <= square(w.max_range_milli))
            })
    {
        return false;
    }
    frame
        .workers
        .iter()
        .filter(|u| distance_sq(u, worker) <= square(4800))
        .take(4)
        .count()
        >= 4
}
