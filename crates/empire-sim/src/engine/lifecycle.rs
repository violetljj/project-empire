use super::{EngineError, Entity, World};
use crate::nav::is_bridge_prop;
use empire_contracts::{generated::*, map::MapEntityPlacement};
use std::collections::{BTreeMap, BTreeSet};

fn changes_building_topology(def: &EntityDef) -> bool {
    let tag = |name| def.tags.iter().any(|t| t == name);
    def.kind == EntityKind::Building
        || def.kind == EntityKind::Unit
            && tag("military")
            && (tag("house")
                || def.building_aura.is_none()
                    && (tag("tech")
                        || def
                            .drop_off_resources
                            .as_ref()
                            .is_some_and(|r| r.contains(&ResourceType::Food))))
}

impl World {
    /// Replace the static site or mobile camp in place, retaining its identity and health fraction.
    pub(crate) fn transform_camp(&mut self, id: u32, def_id: &str, tile: (i32, i32)) -> bool {
        let Some(old) = self.entities.get(id).filter(|entity| entity.hp > 0) else {
            return false;
        };
        let Some(&base) = self.definition_ids.get(def_id) else {
            return false;
        };
        let owner = old.owner_id;
        let index = self.seat_definition_index(owner, base);
        let target = &self.indexed_definitions[index as usize];
        let source = self.get_def_for_entity(old);
        let footprint = &target.footprint;
        let grid = footprint.shape == EntityDefFootprintShape::Grid;
        let (width, height) = (
            footprint.tiles_x.unwrap_or(1),
            footprint.tiles_y.unwrap_or(1),
        );
        let mut replacement = Entity::new(id, def_id.to_owned(), owner, base);
        replacement.definition_index = index;
        replacement.max_hp = target.health.as_ref().map_or(100, |health| health.max_hp);
        let fraction = 1000 * i64::from(old.hp) / i64::from(old.max_hp.max(1));
        replacement.hp = (fraction * i64::from(replacement.max_hp) / 1000)
            .clamp(1, i64::from(replacement.max_hp)) as i32;
        replacement.is_complete = true;
        replacement.construction_work_total = target.build_ticks.max(1);
        replacement.construction_work_done = replacement.construction_work_total;
        replacement.x = tile.0 * 1000 + width * 500;
        replacement.y = tile.1 * 1000 + height * 500;
        let column = replacement.x.div_euclid(1000).clamp(0, self.map.width - 1);
        let row = replacement.y.div_euclid(1000).clamp(0, self.map.height - 1);
        replacement.z = self.map.elevation[(row * self.map.width + column) as usize] * 750;
        replacement.facing_milli_deg = old.facing_milli_deg;
        replacement.stance = if target.kind == EntityKind::Building {
            CombatStance::StandGround
        } else {
            CombatStance::NoAttack
        };
        replacement.turret_upgrade = old.turret_upgrade;
        replacement.tile_x = grid.then_some(tile.0);
        replacement.tile_y = grid.then_some(tile.1);
        let source_stamp = old
            .tile_x
            .zip(old.tile_y)
            .filter(|_| source.footprint.blocks_movement)
            .map(|(x, y)| {
                (
                    x,
                    y,
                    old.footprint_tiles_x
                        .or(source.footprint.tiles_x)
                        .unwrap_or(1),
                    old.footprint_tiles_y
                        .or(source.footprint.tiles_y)
                        .unwrap_or(1),
                )
            });
        if let Some((x, y, width, height)) = source_stamp {
            self.nav.stamp_obstacle(x, y, width, height, -1, None);
        }
        if grid && footprint.blocks_movement {
            self.nav
                .stamp_obstacle(tile.0, tile.1, width, height, 1, None);
        }
        self.entities.rosters.remove(id);
        self.entities
            .rosters
            .add(id, owner, target, replacement.captured());
        *self.entities.get_mut(id).expect("camp was alive") = replacement;
        self.building_topology_version += 1;
        self.recompute_populations();
        self.recompute_prosperity(owner);
        true
    }

