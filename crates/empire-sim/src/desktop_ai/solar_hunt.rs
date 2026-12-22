//! Raid with a group, select exposed capturable targets, and screen the return trip.
#[path = "solar_hunt/diplomacy.rs"]
mod diplomacy;
use std::collections::BTreeSet;

use crate::engine::{PlayerView, VisibleEntityView};
use empire_contracts::{
    generated::{
        AgeId, CaptureMechanic, EntityActionState, EntityKind, SIM_TPS, SimCommand, Vec2i,
    },
    map::TerrainType,
};

use super::{Campaign, attack, distance, point, settlement, tagged_any};

fn travel(view: &PlayerView, ids: Vec<u32>, destination: Vec2i) -> SimCommand {
    SimCommand::Move {
        player_id: view.player_id,
        queued: None,
        entity_ids: ids,
        target: destination,
        formation: None,
        line_end: None,
        facing_milli_deg: None,
    }
}
fn armed(view: &PlayerView, actor: &VisibleEntityView) -> bool {
    view.resolved_defs
        .get(&actor.def_id)
        .is_some_and(|def| def.combat.as_ref().is_some_and(|c| !c.weapons.is_empty()))
}
fn danger(view: &PlayerView, prey: &VisibleEntityView) -> usize {
    view.visible_enemies
        .iter()
        .filter(|e| e.hp > 0 && e.garrisoned_in_id.is_none() && e.id != prey.id && armed(view, e))
        .map(|e| {
            let def = &view.resolved_defs[&e.def_id];
            let radius = def
                .combat
                .as_ref()
                .and_then(|c| c.weapons.iter().map(|w| w.max_range_milli).max())
                .unwrap_or(0)
                + 2500;
            if distance(&point(e), &point(prey)) > i64::from(radius.max(4000)).pow(2) {
                return 0;
            }
            if def.kind == EntityKind::Building
                || def.tags.iter().any(|t| t == "naval" || t == "hero")
            {
                3
            } else {
                1
            }
        })
        .sum()
}
/// A foreign field unit beside the town or shrine is a local defence problem even when
/// our raiding party is abroad. The usual diplomacy rules still govern entering combat.
fn local_incursion(view: &PlayerView, site: &VisibleEntityView, unit: &VisibleEntityView) -> bool {
    unit.hp > 0
        && unit.garrisoned_in_id.is_none()
        && !view.mutually_allied(unit.owner_id)
        && distance(&point(unit), &point(site)) <= 14_000_i64.pow(2)
        && view.other_players.iter().any(|p| {
            p.player_id == unit.owner_id
                && p.team != view.team
                && !p.defeated
                && p.overlord_id.is_none()
                && p.our_stance != empire_contracts::generated::DiplomaticStance::Ally
                && p.their_stance != empire_contracts::generated::DiplomaticStance::Ally
        })
        && view.resolved_defs.get(&unit.def_id).is_some_and(|d| {
            d.kind == EntityKind::Unit
                && d.gatherer.is_none()
                && d.locomotion.is_some()
                && d.combat.as_ref().is_some_and(|c| !c.weapons.is_empty())
                && !d.tags.iter().any(|t| t == "naval")
        })
}

