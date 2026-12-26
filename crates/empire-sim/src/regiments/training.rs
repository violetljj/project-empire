use super::{Regiment, Regiments, living};
use crate::{
    engine::{Entity, World},
    math::{MILLI_TILE, dist_sq_big_int},
    mechanics::herd,
    nav::{TravelProfile, clear_sweep},
    rules::on_civ_unit_spawn,
};
use empire_contracts::{
    generated::{EntityDef, EntityKind, ResourceBundle, Vec2i},
    map::MapEntityPlacement,
};

mod assistance;
pub use assistance::{RefillBlock, ReinforcementHint};

fn scale(cost: &ResourceBundle, count: i32) -> ResourceBundle {
    ResourceBundle {
        food: cost.food.saturating_mul(count),
        wood: cost.wood.saturating_mul(count),
        gold: cost.gold.saturating_mul(count),
        stone: cost.stone.saturating_mul(count),
    }
}

pub fn training_cost(world: &World, def: &EntityDef) -> Option<ResourceBundle> {
    world.regiments.as_ref()?;
    regiment_cost(def)
}

pub fn regiment_cost(def: &EntityDef) -> Option<ResourceBundle> {
    Some(scale(def.cost.as_ref()?, def.regiment.as_ref()?.size))
}

pub fn training_population(world: &World, def: &EntityDef) -> i32 {
    let size = world
        .regiments
        .as_ref()
        .and(def.regiment.as_ref())
        .map_or(1, |r| r.size);
    def.population_cost.saturating_mul(size)
}

pub fn spawn_trained(w: &mut World, building: u32, owner: i32, def_id: &str) -> Option<bool> {
    let def = w.definition(owner, def_id)?;
    let size = usize::try_from(def.regiment.as_ref()?.size).ok()?;
    def.archetype?;
    let r = w.regiments.as_ref()?;
    let tiles = spawn_tiles(
        w,
        building,
        owner,
        def,
        size,
        r.rules.spawn_search_radius_tiles,
        &[],
    );
    if tiles.len() != size || size == 0 {
        return Some(false);
    }
    let mut regiments = w.regiments.take().expect("desktop regiment session");
    let members = spawn(w, owner, def_id, &tiles);
    regiments.register(w, owner, def_id, members);
    w.regiments = Some(regiments);
    w.recompute_populations();
    Some(true)
}

pub(crate) fn spawn(w: &mut World, owner: i32, def_id: &str, tiles: &[Vec2i]) -> Vec<u32> {
    tiles
        .iter()
        .map(|at| {
            let placement = MapEntityPlacement {
                def_id: def_id.into(),
                owner_id: owner,
                tile_x: at.x,
                tile_y: at.y,
                footprint_tiles_x: None,
                footprint_tiles_y: None,
                facing_milli_deg: 0,
            };
            // Definition and walkable unit footprint for every tile were validated before mutation.
            let id = w
                .spawn_entity_at_tile(&placement, true)
                .expect("validated regiment recruit");
            on_civ_unit_spawn(w, owner, id);
            id
        })
        .collect()
}

