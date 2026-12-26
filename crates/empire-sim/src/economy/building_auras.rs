use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::generated::{
    BuildingAuraDef, EntityDef, EntityDefFootprintShape, EntityKind, Vec2i,
};

use crate::{
    engine::{Entity, World},
    math::{MILLI_TILE, milli_to_tile},
    nav::{TravelProfile, clear_sweep},
};

use super::{
    gathering::{distance_sq, has_tag},
    world_helpers::{footprint, placement, point, present},
};

#[derive(Clone, Copy)]
pub enum AuraEffect {
    FarmYield,
    FarmGold,
    MilitaryTraining,
    BuildSpeed,
    Mining,
    Attack,
}

struct Source {
    id: u32,
    owner: i32,
    definition: String,
    position: Vec2i,
    aura: BuildingAuraDef,
    scale: i32,
}

impl Source {
    fn radius(&self) -> i32 {
        self.aura.radius_tiles * MILLI_TILE
    }

    fn includes(&self, target: &Entity) -> bool {
        distance_sq(&self.position, &point(target))
            <= u128::from(self.radius().unsigned_abs()).pow(2)
    }

    fn scaled(&self, amount: Option<i32>) -> i32 {
        amount.unwrap_or_default() * self.scale / 100
    }

    fn bonus(&self, effect: AuraEffect) -> i32 {
        self.scaled(match effect {
            AuraEffect::FarmYield => self.aura.farm_bonus_pct,
            AuraEffect::FarmGold => self.aura.farm_gold_per_deposit,
            AuraEffect::MilitaryTraining => self.aura.military_train_pct,
            AuraEffect::BuildSpeed => self.aura.build_speed_pct,
            AuraEffect::Mining => self.aura.mining_gather_pct,
            AuraEffect::Attack => self.aura.unit_attack_pct,
        })
    }
}

const AURA_CELL: i32 = 4 * MILLI_TILE;
const EFFECTS: [AuraEffect; 6] = [
    AuraEffect::FarmYield,
    AuraEffect::FarmGold,
    AuraEffect::MilitaryTraining,
    AuraEffect::BuildSpeed,
    AuraEffect::Mining,
    AuraEffect::Attack,
];
const DIRECT_LIMIT: usize = 12;

// Most cities have at most one or two sources for a given effect. In
// particular, do not look up a cell for every actor to find a lone hero.
struct Field {
    owner: i32,
    x: i32,
    y: i32,
    radius: u32,
    value: i32,
}

impl Field {
    fn applies(&self, target: &Entity) -> bool {
        let dx = self.x.abs_diff(target.x);
        let dy = self.y.abs_diff(target.y);
        self.owner == target.owner_id
            && dx <= self.radius
            && dy <= self.radius
            && u64::from(dx).pow(2) + u64::from(dy).pow(2) <= u64::from(self.radius).pow(2)
    }
}

#[derive(Default)]
pub struct AuraFrame {
    sources: Vec<Source>,
    fields: [Vec<Field>; EFFECTS.len()],
    cells: BTreeMap<(i32, i32), Vec<usize>>,
}

impl AuraFrame {
    pub(super) fn has_attack_bonus(&self) -> bool {
        self.sources
            .iter()
            .any(|source| source.aura.unit_attack_pct.unwrap_or_default() > 0)
    }

