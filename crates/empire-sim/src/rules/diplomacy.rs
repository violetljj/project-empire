use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::generated::{
    DiplomaticStance, EntityActionState, ResourceBundle, ResourceType, SimCommand,
    SimCommandMapFlareIntent, SimEvent, SimEventMapFlareIntent,
};

use crate::engine::{AlliedFlareView, Player, World};

pub fn hostile(a: &Player, b: &Player) -> bool {
    a.stance(b.player_id) == DiplomaticStance::Enemy
        || b.stance(a.player_id) == DiplomaticStance::Enemy
}

pub fn has_truce(player: &Player, target: i32, tick: u32) -> bool {
    player.truces.get(&target).copied().unwrap_or_default() > tick as i32
}

pub(super) fn sovereign(world: &World, mut player: i32) -> i32 {
    while let Some(lord) = world.players.get(&player).and_then(|p| p.overlord_id) {
        if world.players.get(&lord).is_none_or(|p| p.defeated) {
            break;
        }
        player = lord;
    }
    player
}

fn realm(world: &World, ruler: i32) -> Vec<i32> {
    world
        .players
        .iter()
        .filter_map(|(&id, player)| {
            (!player.defeated && sovereign(world, id) == ruler).then_some(id)
        })
        .collect()
}

fn set_stance(
    world: &mut World,
    from: i32,
    to: i32,
    stance: DiplomaticStance,
    changed: &mut BTreeSet<i32>,
) {
    let from_player = world
        .players
        .get_mut(&from)
        .expect("faction belongs to the match");
    if from_player.stance(to) == stance {
        return;
    }
    from_player.diplomacy.insert(to, stance);
    changed.extend([from, to]);
    world.events.push(SimEvent::DiplomacyChanged {
        tick: world.tick,
        player_id: from,
        target_player_id: to,
        stance,
    });
}

fn protect_truce(world: &mut World, a: i32, b: i32, expires: i32) {
    world
        .players
        .get_mut(&a)
        .expect("realm member exists")
        .truces
        .insert(b, expires);
    world
        .players
        .get_mut(&b)
        .expect("realm member exists")
        .truces
        .insert(a, expires);
}

pub(crate) fn set_realm_stance(
    world: &mut World,
    from: i32,
    to: i32,
    stance: DiplomaticStance,
    mutual: bool,
    truce_until: i32,
) {
    let (from, to) = (sovereign(world, from), sovereign(world, to));
    if from == to {
        return;
    }
    let (senders, recipients) = (realm(world, from), realm(world, to));
    if stance == DiplomaticStance::Enemy
        && senders.iter().any(|a| {
            recipients
                .iter()
                .any(|&b| has_truce(&world.players[a], b, world.tick))
        })
    {
        return;
    }
    let mut changed = BTreeSet::new();
    for a in senders {
        for &b in &recipients {
            set_stance(world, a, b, stance, &mut changed);
            if mutual {
                set_stance(world, b, a, stance, &mut changed);
            }
            if truce_until != 0 {
                protect_truce(world, a, b, truce_until);
            }
        }
    }
    refresh_relations(world, &changed);
}

pub(super) fn swear_fealty(world: &mut World, subject: i32, lord: i32) {
    let player = world
        .players
        .get_mut(&subject)
        .expect("subject belongs to the match");
    player.overlord_id = Some(lord);
    player.vassal_tax_remainders = None;
    let members = realm(world, lord);
    let mut changed = BTreeSet::new();
    for &a in &members {
        for &b in &members {
            set_stance(world, a, b, DiplomaticStance::Ally, &mut changed);
            world
                .players
                .get_mut(&a)
                .expect("realm member exists")
                .truces
                .remove(&b);
        }
    }
    let rulers: Vec<_> = world
        .players
        .iter()
        .filter_map(|(&id, p)| (id != lord && !p.defeated && p.overlord_id.is_none()).then_some(id))
        .collect();
    for other in rulers {
        let outsiders = realm(world, other);
        let until = members
            .iter()
            .flat_map(|a| {
                outsiders
                    .iter()
                    .filter_map(|b| world.players[a].truces.get(b).copied())
            })
            .max()
            .unwrap_or_default();
        let protected = until > world.tick as i32;
        let (outward, inward) = if protected {
            (DiplomaticStance::Neutral, DiplomaticStance::Neutral)
        } else {
            (
                world.players[&lord].stance(other),
                world.players[&other].stance(lord),
            )
        };
        for &a in &members {
            for &b in &outsiders {
                set_stance(world, a, b, outward, &mut changed);
                set_stance(world, b, a, inward, &mut changed);
                if protected {
                    protect_truce(world, a, b, until);
                }
            }
        }
    }
    refresh_relations(world, &changed);
}