/// Plan a whole batch before spending or spawning. Prefer the building's front,
/// search outward, reserve room for both existing units and other recruits.
pub(crate) fn spawn_tiles(
    w: &World,
    building: u32,
    owner: i32,
    def: &EntityDef,
    count: usize,
    search: i32,
    reserved: &[(i32, i32, i32)],
) -> Vec<Vec2i> {
    let Some(b) = w.entities.get(building) else {
        return Vec::new();
    };
    let fp = &w.get_def_for_entity(b).footprint;
    let x0 = b.tile_x.unwrap_or(b.x.div_euclid(MILLI_TILE));
    let y0 = b.tile_y.unwrap_or(b.y.div_euclid(MILLI_TILE));
    let width = b.footprint_tiles_x.or(fp.tiles_x).unwrap_or(1);
    let height = b.footprint_tiles_y.or(fp.tiles_y).unwrap_or(1);
    let yard = crate::engine::muster::Yard::producer(w, b, (x0, y0), (width, height));
    let anchor = yard.map_or(
        Vec2i {
            x: (x0 + width / 2) * MILLI_TILE + MILLI_TILE / 2,
            y: (y0 + height) * MILLI_TILE + MILLI_TILE / 2,
        },
        |yard| yard.door(),
    );
    let radius = def.footprint.radius_milli.unwrap_or(300);
    let team = w.players.get(&owner).map(|p| p.team);
    let profile = TravelProfile {
        mask: def.footprint.passability_mask,
        radius,
        team,
        excluded_tiles: None,
    };
    let mut options = Vec::new();
    let mut exits = Vec::new();
    for y in (y0 - search).max(0)..=(y0 + height - 1 + search).min(w.map.height - 1) {
        for x in (x0 - search).max(0)..=(x0 + width - 1 + search).min(w.map.width - 1) {
            if (x0..x0 + width).contains(&x) && (y0..y0 + height).contains(&y) {
                continue;
            }
            let pos = Vec2i {
                x: x * MILLI_TILE + MILLI_TILE / 2,
                y: y * MILLI_TILE + MILLI_TILE / 2,
            };
            if !clear_sweep(&w.nav, &pos, &pos, profile) {
                continue;
            }
            if ((x0..x0 + width).contains(&x) && (y == y0 - 1 || y == y0 + height))
                || ((y0..y0 + height).contains(&y) && (x == x0 - 1 || x == x0 + width))
            {
                exits.push(pos.clone());
            }
            options.push((dist_sq_big_int(pos.x, pos.y, anchor.x, anchor.y), y, x, pos));
        }
    }
    super::outlets::prefer_room(&w.nav, profile, &mut exits);
    if exits.is_empty() {
        return Vec::new();
    }
    let mut occupied = Vec::new();
    let mut guards = Vec::new();
    for e in w
        .entities
        .roster(crate::engine::Roster::UnitsAndBuildings)
        .filter(|e| living(e) && e.garrisoned_in_id.is_none())
    {
        let d = w.get_def_for_entity(e);
        if d.kind != EntityKind::Unit {
            continue;
        }
        occupied.push((e.x, e.y, d.footprint.radius_milli.unwrap_or(300)));
        if w.treaty_remaining_ticks <= 0
            && e.owner_id >= 0
            && e.owner_id != owner
            && (e.x - b.x).abs() < (width + search + 3) * MILLI_TILE
            && (e.y - b.y).abs() < (height + search + 3) * MILLI_TILE
            && d.combat.as_ref().is_some_and(|c| !c.weapons.is_empty())
            && w.players
                .get(&owner)
                .zip(w.players.get(&e.owner_id))
                .is_some_and(|(us, other)| {
                    !other.defeated
                        && crate::rules::hostile(other, us)
                        && !crate::rules::has_truce(us, e.owner_id, w.tick)
                        && !crate::rules::has_truce(other, owner, w.tick)
                })
            && w.is_visible(
                owner,
                e.x.div_euclid(MILLI_TILE),
                e.y.div_euclid(MILLI_TILE),
            )
            && (!e.stealthed || crate::combat::is_entity_visible(w, owner, e))
        {
            guards.push((e.x, e.y));
        }
    }
    // Don't feed one soldier at a time into a visible enemy on the doorstep.
    // Prefer an alternative within three tiles, never bypass the footprint or walls.
    for (dist, _, _, pos) in &mut options {
        if guards
            .iter()
            .any(|&(x, y)| dist_sq_big_int(x, y, pos.x, pos.y) <= i128::from(2 * MILLI_TILE).pow(2))
        {
            *dist += i128::from(3 * MILLI_TILE).pow(2);
        }
    }
    options.sort_unstable_by_key(|&(dist, y, x, _)| {
        (dist, yard.map_or((y, x), |yard| yard.order(x, y)))
    });
    occupied.extend_from_slice(reserved);
    let mut taken = Vec::<Vec2i>::new();
    let mut tiles = Vec::new();
    for (_, y, x, pos) in options {
        if tiles.len() == count {
            break;
        }
        if occupied.iter().any(|&(ox, oy, r)| {
            dist_sq_big_int(ox, oy, pos.x, pos.y) < i128::from(r + radius).pow(2)
        }) || taken.iter().any(|other| {
            dist_sq_big_int(other.x, other.y, pos.x, pos.y) < i128::from(2 * radius).pow(2)
        }) {
            continue;
        }
        if !exits
            .iter()
            .any(|exit| clear_sweep(&w.nav, exit, &pos, profile))
        {
            continue;
        }
        taken.push(pos);
        tiles.push(Vec2i { x, y });
    }
    tiles
}

