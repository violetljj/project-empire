//! The hegemony ledger for the HUD: the map's public targets and every running clock, each named by
//! civilization and placed relative to this seat. Clocks are public rules (TASK-256); the seat's own
//! standing travels separately in `hegemonyProgress`.

use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::generated::{CivilizationDef, EntityKind};
use empire_sim::{engine::PlayerView, rules::HegemonyTargets};
use serde::Serialize;

#[derive(Clone, Debug, PartialEq, Serialize)]
pub(super) struct Ledger {
    targets: Targets,
    clocks: Vec<Clock>,
    #[serde(rename = "canTrade", skip_serializing_if = "Option::is_none")]
    can_trade: Option<bool>,
    #[serde(skip_serializing_if = "BTreeMap::is_empty")]
    march: BTreeMap<String, [u64; 2]>,
    #[serde(skip_serializing_if = "BTreeMap::is_empty")]
    contacts: BTreeMap<i32, Contact>,
    #[serde(rename = "exposedPosts", skip_serializing_if = "Vec::is_empty")]
    exposed_posts: Vec<String>,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
struct Targets {
    #[serde(skip_serializing_if = "Option::is_none")]
    battle: Option<empire_sim::rules::BattleRule>,
    #[serde(skip_serializing_if = "Option::is_none")]
    routes: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    wealth: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    economy_hold: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    region_permille: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    diplomacy_hold: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    lead_decay: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    council_tick: Option<u32>,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
#[serde(rename_all = "camelCase")]
struct Clock {
    player_id: i32,
    civ: String,
    relation: &'static str,
    #[serde(skip_serializing_if = "Option::is_none")]
    economy: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    diplomacy: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    battle: Option<i32>,
}

/// One currently visible trader per public economic contender. This is a
/// location report, not a peek at their cargo, orders or route eligibility.
#[derive(Clone, Debug, PartialEq, Serialize)]
struct Contact {
    id: u32,
    x: i32,
    y: i32,
    #[serde(skip_serializing_if = "Option::is_none")]
    march: Option<[u64; 2]>,
}

/// Roster access, not today's production queue, age, population or treasury.
/// A scenario can grant traders even where the player cannot train another.
fn can_trade(view: &PlayerView, civs: &[CivilizationDef], blocked: &BTreeSet<String>) -> bool {
    let civ = civs.iter().find(|c| c.id == view.civ_id);
    let enabled = |id: &String| {
        !blocked.contains(id) && civ.is_none_or(|c| !c.disabled_entity_ids.contains(id))
    };
    view.resolved_defs.values().any(|unit| {
        if unit.kind != EntityKind::Unit || !unit.tags.iter().any(|tag| tag == "trade") {
            return false;
        }
        if enabled(&unit.id)
            && view.resolved_defs.values().any(|site| {
                site.kind == EntityKind::Building
                    && site
                        .production
                        .as_ref()
                        .is_some_and(|p| p.trainable_ids.contains(&unit.id))
                    && enabled(&site.id)
                    && !civs.iter().any(|other| {
                        other.id != view.civ_id
                            && (other.unique_building_id.as_ref() == Some(&site.id)
                                || other
                                    .extra_unique_building_ids
                                    .as_ref()
                                    .is_some_and(|ids| ids.contains(&site.id)))
                    })
            })
        {
            return true;
        }
        view.own_entities
            .iter()
            .any(|e| e.hp > 0 && e.def_id == unit.id)
    })
}

/// `None` on maps that play without hegemony.
pub(super) fn ledger(
    targets: Option<HegemonyTargets>,
    view: &PlayerView,
    civs: &[CivilizationDef],
    blocked: &BTreeSet<String>,
) -> Option<Ledger> {
    let t = targets?;
    let civ_name = |player_id: i32| {
        let civ_id = if player_id == view.player_id {
            Some(view.civ_id.as_str())
        } else {
            view.other_players
                .iter()
                .find(|seat| seat.player_id == player_id)
                .map(|seat| seat.civ_id.as_str())
        };
        civ_id.map_or_else(
            || format!("玩家 {}", player_id + 1),
            |id| {
                civs.iter()
                    .find(|civ| civ.id == id)
                    .map_or_else(|| id.to_owned(), |civ| civ.display_name.clone())
            },
        )
    };
    let clocks = view
        .hegemony_countdowns
        .iter()
        .map(|clock| Clock {
            player_id: clock.player_id,
            civ: civ_name(clock.player_id),
            relation: if clock.player_id == view.player_id {
                "own"
            } else if view.allied_player_ids.contains(&clock.player_id) {
                "ally"
            } else {
                "enemy"
            },
            economy: clock.economy,
            diplomacy: clock.diplomacy,
            battle: clock.battle,
        })
        .collect();
    Some(Ledger {
        march: BTreeMap::new(),
        contacts: BTreeMap::new(),
        exposed_posts: Vec::new(),
        targets: Targets {
            battle: t.battle,
            routes: t.guarded_trade_routes,
            wealth: t.wealth,
            economy_hold: t.economy_hold_ticks,
            region_permille: t.region_permille,
            diplomacy_hold: t.diplomacy_hold_ticks,
            lead_decay: t.lead_decay,
            council_tick: t.council_tick,
        },
        clocks,
        can_trade: t
            .guarded_trade_routes
            .map(|_| can_trade(view, civs, blocked)),
    })
}

impl Ledger {
    /// The spread of direct travel times, not a path estimate. Do not inspect
    /// obstacles, targets or movements in fog, or use a rival unit as the origin.
    pub(super) fn with_march(
        mut self,
        view: &PlayerView,
        selected: &BTreeSet<u32>,
        flag_guards: &BTreeMap<String, Vec<u32>>,
    ) -> Self {
        if !self.clocks.iter().any(|c| c.relation == "enemy") {
            return self;
        }
        if self.targets.routes.is_some_and(|n| n > 0) {
            for clock in &self.clocks {
                if clock.relation != "enemy" || clock.economy.is_none() {
                    continue;
                }
                // Stable id, not nearest-to-destination: that could reveal
                // a hidden itinerary. Never fall back to a remembered actor.
                let next = view
                    .visible_enemies
                    .iter()
                    .filter(|e| {
                        e.owner_id == clock.player_id && e.hp > 0 && e.garrisoned_in_id.is_none()
                    })
                    .filter(|e| view.is_visible(e.x.div_euclid(1000), e.y.div_euclid(1000)))
                    .filter(|e| {
                        view.resolved_defs.get(&e.def_id).is_some_and(|d| {
                            d.kind == EntityKind::Unit && d.tags.iter().any(|t| t == "trade")
                        })
                    })
                    .min_by_key(|e| e.id);
                if let Some(cart) = next {
                    self.contacts.insert(
                        clock.player_id,
                        Contact {
                            id: cart.id,
                            x: cart.x,
                            y: cart.y,
                            march: None,
                        },
                    );
                }
            }
        }
        if selected.is_empty() {
            return self;
        }
        for (key, ids) in flag_guards {
            if !ids.is_empty() && ids.iter().all(|id| selected.contains(id)) {
                self.exposed_posts.push(key.clone());
            }
        }
        for unit in view
            .own_entities
            .iter()
            .filter(|u| u.hp > 0 && u.garrisoned_in_id.is_none() && selected.contains(&u.id))
        {
            let Some(def) = view.resolved_defs.get(&unit.def_id) else {
                continue;
            };
            if !def.tags.iter().any(|t| t == "military") {
                continue;
            }
            let Some(speed) = def
                .locomotion
                .as_ref()
                .map(|m| m.speed_milli_per_tick)
                .filter(|&s| s > 0)
            else {
                continue;
            };
            let seconds = |x: i64, y: i64| {
                let dx = x - i64::from(unit.x);
                let dy = y - i64::from(unit.y);
                (dx * dx + dy * dy)
                    .unsigned_abs()
                    .isqrt()
                    .div_ceil(speed as u64 * u64::from(empire_contracts::generated::SIM_TPS))
            };
            for contact in self.contacts.values_mut() {
                let time = seconds(i64::from(contact.x), i64::from(contact.y));
                let pair = contact.march.get_or_insert([time; 2]);
                pair[0] = pair[0].min(time);
                pair[1] = pair[1].max(time);
            }
            for flag in view.regions.iter().flatten() {
                let time = seconds(
                    i64::from(flag.capture_tile.x) * 1000 + 500,
                    i64::from(flag.capture_tile.y) * 1000 + 500,
                );
                let pair = self.march.entry(flag.id.clone()).or_insert([time; 2]);
                pair[0] = pair[0].min(time);
                pair[1] = pair[1].max(time);
            }
        }
        self
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{SimSpeed, blackwood::TEST_REGISTRY, scenarios};

    #[test]
    fn intercept_names_a_visible_trader_but_never_follows_its_memory() {
        let (host, _) =
            scenarios::spawn("hegemony_economy", TEST_REGISTRY, SimSpeed::Normal, true).unwrap();
        let frame = host.sample_view().current;
        let mut view = frame.player_view.as_deref().unwrap().clone();
        let mut cart = view
            .own_entities
            .iter()
            .find(|e| e.def_id == "trade_cart")
            .unwrap()
            .clone();
        cart.id += 50000;
        cart.owner_id = 1;
        let id = cart.id;
        let guards: Vec<u32> = view
            .own_entities
            .iter()
            .filter(|e| e.def_id == "spearman")
            .map(|e| e.id)
            .collect();
        let pick = BTreeSet::from([guards[0]]);
        let posts = BTreeMap::from([
            ("east".into(), vec![guards[0]]),
            ("west".into(), vec![guards[0], id + 10]),
        ]);
        let signal = |view: &PlayerView, selected: &BTreeSet<u32>, rival| {
            let mut ledger = ledger(
                frame.hegemony_targets,
                view,
                &frame.civilization_defs,
                &frame.mechanic_blocked_entities,
            )
            .unwrap();
            ledger.clocks = vec![Clock {
                player_id: 1,
                civ: "rival".into(),
                relation: if rival { "enemy" } else { "ally" },
                economy: Some(300),
                diplomacy: None,
                battle: None,
            }];
            ledger.with_march(view, selected, &posts)
        };
        view.visible_enemies = vec![cart.clone()];
        let q = signal(&view, &pick, true);
        assert_eq!(q.contacts[&1].id, id);
        assert!(q.contacts[&1].march.is_some());
        assert_eq!(q.exposed_posts, ["east"]);
        let q = signal(&view, &BTreeSet::new(), true);
        assert!(q.contacts[&1].march.is_none());
        assert!(q.exposed_posts.is_empty());
        assert!(signal(&view, &pick, false).contacts.is_empty());
        view.visible_enemies[0].garrisoned_in_id = Some(1);
        assert!(signal(&view, &pick, true).contacts.is_empty());
        view.visible_enemies[0] = cart;
        view.visible_enemies[0].x = -1000;
        assert!(signal(&view, &pick, true).contacts.is_empty());
        view.visible_enemies.clear();
        assert!(signal(&view, &pick, true).contacts.is_empty());
    }

    #[test]
    fn a_granted_cart_keeps_the_route_playable_even_if_recruitment_is_blocked() {
        let (host, _) =
            scenarios::spawn("hegemony_economy", TEST_REGISTRY, SimSpeed::Normal, true).unwrap();
        let frame = host.sample_view().current;
        let mut view = frame.player_view.as_deref().unwrap().clone();
        let signal = |view: &PlayerView, blocked| {
            let ledger = ledger(
                frame.hegemony_targets,
                view,
                &frame.civilization_defs,
                blocked,
            )
            .unwrap();
            assert_eq!(ledger.targets.routes, Some(1));
            ledger.can_trade
        };
        let blocked = BTreeSet::from(["trade_cart".to_owned()]);
        assert_eq!(signal(&view, &blocked), Some(true));
        view.own_entities.retain(|e| e.def_id != "trade_cart");
        assert_eq!(signal(&view, &blocked), Some(false));
        assert_eq!(signal(&view, &frame.mechanic_blocked_entities), Some(true));
    }
}
