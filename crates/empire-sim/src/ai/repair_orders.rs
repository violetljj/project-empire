use crate::ai::battlefield::{distance_sq, square};
use crate::ai::scout_memory::position;
use crate::ai::{
    CountdownMode, CountdownPlan, KnownHarvestJobs, OrderBudget, TacticalFrame, has_tag,
};
use crate::engine::VisibleEntityView as Unit;
use crate::math::dist_sq_big_int;
use empire_contracts::generated::{
    EntityActionState as Action, EntityDef, EntityKind, ResourceType, SimCommand, Vec2i,
};
use std::collections::{BTreeMap, BTreeSet};

pub(super) fn repair(
    frame: &TacticalFrame<'_>,
    budget: &mut OrderBudget<'_>,
    crisis: Option<&CountdownPlan<'_>>,
    harvest: &impl KnownHarvestJobs,
    jobs: &mut BTreeMap<u32, u32>,
) {
    let repairing: BTreeSet<_> = frame
        .workers
        .iter()
        .filter(|w| w.action == Action::Repairing)
        .map(|w| w.id)
        .collect();
    budget.hold(&repairing.iter().copied().collect::<Vec<_>>());
    let mut active = BTreeMap::new();
    jobs.retain(|worker, site| {
        if repairing.contains(worker) {
            *active.entry(*site).or_insert(0) += 1;
            true
        } else {
            false
        }
    });
    if budget.funds().wood <= 0 {
        return;
    }
    if let Some(crisis) = crisis.filter(|plan| plan.mode == CountdownMode::Hold) {
        if let Some(anchor) = crisis.anchor.or(frame.home) {
            defend(frame, budget, anchor, &active, jobs);
        }
        return;
    }
    for &site in frame.own.items() {
        let Some(def) = frame.definition(site) else {
            continue;
        };
        if !site.is_complete
            || i64::from(site.hp) * 10 >= i64::from(site.max_hp) * 7
            || def.kind != EntityKind::Building
            || !(capital(def) || has_tag(def, "castle") || has_tag(def, "tower"))
            || stone_repair(def) && budget.funds().stone <= 0
        {
            continue;
        }
        let at = position(site);
        if frame.enemies.any(&at, 6500, |e| {
            frame
                .enemy_definition(e)
                .is_some_and(|d| d.combat.is_some())
        }) {
            continue;
        }
        let needed = 2 - active.get(&site.id).copied().unwrap_or(0);
        if needed > 0 {
            issue(frame, budget, site, needed as usize, jobs, |w| {
                distance_sq(w, site) <= square(10_000)
                    && (w.action == Action::Idle
                        || w.action == Action::Gathering
                            && harvest.job(w.id) == Some(ResourceType::Wood))
                    && frame.safe_leg(&position(w), &at)
            });
        }
    }
}

fn defend(
    frame: &TacticalFrame<'_>,
    budget: &mut OrderBudget<'_>,
    anchor: &Unit,
    active: &BTreeMap<u32, i32>,
    jobs: &mut BTreeMap<u32, u32>,
) {
    let mut sites = Vec::new();
    for &site in frame.own.items() {
        let Some(def) = frame.definition(site) else {
            continue;
        };
        if def.kind != EntityKind::Building
            || site.hp <= 0
            || site.hp >= site.max_hp
            || !site.is_complete
            || stone_repair(def) && budget.funds().stone == 0
        {
            continue;
        }
        if site.id == anchor.id {
            sites.push((site, def, 3));
        } else if distance_sq(site, anchor) <= square(15_000)
            && (has_tag(def, "defense") || capital(def))
        {
            sites.push((site, def, 2));
        }
    }
    sites.sort_by(|(a, _, a_rank), (b, _, b_rank)| {
        b_rank
            .cmp(a_rank)
            .then_with(|| {
                (i64::from(a.hp) * i64::from(b.max_hp))
                    .cmp(&(i64::from(b.hp) * i64::from(a.max_hp)))
            })
            .then_with(|| a.id.cmp(&b.id))
    });
    for (site, def, rank) in sites {
        let loss = i64::from(site.max_hp) - i64::from(site.hp);
        let limit = if rank == 3 { 4 } else { 2 };
        let count =
            ((loss + 99) / 100).min(limit) as i32 - active.get(&site.id).copied().unwrap_or(0);
        if count > 0 {
            issue(frame, budget, site, count as usize, jobs, |w| {
                w.action != Action::Building
                    && distance_sq(w, site) <= square(12_000)
                    && safe_approach(frame, w, site, def)
            });
        }
    }
}

fn issue(
    frame: &TacticalFrame<'_>,
    budget: &mut OrderBudget<'_>,
    site: &Unit,
    need: usize,
    jobs: &mut BTreeMap<u32, u32>,
    admissible: impl Fn(&Unit) -> bool,
) {
    let mut workers: Vec<_> = frame
        .workers
        .iter()
        .copied()
        .filter(|w| budget.available(w.id) && admissible(w))
        .collect();
    workers.sort_by_key(|w| (distance_sq(w, site), w.id));
    let ids: Vec<_> = workers.into_iter().take(need).map(|w| w.id).collect();
    if !ids.is_empty()
        && budget.issue(
            SimCommand::Repair {
                player_id: frame.view.player_id,
                target_entity_id: site.id,
                entity_ids: ids.clone(),
                queued: None,
            },
            None,
        )
    {
        jobs.extend(ids.into_iter().map(|id| (id, site.id)));
    }
}

fn safe_approach(frame: &TacticalFrame<'_>, worker: &Unit, site: &Unit, def: &EntityDef) -> bool {
    let half_x = def.footprint.tiles_x.unwrap_or(1) * 500;
    let half_y = def.footprint.tiles_y.unwrap_or(1) * 500;
    let dx = worker.x - site.x;
    let dy = worker.y - site.y;
    let mut dock = Vec2i {
        x: site.x + dx.clamp(-half_x, half_x),
        y: site.y + dy.clamp(-half_y, half_y),
    };
    let side = |delta| if delta >= 0 { 1 } else { -1 };
    if dx.abs() - half_x >= dy.abs() - half_y {
        dock.x = site.x + side(dx) * (half_x + 500);
    } else {
        dock.y = site.y + side(dy) * (half_y + 500);
    }
    if !frame.safe_leg(&position(worker), &dock) {
        return false;
    }
    let vx = i128::from(dock.x) - i128::from(worker.x);
    let vy = i128::from(dock.y) - i128::from(worker.y);
    let length = (vx * vx + vy * vy).max(1);
    frame.view.visible_enemies.iter().all(|enemy| {
        let Some(def) = frame.enemy_definition(enemy) else {
            return true;
        };
        if def.gatherer.is_some() && enemy.action != Action::Attacking {
            return true;
        }
        let dx = i128::from(enemy.x) - i128::from(worker.x);
        let dy = i128::from(enemy.y) - i128::from(worker.y);
        let t = (1000 * (dx * vx + dy * vy) / length).clamp(0, 1000);
        let near_x = worker.x + (vx * t / 1000) as i32;
        let near_y = worker.y + (vy * t / 1000) as i32;
        def.combat.as_ref().is_none_or(|combat| {
            combat.weapons.iter().all(|weapon| {
                dist_sq_big_int(enemy.x, enemy.y, near_x, near_y)
                    > square(weapon.max_range_milli + 400)
            })
        })
    })
}

fn capital(def: &EntityDef) -> bool {
    def.production.as_ref().is_some_and(|p| p.can_advance_age)
}

fn stone_repair(def: &EntityDef) -> bool {
    def.cost.as_ref().is_some_and(|cost| cost.stone > cost.wood)
}
