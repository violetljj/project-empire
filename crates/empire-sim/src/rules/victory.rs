use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::generated::{
    EntityActionState, EntityKind, RulesetId, SimEvent, SimEventPlayerDefeatedReason,
    SimEventVictoryCountdownStartedKind, VictoryCountdown, VictoryCountdownKind, VictoryMode,
};

use crate::engine::{Entity, World};

use super::{diplomacy::sovereign, sacred};

fn alive(entity: &Entity) -> bool {
    entity.action != EntityActionState::Dead && entity.hp > 0
}

fn allied(world: &World, players: &[i32]) -> bool {
    players.iter().enumerate().all(|(i, &id)| {
        players[i + 1..]
            .iter()
            .all(|&other| world.mutually_allied(id, other))
    })
}

pub(super) fn finish(world: &mut World, winner_team: i32, reason: &str) {
    let result = SimEvent::GameOver {
        tick: world.tick,
        winner_team,
        reason: reason.into(),
    };
    world.game_over = Some(result.clone());
    world.events.push(result);
}

pub(super) fn defeat_player(
    world: &mut World,
    player_id: i32,
    reason: SimEventPlayerDefeatedReason,
    by_player_id: Option<i32>,
) {
    let player = world
        .players
        .get_mut(&player_id)
        .expect("defeated nation has a seat");
    if player.defeated {
        return;
    }
    player.defeated = true;
    let lord = player.overlord_id.take();
    player.vassal_tax_remainders = None;
    for subject in world
        .players
        .values_mut()
        .filter(|player| player.overlord_id == Some(player_id))
    {
        subject.overlord_id = lord;
        subject.vassal_tax_remainders = None;
    }
    if let Some(territory) = &mut world.territory {
        territory.release_control(player_id);
    }
    world.events.push(SimEvent::PlayerDefeated {
        tick: world.tick,
        player_id,
        reason,
        by_player_id,
    });
}

pub(super) fn remove_defeated_assets(world: &mut World) {
    let defeated: Vec<_> = world
        .entities
        .roster(crate::engine::Roster::UnitsAndBuildings)
        .filter(|entity| {
            world
                .players
                .get(&entity.owner_id)
                .is_some_and(|p| p.defeated)
                && matches!(
                    world.get_def_for_entity(entity).kind,
                    EntityKind::Unit | EntityKind::Building
                )
        })
        .map(|entity| entity.id)
        .collect();
    for id in defeated {
        world.kill_entity(id);
    }
    world.recompute_populations();
    world.update_fog();
}

pub(super) fn step(world: &mut World) {
    if world.game_over.is_some() {
        return;
    }
    let territorial = world.territory.is_some();
    let mode = if world.config.ruleset == Some(RulesetId::DesktopV1) {
        VictoryMode::Conquest
    } else {
        world.config.victory_mode.unwrap_or(VictoryMode::Standard)
    };
    let mut missing: BTreeSet<_> = world
        .players
        .values()
        .filter(|player| !player.defeated)
        .map(|player| player.player_id)
        .collect();
    for force in world
        .entities
        .roster(crate::engine::Roster::UnitsAndBuildings)
    {
        if missing.is_empty() {
            break;
        }
        if !alive(force) || !missing.contains(&force.owner_id) {
            continue;
        }
        let def = world.get_def_for_entity(force);
        if def.kind == EntityKind::Unit
            || (def.kind == EntityKind::Building
                && (territorial
                    || def
                        .production
                        .as_ref()
                        .is_some_and(|p| !p.trainable_ids.is_empty())))
        {
            missing.remove(&force.owner_id);
        }
    }
    let mut fallen = BTreeMap::new();
    if mode == VictoryMode::Regicide {
        for royal in world
            .entities
            .history()
            .filter(|entity| entity.def_id == "king" && !alive(entity))
        {
            fallen.insert(royal.owner_id, world.regicide_kills.get(&royal.id).copied());
        }
    }
    let mut king_lost = false;
    let mut eliminated = false;
    let mut survivors = Vec::new();
    let seats: Vec<_> = world.players.keys().copied().collect();
    for &id in &seats {
        let player = &world.players[&id];
        if player.defeated {
            continue;
        }
        let royal_fell = fallen.contains_key(&id);
        if royal_fell || missing.contains(&id) {
            king_lost |= royal_fell;
            eliminated = true;
            let reason = if royal_fell {
                SimEventPlayerDefeatedReason::Regicide
            } else {
                SimEventPlayerDefeatedReason::Conquest
            };
            let killer = fallen
                .get(&id)
                .copied()
                .flatten()
                .or(player.last_hostile_killer_id);
            defeat_player(world, id, reason, killer);
        } else {
            survivors.push(id);
        }
    }
    if eliminated && seats.len() > 1 && !survivors.is_empty() {
        remove_defeated_assets(world);
    }
    world.all_players_defeated = !seats.is_empty() && survivors.is_empty();
    if territorial {
        regional_conquest(world);
        return;
    }
    let sites: Vec<_> = world
        .entities
        .roster(crate::engine::Roster::Sites)
        .filter(|site| alive(site))
        .map(|site| site.id)
        .collect();
    sacred::step(world, &sites);
    if let Some(&first) = survivors.first()
        && seats.len() > 1
        && allied(world, &survivors)
    {
        world.victory_countdown = None;
        finish(
            world,
            world.players[&sovereign(world, first)].team,
            if king_lost { "regicide" } else { "conquest" },
        );
        return;
    }
    if mode == VictoryMode::Standard {
        countdown(world, &survivors, &sites);
    }
}

