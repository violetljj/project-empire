//! A beachhead is an expedition, not a shuttle: delivered men advance inland,
//! fresh crews rendezvous at home and the field deputy retains the other troops.
use super::river_detail::{pick, ready};
use super::{BOARDING_RETRY, Campaign, attack, combatants, distance, march, point, tagged_any};
use crate::engine::{PlayerView, VisibleEntityView};
use empire_contracts::{
    generated::{EntityActionState, EntityKind, LandingBuffMechanic, SimCommand, Vec2i},
    map::TerrainType,
};
use std::collections::{BTreeMap, BTreeSet};

fn coast(view: &PlayerView, town: &Vec2i) -> Option<Vec2i> {
    let (cx, cy) = (town.x / 1000, town.y / 1000);
    ((cy - 20)..=cy + 20)
        .flat_map(|y| ((cx - 20)..=cx + 20).map(move |x| (x, y)))
        .filter(|&(x, y)| {
            matches!(view.tile_terrain(x, y), Some(t) if !matches!(t, TerrainType::DeepWater | TerrainType::ShallowWater | TerrainType::Rock))
                && [(-1,0),(1,0),(0,-1),(0,1)].iter().any(|&(dx,dy)| {
                    matches!(view.tile_terrain(x+dx,y+dy),Some(TerrainType::DeepWater|TerrainType::ShallowWater))
                })
        })
        .min_by_key(|&(x,y)| ((x-cx).pow(2)+(y-cy).pow(2),y,x))
        .map(|(x,y)| Vec2i { x:x*1000+500, y:y*1000+500 })
}

fn regiment_mates(view: &PlayerView, selected: &[u32]) -> BTreeSet<u32> {
    let groups: BTreeSet<_> = view
        .own_entities
        .iter()
        .filter(|e| selected.contains(&e.id))
        .filter_map(|e| e.regiment_id)
        .collect();
    view.own_entities
        .iter()
        .filter(|e| selected.contains(&e.id) || e.regiment_id.is_some_and(|r| groups.contains(&r)))
        .map(|e| e.id)
        .collect()
}

