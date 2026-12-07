//! Home forces stay in their military district. Foundry guards stay near the supply
//! line when threatened; field troops otherwise remain available to the main army.
use super::{
    expeditions::can_enlist,
    placement::{Sites, tile},
};
use crate::engine::{PlayerView, VisibleEntityView};
use empire_contracts::generated::{EntityKind, SimCommand};
use serde::{Deserialize, Serialize};
use std::collections::BTreeSet;
mod equipment;
mod subversion;

fn distance(a: &VisibleEntityView, b: &VisibleEntityView) -> i64 {
    i64::from(a.x - b.x).pow(2) + i64::from(a.y - b.y).pow(2)
}

fn live(e: &VisibleEntityView) -> bool {
    e.hp > 0 && e.is_complete && e.garrisoned_in_id.is_none()
}
fn soldier(view: &PlayerView, e: &VisibleEntityView) -> bool {
    live(e)
        && view.resolved_defs.get(&e.def_id).is_some_and(|d| {
            d.kind == EntityKind::Unit && d.gatherer.is_none() && d.combat.is_some()
        })
}

pub(super) fn project(sites: &Sites, home: &VisibleEntityView) -> Option<SimCommand> {
    let rules = sites.city.rules.as_ref()?;
    let district = rules.district.as_ref()?;
    let view = sites.view;
    if !view
        .own_entities
        .iter()
        .any(|e| e.hp > 0 && district.building_def_ids.contains(&e.def_id))
    {
        let hall = district
            .building_def_ids
            .iter()
            .filter_map(|id| view.resolved_defs.get(id))
            .min_by_key(|def| def.cost.as_ref().map(|c| c.wood + c.stone))?;
        return sites.build(hall, tile(home), 3, 9);
    }
    let walls = rules.fortification.as_ref()?;
    let fortified = |def: &empire_contracts::generated::EntityDef| {
        def.tags.iter().any(|tag| walls.building_tags.contains(tag))
    };
    if view
        .own_entities
        .iter()
        .any(|e| e.hp > 0 && view.resolved_defs.get(&e.def_id).is_some_and(fortified))
    {
        return None;
    }
    let tower = sites
        .city
        .available
        .iter()
        .filter_map(|id| view.resolved_defs.get(id))
        .filter(|d| {
            fortified(d) && d.combat.is_some() && d.age as u8 <= view.age as u8 && sites.affords(d)
        })
        .min_by_key(|d| d.cost.as_ref().map(|c| (c.stone + c.wood, &d.id)))?;
    let (x, y) = tile(home);
    let towards = nearest_threat(view, home, 20)
        .map(tile)
        .unwrap_or((view.map_width / 2, view.map_height / 2));
    sites.build(
        tower,
        (
            x + (towards.0 - x).signum() * 6,
            y + (towards.1 - y).signum() * 6,
        ),
        0,
        4,
    )
}

#[derive(Clone, Debug, Default, Serialize, Deserialize)]
#[serde(default)]
pub(crate) struct Defense {
    reserved: BTreeSet<u32>,
    next_review: u32,
    subversion: subversion::Treasury,
}

impl Defense {
    pub(crate) fn reserved(&self) -> &BTreeSet<u32> {
        &self.reserved
    }