// Territorial victories name the winning team of the sovereign, not
// every diplomat temporarily marked Ally. Keep classic shared victories.
impl World {
    pub fn is_winning_seat(&self, viewer: i32, winner_team: i32) -> bool {
        self.players.get(&viewer).is_some_and(|seat| {
            !seat.defeated
                && (seat.team == winner_team
                    || (self.territory.is_none()
                        && self.players.values().any(|p| {
                            !p.defeated
                                && p.team == winner_team
                                && self.mutually_allied(viewer, p.player_id)
                        })))
        })
    }

    pub fn united_with_subjects(&self, winner_team: i32) -> bool {
        self.territory.is_some()
            && self
                .players
                .values()
                .any(|p| !p.defeated && p.team != winner_team && p.overlord_id.is_some())
    }
}

// Exactly the same public team, overlord and survival test for the
// decision screen and the actual end of the tick. No armies or hidden
// territory participate. A proposed bond changes the subject's whole realm.
fn sole_team(world: &World, proposed: Option<(i32, i32)>) -> Option<i32> {
    let mut live = world.players.values().filter(|p| !p.defeated);
    let team = |id| {
        let lord = sovereign(world, id);
        let head = match proposed {
            Some((subject, target)) if lord == subject => target,
            _ => lord,
        };
        world.players[&head].team
    };
    let winning = team(live.next()?.player_id);
    (live.all(|p| team(p.player_id) == winning)
        && world.players.values().any(|p| p.team != winning))
    .then_some(winning)
}

pub(super) fn unites(world: &World, subject: i32, lord: i32) -> bool {
    world.territory.is_some() && sole_team(world, Some((subject, lord))).is_some()
}

fn regional_conquest(world: &mut World) {
    if let Some(winner) = sole_team(world, None) {
        finish(world, winner, "conquest");
    }
}