struct Recruits {
    camp: u32,
    tiles: Vec<Vec2i>,
    cost: ResourceBundle,
    arms: i32,
    animals: Vec<u32>,
}

pub(crate) fn reinforce_price(
    def: &EntityDef,
    profile: &super::config::ArchetypeRule,
) -> ResourceBundle {
    let base = &profile.member_cost;
    let price = &profile.reinforce_cost;
    let Some(resolved) = &def.cost else {
        return price.clone();
    };
    let adjust = |price: i32, base: i32, modified: i32| {
        if base > 0 {
            (i64::from(price) * i64::from(modified) / i64::from(base)).clamp(0, i64::from(i32::MAX))
                as i32
        } else {
            price
        }
    };
    ResourceBundle {
        food: adjust(price.food, base.food, resolved.food),
        wood: adjust(price.wood, base.wood, resolved.wood),
        gold: adjust(price.gold, base.gold, resolved.gold),
        stone: adjust(price.stone, base.stone, resolved.stone),
    }
}
/// Both an existing company and a proposed AI order use this camp test.
pub(crate) fn refill_site(rules: &super::RegimentRules, site: &EntityDef, unit: &str) -> bool {
    site.kind == EntityKind::Building
        && (site.tags.iter().any(|t| rules.reinforce_tags.contains(t))
            || site.tags.iter().any(|t| t == "stable")
                && site
                    .production
                    .as_ref()
                    .is_some_and(|p| p.trainable_ids.iter().any(|id| id == unit)))
}
impl Regiments {
    fn recruit_plan(&self, w: &World, owner: i32, id: u32) -> Result<Recruits, RefillBlock> {
        use RefillBlock as Block;
        let group = self
            .groups
            .get(&id)
            .filter(|g| g.owner == owner)
            .ok_or(Block::Unavailable)?;
        if group.refit_pending(w.tick) {
            return Err(Block::Refit);
        }
        let at = group.center(w).ok_or(Block::Unavailable)?;
        let missing = group.size - group.living(w).count() as i32;
        let seat = w
            .players
            .get(&owner)
            .filter(|p| !p.defeated)
            .ok_or(Block::Unavailable)?;
        let def = w
            .definition(owner, &group.def_id)
            .ok_or(Block::Unavailable)?;
        let room = (seat.population_cap - seat.population).max(0);
        let cost = reinforce_price(def, self.rules.profile(group.archetype));
        let mut count = if def.population_cost > 0 {
            missing.min(room / def.population_cost)
        } else {
            missing
        };
        if missing <= 0 {
            return Err(Block::Unavailable);
        }
        if count <= 0 {
            return Err(Block::Population);
        }
        let arms = crate::mechanics::chain::unit_cost(w, owner, &group.def_id);
        if arms > 0 {
            count = count.min(crate::mechanics::chain::balance(w, owner) / arms);
            if count <= 0 {
                return Err(Block::Arms);
            }
        }
        for (stock, unit_cost) in [
            (seat.resources.food, cost.food),
            (seat.resources.wood, cost.wood),
            (seat.resources.gold, cost.gold),
            (seat.resources.stone, cost.stone),
        ] {
            if unit_cost > 0 {
                count = count.min(stock / unit_cost);
            }
        }
        if count <= 0 {
            return Err(Block::Stock);
        }
        let mut animals = Vec::new();
        let mut animals_per_recruit = 0;
        if let Some(livestock) = herd::livestock_cost(w, owner, def).filter(|cost| cost.count > 0) {
            animals_per_recruit = livestock.count as usize;
            animals = herd::reinforcement_animals(
                w,
                owner,
                &livestock.livestock_def_id,
                (count as usize).saturating_mul(animals_per_recruit),
            );
            count = count.min((animals.len() / animals_per_recruit) as i32);
            if count == 0 {
                return Err(Block::Livestock);
            }
        }
        let radius = i128::from(self.rules.reinforce_radius_milli).pow(2);
        let mut camps: Vec<_> = w
            .entities
            .owned()
            .filter(|e| e.owner_id == owner && living(e) && e.is_complete)
            .filter(|e| refill_site(&self.rules, w.get_def_for_entity(e), &group.def_id))
            .map(|e| (dist_sq_big_int(at.x, at.y, e.x, e.y), e.id))
            .filter(|(distance, _)| *distance <= radius)
            .collect();
        camps.sort_unstable();
        for (_, camp) in camps {
            // A scattered regiment cannot replenish by leaving a single member at a distant camp.
            let host = w.entities.get(camp).expect("reinforcement camp");
            if let Some(territory) = &w.territory
                && territory.occupation_rules().reinforce_owned_region_only
                && !territory.supplies_at_position(&w.map, host.x, host.y, owner)
            {
                continue;
            }
            if !at_camp(group, w, host, radius) {
                continue;
            }
            let tiles = spawn_tiles(
                w,
                camp,
                owner,
                def,
                count as usize,
                self.rules.spawn_search_radius_tiles,
                &[],
            );
            if !tiles.is_empty() {
                let cost = scale(&cost, tiles.len() as i32);
                animals.truncate(tiles.len() * animals_per_recruit);
                return crate::economy::contains(&seat.resources, &cost)
                    .then_some(Recruits {
                        camp,
                        cost,
                        arms: arms.saturating_mul(tiles.len() as i32),
                        tiles,
                        animals,
                    })
                    .ok_or(Block::Stock);
            }
        }
        Err(Block::Camp)
    }
    pub fn reinforce_cost(&self, w: &World, owner: i32, id: u32) -> Option<ResourceBundle> {
        self.recruit_plan(w, owner, id).ok().map(|plan| plan.cost)
    }
    pub(super) fn reinforce(&mut self, w: &mut World, owner: i32, id: u32) -> bool {
        let Ok(plan) = self.recruit_plan(w, owner, id) else {
            return false;
        };
        let group = self.groups.get_mut(&id).expect("reinforcement group");
        crate::mechanics::chain::pay(w, owner, plan.arms);
        crate::economy::spend(
            &mut w
                .players
                .get_mut(&owner)
                .expect("reinforcement owner")
                .resources,
            &plan.cost,
        );
        for animal in plan.animals {
            w.deplete_resource(animal);
        }
        for recruit in spawn(w, owner, &group.def_id, &plan.tiles) {
            let e = w.entities.get_mut(recruit).expect("recruit exists");
            e.stance = group.stance;
            e.formation = group.formation;
            e.tactical_formation = Some(group.formation);
            self.membership.insert(recruit, id);
            group.members.push(recruit);
        }
        w.recompute_populations();
        true
    }
}
fn at_camp(group: &Regiment, w: &World, camp: &Entity, radius: i128) -> bool {
    group.living(w).all(|e| {
        e.garrisoned_in_id.is_none() && dist_sq_big_int(e.x, e.y, camp.x, camp.y) <= radius
    })
}