impl Campaign {
    /// The longship is also marked as military. Identify the same ship before
    /// the field muster and the boarding decision, including on launch day.
    pub(super) fn transport<'a>(&self, view: &'a PlayerView) -> Option<&'a VisibleEntityView> {
        if let Some(id) = self.ship
            && let Ok(i) = view.own_entities.binary_search_by_key(&id, |e| e.id)
            && view.own_entities[i].hp > 0
        {
            return Some(&view.own_entities[i]);
        }
        let landing = super::rules(view)?.landing_buff.as_ref()?;
        view.own_entities.iter().find(|e| {
            e.hp > 0
                && view
                    .resolved_defs
                    .get(&e.def_id)
                    .is_some_and(|d| d.garrison.is_some() && tagged_any(d, &landing.transport_tags))
        })
    }

    pub(super) fn raiders(
        &mut self,
        view: &PlayerView,
        home: &VisibleEntityView,
        rule: &LandingBuffMechanic,
        raid_tags: &[String],
        field: &BTreeSet<u32>,
        out: &mut Vec<SimCommand>,
    ) {
        let mut troops = combatants(view, &rule.unit_tags);
        troops.retain(|e| ready(e) && !field.contains(&e.id));
        let ship = self.transport(view);
        if self.ship != ship.map(|e| e.id) {
            self.ship = ship.map(|e| e.id);
            self.boarding.clear();
            self.crossing = false;
            self.ferry_gap = None;
            self.last_ferry_order = 0;
        }
        self.veterans_ashore.retain(|id| {
            view.own_entities.iter().any(|e| e.id == *id && e.hp > 0)
                || view.own_passengers.contains(id)
        });
        if let Some(ship) = ship {
            // A timed-out boarder can now be sent elsewhere. Never call it
            // back out of the field column on the next ferry retry.
            if ship.garrisoned_ids.is_empty()
                && !self.crossing
                && !self.boarding.is_empty()
                && (!self.arriving(view, ship)
                    || self
                        .boarding
                        .iter()
                        .any(|&id| !troops.iter().any(|e| e.id == id)))
            {
                // Hand a stalled or intercepted party back on this beat, not
                // after its replacement is chosen by the shore patrol.
                troops.retain(|e| !self.boarding.contains(&e.id));
                self.boarding.clear();
                self.ferry_gap = None;
                self.next_ferry = view.tick.saturating_add(600);
            }
            self.boarding
                .retain(|id| !field.contains(id) || ship.garrisoned_ids.contains(id));
            self.ferry(view, home, ship, &troops, out);
            let crew = regiment_mates(view, &self.boarding);
            troops.retain(|e| !crew.contains(&e.id));
            self.claimed.extend(crew);
        } else {
            // Survey in a pair rather than sending the first soldier alone through an
            // enemy town while the other stands at the waterfront with no transport.
            let town = point(home);
            let shore = coast(view, &town);
            if view.tick < 1800 || shore.is_some() {
                let guard: Vec<_> = troops
                    .iter()
                    .copied()
                    .filter(|e| !self.veterans_ashore.contains(&e.id))
                    .collect();
                let guard = pick(view, &guard, 2);
                let ids: Vec<_> = guard.iter().map(|e| e.id).collect();
                self.claimed.extend(&ids);
                troops.retain(|e| !ids.contains(&e.id));
                if view.tick >= self.next_review && !guard.is_empty() {
                    if let Some(threat) = view
                        .visible_enemies
                        .iter()
                        .filter(|e| {
                            e.owner_id >= 0
                                && e.hp > 0
                                && e.garrisoned_in_id.is_none()
                                && distance(&point(e), &town) < 16_000_i64.pow(2)
                        })
                        .min_by_key(|e| (distance(&point(e), &town), e.id))
                    {
                        out.extend(attack(view, &guard, threat));
                    } else {
                        let goal = shore.unwrap_or(Vec2i {
                            x: (3 * town.x + view.map_width * 500) / 4,
                            y: (3 * town.y + view.map_height * 500) / 4,
                        });
                        let resting: Vec<_> = guard
                            .iter()
                            .filter(|e| {
                                e.action == EntityActionState::Idle
                                    && distance(&point(e), &goal) > 2500_i64.pow(2)
                            })
                            .map(|e| e.id)
                            .collect();
                        if !resting.is_empty() {
                            out.push(march(view, resting, goal));
                        }
                    }
                }
            }
        }
        // A beachhead can straddle two banks. A veteran stranded at a landing is
        // not the center of a squad already in an enemy settlement. Give that
        // squad its own economic target and leave the rest on their current mission.
        let sites: Vec<_> = view
            .visible_enemies
            .iter()
            .filter(|e| {
                let def = &view.resolved_defs[&e.def_id];
                e.owner_id >= 0
                    && e.hp > 0
                    && def.kind == EntityKind::Building
                    && tagged_any(def, raid_tags)
            })
            .collect();
        let mut choices: Vec<_> = troops
            .iter()
            .filter_map(|soldier| {
                let (range, site) = sites
                    .iter()
                    .map(|site| (distance(&point(soldier), &point(site)), *site))
                    .min_by_key(|(range, site)| (*range, site.id))?;
                (range < 9000_i64.pow(2)).then_some((range, *soldier, site))
            })
            .collect();
        choices.sort_by_key(|(range, soldier, _)| (*range, soldier.id));
        let ordered: Vec<_> = choices.iter().map(|(_, e, _)| *e).collect();
        let detached = pick(view, &ordered, 6);
        let mut raiding = BTreeSet::new();
        let mut parties = BTreeMap::new();
        for (_, soldier, site) in choices {
            if raiding.len() >= 6 {
                break;
            }
            if raiding.contains(&soldier.id) || !detached.iter().any(|mate| mate.id == soldier.id) {
                continue;
            }
            let mates = regiment_mates(view, &[soldier.id]);
            let (_, party) = parties.entry(site.id).or_insert_with(|| (site, Vec::new()));
            for &mate in &detached {
                if mates.contains(&mate.id) {
                    party.push(mate);
                    raiding.insert(mate.id);
                }
            }
        }
        if view.tick >= self.next_review {
            for (_, (site, party)) in parties {
                out.extend(attack(view, &party, site));
            }
        }
        self.claimed.extend(&raiding);
        troops.retain(|e| !raiding.contains(&e.id));
        let objective = self.scout_goal(view, home);
        troops.sort_by_key(|e| {
            (
                !self.veterans_ashore.contains(&e.id),
                distance(&point(e), &objective),
                e.id,
            )
        });
        let troops = pick(view, &troops, 6usize.saturating_sub(raiding.len()));
        self.claimed.extend(troops.iter().map(|e| e.id));
        if troops.is_empty() || view.tick < self.next_review {
            return;
        }
        let lead = point(troops[0]);
        if let Some(target) = view
            .visible_enemies
            .iter()
            .filter(|e| e.owner_id >= 0 && e.hp > 0 && e.garrisoned_in_id.is_none())
            .filter(|e| distance(&point(e), &lead) < 32_000_i64.pow(2))
            .min_by_key(|e| {
                let d = &view.resolved_defs[&e.def_id];
                let band = if d.kind == EntityKind::Building && tagged_any(d, raid_tags) {
                    0
                } else if d.kind == EntityKind::Unit {
                    1
                } else {
                    2
                };
                (band, distance(&point(e), &lead), e.id)
            })
        {
            out.extend(attack(view, &troops, target));
        } else {
            let march_due = view.tick.saturating_sub(self.last_march) >= 480;
            let ids: Vec<_> = troops
                .iter()
                .filter(|e| {
                    e.action == EntityActionState::Idle
                        || (march_due && e.action == EntityActionState::Moving)
                })
                .map(|e| e.id)
                .collect();
            if !ids.is_empty() {
                self.last_march = view.tick;
                out.push(march(view, ids, objective));
            }
        }
    }

    fn ferry(
        &mut self,
        view: &PlayerView,
        home: &VisibleEntityView,
        ship: &VisibleEntityView,
        troops: &[&VisibleEntityView],
        out: &mut Vec<SimCommand>,
    ) {
        self.claimed.insert(ship.id);
        if self.crossing && ship.garrisoned_ids.is_empty() {
            self.crossing = false;
            self.boarding.clear();
            self.next_ferry = view.tick + 600;
        }
        self.boarding.retain(|id| {
            view.own_entities.iter().any(|e| e.id == *id && e.hp > 0)
                || ship.garrisoned_ids.contains(id)
        });
        if !ship.garrisoned_ids.is_empty() {
            self.claimed.extend(&ship.garrisoned_ids);
            if !self.crossing
                && (self.boarding.len() <= ship.garrisoned_ids.len()
                    || view.tick.saturating_sub(self.last_ferry_order) >= 140)
                || self.crossing && view.tick.saturating_sub(self.last_ferry_order) > 1400
            {
                self.veterans_ashore.extend(&ship.garrisoned_ids);
                self.boarding.clone_from(&ship.garrisoned_ids);
                let destination = self
                    .enemy_position
                    .clone()
                    .unwrap_or_else(|| self.scout_goal(view, home));
                out.push(SimCommand::Ungarrison {
                    player_id: view.player_id,
                    queued: None,
                    building_id: ship.id,
                    target: Some(destination),
                });
                self.last_ferry_order = view.tick;
                self.crossing = true;
            }
            return;
        }
        if self.crossing || view.tick < self.next_ferry {
            return;
        }
        if self.boarding.is_empty() {
            let capacity = view.resolved_defs[&ship.def_id]
                .garrison
                .as_ref()
                .expect("transport has garrison")
                .capacity as usize;
            let mut crew: Vec<_> = troops
                .iter()
                .copied()
                .filter(|e| {
                    !self.veterans_ashore.contains(&e.id)
                        && distance(&point(e), &point(home)) < 28_000_i64.pow(2)
                })
                .collect();
            crew.sort_by_key(|e| {
                (
                    e.regiment_id.is_some(),
                    distance(&point(e), &point(ship)),
                    e.id,
                )
            });
            let applicants = pick(view, &crew, capacity.min(6));
            self.boarding.extend(applicants.iter().map(|e| e.id));
            if Self::pressed(view, ship, &self.boarding) {
                self.boarding.clear();
                self.next_ferry = view.tick.saturating_add(140);
                return;
            }
            self.last_ferry_order = 0;
        }
        if !self.boarding.is_empty()
            && (self.last_ferry_order == 0
                || view.tick.saturating_sub(self.last_ferry_order) > BOARDING_RETRY)
        {
            out.push(SimCommand::Garrison {
                player_id: view.player_id,
                queued: None,
                entity_ids: self.boarding.clone(),
                building_id: ship.id,
            });
            self.last_ferry_order = view.tick;
            self.ferry_gap = self.boarding_gap(view, ship);
        }
    }
}