pub(crate) fn release_vassal(world: &mut World, subject: i32, lord: i32, stance: DiplomaticStance) {
    let player = world
        .players
        .get_mut(&subject)
        .expect("subject belongs to the match");
    player.overlord_id = None;
    player.vassal_tax_remainders = None;
    if stance == DiplomaticStance::Enemy {
        world.events.push(SimEvent::VassalRebelled {
            tick: world.tick,
            vassal_id: subject,
            overlord_id: lord,
        });
    }
    set_realm_stance(world, subject, lord, stance, true, 0);
}

pub fn allowed_gate_teams(world: &World, owner: i32) -> BTreeSet<i32> {
    let mut teams: BTreeSet<_> = world
        .players
        .values()
        .filter(|p| !p.defeated)
        .map(|p| p.team)
        .collect();
    for player in world.players.values() {
        if !player.defeated && !world.mutually_allied(owner, player.player_id) {
            teams.remove(&player.team);
        }
    }
    teams
}

fn refresh_relations(world: &mut World, changed: &BTreeSet<i32>) {
    if changed.is_empty() {
        return;
    }
    let mut teams = BTreeMap::new();
    for gate in world.entities.iter() {
        if gate.action == EntityActionState::Dead || !changed.contains(&gate.owner_id) {
            continue;
        }
        let footprint = &world.get_def_for_entity(gate).footprint;
        if !footprint.is_gate {
            continue;
        }
        let (Some(x), Some(y)) = (gate.tile_x, gate.tile_y) else {
            continue;
        };
        let size = (
            gate.footprint_tiles_x.or(footprint.tiles_x).unwrap_or(1),
            gate.footprint_tiles_y.or(footprint.tiles_y).unwrap_or(1),
        );
        let allowed = teams
            .entry(gate.owner_id)
            .or_insert_with(|| allowed_gate_teams(world, gate.owner_id));
        world.nav.set_gate_access(
            world.nav.index(x, y),
            gate.gate_locked,
            world.players[&gate.owner_id].team,
            allowed,
            size,
            false,
        );
    }
    world.update_fog();
}

pub(super) fn stock(bundle: &ResourceBundle, resource: ResourceType) -> i32 {
    match resource {
        ResourceType::Food => bundle.food,
        ResourceType::Wood => bundle.wood,
        ResourceType::Stone => bundle.stone,
        ResourceType::Gold => bundle.gold,
    }
}

pub(super) fn stock_mut(bundle: &mut ResourceBundle, resource: ResourceType) -> &mut i32 {
    match resource {
        ResourceType::Food => &mut bundle.food,
        ResourceType::Wood => &mut bundle.wood,
        ResourceType::Stone => &mut bundle.stone,
        ResourceType::Gold => &mut bundle.gold,
    }
}

pub fn market_fee(world: &World, player: &Player) -> Option<i32> {
    let has_market = world.entities.iter().any(|e| {
        e.owner_id == player.player_id
            && e.is_complete
            && e.action != EntityActionState::Dead
            && world
                .get_def_for_entity(e)
                .tags
                .iter()
                .any(|tag| tag == "market")
    });
    has_market.then(|| market_fee_percent(world, player))
}

pub(crate) fn market_fee_percent(world: &World, player: &Player) -> i32 {
    let civ = world.table_row("civilizations", &player.civ_id);
    let techs = player
        .researched_tech_ids
        .iter()
        .filter_map(|id| world.table_row("techs", id));
    civ.into_iter()
        .chain(techs)
        .filter_map(|def| def["hooks"].as_array())
        .flatten()
        .filter_map(|hook| hook["params"]["marketFeePercent"].as_i64())
        .filter(|&fee| fee >= 0)
        .fold(20, |fee, discount| fee.min(discount)) as i32
}

pub(super) fn expire_flares(world: &mut World) {
    if !world.recent_flares.is_empty() {
        expire_tributes(world);
        let expired = world
            .recent_flares
            .partition_point(|(flare, _)| world.tick - flare.tick >= 1_200);
        world.recent_flares.drain(..expired);
    }
}

