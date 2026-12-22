//! Auto-shelter only. The town bell and explicit dismissal remain player orders.
use std::collections::BTreeSet;

use super::{
    Action, Refuge, ShelterSettings, ShelterWatch, Vec2i, Workers, World, complete, danger,
    distance_sq, point, restore_job, visible_threat,
};

pub(super) fn dismiss(
    world: &mut World,
    workers: &mut Workers,
    owner: i32,
    host: u32,
    refuge: &mut Refuge,
) {
    dismiss_if(world, workers, owner, host, refuge, |_, _| true);
}

fn dismiss_if(
    world: &mut World,
    workers: &mut Workers,
    owner: i32,
    host: u32,
    refuge: &mut Refuge,
    safe: impl Fn(&World, u32) -> bool,
) {
    let selected: BTreeSet<_> = refuge
        .members
        .iter()
        .copied()
        .filter(|&id| safe(world, id))
        .collect();
    if selected.is_empty() {
        return;
    }
    if world
        .entities
        .get(host)
        .is_some_and(|host| host.owner_id == owner)
    {
        world.release_garrison(host, Some(&selected));
    }
    refuge.members.retain(|&id| {
        if !selected.contains(&id) {
            return true;
        }
        let Some(worker) = world.entities.get_mut(id) else {
            return false;
        };
        if worker.garrisoned_in_id == Some(host) {
            return true;
        }
        if worker.owner_id != owner || worker.action == Action::Dead {
            return false;
        }
        let en_route = worker
            .garrison_order
            .is_some_and(|(building, _)| building == host);
        if en_route {
            worker.garrison_order = None;
        }
        if en_route || (worker.garrisoned_in_id.is_none() && worker.action == Action::Idle) {
            restore_job(world, workers, id);
        } else {
            worker.saved_job = None;
        }
        false
    });
}

/// The retained entry position is also the first exit tried by the garrison.
/// Check both ends and the direct return corridor, not a path through hidden terrain.
fn safe_return(
    world: &World,
    threats: &[u32],
    owner: i32,
    id: u32,
    settings: ShelterSettings,
) -> bool {
    let Some(worker) = world.entities.get(id) else {
        return true;
    };
    let exit = point(worker);
    let post = world
        .residents
        .as_ref()
        .and_then(|city| city.reserved_workplace(id))
        .and_then(|job| world.entities.get(job))
        .filter(|e| e.owner_id == owner && complete(e));
    let saved = worker.saved_job.and_then(|(action, target)| {
        world.entities.get(target).filter(|e| {
            e.hp > 0
                && if action == Action::Building {
                    e.owner_id == owner && !e.is_complete
                } else {
                    e.resource_remaining.unwrap_or_default() > 0
                }
        })
    });
    let alert = u128::from(settings.danger.unsigned_abs()).pow(2);
    let margin = u128::from(settings.release.unsigned_abs()).pow(2);
    !visible_threat(world, threats, owner, |enemy| {
        distance_sq(&exit, enemy) <= alert
            || [post, saved].into_iter().flatten().any(|place| {
                let at = point(place);
                distance_sq(&at, enemy) <= margin || crosses(&exit, &at, enemy, alert)
            })
    })
}

// Project onto the open segment. The endpoints are checked separately above.
pub(super) fn crosses(start: &Vec2i, end: &Vec2i, enemy: &Vec2i, radius_sq: u128) -> bool {
    let dx = i128::from(end.x) - i128::from(start.x);
    let dy = i128::from(end.y) - i128::from(start.y);
    let x = i128::from(enemy.x) - i128::from(start.x);
    let y = i128::from(enemy.y) - i128::from(start.y);
    let dot = dx * x + dy * y;
    let length_sq = dx * dx + dy * dy;
    dot > 0
        && dot < length_sq
        && (x * dy - y * dx).unsigned_abs().pow(2) <= radius_sq * length_sq as u128
}

pub(super) fn update_refuges(
    world: &mut World,
    workers: &mut Workers,
    player: i32,
    watch: &mut ShelterWatch,
    settings: ShelterSettings,
    threats: &[u32],
) {
    watch.refuges.retain_mut(|(id, refuge)| {
        let Some(host) = world
            .entities
            .get(*id)
            .filter(|host| complete(host) && host.owner_id == player)
        else {
            dismiss(world, workers, player, *id, refuge);
            return !refuge.members.is_empty();
        };
        let ring = host.town_bell_active;
        let position = point(host);
        refuge.members.retain(|&member| {
            let Some(worker) = world.entities.get_mut(member) else {
                return false;
            };
            if worker.garrisoned_in_id == Some(*id)
                || worker.garrison_order.is_some_and(|(host, _)| host == *id)
            {
                return true;
            }
            if worker.owner_id == player && worker.saved_job.is_some() {
                if worker.action == Action::Idle && worker.garrisoned_in_id.is_none() {
                    restore_job(world, workers, member);
                } else {
                    worker.saved_job = None;
                }
            }
            false
        });
        if ring || danger(world, threats, player, &position, settings.release) {
            refuge.safe_since = None;
            if ring || !watch.hits.is_empty() {
                refuge.gate = None;
            } else {
                super::door::consider(world, *id, refuge, settings, threats);
            }
        } else {
            refuge.gate = None;
            let safe = *refuge.safe_since.get_or_insert(world.tick);
            if world.tick - safe >= settings.calm {
                if settings.check_posts {
                    dismiss_if(world, workers, player, *id, refuge, |world, member| {
                        safe_return(world, threats, player, member, settings)
                    });
                    // Keep blocked exits and unsafe posts in the watch. Reuse
                    // the host's calm window instead of polling them every tick.
                    refuge.safe_since = Some(world.tick);
                } else {
                    dismiss(world, workers, player, *id, refuge);
                }
            }
        }
        !refuge.members.is_empty()
    });
}
