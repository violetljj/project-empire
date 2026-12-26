mod validation;
pub(super) use validation::validate;

use std::{
    borrow::Cow,
    collections::{BTreeMap, BTreeSet},
};

use empire_contracts::generated::{
    DesktopHudOfficial, DesktopHudWard, DesktopHudWardCombinations, EntityActionState as Action,
    EntityDef, EntityKind, ResourceType, WardMechanic,
};

use crate::{
    engine::{Entity, World, can_interact, interaction_path},
    math::StateHasher,
    rules::credit_harvest,
};

use super::Mechanics;

type Origin = (i32, i32);
/// Per ward and visit; completed combinations still pay above this base.
pub const MAX_TAXABLE_BUILDINGS: usize = 8;

/// Nearest building lattice point; ties go towards the lower coordinate. Continuous spans,
/// walls and gates keep their tile alignment so a dragged wall has no holes.
pub fn snap_tile(rule: &WardMechanic, def: &EntityDef, x: i32, y: i32) -> (i32, i32) {
    if def.footprint.is_gate
        || def.footprint.variable_span.is_some()
        || def.tags.iter().any(|tag| tag == "wall")
    {
        return (x, y);
    }
    let step = i64::from(rule.snap_step_tiles);
    let snap = |n| {
        let snapped = (i64::from(n) + (step - 1) / 2).div_euclid(step) * step;
        snapped.clamp(i64::from(i32::MIN), i64::from(i32::MAX)) as i32
    };
    (snap(x), snap(y))
}

pub(crate) fn rule(world: &World, owner: i32) -> Option<&WardMechanic> {
    super::rules(world, owner)?.mechanics.ward.as_ref()
}

fn origin(site: &Entity, size: i32) -> Option<Origin> {
    Some((
        site.tile_x?.div_euclid(size) * size,
        site.tile_y?.div_euclid(size) * size,
    ))
}

#[derive(Clone, Default)]
struct District {
    buildings: Vec<u32>,
    tags: BTreeSet<String>,
    tax: i32,
    gather_bps: i32,
    production_bps: i32,
}

impl District {
    fn finish(&mut self, rule: &WardMechanic) {
        self.tax = rule
            .tax_per_building
            .saturating_mul(self.buildings.len().min(MAX_TAXABLE_BUILDINGS) as i32);
        for combination in &rule.combinations {
            if combination
                .required_tags
                .iter()
                .all(|tag| self.tags.contains(tag))
            {
                self.tax = self.tax.saturating_add(rule.tax_per_combination);
                self.gather_bps = self.gather_bps.saturating_add(combination.gather_bonus_bps);
                self.production_bps = self
                    .production_bps
                    .saturating_add(combination.production_bonus_bps);
            }
        }
    }

    fn hud(&self, (tile_x, tile_y): Origin, rule: &WardMechanic) -> DesktopHudWard {
        DesktopHudWard {
            tile_x,
            tile_y,
            building_count: self.buildings.len() as i32,
            combinations: rule
                .combinations
                .iter()
                .map(|combo| DesktopHudWardCombinations {
                    id: combo.id.clone(),
                    matched_tags: combo
                        .required_tags
                        .iter()
                        .filter(|tag| self.tags.contains(*tag))
                        .cloned()
                        .collect(),
                    required_tags: combo.required_tags.clone(),
                })
                .collect(),
        }
    }
}

/// Derived solely from completed building identities, ownership, positions and resolved tags.
#[derive(Clone, Default)]
pub(super) struct Layout {
    topology: u64,
    districts: BTreeMap<(i32, Origin), District>,
}

impl Layout {
    fn build(world: &World) -> Self {
        let mut layout = Self {
            topology: world.building_topology_version,
            ..Self::default()
        };
        for site in world
            .entities
            .roster(crate::engine::Roster::UnitsAndBuildings)
            .filter(|site| site.is_complete && site.hp > 0)
        {
            let Some(rule) = rule(world, site.owner_id) else {
                continue;
            };
            let def = world.get_def_for_entity(site);
            let Some(key) = origin(site, rule.grid_size_tiles) else {
                continue;
            };
            if def.kind != EntityKind::Building {
                continue;
            }
            let district = layout.districts.entry((site.owner_id, key)).or_default();
            if !def
                .tags
                .iter()
                .any(|tag| matches!(tag.as_str(), "wall" | "gate" | "farm"))
            {
                district.buildings.push(site.id);
            }
            district.tags.extend(def.tags.iter().cloned());
        }
        for (&(owner, _), district) in &mut layout.districts {
            district.finish(rule(world, owner).expect("only enabled wards were indexed"));
        }
        layout
    }
}