fn expire_tributes(world: &mut World) {
    let expired = world
        .recent_tributes
        .partition_point(|&(tick, _, _, _)| world.tick - tick >= 3_600);
    world.recent_tributes.drain(..expired);
}

pub fn received_tributes(world: &mut World, viewer: i32) -> BTreeMap<i32, i32> {
    expire_tributes(world);
    let mut receipts = BTreeMap::new();
    for &(_, from, to, amount) in &world.recent_tributes {
        if viewer == to {
            *receipts.entry(from).or_default() += amount;
        }
    }
    receipts
}

fn tribute(world: &mut World, from: i32, to: i32, resource: ResourceType, amount: i32) {
    let player = &world.players[&from];
    if amount <= 0 || stock(&player.resources, resource) < amount {
        return;
    }
    let fee = market_fee(world, player);
    if fee.is_none() && !world.mutually_allied(from, to) {
        return;
    }
    let discount = player
        .economic_policy_id
        .as_ref()
        .and_then(|id| world.table_row("economicPolicies", id))
        .and_then(|policy| policy["marketFeeDiscountPct"].as_i64())
        .unwrap_or_default();
    let basis_points = i64::from(fee.unwrap_or(30)) * (100 - discount).max(0);
    let net_amount = (i64::from(amount) * (10_000 - basis_points)).div_euclid(10_000) as i32;
    if net_amount < 1 {
        return;
    }
    *stock_mut(
        &mut world
            .players
            .get_mut(&from)
            .expect("payer exists")
            .resources,
        resource,
    ) -= amount;
    *stock_mut(
        &mut world.players.get_mut(&to).expect("payee exists").resources,
        resource,
    ) += net_amount;
    expire_tributes(world);
    world
        .recent_tributes
        .push((world.tick, from, to, net_amount));
    world.events.push(SimEvent::TributeSent {
        tick: world.tick,
        from_player_id: from,
        to_player_id: to,
        resource,
        amount,
        net_amount,
    });
}

pub(super) fn command(world: &mut World, command: &SimCommand) -> bool {
    let from = command.player_id();
    let valid =
        |world: &World, to: i32| from != to && world.players.get(&to).is_some_and(|p| !p.defeated);
    match command {
        SimCommand::SetDiplomacy {
            target_player_id: to,
            stance,
            ..
        } => {
            if world.config.diplomacy_locked.unwrap_or(false) || !valid(world, *to) {
                return true;
            }
            if world.players[to].overlord_id == Some(from) && *stance == DiplomaticStance::Neutral {
                release_vassal(world, *to, from, DiplomaticStance::Neutral);
            } else if world.players[&from].overlord_id.is_none()
                && world.players[&from].stance(*to) != *stance
            {
                set_realm_stance(world, from, *to, *stance, false, 0);
            }
        }
        SimCommand::Tribute {
            target_player_id: to,
            resource,
            amount,
            ..
        } => {
            if valid(world, *to) {
                tribute(world, from, *to, *resource, *amount);
            }
        }
        SimCommand::MapFlare {
            target,
            intent,
            note,
            ..
        } => {
            let intent = intent.unwrap_or(SimCommandMapFlareIntent::Ping);
            let recipients = world
                .players
                .keys()
                .copied()
                .filter(|&to| from != to && world.mutually_allied(from, to))
                .collect();
            let flare = AlliedFlareView {
                tick: world.tick,
                player_id: from,
                x: target.x,
                y: target.y,
                intent,
                note: note.clone(),
            };
            world.recent_flares.push((flare, recipients));
            let intent = match intent {
                SimCommandMapFlareIntent::Ping => SimEventMapFlareIntent::Ping,
                SimCommandMapFlareIntent::Attack => SimEventMapFlareIntent::Attack,
                SimCommandMapFlareIntent::Defend => SimEventMapFlareIntent::Defend,
                SimCommandMapFlareIntent::Resources => SimEventMapFlareIntent::Resources,
            };
            world.events.push(SimEvent::MapFlare {
                tick: world.tick,
                player_id: from,
                x: target.x,
                y: target.y,
                intent: Some(intent),
                note: note.clone(),
            });
        }
        _ => return false,
    }
    true
}