    pub(crate) fn orders(
        &mut self,
        view: &PlayerView,
        economy: bool,
        diplomacy: bool,
        commands: &mut Vec<SimCommand>,
    ) -> BTreeSet<u32> {
        let mut extra = Vec::new();
        if !view.military_delegated {
            self.reserved.clear();
        }
        if let Some(city) = &view.desktop_city
            && let Some(rules) = &city.rules
            && let Some(hud) = &city.mechanics
        {
            if diplomacy
                && let Some(offers) = &hud.subvert
                && let Some(rule) = &rules.subvert
                && let Some(order) = self.subversion.order(view, offers, rule)
            {
                extra.push(order);
            }
            if view.military_delegated
                && economy
                && (rules.district.is_some() || rules.refit.is_some())
            {
                self.reserved.clear();
                let sites = Sites::observe(view, city);
                let review = view.tick >= self.next_review;
                if let Some(districts) = &hud.districts {
                    for district in districts {
                        let Some(headquarters) = view
                            .own_entities
                            .iter()
                            .find(|e| e.id == district.entity_id)
                        else {
                            continue;
                        };
                        let threat = nearest_threat(view, headquarters, district.radius_tiles + 4);
                        let quota = rules.district.as_ref().map_or(1, |d| d.unit_count) as usize;
                        if district.entity_ids.is_empty()
                            && crate::economy::contains(&view.resources, &district.cost)
                            && rules
                                .district
                                .as_ref()
                                .and_then(|d| view.resolved_defs.get(&d.unit_def_id))
                                .is_some_and(|u| {
                                    view.population + quota as i32 * u.population_cost
                                        <= view.population_cap
                                })
                        {
                            extra.push(SimCommand::LevyDistrict {
                                player_id: view.player_id,
                                queued: None,
                                building_id: headquarters.id,
                            });
                        }
                        self.reserved.extend(&district.entity_ids);
                        if review {
                            guard(view, headquarters, &district.entity_ids, threat, &mut extra);
                        }
                    }
                }
                if let Some(refit) = &rules.refit {
                    equipment::prepare(&sites, refit, review, &mut self.reserved, &mut extra);
                    if let Some(chain) = &hud.chain {
                        for furnace in &chain.foundries {
                            let Some(forge) =
                                view.own_entities.iter().find(|e| e.id == furnace.entity_id)
                            else {
                                continue;
                            };
                            let Some((asset, attacker)) = threatened_line(view, hud, forge) else {
                                continue;
                            };
                            let mut army: Vec<_> = view
                                .own_entities
                                .iter()
                                .filter(|e| soldier(view, e) && !self.reserved.contains(&e.id))
                                .collect();
                            army.sort_by_key(|e| (distance(e, asset), e.id));
                            let guard_ids: Vec<_> =
                                army.into_iter().take(6).map(|e| e.id).collect();
                            self.reserved.extend(&guard_ids);
                            if review {
                                guard(view, asset, &guard_ids, Some(attacker), &mut extra);
                            }
                        }
                    }
                }
                if review {
                    self.next_review = view.tick + 96;
                }
            }
        }
        if !self.reserved.is_empty() {
            commands.retain_mut(|c| {
                crate::desktop_ai::coordinator::river_campaign::unclaimed(c, &self.reserved)
            });
        }
        commands.extend(extra);
        self.reserved.clone()
    }
}

/// Defend an actual asset of the operating line: a raider at the far end of a long
/// railroad can destroy the car without approaching the workshop.
fn threatened_line<'a>(
    view: &'a PlayerView,
    hud: &empire_contracts::generated::DesktopHudMechanics,
    forge: &'a VisibleEntityView,
) -> Option<(&'a VisibleEntityView, &'a VisibleEntityView)> {
    if let Some(enemy) = nearest_threat(view, forge, 14) {
        return Some((forge, enemy));
    }
    let line = hud
        .rails
        .as_ref()?
        .iter()
        .find(|line| line.building_id == forge.id)?;
    let assets = line
        .entity_id
        .iter()
        .chain(&line.entity_ids)
        .filter_map(|id| {
            view.own_entities
                .binary_search_by_key(id, |e| e.id)
                .ok()
                .map(|i| &view.own_entities[i])
        });
    assets
        .filter_map(|asset| nearest_threat(view, asset, 6).map(|enemy| (asset, enemy)))
        .min_by_key(|(asset, enemy)| (distance(asset, enemy), asset.id, enemy.id))
}

fn nearest_threat<'a>(
    view: &'a PlayerView,
    building: &VisibleEntityView,
    radius: i32,
) -> Option<&'a VisibleEntityView> {
    view.visible_enemies
        .iter()
        .filter(|e| soldier(view, e) && distance(e, building) <= (1000 * i64::from(radius)).pow(2))
        .min_by_key(|e| (distance(e, building), e.id))
}

fn guard(
    view: &PlayerView,
    facility: &VisibleEntityView,
    ids: &[u32],
    threat: Option<&VisibleEntityView>,
    orders: &mut Vec<SimCommand>,
) {
    if ids.is_empty() {
        return;
    }
    let target = threat.unwrap_or(facility);
    let selected: Vec<_> = view
        .own_entities
        .iter()
        .filter(|e| ids.contains(&e.id) && e.target_entity_id != Some(target.id))
        .map(|e| e.id)
        .collect();
    if selected.is_empty() {
        return;
    }
    orders.push(if threat.is_some() {
        SimCommand::AttackTarget {
            player_id: view.player_id,
            queued: None,
            entity_ids: selected,
            target_entity_id: target.id,
        }
    } else {
        SimCommand::Guard {
            player_id: view.player_id,
            queued: None,
            entity_ids: selected,
            target_entity_id: target.id,
        }
    });
}
