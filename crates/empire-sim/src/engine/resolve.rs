use super::{EngineError, World};
use empire_contracts::generated::*;
use serde_json::Value;
use std::collections::BTreeSet;

mod number;
use number::numeric_scaled;
pub(crate) use number::round_content_value;

fn strings(value: &Value) -> impl Iterator<Item = &str> {
    value
        .as_array()
        .into_iter()
        .flatten()
        .filter_map(Value::as_str)
}
fn rank(age: &str) -> i32 {
    match age {
        "feudal" => 1,
        "castle" => 2,
        "imperial" => 3,
        _ => 0,
    }
}
fn apply(
    d: &mut EntityDef,
    m: &Value,
    age: i32,
    research: &BTreeSet<String>,
    power: &mut Option<i32>,
) {
    let target = &m["target"];
    let tags = &d.tags;
    if target["defIds"]
        .as_array()
        .is_some_and(|ids| !ids.is_empty() && !ids.iter().any(|id| id == &d.id))
        || strings(&target["tags"]).any(|t| !tags.iter().any(|s| s == t))
        || strings(&target["notTags"]).any(|t| tags.iter().any(|s| s == t))
    {
        return;
    }
    let cond = &m["condition"];
    if cond["minAge"].as_str().is_some_and(|a| age < rank(a))
        || cond["maxAge"].as_str().is_some_and(|a| age > rank(a))
        || cond["requiresTech"]
            .as_str()
            .is_some_and(|t| !research.contains(t))
    {
        return;
    }
    let path: Vec<_> = m["stat"].as_str().unwrap_or("").split('.').collect();
    if path.as_slice() == ["gatherer", "buildPowerPerTick"]
        && let Some(n) = power
    {
        if let Some(next) = numeric_scaled(*n, m, 1000) {
            *n = next.max(1000);
            if let Some(g) = &mut d.gatherer {
                g.build_power_per_tick = (*n + 500) / 1000;
            }
        }
        return;
    }
    let slot = match path.as_slice() {
        ["populationProvided"] => Some((&mut d.population_provided, i32::MIN)),
        ["trainTicks"] => Some((&mut d.train_ticks, 1)),
        ["visionRadiusTiles"] => Some((&mut d.vision_radius_tiles, 1)),
        ["health", "maxHp"] => d.health.as_mut().map(|h| (&mut h.max_hp, 1)),
        ["health", "armorByClass", k] => d
            .health
            .as_mut()
            .map(|h| (h.armor_by_class.entry((*k).into()).or_default(), i32::MIN)),
        ["resourceNode", "initialAmount"] => {
            d.resource_node.as_mut().map(|r| (&mut r.initial_amount, 1))
        }
        ["locomotion", "speedMilliPerTick"] => d
            .locomotion
            .as_mut()
            .map(|l| (&mut l.speed_milli_per_tick, 1)),
        ["gatherer", "carryCapacity"] => d.gatherer.as_mut().map(|g| (&mut g.carry_capacity, 1)),
        ["gatherer", "buildPowerPerTick"] => d
            .gatherer
            .as_mut()
            .map(|g| (&mut g.build_power_per_tick, 1)),
        ["gatherer", "gatherPerTickMilli", k] => d
            .gatherer
            .as_mut()
            .and_then(|g| g.gather_per_tick_milli.get_mut(*k))
            .map(|v| (v, 1)),
        ["cost", k] => d
            .cost
            .as_mut()
            .and_then(|c| match *k {
                "food" => Some(&mut c.food),
                "wood" => Some(&mut c.wood),
                "gold" => Some(&mut c.gold),
                "stone" => Some(&mut c.stone),
                _ => None,
            })
            .map(|v| (v, 0)),
        ["combat", "primaryAttack", k] => d
            .combat
            .as_mut()
            .and_then(|c| c.weapons.first_mut())
            .map(|w| (w.damage_by_class.entry((*k).into()).or_default(), 0)),
        ["combat", "primaryMaxRangeMilli"] => d
            .combat
            .as_mut()
            .and_then(|c| c.weapons.first_mut())
            .map(|w| (&mut w.max_range_milli, 0)),
        ["garrison", "capacity"] => d.garrison.as_mut().map(|g| (&mut g.capacity, 0)),
        _ => None,
    };
    if let Some((v, min)) = slot
        && let Some(n) = numeric_scaled(*v, m, 1)
    {
        *v = n.max(min)
    }
    if path.as_slice() == ["combat", "primaryMaxRangeMilli"]
        && let Some(c) = &mut d.combat
        && let Some(w) = c.weapons.first()
    {
        c.aggro_range_milli = c.aggro_range_milli.max(w.max_range_milli);
    }
}
impl World {
    pub fn rebuild_resolved_defs(&mut self, pid: i32) -> Result<(), EngineError> {
        let p = self
            .players
            .get(&pid)
            .ok_or_else(|| EngineError(format!("unknown player {pid}")))?;
        let mut mods = Vec::new();
        let mut add = |row: &Value| {
            mods.extend(row["modifiers"].as_array().into_iter().flatten().cloned());
        };
        if let Some(civ) = self.table_row("civilizations", &p.civ_id) {
            add(civ)
        }
        for id in p.chosen_age_branches.values().collect::<BTreeSet<_>>() {
            if let Some(row) = self.table_row("ageBranches", id) {
                add(row)
            }
        }
        if let Some(row) = p
            .economic_policy_id
            .as_ref()
            .and_then(|id| self.table_row("economicPolicies", id))
        {
            add(row)
        }
        if let Some(row) = p
            .doctrine_id
            .as_ref()
            .and_then(|id| self.table_row("doctrines", id))
        {
            add(row)
        }
        let mut techs: Vec<_> = p
            .researched_tech_ids
            .iter()
            .filter_map(|id| self.table_row("techs", id))
            .collect();
        techs.sort_by_key(|t| {
            (
                rank(t["age"].as_str().unwrap_or("")),
                t["id"].as_str().unwrap_or(""),
            )
        });
        for t in &techs {
            add(t)
        }
        let mut defs = self.base_defs.clone();
        super::plots::resolve(self, pid, &mut defs)?;
        let mut build_power = std::collections::BTreeMap::new();
        for d in defs.values_mut() {
            if let Some(city) = &self.residents
                && city.is_town_center(d)
                && let Some(production) = &mut d.production
            {
                production
                    .trainable_ids
                    .retain(|id| id != city.resident_def_id());
            }
            let mut power = d.gatherer.as_ref().map(|g| g.build_power_per_tick * 1000);
            for t in &techs {
                if let Some(rename) = t["displayNameOverrides"][&d.id].as_str() {
                    d.display_name = rename.to_owned();
                }
            }
            for m in &mods {
                apply(d, m, p.age as i32, &p.researched_tech_ids, &mut power)
            }
            crate::mechanics::fortification::apply(self, pid, d);
            if let Some(p) = power {
                build_power.insert(d.id.clone(), p);
            }
        }
        if let Some(variants) = self.span_defs.get_mut(&pid) {
            for (&base_index, sizes) in variants {
                let base = &defs[&self.indexed_definitions[base_index as usize].id];
                for (&(x, y), &mut index) in sizes {
                    if let Some(v) = super::plots::recorded_variant(
                        base,
                        &self.indexed_definitions[base_index as usize],
                        x,
                        y,
                    ) {
                        self.indexed_definitions[index as usize] = v;
                    }
                }
            }
        }
        for e in self.entities.iter_mut().filter(|e| e.owner_id == pid) {
            if let (Some(old), Some(new)) = (
                p.resolved_defs
                    .get(&e.def_id)
                    .and_then(|d| d.health.as_ref()),
                defs[&e.def_id].health.as_ref(),
            ) && old.max_hp != new.max_hp
            {
                let size = e.footprint_tiles_x.zip(e.footprint_tiles_y);
                let hp = size
                    .and_then(|s| {
                        let &index = self
                            .span_defs
                            .get(&pid)?
                            .get(&e.base_definition_index)?
                            .get(&s)?;
                        self.indexed_definitions[index as usize].health.as_ref()
                    })
                    .map_or(new.max_hp, |h| h.max_hp);
                let cap = crate::combat::veteran_hit_points(hp, e.veteran_rank);
                e.hp = (e.hp + cap - e.max_hp).clamp(1, cap);
                e.max_hp = cap;
            }
        }
        if let Some(&index) = self.player_definition_offsets.get(&pid) {
            let start = index as usize;
            for (slot, def) in self.indexed_definitions[start..start + defs.len()]
                .iter_mut()
                .zip(defs.values())
            {
                slot.clone_from(def);
            }
        } else {
            self.player_definition_offsets
                .insert(pid, self.indexed_definitions.len() as u32);
            self.indexed_definitions.extend(defs.values().cloned());
        }
        self.players.get_mut(&pid).expect("seat").build_power_milli =
            std::sync::Arc::new(build_power);
        self.players
            .get_mut(&pid)
            .expect("seat was checked")
            .resolved_defs = std::sync::Arc::new(defs);
        self.building_topology_version += 1;
        Ok(())
    }
}