fn current(world: &World) -> Cow<'_, Layout> {
    world
        .mechanics
        .as_ref()
        .and_then(|state| state.district_layout.as_ref())
        .filter(|frame| frame.topology == world.building_topology_version)
        .map_or_else(|| Cow::Owned(Layout::build(world)), Cow::Borrowed)
}

fn bonuses(world: &World, site: &Entity) -> Option<(i32, i32)> {
    let key = origin(site, rule(world, site.owner_id)?.grid_size_tiles)?;
    let frame = current(world);
    let district = frame.districts.get(&(site.owner_id, key))?;
    Some((district.gather_bps, district.production_bps))
}

pub(crate) fn delivery(world: &World, site: u32, base: i32) -> i32 {
    let bps = world
        .entities
        .get(site)
        .and_then(|e| bonuses(world, e))
        .map_or(0, |b| b.0);
    (i64::from(base) * (10_000 + i64::from(bps)) / 10_000).min(i64::from(i32::MAX)) as i32
}

pub(crate) fn extra_production_ticks(world: &World, site: &Entity) -> i32 {
    let Some((_, bps)) = bonuses(world, site) else {
        return 0;
    };
    let phase = i64::from(world.tick % 10_000);
    (((phase + 1) * i64::from(bps)) / 10_000 - (phase * i64::from(bps)) / 10_000) as i32
}

#[derive(Clone, Default, serde::Deserialize, serde::Serialize)]
pub(super) struct Patrol {
    owner: i32,
    target: Option<u32>,
    collected: i32,
}

fn officials(world: &World, owner: i32, rule: &WardMechanic) -> Vec<u32> {
    world
        .entities
        .owned()
        .filter(|e| {
            e.owner_id == owner && e.def_id == rule.official_def_id && e.is_complete && e.hp > 0
        })
        .map(|e| e.id)
        .collect()
}

pub(super) fn hud(
    world: &World,
    owner: i32,
) -> (Option<Vec<DesktopHudWard>>, Option<Vec<DesktopHudOfficial>>) {
    let Some(rule) = rule(world, owner) else {
        return (None, None);
    };
    let state = world.mechanics.as_ref().expect("ward enabled");
    let districts = current(world)
        .districts
        .iter()
        .filter(|((seat, _), _)| *seat == owner)
        .map(|(&(_, key), district)| district.hud(key, rule))
        .collect();
    let officials = officials(world, owner, rule)
        .into_iter()
        .map(|entity_id| {
            let patrol = state
                .patrols
                .get(&entity_id)
                .filter(|patrol| patrol.owner == owner);
            DesktopHudOfficial {
                entity_id,
                target_entity_id: patrol.and_then(|patrol| patrol.target).filter(|&id| {
                    world
                        .entities
                        .get(id)
                        .is_some_and(|site| site.owner_id == owner && site.hp > 0)
                }),
                tax_collected: patrol.map_or(0, |patrol| patrol.collected),
            }
        })
        .collect();
    (Some(districts), Some(officials))
}

fn walk_or_arrive(
    world: &mut World,
    official: u32,
    district: &District,
    patrol: &mut Patrol,
) -> bool {
    let actor = world.entities.get(official).expect("live official");
    let mut sites: Vec<_> = district
        .buildings
        .iter()
        .filter_map(|&id| world.entities.get(id))
        .collect();
    sites.sort_by_key(|site| (super::estate::distance(actor, site), site.id));
    if let Some(site) = sites.iter().find(|site| can_interact(world, actor, site)) {
        patrol.target = Some(site.id);
        return true;
    }
    for site in sites {
        let route = interaction_path(world, actor, site);
        if !route.is_empty() {
            patrol.target = Some(site.id);
            let actor = world.entities.get_mut(official).expect("live official");
            // A completed rally move can retain a formation slot. The patrol route
            // now owns movement; do not steer it back to that old rally point.
            actor.cancel_march();
            actor.replace_waypoints(route);
            actor.action = Action::Moving;
            return false;
        }
    }
    patrol.target = None;
    false
}