    pub fn refresh(&mut self, world: &World) {
        // Roster order is stable. A moving hero changes the field geometry
        // but not a network's copy counts. Stationary sources usually need
        // neither allocations nor a rebuild.
        let mut count = 0;
        let mut moved = false;
        let mut changed = false;
        for entity in world.entities.roster(crate::engine::Roster::Auras) {
            if !entity.is_complete
                || !present(entity)
                || world
                    .players
                    .get(&entity.owner_id)
                    .is_none_or(|owner| owner.defeated)
            {
                continue;
            }
            let def = world.get_def_for_entity(entity);
            let Some(aura) = def.building_aura.as_ref().filter(|_| {
                def.kind == EntityKind::Building
                    || crate::mechanics::fame::is_hero(world, entity.owner_id, &def.id)
            }) else {
                continue;
            };
            let index = count;
            count += 1;
            if let Some(old) = self.sources.get_mut(index)
                && old.id == entity.id
                && old.owner == entity.owner_id
                && old.definition == entity.def_id
                && &old.aura == aura
            {
                if (old.position.x, old.position.y) != (entity.x, entity.y) {
                    old.position = point(entity);
                    moved = true;
                }
                continue;
            }
            changed = true;
            let source = Source {
                id: entity.id,
                owner: entity.owner_id,
                definition: entity.def_id.clone(),
                position: point(entity),
                aura: aura.clone(),
                scale: 100,
            };
            if let Some(slot) = self.sources.get_mut(index) {
                *slot = source;
            } else {
                self.sources.push(source);
            }
        }
        if changed || count != self.sources.len() {
            self.sources.truncate(count);
            let mut copies = BTreeMap::<(i32, &str), i32>::new();
            for source in &self.sources {
                if source.aura.network_scale_per_copy_pct.unwrap_or_default() != 0 {
                    let n = copies
                        .entry((source.owner, &source.definition))
                        .or_default();
                    *n = (*n + 1).min(5);
                }
            }
            if !copies.is_empty() {
                let scales: Vec<_> = self
                    .sources
                    .iter()
                    .map(|source| {
                        let scale = source.aura.network_scale_per_copy_pct.unwrap_or_default();
                        let n = copies
                            .get(&(source.owner, source.definition.as_str()))
                            .copied()
                            .unwrap_or(1);
                        100 + (n - 1) * scale
                    })
                    .collect();
                for (source, scale) in self.sources.iter_mut().zip(scales) {
                    source.scale = scale;
                }
            }
        } else if !moved {
            return;
        }
        for area in &mut self.fields {
            area.clear();
        }
        for source in &self.sources {
            for effect in EFFECTS {
                let value = source.bonus(effect);
                if value > 0 {
                    self.fields[effect as usize].push(Field {
                        owner: source.owner,
                        x: source.position.x,
                        y: source.position.y,
                        radius: source.radius().unsigned_abs(),
                        value,
                    });
                }
            }
        }
        self.cells.clear();
        if self.fields.iter().all(|area| area.len() <= DIRECT_LIMIT) {
            return;
        }
        for (index, source) in self.sources.iter().enumerate() {
            let radius = source.radius();
            for y in (source.position.y - radius).div_euclid(AURA_CELL)
                ..=(source.position.y + radius).div_euclid(AURA_CELL)
            {
                for x in (source.position.x - radius).div_euclid(AURA_CELL)
                    ..=(source.position.x + radius).div_euclid(AURA_CELL)
                {
                    self.cells.entry((x, y)).or_default().push(index);
                }
            }
        }
    }

    pub fn bonus(&self, target: &Entity, effect: AuraEffect) -> i32 {
        let fields = &self.fields[effect as usize];
        if fields.len() <= DIRECT_LIMIT {
            return fields
                .iter()
                .filter(|field| field.applies(target))
                .map(|field| field.value)
                .max()
                .unwrap_or_default();
        }
        let cell = (
            target.x.div_euclid(AURA_CELL),
            target.y.div_euclid(AURA_CELL),
        );
        let best = self
            .cells
            .get(&cell)
            .into_iter()
            .flatten()
            .map(|&index| &self.sources[index])
            .filter(|source| source.owner == target.owner_id && source.includes(target))
            .map(|source| source.bonus(effect))
            .max()
            .unwrap_or_default();
        best.max(0)
    }

    pub fn step(&mut self, world: &mut World) {
        self.refresh(world);
        let elapsed = world.tick + 1;
        let mut healing = BTreeMap::new();
        for source in &self.sources {
            if elapsed.is_multiple_of(60)
                && let Some(prestige) = source.aura.prestige_per60_ticks
                && let Some(owner) = world.players.get_mut(&source.owner)
            {
                owner.prestige = (owner.prestige + source.scaled(Some(prestige))).clamp(0, 100);
            }
            if elapsed.is_multiple_of(40) {
                pulse(world, source, &mut healing);
            }
            if let (Some(interval), Some(def_id)) = (
                source.aura.spawn_interval_ticks,
                &source.aura.spawn_entity_def_id,
            ) && interval > 0
                && elapsed.is_multiple_of(interval as u32)
                && below_spawn_cap(world, source, def_id)
            {
                spawn_nearby(world, source, def_id);
            }
        }
        for (id, amount) in healing {
            if let Some(target) = world.entities.get_mut(id) {
                target.hp = target.max_hp.min(target.hp + amount);
            }
        }
    }
}

fn pulse(world: &mut World, source: &Source, healing: &mut BTreeMap<u32, i32>) {
    let aura = &source.aura;
    let mut gold = source.scaled(aura.passive_gold_per40_ticks);
    let radius_effects = [
        aura.gold_per_nearby_distinct_building,
        aura.gold_per_nearby_house,
        aura.ship_repair_per_interval,
        aura.building_heal_per_interval,
        aura.infantry_heal_per_interval,
    ];
    if radius_effects.into_iter().flatten().any(|value| value != 0) {
        let mut distinct = BTreeSet::new();
        let mut houses = 0;
        // An aura is registered only for a live player and only affects that
        // owner's entities. Static neutral scenery cannot contribute.
        for target in world.entities.owned() {
            if target.owner_id != source.owner || !present(target) || !source.includes(target) {
                continue;
            }
            let def = world.get_def_for_entity(target);
            if target.id != source.id && def.kind == EntityKind::Building && target.is_complete {
                distinct.insert(target.def_id.as_str());
                houses += i32::from(has_tag(def, "house"));
            }
            if target.hp >= target.max_hp {
                continue;
            }
            let amount = if def.kind == EntityKind::Building {
                aura.building_heal_per_interval
            } else if has_tag(def, "ship") {
                aura.ship_repair_per_interval
            } else if def.kind == EntityKind::Unit && has_tag(def, "infantry") {
                aura.infantry_heal_per_interval
            } else {
                None
            };
            if let Some(amount) = amount.filter(|&value| value != 0) {
                let pending = healing.entry(target.id).or_default();
                *pending = (*pending).max(source.scaled(Some(amount)));
            }
        }
        gold += source
            .scaled(
                aura.gold_per_nearby_distinct_building
                    .map(|amount| distinct.len() as i32 * amount),
            )
            .min(10);
        gold += source
            .scaled(aura.gold_per_nearby_house.map(|amount| houses * amount))
            .min(10);
    }
    if gold != 0
        && let Some(owner) = world.players.get_mut(&source.owner)
    {
        owner.resources.gold += gold;
    }
}