    pub fn spawn_entity_at_tile(
        &mut self,
        p: &MapEntityPlacement,
        complete: bool,
    ) -> Result<u32, EngineError> {
        let base_index = self
            .definition_ids
            .get(&p.def_id)
            .copied()
            .ok_or_else(|| EngineError(format!("unknown entity {}", p.def_id)))?;
        let definition_index = self.seat_definition_index(p.owner_id, base_index);
        let def = &self.indexed_definitions[definition_index as usize];
        let fp = &def.footprint;
        let base = (fp.tiles_x.unwrap_or(1), fp.tiles_y.unwrap_or(1));
        let (w, h) = (
            p.footprint_tiles_x.unwrap_or(base.0),
            p.footprint_tiles_y.unwrap_or(base.1),
        );
        let explicit = p.footprint_tiles_x.is_some() || p.footprint_tiles_y.is_some();
        if explicit
            && (!fp.variable_span.as_ref().map_or_else(
                || super::plots::accepts(fp, w, h),
                |r| w.min(h) == 1 && (r.min..=r.max).contains(&w.max(h)),
            ) || p.tile_x < 0
                || p.tile_y < 0
                || w > self.map.width - p.tile_x
                || h > self.map.height - p.tile_y)
        {
            return Err(EngineError(format!("invalid footprint for {}", p.def_id)));
        }
        let id = self.entities.next_id();
        let mut e = Entity::new(id, p.def_id.clone(), p.owner_id, base_index);
        e.definition_index = definition_index;
        let grid = fp.shape == EntityDefFootprintShape::Grid;
        let span = explicit && fp.variable_span.is_some();
        let extra = if span && (w, h) != base {
            w.max(h) - 1
        } else {
            0
        };
        e.x = p.tile_x * 1000 + if grid { w * 500 } else { 500 };
        e.y = p.tile_y * 1000 + if grid { h * 500 } else { 500 };
        let column = (e.x.div_euclid(1000)).clamp(0, self.map.width - 1);
        let row = (e.y.div_euclid(1000)).clamp(0, self.map.height - 1);
        e.z = self.map.elevation[(row * self.map.width + column) as usize] * 750;
        let street = super::plots::open(fp, (w, h));
        let court = fp.quarter_turn == Some(true) || street;
        e.facing_milli_deg = if court {
            // A model faces +Z: an unturned facade spans world X.
            if (w, h) == base || street && w > h {
                90_000
            } else {
                0
            }
        } else if fp.variable_span.is_some() && w != h {
            if h > w { 90000 } else { 0 }
        } else {
            p.facing_milli_deg
        };
        e.tile_x = grid.then_some(p.tile_x);
        e.tile_y = grid.then_some(p.tile_y);
        e.footprint_tiles_x = (span || court).then_some(w);
        e.footprint_tiles_y = (span || court).then_some(h);
        e.max_hp = def.health.as_ref().map_or(100, |c| c.max_hp)
            + extra * fp.variable_span.as_ref().map_or(0, |s| s.extra_tile_hp);
        e.hp = if complete {
            e.max_hp
        } else {
            (e.max_hp / 10).max(1)
        };
        e.is_complete = complete;
        e.construction_work_total = (def.build_ticks
            + extra
                * fp.variable_span
                    .as_ref()
                    .map_or(0, |s| s.extra_tile_build_ticks))
        .max(1);
        e.construction_work_done = if complete {
            e.construction_work_total
        } else {
            0
        };
        e.stance = if def.kind == EntityKind::Unit {
            CombatStance::Aggressive
        } else {
            CombatStance::StandGround
        };
        e.resource_remaining = def.resource_node.as_ref().map(|n| n.initial_amount);
        let gate = fp
            .is_gate
            .then(|| self.players.get(&p.owner_id).map(|pl| pl.team))
            .flatten();
        let wall = def.kind == EntityKind::Building
            && (fp.is_gate || def.tags.iter().any(|t| t == "wall"));
        let stakes = complete && def.tags.iter().any(|t| t == "stakes");
        let blocks = fp.blocks_movement;
        let prosperity = complete
            && (def.prosperity_points.unwrap_or(0) > 0
                || def.tags.iter().any(|t| t == "town_center"));
        if let Some(variant) = super::span::variant(def, w, h) {
            self.register_span(&mut e, (w, h), variant);
        }
        if grid && blocks {
            super::plots::stamp(&mut self.nav, (p.tile_x, p.tile_y), (w, h), 1, gate, street)
        }
        if is_bridge_prop(&p.def_id) {
            self.nav.stamp_bridge(p.tile_x, p.tile_y, w, h, 1)
        }
        self.events.push(SimEvent::EntitySpawned {
            tick: self.tick,
            entity_id: id,
            def_id: p.def_id.clone(),
            owner_id: p.owner_id,
            x: e.x,
            y: e.y,
        });
        self.entities
            .insert(e, &self.indexed_definitions[definition_index as usize]);
        if self
            .base_defs
            .get(&p.def_id)
            .is_some_and(changes_building_topology)
        {
            self.building_topology_version += 1;
        }
        if stakes {
            self.active_terrain_stakes.push(id);
        }
        crate::combat::stamp_tactics_tree(self, id, 1);
        if wall {
            crate::economy::sync_wall_orientations(
                self,
                crate::economy::TileRect {
                    x: p.tile_x,
                    y: p.tile_y,
                    width: w,
                    height: h,
                },
                p.owner_id,
            );
        }
        if prosperity {
            self.recompute_prosperity(p.owner_id)
        }
        Ok(id)
    }
    pub fn recompute_populations(&mut self) {
        for p in self.players.values_mut() {
            p.population = 0;
            p.population_cap = 0;
        }
        for e in self.entities.roster(crate::engine::Roster::Owned) {
            if let Some(p) = self.players.get_mut(&e.owner_id)
                && e.action != EntityActionState::Dead
            {
                let d = &p.resolved_defs[&e.def_id];
                p.population += d.population_cost;
                if e.is_complete {
                    p.population_cap += self
                        .residents
                        .as_ref()
                        .and_then(|city| city.house_support(e.id, d, &self.base_defs[&d.id]))
                        .unwrap_or(d.population_provided);
                }
            }
        }
        for p in self.players.values_mut() {
            p.population_cap = p
                .population_cap
                .min(self.config.max_population_cap.unwrap_or(200));
            if let Some(a) = &mut self.analytics {
                a.record_population(p.player_id, p.population);
            }
        }
    }
    pub fn recompute_prosperity(&mut self, id: i32) {
        let Some(player) = self.players.get(&id) else {
            return;
        };
        let mut counted = BTreeSet::new();
        let mut counts: BTreeMap<&str, i32> = BTreeMap::new();
        let owned: Vec<_> = self
            .entities
            .roster(crate::engine::Roster::UnitsAndBuildings)
            .filter(|e| {
                e.owner_id == id
                    && e.is_complete
                    && e.action != EntityActionState::Dead
                    && player.resolved_defs[&e.def_id].kind == EntityKind::Building
            })
            .collect();
        for center in &owned {
            if !player.resolved_defs[&center.def_id]
                .tags
                .iter()
                .any(|t| t == "town_center")
            {
                continue;
            }
            for site in &owned {
                if player.resolved_defs[&site.def_id]
                    .prosperity_points
                    .unwrap_or(0)
                    > 0
                    && i64::from(site.x - center.x).pow(2) + i64::from(site.y - center.y).pow(2)
                        <= 9000_i64.pow(2)
                    && counted.insert(site.id)
                {
                    *counts.entry(&site.def_id).or_default() += 1;
                }
            }
        }
        let score = counts
            .iter()
            .map(|(k, &n)| {
                let d = &player.resolved_defs[*k];
                let points = d.prosperity_points.unwrap_or(0);
                if d.tags.iter().any(|t| t == "house") {
                    (n.min(4) * points).min(8)
                } else {
                    n.min(2) * points
                }
            })
            .sum();
        let tier = self
            .registry
            .table("prosperityTiers")
            .into_iter()
            .flatten()
            .filter_map(|t| {
                let tier = t["tier"].as_i64()? as i32;
                (score >= t["minScore"].as_i64()? as i32 && counts.len() as i32 >= tier * 2 - 1)
                    .then_some(tier)
            })
            .max()
            .unwrap_or(0);
        let p = self.players.get_mut(&id).expect("seat exists");
        p.prosperity_score = score;
        p.prosperity_tier = tier;
    }
    pub fn release_garrison(&mut self, host: u32, selected: Option<&BTreeSet<u32>>) {
        if self.entities.get(host).is_some_and(|e| {
            self.get_def_for_entity(e)
                .tags
                .iter()
                .any(|t| t == "transport")
        }) {
            super::transport::release(self, host, selected);
        } else {
            crate::economy::release_selected_garrison(self, host, selected);
        }
    }
    pub fn kill_entity(&mut self, id: u32) {
        self.remove_entity(id, false, false);
    }
    pub fn deplete_resource(&mut self, id: u32) {
        self.remove_entity(id, true, false);
    }
    pub fn replace_wall(&mut self, id: u32) {
        self.remove_entity(id, false, true);
    }
    fn remove_entity(&mut self, id: u32, depleted: bool, replacement: bool) {
        if self
            .entities
            .get(id)
            .is_none_or(|e| e.action == EntityActionState::Dead)
        {
            return;
        }
        crate::combat::stamp_tactics_tree(self, id, -1);
        let Some(e) = self.entities.mark_dead(id) else {
            return;
        };
        crate::mechanics::veterancy::removed(self, &e);
        if self
            .base_defs
            .get(&e.def_id)
            .is_some_and(changes_building_topology)
        {
            self.building_topology_version += 1;
        }
        self.active_terrain_stakes.retain(|&s| s != id);
        self.carried_farm_ids.remove(&id);
        let d = self.get_def_for_entity(&e);
        let kind = d.kind;
        let wall = kind == EntityKind::Building
            && (d.footprint.is_gate || d.tags.iter().any(|t| t == "wall"));
        let (w, h) = (
            e.footprint_tiles_x.or(d.footprint.tiles_x).unwrap_or(1),
            e.footprint_tiles_y.or(d.footprint.tiles_y).unwrap_or(1),
        );
        if let (Some(x), Some(y)) = (e.tile_x, e.tile_y) {
            if d.footprint.blocks_movement
                && (!depleted
                    || d.resource_node
                        .as_ref()
                        .is_some_and(|r| r.clears_obstacle_on_deplete))
            {
                let team = d
                    .footprint
                    .is_gate
                    .then(|| self.players.get(&e.owner_id).map(|p| p.team))
                    .flatten();
                let street = super::plots::open(&d.footprint, (w, h));
                super::plots::stamp(&mut self.nav, (x, y), (w, h), -1, team, street);
            }
            if is_bridge_prop(&e.def_id) {
                self.nav.stamp_bridge(x, y, w, h, -1);
            }
        }
        if let Some(host) = e.garrisoned_in_id.and_then(|id| self.entities.get_mut(id)) {
            host.garrisoned_ids.retain(|&u| u != id);
            if host.carrying_relic_id == Some(id) {
                host.carrying_relic_id = None;
            }
        }
        // Cleanup removes every asset of an eliminated seat, including an
        // untouched capital. Keep the death events and world identical, but
        // do not turn that bookkeeping (or a wall upgrade) into casualties.
        let cleanup = self.config.ruleset == Some(RulesetId::DesktopV1)
            && (replacement || self.players.get(&e.owner_id).is_some_and(|p| p.defeated));
        if !depleted
            && !cleanup
            && let Some(a) = &mut self.analytics
        {
            a.record_loss(e.owner_id, kind);
        }
        if !depleted && !replacement && crate::economy::has_battlements(self.get_def_for_entity(&e))
        {
            let area = (
                "wall_breach".to_owned(),
                e.x.div_euclid(8000),
                e.y.div_euclid(8000),
            );
            if self.config.retain_history != Some(false)
                && self
                    .tactical_callouts
                    .get(&area)
                    .is_none_or(|last| self.tick.saturating_sub(*last) >= 40)
            {
                self.tactical_callouts.insert(area, self.tick);
                self.events.push(SimEvent::TacticalCallout {
                    tick: self.tick,
                    kind: SimEventTacticalCalloutKind::WallBreach,
                    x: e.x,
                    y: e.y,
                    value: None,
                });
            }
            for &uid in &e.garrisoned_ids {
                if let Some(u) = self.entities.get_mut(uid)
                    && u.mounted_on_wall_id == Some(id)
                {
                    u.hp = (u.hp - u.max_hp / 4).max(1);
                }
            }
        }
        self.release_garrison(id, None);
        if self
            .get_def_for_entity(&e)
            .tags
            .iter()
            .any(|t| t == "transport")
        {
            let remaining = self
                .entities
                .get(id)
                .map_or_else(Vec::new, |h| h.garrisoned_ids.clone());
            for uid in remaining {
                self.kill_entity(uid);
            }
        }
        if wall && let (Some(x), Some(y)) = (e.tile_x, e.tile_y) {
            crate::economy::sync_wall_orientations(
                self,
                crate::economy::TileRect {
                    x,
                    y,
                    width: w,
                    height: h,
                },
                e.owner_id,
            );
        }
        if !depleted {
            crate::combat::drop_held_relics(self, id);
        }
        self.recompute_prosperity(e.owner_id);
        self.events.push(if depleted {
            SimEvent::ResourceDepleted {
                tick: self.tick,
                entity_id: id,
                tile_x: e.tile_x.unwrap_or(e.x.div_euclid(1000)),
                tile_y: e.tile_y.unwrap_or(e.y.div_euclid(1000)),
            }
        } else {
            SimEvent::EntityDied {
                tick: self.tick,
                entity_id: id,
                def_id: e.def_id,
                owner_id: e.owner_id,
                x: e.x,
                y: e.y,
            }
        });
    }
    pub fn building_completed(&mut self, id: u32) {
        let Some(e) = self.entities.get_mut(id) else {
            return;
        };
        e.is_complete = true;
        e.hp = e.max_hp;
        let owner = e.owner_id;
        let landmark = e.landmark_age_target;
        let branch = e.landmark_branch_id.clone();
        let event = SimEvent::BuildingCompleted {
            tick: self.tick,
            entity_id: id,
            def_id: e.def_id.clone(),
            owner_id: owner,
        };
        self.building_topology_version += 1;
        if self.entities.get(id).is_some_and(|s| {
            self.get_def_for_entity(s)
                .tags
                .iter()
                .any(|t| t == "stakes")
        }) && !self.active_terrain_stakes.contains(&id)
        {
            self.active_terrain_stakes.push(id);
        }
        self.recompute_populations();
        if let Some(p) = self.players.get_mut(&owner) {
            p.score += 100;
            crate::rules::on_civ_building_complete(self, owner, id);
            self.recompute_prosperity(owner);
            if let Some(age) = landmark {
                crate::rules::apply_age_branch(self, owner, age, branch.as_deref(), Some(id));
            }
        }
        self.events.push(event);
    }
}