fn visit(world: &mut World, official: u32, assigned: &[&District], patrol: &mut Patrol) {
    let actor = world.entities.get(official).expect("live official");
    // Direct orders, shelter and combat always take precedence over automatic tax collection.
    if actor.action != Action::Idle
        || !actor.waypoints.is_empty()
        || actor.guard_target_id.is_some()
        || !actor.command_queue.is_empty()
        || actor.garrison_order.is_some()
        || actor.transport_landing.is_some()
    {
        return;
    }
    let start = patrol
        .target
        .and_then(|id| assigned.iter().position(|d| d.buildings.contains(&id)))
        .unwrap_or_else(|| {
            // Start where the official actually trained, not at a distant, low-x outpost.
            assigned
                .iter()
                .enumerate()
                .min_by_key(|(_, district)| {
                    district
                        .buildings
                        .iter()
                        .map(|&id| {
                            let site = world.entities.get(id).expect("live district member");
                            super::estate::distance(actor, site)
                        })
                        .min()
                })
                .map_or(0, |(index, _)| index)
        });
    for offset in 0..assigned.len() {
        let index = (start + offset) % assigned.len();
        let district = assigned[index];
        if walk_or_arrive(world, official, district, patrol) {
            credit_harvest(world, patrol.owner, ResourceType::Gold, district.tax);
            patrol.collected = patrol.collected.saturating_add(district.tax);
            // Leave for the next ward now, not one tax period later.
            if assigned.len() > 1 {
                walk_or_arrive(
                    world,
                    official,
                    assigned[(index + 1) % assigned.len()],
                    patrol,
                );
            }
            return;
        }
        if patrol.target.is_some() {
            return;
        }
    }
}

pub(super) fn step(world: &mut World) {
    let Some(state) = world.mechanics.as_ref() else {
        return;
    };
    if !state
        .seats
        .values()
        .any(|seat| seat.mechanics.ward.is_some())
    {
        return;
    }
    let due: Vec<_> = state
        .seats
        .iter()
        .filter_map(|(&owner, seat)| {
            let ward = seat.mechanics.ward.as_ref()?;
            (world.tick.is_multiple_of(ward.tax_interval_ticks as u32)
                && !world.players[&owner].defeated)
                .then_some(owner)
        })
        .collect();
    if due.is_empty()
        && state
            .district_layout
            .as_ref()
            .is_some_and(|layout| layout.topology == world.building_topology_version)
    {
        return;
    }
    let layout = world
        .mechanics
        .as_mut()
        .expect("ward enabled")
        .district_layout
        .take()
        .filter(|layout| layout.topology == world.building_topology_version)
        .unwrap_or_else(|| Layout::build(world));
    let mut patrols = std::mem::take(&mut world.mechanics.as_mut().expect("ward enabled").patrols);
    patrols.retain(|id, patrol| {
        world
            .entities
            .get(*id)
            .is_some_and(|actor| actor.hp > 0 && actor.owner_id == patrol.owner)
    });
    for owner in due {
        let rule = rule(world, owner).expect("due ward");
        let officers: Vec<_> = officials(world, owner, rule)
            .into_iter()
            .filter(|&id| {
                world
                    .entities
                    .get(id)
                    .is_some_and(|e| e.garrisoned_in_id.is_none())
            })
            .collect();
        let districts: Vec<_> = layout
            .districts
            .iter()
            .filter(|((seat, _), _)| *seat == owner)
            .map(|(_, d)| d)
            .collect();
        // Partition rather than paying a ward repeatedly for each additional official.
        for (index, &official) in officers.iter().enumerate() {
            let assigned: Vec<_> = districts
                .iter()
                .copied()
                .skip(index)
                .step_by(officers.len())
                .collect();
            let patrol = patrols.entry(official).or_insert_with(|| Patrol {
                owner,
                ..Patrol::default()
            });
            if assigned.is_empty() {
                patrol.target = None;
            } else {
                visit(world, official, &assigned, patrol);
            }
        }
    }
    let state = world.mechanics.as_mut().expect("ward enabled");
    state.district_layout = Some(layout);
    state.patrols = patrols;
}

pub(super) fn write_hash(state: &Mechanics, hash: &mut StateHasher) {
    if state.patrols.is_empty() {
        return;
    }
    hash.write_string("ward-patrols");
    hash.write_int(state.patrols.len() as i32);
    for (&official, patrol) in &state.patrols {
        hash.write_int(official as i32);
        hash.write_int(patrol.owner);
        hash.write_int(patrol.target.unwrap_or_default() as i32);
        hash.write_int(patrol.collected);
    }
}

#[cfg(test)]
mod tests;