fn below_spawn_cap(world: &World, source: &Source, def_id: &str) -> bool {
    source.aura.spawn_max_nearby.is_none_or(|cap| {
        cap > 0
            && world
                .entities
                .iter()
                .filter(|entity| {
                    entity.def_id == def_id
                        && !entity.resource_felled
                        && present(entity)
                        && source.includes(entity)
                })
                .take(cap as usize)
                .count()
                < cap as usize
    })
}

#[derive(Clone, Copy)]
struct Body {
    half_x: i32,
    half_y: i32,
    radius: i32,
}

impl Body {
    fn new(def: &EntityDef, size: (i32, i32)) -> Self {
        if def.footprint.shape == EntityDefFootprintShape::Grid {
            Self {
                half_x: size.0 * MILLI_TILE / 2,
                half_y: size.1 * MILLI_TILE / 2,
                radius: 0,
            }
        } else {
            let animal = has_tag(def, "huntable") || has_tag(def, "herdable");
            Self {
                half_x: 0,
                half_y: 0,
                radius: def
                    .footprint
                    .radius_milli
                    .unwrap_or(300)
                    .max(if animal { 380 } else { 0 }),
            }
        }
    }

    fn overlaps(self, position: &Vec2i, other: &Entity, shape: Self) -> bool {
        let dx = (i64::from(position.x) - i64::from(other.x)).abs()
            - i64::from(self.half_x + shape.half_x);
        let dy = (i64::from(position.y) - i64::from(other.y)).abs()
            - i64::from(self.half_y + shape.half_y);
        let gap = i64::from(self.radius + shape.radius);
        if gap == 0 {
            dx < 0 && dy < 0
        } else {
            dx < gap && dy < gap && dx.max(0).pow(2) + dy.max(0).pow(2) < gap.pow(2)
        }
    }
}

fn spawn_nearby(world: &mut World, source: &Source, def_id: &str) {
    let Some(def) = world.definition(source.owner, def_id) else {
        return;
    };
    let fp = &def.footprint;
    let width = fp.tiles_x.unwrap_or(1);
    let height = fp.tiles_y.unwrap_or(1);
    let (offset_x, offset_y) = (width * MILLI_TILE / 2, height * MILLI_TILE / 2);
    let (cx, cy) = (
        milli_to_tile(source.position.x - offset_x),
        milli_to_tile(source.position.y - offset_y),
    );
    let shape = Body::new(def, (width, height));
    let profile = TravelProfile {
        mask: fp.passability_mask,
        radius: shape.radius,
        team: world.players.get(&source.owner).map(|owner| owner.team),
        excluded_tiles: None,
    };
    let occupied: Vec<_> = world
        .entities
        .iter()
        .filter(|entity| present(entity))
        .map(|entity| {
            let def = world.get_def_for_entity(entity);
            (entity, Body::new(def, footprint(entity, def)))
        })
        .collect();
    let mut best = None;
    let mut best_sq = u128::MAX;
    for ring in 0..=world.map.width.max(world.map.height) {
        for y in (cy - ring).max(0)..=(cy + ring).min(world.map.height - height) {
            for x in (cx - ring).max(0)..=(cx + ring).min(world.map.width - width) {
                if (x - cx).abs().max((y - cy).abs()) != ring {
                    continue;
                }
                let point = Vec2i {
                    x: x * MILLI_TILE + offset_x,
                    y: y * MILLI_TILE + offset_y,
                };
                let squared = distance_sq(&point, &source.position);
                if squared >= best_sq {
                    continue;
                }
                let free = if fp.shape == EntityDefFootprintShape::Grid {
                    world
                        .nav
                        .can_place_building(x, y, width, height, fp.placement_rule)
                } else {
                    clear_sweep(&world.nav, &point, &point, profile)
                };
                if free
                    && !occupied
                        .iter()
                        .any(|&(other, body)| shape.overlaps(&point, other, body))
                {
                    best = Some((x, y));
                    best_sq = squared;
                }
            }
        }
        if best_sq <= u128::from((ring * MILLI_TILE).unsigned_abs()).pow(2) {
            break;
        }
    }
    if let Some((x, y)) = best
        && world
            .spawn_entity_at_tile(&placement(def_id.to_owned(), source.owner, x, y), true)
            .is_ok()
    {
        world.recompute_populations();
    }
}
