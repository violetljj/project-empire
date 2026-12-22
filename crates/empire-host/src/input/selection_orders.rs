use std::collections::BTreeSet;

use empire_contracts::generated::{EntityKind, FormationType, SimCommand};

use super::{
    Selection, TargetOrder,
    context_target::{can_board, free_seats},
    frame::{Actor, Frame},
    orders::{attack_ground_capable, loaded_transport, rally_capable},
    targeting::armed,
};

pub enum SelectionOrder {
    AttackMove,
    AttackGround,
    Patrol,
    Stop,
    Formation(FormationType),
    RallyOrShelter,
    TownBell,
    Unload,
}

pub enum SelectionIntent {
    None,
    Target(TargetOrder),
    Patrol(BTreeSet<u32>),
    Commands(Vec<SimCommand>),
    TechTree,
}

pub fn selected_order(
    frame: &Frame<'_>,
    selection: &Selection,
    current: TargetOrder,
    order: SelectionOrder,
) -> SelectionIntent {
    use SelectionIntent as Intent;
    use SelectionOrder as Order;
    let actors: Vec<_> = selection.actors(frame).collect();
    let player_id = frame.local_id();
    match order {
        Order::AttackMove if actors.iter().copied().any(armed) => {
            Intent::Target(TargetOrder::AttackMove)
        }
        Order::AttackGround => {
            if actors.iter().copied().any(attack_ground_capable) {
                Intent::Target(TargetOrder::AttackGround)
            } else {
                Intent::TechTree
            }
        }
        Order::Patrol if current == TargetOrder::Patrol => Intent::Target(TargetOrder::Patrol),
        Order::Patrol => {
            let members: BTreeSet<_> = actors
                .iter()
                .copied()
                .filter(|actor| {
                    armed(*actor) && actor.def.is_none_or(|def| def.locomotion.is_some())
                })
                .map(|actor| actor.view.id)
                .collect();
            if members.is_empty() {
                Intent::None
            } else {
                Intent::Patrol(members)
            }
        }
        Order::Stop => {
            let entity_ids: Vec<_> = unit_ids(&actors).collect();
            if entity_ids.is_empty() {
                Intent::None
            } else {
                Intent::Commands(vec![SimCommand::Stop {
                    player_id,
                    entity_ids,
                    queued: None,
                }])
            }
        }
        Order::Formation(formation) if actors.iter().copied().any(armed) => {
            Intent::Commands(vec![SimCommand::SetFormation {
                player_id,
                entity_ids: unit_ids(&actors).collect(),
                formation,
                queued: None,
            }])
        }
        Order::RallyOrShelter if actors.iter().copied().any(rally_capable) => {
            Intent::Target(TargetOrder::Rally)
        }
        Order::RallyOrShelter => Intent::Commands(shelters(frame, &actors)),
        Order::TownBell => {
            let towns: Vec<_> = actors
                .iter()
                .copied()
                .filter(|actor| actor.kind() == EntityKind::Building && actor.tags("town_center"))
                .collect();
            let active = towns.iter().all(|actor| actor.bell_active());
            Intent::Commands(
                towns
                    .into_iter()
                    .filter(|actor| actor.bell_active() == active)
                    .map(|actor| SimCommand::TownBell {
                        player_id,
                        building_id: actor.view.id,
                        ring: !active,
                        queued: None,
                    })
                    .collect(),
            )
        }
        Order::Unload if actors.iter().copied().any(loaded_transport) => {
            Intent::Target(TargetOrder::LandTransport)
        }
        Order::Unload => Intent::Commands(
            actors
                .iter()
                .filter(|actor| actor.passengers() > 0)
                .map(|actor| SimCommand::Ungarrison {
                    player_id,
                    building_id: actor.view.id,
                    target: None,
                    queued: None,
                })
                .collect(),
        ),
        _ => Intent::None,
    }
}

fn unit_ids<'a>(actors: &'a [Actor<'_>]) -> impl Iterator<Item = u32> + 'a {
    actors
        .iter()
        .filter(|actor| actor.kind() == EntityKind::Unit)
        .map(|actor| actor.view.id)
}

fn shelters(frame: &Frame<'_>, selected: &[Actor<'_>]) -> Vec<SimCommand> {
    let mut hosts: Vec<_> = frame
        .actors()
        .filter(|actor| {
            actor.view.owner_id == frame.local_id()
                && actor.live()
                && actor.kind() == EntityKind::Building
                && free_seats(*actor) > 0
        })
        .map(|actor| (actor, free_seats(actor), Vec::new()))
        .collect();
    let mut ordered = Vec::new();
    for unit in selected
        .iter()
        .copied()
        .filter(|actor| actor.tags("villager"))
    {
        let nearest = hosts
            .iter()
            .enumerate()
            .filter(|(_, (host, seats, _))| *seats > 0 && can_board(unit, *host))
            .min_by_key(|(_, (host, _, _))| {
                let dx = i64::from(host.view.x) - i64::from(unit.view.x);
                let dy = i64::from(host.view.y) - i64::from(unit.view.y);
                (dx * dx + dy * dy, host.view.id)
            })
            .map(|(index, _)| index);
        if let Some(index) = nearest {
            let (_, seats, ids) = &mut hosts[index];
            if ids.is_empty() {
                ordered.push(index);
            }
            *seats -= 1;
            ids.push(unit.view.id);
        }
    }
    ordered
        .into_iter()
        .map(|index| {
            let (host, _, ids) = &mut hosts[index];
            SimCommand::Garrison {
                player_id: frame.local_id(),
                building_id: host.view.id,
                entity_ids: std::mem::take(ids),
                queued: None,
            }
        })
        .collect()
}

#[derive(Default)]
pub struct PendingRemoval {
    armed: Option<(BTreeSet<u32>, f64)>,
    dismissed: bool,
}

pub enum RemovalIntent {
    None,
    Confirm,
    Command(SimCommand),
}

impl PendingRemoval {
    pub fn clear(&mut self) {
        self.dismissed |= self.armed.take().is_some();
    }

    fn matches(&self, selection: &Selection, now: f64) -> bool {
        self.armed
            .as_ref()
            .is_some_and(|(ids, at)| ids == &selection.ids && now - at < 3.5)
    }

    /// Leave a selection and return to it: Delete must arm afresh, not
    /// consume an old confirmation that the player can no longer see.
    pub fn take_dismissal(&mut self, selection: &Selection, now: f64) -> bool {
        if self.armed.is_some() && !self.matches(selection, now) {
            self.clear();
        }
        std::mem::take(&mut self.dismissed)
    }

    pub fn request(&mut self, frame: &Frame<'_>, selection: &Selection, now: f64) -> RemovalIntent {
        let selected: Vec<_> = selection.actors(frame).collect();
        let Some(first) = selected.first() else {
            return RemovalIntent::None;
        };
        let kind = first.kind();
        if selected.len() != selection.ids.len()
            || !matches!(kind, EntityKind::Unit | EntityKind::Building)
            || selected
                .iter()
                .any(|actor| actor.kind() != kind || actor.tags("king"))
        {
            self.clear();
            return RemovalIntent::None;
        }
        if self.matches(selection, now) {
            self.clear();
            RemovalIntent::Command(SimCommand::DeleteEntity {
                player_id: frame.local_id(),
                queued: None,
                entity_ids: selection.ids.iter().copied().collect(),
            })
        } else {
            self.armed = Some((selection.ids.clone(), now));
            self.dismissed = false;
            RemovalIntent::Confirm
        }
    }
}