fn medoid<'a>(group: &[&'a VisibleEntityView]) -> &'a VisibleEntityView {
    group
        .iter()
        .copied()
        .min_by_key(|a| {
            group
                .iter()
                .map(|b| distance(&point(a), &point(b)))
                .sum::<i64>()
        })
        .expect("nonempty detachment")
}
fn screen(
    view: &PlayerView,
    escorts: &BTreeSet<u32>,
    hunters: &[&VisibleEntityView],
    field: &BTreeSet<u32>,
    assigned: &mut BTreeSet<u32>,
    orders: &mut Vec<SimCommand>,
    review: bool,
) {
    for escort in view.own_entities.iter().filter(|e| escorts.contains(&e.id)) {
        let mut helpers: Vec<_> = view
            .own_entities
            .iter()
            .filter(|unit| {
                unit.hp > 0
                    && unit.is_complete
                    && unit.garrisoned_in_id.is_none()
                    && !escorts.contains(&unit.id)
                    && !field.contains(&unit.id)
                    && !assigned.contains(&unit.id)
                    && unit
                        .guard_target_id
                        .is_none_or(|id| id == escort.id || !escorts.contains(&id))
                    && view.resolved_defs.get(&unit.def_id).is_some_and(|d| {
                        d.kind == EntityKind::Unit
                            && d.gatherer.is_none()
                            && d.locomotion
                                .as_ref()
                                .is_some_and(|m| m.speed_milli_per_tick > 0)
                            && d.combat.as_ref().is_some_and(|c| !c.weapons.is_empty())
                            && d.tags.iter().any(|tag| tag == "military")
                            && !d.tags.iter().any(|t| t == "naval")
                    })
                    && distance(&point(unit), &point(escort)) <= 16_000_i64.pow(2)
            })
            .collect();
        helpers.sort_by_key(|e| {
            (
                e.guard_target_id != Some(escort.id),
                hunters.iter().any(|hunter| hunter.id == e.id),
                distance(&point(e), &point(escort)),
                e.id,
            )
        });
        for guard in helpers.into_iter().take(2) {
            assigned.insert(guard.id);
            if review && guard.guard_target_id != Some(escort.id) {
                orders.push(SimCommand::Guard {
                    player_id: view.player_id,
                    queued: None,
                    entity_ids: vec![guard.id],
                    target_entity_id: escort.id,
                });
            }
        }
    }
}

#[test]
fn a_returning_captive_keeps_its_screen_without_reissuing_guard_during_combat() {
    use crate::{
        content::ContentRegistry,
        engine::{Engine, MatchConfig},
    };
    use empire_contracts::generated::RulesetId;
    use serde_json::{Value, json};
    use std::sync::Arc;

    let mut fixture: Value =
        serde_json::from_str(include_str!("../economy/fixtures/settlement.json")).unwrap();
    let mut config: MatchConfig = serde_json::from_value(fixture["config"].take()).unwrap();
    config.ruleset = Some(RulesetId::DesktopV1);
    config.map.placements = serde_json::from_value(json!([
        {"defId":"militia","ownerId":0,"tileX":7,"tileY":11},
        {"defId":"spearman","ownerId":0,"tileX":8,"tileY":11},
        {"defId":"spearman","ownerId":0,"tileX":9,"tileY":11},
        {"defId":"spearman","ownerId":0,"tileX":13,"tileY":11}
    ]))
    .unwrap();
    let registry = ContentRegistry::from_json(include_bytes!(
        "../../../empire-client/src/host/registry.generated.json"
    ))
    .unwrap();
    let mut engine = Engine::new(Arc::new(registry), config).unwrap();
    let view = engine.player_view(0).unwrap();
    let escort = view.own_entities[0].id;
    let review = |view: &PlayerView| {
        let mut assigned = BTreeSet::new();
        let mut orders = Vec::new();
        screen(
            view,
            &BTreeSet::from([escort]),
            &[],
            &BTreeSet::new(),
            &mut assigned,
            &mut orders,
            true,
        );
        (assigned, orders)
    };
    let (guards, orders) = review(&view);
    assert_eq!(orders.len(), 2);
    engine.step(&orders);
    let mut active = engine.player_view(0).unwrap();
    // A closer passer-by and a guard's combat target are not new escorts.
    active.own_entities[3].x = active.own_entities[0].x;
    active.own_entities[1].target_entity_id = Some(999);
    assert_eq!(review(&active), (guards, Vec::new()));
    active.own_entities[1].guard_target_id = None;
    let (_, replacements) = review(&active);
    assert!(
        matches!(replacements.as_slice(), [SimCommand::Guard { target_entity_id, .. }] if *target_entity_id == escort)
    );
}
fn open_point(view: &PlayerView, desired: Vec2i) -> Vec2i {
    let (x, y) = (
        (desired.x / 1000).clamp(1, view.map_width - 2),
        (desired.y / 1000).clamp(1, view.map_height - 2),
    );
    (-4..=4)
        .flat_map(|dy| (-4..=4).map(move |dx| (x + dx, y + dy)))
        .filter(|&(tx, ty)| {
            tx > 0
                && ty > 0
                && tx + 1 < view.map_width
                && ty + 1 < view.map_height
                && !matches!(
                    view.tile_terrain(tx, ty),
                    Some(TerrainType::DeepWater | TerrainType::Rock)
                )
        })
        .min_by_key(|&(tx, ty)| ((tx - x).pow(2) + (ty - y).pow(2), ty, tx))
        .map_or(desired, |(tx, ty)| Vec2i {
            x: tx * 1000 + 500,
            y: ty * 1000 + 500,
        })
}