fn countdown(world: &mut World, survivors: &[i32], sites: &[u32]) {
    let mut wonder_owners = BTreeSet::new();
    let mut relic_owners = BTreeSet::new();
    let mut unclaimed_relic = false;
    for entity in world
        .entities
        .roster(crate::engine::Roster::VictoryObjects)
        .filter(|entity| alive(entity))
    {
        let def = world.get_def_for_entity(entity);
        if entity.is_complete
            && def.kind == EntityKind::Building
            && def.tags.iter().any(|tag| tag == "wonder")
        {
            wonder_owners.insert(entity.owner_id);
        }
        if !def.tags.iter().any(|tag| tag == "relic") {
            continue;
        }
        let monastery = entity
            .garrisoned_in_id
            .and_then(|id| world.entities.get(id))
            .filter(|host| {
                let def = world.get_def_for_entity(host);
                alive(host)
                    && host.is_complete
                    && def.kind == EntityKind::Building
                    && def.tags.iter().any(|tag| tag == "religious")
            });
        if let Some(host) = monastery {
            relic_owners.insert(host.owner_id);
        } else {
            unclaimed_relic = true;
        }
    }
    let sacred_owners: BTreeSet<_> = sites
        .iter()
        .map(|&id| world.entities.get(id).and_then(|site| site.sacred_owner_id))
        .collect();
    let holders: Vec<_> = survivors
        .iter()
        .copied()
        .filter(|id| relic_owners.contains(id))
        .collect();
    let sacred_holders: Vec<_> = survivors
        .iter()
        .copied()
        .filter(|&id| sacred_owners.contains(&Some(id)))
        .collect();
    let relic_leader =
        (!unclaimed_relic && holders.len() == relic_owners.len() && allied(world, &holders))
            .then(|| holders.first().copied())
            .flatten();
    let sacred_leader = (sacred_holders.len() == sacred_owners.len()
        && allied(world, &sacred_holders))
    .then(|| sacred_holders.first().copied())
    .flatten();

    if let Some(mut current) = world.victory_countdown.take() {
        let incumbent = current.owner_player_id;
        let valid = survivors.contains(&incumbent)
            && match current.kind {
                VictoryCountdownKind::Wonder => wonder_owners.contains(&incumbent),
                VictoryCountdownKind::Relics => {
                    relic_leader.is_some()
                        && holders
                            .iter()
                            .all(|&id| world.mutually_allied(incumbent, id))
                }
                VictoryCountdownKind::SacredSites => {
                    sacred_leader.is_some()
                        && sacred_holders
                            .iter()
                            .all(|&id| world.mutually_allied(incumbent, id))
                }
            };
        if valid {
            current.owner_team = world.players[&sovereign(world, incumbent)].team;
            current.remaining_ticks -= 1;
            if current.remaining_ticks == 0 {
                let winners = match current.kind {
                    VictoryCountdownKind::Wonder => std::slice::from_ref(&incumbent),
                    VictoryCountdownKind::Relics => &holders,
                    VictoryCountdownKind::SacredSites => &sacred_holders,
                };
                for &loser in survivors {
                    if !winners
                        .iter()
                        .all(|&winner| world.mutually_allied(winner, loser))
                    {
                        defeat_player(
                            world,
                            loser,
                            SimEventPlayerDefeatedReason::Countdown,
                            Some(incumbent),
                        );
                    }
                }
                remove_defeated_assets(world);
                let reason = match current.kind {
                    VictoryCountdownKind::Wonder => "wonder",
                    VictoryCountdownKind::Relics => "relics",
                    VictoryCountdownKind::SacredSites => "sacred_sites",
                };
                finish(world, current.owner_team, reason);
            }
            world.victory_countdown = Some(current);
            return;
        }
    }

    let (owner, kind, event_kind, total_ticks) =
        if let Some(&owner) = survivors.iter().find(|id| wonder_owners.contains(id)) {
            (
                owner,
                VictoryCountdownKind::Wonder,
                SimEventVictoryCountdownStartedKind::Wonder,
                6_000,
            )
        } else if let Some(owner) = relic_leader {
            (
                owner,
                VictoryCountdownKind::Relics,
                SimEventVictoryCountdownStartedKind::Relics,
                4_000,
            )
        } else if let Some(owner) = sacred_leader {
            (
                owner,
                VictoryCountdownKind::SacredSites,
                SimEventVictoryCountdownStartedKind::SacredSites,
                4_800,
            )
        } else {
            return;
        };
    world.victory_countdown = Some(VictoryCountdown {
        kind,
        owner_player_id: owner,
        owner_team: world.players[&sovereign(world, owner)].team,
        remaining_ticks: total_ticks,
        total_ticks,
    });
    world.events.push(SimEvent::VictoryCountdownStarted {
        tick: world.tick,
        kind: event_kind,
        owner_player_id: owner,
        total_ticks,
    });
}
