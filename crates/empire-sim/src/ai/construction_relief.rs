use super::battlefield::{distance_sq, square};
use super::scout_memory::position;
use super::{OrderBudget, SiteMap, SiteRect, TacticalFrame, has_tag};
use crate::engine::VisibleEntityView as Unit;
use empire_contracts::generated::{EntityActionState as Action, EntityKind, SimCommand};
use std::collections::{BTreeMap, BTreeSet};

#[derive(Default, Clone, serde::Deserialize, serde::Serialize)]
pub struct ConstructionRelief {
    progress: BTreeMap<u32, Progress>,
    reinforced: BTreeMap<u32, u32>,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct Progress {
    done: i32,
    total: i32,
    since: u32,
    last_helper: Option<u32>,
}

impl ConstructionRelief {
    pub fn resume(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        sites: &SiteMap,
    ) {
        let tick = frame.view.tick;
        let mut active = BTreeSet::new();
        for &site in frame.own.items() {
            let Some(def) = frame
                .definition(site)
                .filter(|d| !site.is_complete && d.kind == EntityKind::Building)
            else {
                continue;
            };
            active.insert(site.id);
            let landmark = has_tag(def, "age_landmark");
            let position_ = position(site);
            let unsafe_ = frame.enemies.any(&position_, 4500, |foe| {
                distance_sq(foe, site) < square(4500)
                    && frame
                        .enemy_definition(foe)
                        .is_some_and(|d| d.combat.is_some())
            });
            let area = SiteRect::of(&position_, def);
            let can_approach = |candidate: &Unit| {
                frame.safe_leg(&position(candidate), &position_)
                    && sites.clear_work_approach(&position(candidate), area)
            };
            if landmark && !unsafe_ && tick >= self.reinforced.get(&site.id).copied().unwrap_or(0) {
                let working = frame
                    .workers
                    .iter()
                    .filter(|w| {
                        w.action == Action::Building && distance_sq(w, site) <= square(4000)
                    })
                    .count();
                let needed = 6.min(frame.workers.len() / 3).saturating_sub(working);
                if needed > 0 {
                    let mut helpers: Vec<_> = available_builders(frame, budget)
                        .into_iter()
                        .filter(|worker| {
                            distance_sq(worker, site) <= square(8500) && can_approach(worker)
                        })
                        .collect();
                    helpers.sort_by_key(|worker| (distance_sq(worker, site), worker.id));
                    helpers.truncate(3.min(needed));
                    if !helpers.is_empty()
                        && help(
                            frame,
                            budget,
                            site.id,
                            helpers.iter().map(|w| w.id).collect(),
                        )
                    {
                        self.reinforced.insert(site.id, tick + 120);
                    }
                }
            }
            let num = site.construction_work_done;
            let den = site.construction_work_total.max(1);
            let progress = self.progress.entry(site.id).or_insert_with(|| Progress {
                done: num,
                total: den,
                since: tick,
                last_helper: None,
            });
            if i64::from(num) * i64::from(progress.total)
                > i64::from(progress.done) * i64::from(den)
            {
                *progress = Progress {
                    done: num,
                    total: den,
                    since: tick,
                    last_helper: None,
                };
                continue;
            }
            if tick - progress.since < 160 || unsafe_ {
                continue;
            }
            let mut candidates: Vec<_> = available_builders(frame, budget)
                .into_iter()
                .filter(|w| !landmark || frame.safe_leg(&position(w), &position_))
                .collect();
            candidates.sort_by_key(|w| (distance_sq(w, site), w.id));
            let direct: Vec<_> = if landmark {
                candidates
                    .iter()
                    .copied()
                    .filter(|w| can_approach(w))
                    .collect()
            } else {
                Vec::new()
            };
            let pool = if direct.is_empty() {
                &candidates
            } else {
                &direct
            };
            let previous = landmark
                .then(|| pool.iter().position(|w| Some(w.id) == progress.last_helper))
                .flatten();
            if let Some(worker) = previous
                .and_then(|i| pool.get(i + 1))
                .or_else(|| pool.first())
                && help(frame, budget, site.id, vec![worker.id])
            {
                progress.since = tick;
                progress.last_helper = Some(worker.id);
            }
        }
        self.progress.retain(|id, _| {
            if !active.contains(id) {
                self.reinforced.remove(id);
                return false;
            }
            true
        });
    }
}

pub(super) fn available_builders<'a>(
    frame: &TacticalFrame<'a>,
    budget: &OrderBudget<'_>,
) -> Vec<&'a Unit> {
    frame
        .workers
        .iter()
        .copied()
        .filter(|worker| {
            !matches!(worker.action, Action::Building | Action::Returning)
                && budget.available(worker.id)
        })
        .collect()
}

fn help(
    frame: &TacticalFrame<'_>,
    budget: &mut OrderBudget<'_>,
    site: u32,
    entity_ids: Vec<u32>,
) -> bool {
    budget.issue(
        SimCommand::Gather {
            player_id: frame.view.player_id,
            queued: None,
            entity_ids,
            resource_entity_id: site,
        },
        None,
    )
}