impl Campaign {
    pub(super) fn hunters(
        &mut self,
        view: &PlayerView,
        home: &VisibleEntityView,
        rule: &CaptureMechanic,
        escorts: &BTreeSet<u32>,
        field: &BTreeSet<u32>,
        out: &mut Vec<SimCommand>,
    ) {
        let mut hunters: Vec<_> = view
            .own_entities
            .iter()
            .filter(|e| {
                e.hp > 0
                    && e.garrisoned_in_id.is_none()
                    && rule.captor_def_ids.contains(&e.def_id)
                    && !escorts.contains(&e.id)
                    && !field.contains(&e.id)
            })
            .take(10)
            .collect();
        let review = view.tick >= self.next_review;
        let mut guards = BTreeSet::new();
        screen(view, escorts, &hunters, field, &mut guards, out, review);
        self.claimed.extend(&guards);
        hunters.retain(|e| !guards.contains(&e.id));
        self.claimed.extend(hunters.iter().map(|e| e.id));
        if !review || hunters.is_empty() {
            return;
        }
        let altar = view
            .own_entities
            .iter()
            .find(|e| e.hp > 0 && e.is_complete && rule.altar_def_ids.contains(&e.def_id));
        let anchor = altar.unwrap_or(home);
        // Deputies may have made a truce while these soldiers were on the river. Rally a
        // detachment against a real incursion rather than continuing a patrol on the far bank.
        // Movement is legal during a truce; an attack is never sent against a neutral unit.
        if let Some(intruder) = view
            .neutral_entities
            .iter()
            .filter(|e| local_incursion(view, home, e) || local_incursion(view, anchor, e))
            .min_by_key(|e| (distance(&point(e), &point(anchor)), e.id))
        {
            hunters.sort_by_key(|h| (distance(&point(h), &point(intruder)), h.id));
            let guards = hunters.len().div_ceil(2).min(4);
            let destination = open_point(view, point(intruder));
            let ids: Vec<_> = hunters[..guards]
                .iter()
                .filter(|h| distance(&point(h), &destination) > 2500_i64.pow(2))
                .map(|h| h.id)
                .collect();
            if !ids.is_empty() {
                out.push(travel(view, ids, destination));
            }
            hunters.drain(..guards);
            if hunters.is_empty() {
                return;
            }
        }
        let center = medoid(&hunters);
        let captives: BTreeSet<_> = view
            .desktop_city
            .as_ref()
            .and_then(|c| c.mechanics.as_ref())
            .into_iter()
            .flat_map(|h| h.captives.iter().flatten())
            .map(|c| c.entity_id)
            .collect();
        // A quiet border or a mounted raid may offer no eligible prey. Once
        // a party can cover the return journey, look for the first captive
        // on the far flank. Fall back to the short patrol while escorting.
        let first_hunt = view.age == AgeId::Dark && captives.is_empty() && hunters.len() >= 3;
        let short_sortie = altar.is_some()
            && !first_hunt
            && view.age != AgeId::Imperial
            && view.tick < 7 * 60 * SIM_TPS;
        let target = view
            .visible_enemies
            .iter()
            .filter(|e| {
                e.hp > 0
                    && e.garrisoned_in_id.is_none()
                    && e.garrison_count == 0
                    && !captives.contains(&e.id)
                    && view.resolved_defs.get(&e.def_id).is_some_and(|d| {
                        d.kind == EntityKind::Unit && !tagged_any(d, &rule.immune_tags)
                    })
            })
            .filter_map(|e| {
                let threat = danger(view, e);
                let near_home = distance(&point(e), &point(anchor)) <= 14_000_i64.pow(2);
                let support = hunters
                    .iter()
                    .filter(|h| distance(&point(h), &point(e)) < 12_000_i64.pow(2))
                    .count();
                if short_sortie && distance(&point(e), &point(anchor)) > 24_000_i64.pow(2) {
                    return None;
                }
                if !near_home && (altar.is_none() || threat > support.max(2)) {
                    return None;
                }
                let weak =
                    e.hp * 3 <= e.max_hp * 2 || view.resolved_defs[&e.def_id].gatherer.is_some();
                // Do not abandon a close capture to chase an apparently safer
                // worker across a whole village. The threat veto still applies.
                let finish = first_hunt
                    && altar.is_some()
                    && (hunters
                        .iter()
                        .filter(|h| distance(&point(h), &point(e)) <= 6000_i64.pow(2))
                        .take(2)
                        .count()
                        == 2
                        || (e.hp < e.max_hp
                            && hunters.iter().any(|h| {
                                h.target_entity_id == Some(e.id)
                                    && distance(&point(h), &point(e)) <= 4000_i64.pow(2)
                            })));
                let rank = (
                    !near_home,
                    !finish,
                    threat / 2,
                    !weak,
                    distance(&point(e), &point(center)) / 9_000_000,
                    e.hp,
                    e.id,
                );
                Some((rank, e))
            })
            .min_by_key(|(rank, _)| *rank)
            .map(|(_, e)| e);
        if let Some(prey) = target {
            out.extend(attack(view, &hunters, prey));
            return;
        }
        if altar.is_none() {
            return;
        }
        let base = point(anchor);
        let known = view
            .visible_enemies
            .iter()
            .chain(&view.neutral_entities)
            .filter(|e| {
                e.hp > 0
                    && e.owner_id >= 0
                    && e.owner_id != view.player_id
                    && !view.mutually_allied(e.owner_id)
                    && view.resolved_defs.get(&e.def_id).is_some_and(|d| {
                        settlement(d)
                            && d.tags.iter().any(|tag| {
                                matches!(tag.as_str(), "house" | "economic" | "town_center")
                            })
                    })
            })
            .min_by_key(|e| distance(&point(e), &base))
            .map(point)
            .or_else(|| self.enemy_position.clone())
            .unwrap_or_else(|| Vec2i {
                x: view.map_width * 1000 - home.x,
                y: view.map_height * 1000 - home.y,
            });
        let (dx, dy) = (known.x - base.x, known.y - base.y);
        let norm = dx.abs().max(dy.abs()).max(1);
        let side = if (view.tick / 900).is_multiple_of(2) {
            1
        } else {
            -1
        };
        // Sweep the flanks rather than attack-moving straight into a dock or castle that cannot be captured.
        let flank = |delta: i32| (i64::from(delta) * 8500 / i64::from(norm)) as i32;
        let patrol = |advance: i32| {
            open_point(
                view,
                Vec2i {
                    x: base.x + dx * advance / 100 - side * flank(dy),
                    y: base.y + dy * advance / 100 + side * flank(dx),
                },
            )
        };
        let goal = if short_sortie {
            patrol((1_700_000 / norm).min(36))
        } else if hunters.len() < 3 {
            patrol(25)
        } else if view.neutral_entities.iter().any(|e| {
            e.owner_id >= 0
                && e.owner_id != view.player_id
                && !view.mutually_allied(e.owner_id)
                && view.resolved_defs.get(&e.def_id).is_some_and(settlement)
        }) {
            open_point(view, known)
        } else {
            patrol(if first_hunt { 95 } else { 87 })
        };
        let ids: Vec<_> = hunters
            .iter()
            .filter(|e| {
                distance(&point(e), &goal) > 4500_i64.pow(2)
                    && (e.action != EntityActionState::Moving
                        || view.tick.saturating_sub(self.last_hunt_order) > 400)
            })
            .map(|e| e.id)
            .collect();
        if !ids.is_empty() {
            self.last_hunt_order = view.tick;
            out.push(travel(view, ids, goal));
        }
    }
}
