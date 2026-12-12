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

#[derive(PartialEq)]
struct Source {
    id: u32,
    owner: i32,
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

#[derive(Default)]
pub struct AuraFrame {
    sources: Vec<Source>,
    cells: BTreeMap<(i32, i32), Vec<usize>>,
}

impl AuraFrame {
    pub(super) fn has_attack_bonus(&self) -> bool {
        self.sources
            .iter()
            .any(|source| source.aura.unit_attack_pct.unwrap_or_default() > 0)
    }

    pub fn refresh(&mut self, world: &World) {
        let mut sources = Vec::new();
        let mut copies: BTreeMap<(i32, &str), i32> = BTreeMap::new();
        let mut keys = Vec::new();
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
            let key = (entity.owner_id, entity.def_id.as_str());
            if aura.network_scale_per_copy_pct.unwrap_or_default() != 0 {
                let count = copies.entry(key).or_default();
                *count = (*count + 1).min(5);
            }
            keys.push(key);
            sources.push(Source {
                id: entity.id,
                owner: entity.owner_id,
                position: point(entity),
                aura: aura.clone(),
                scale: 100,
            });
        }
        for (source, key) in sources.iter_mut().zip(keys) {
            source.scale += (copies.get(&key).copied().unwrap_or(1) - 1)
                * source.aura.network_scale_per_copy_pct.unwrap_or_default();
        }
        if sources == self.sources {
            return;
        }
        self.cells.clear();
        for (index, source) in sources.iter().enumerate() {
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
        self.sources = sources;
    }

    pub fn bonus(&self, target: &Entity, effect: AuraEffect) -> i32 {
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
        for target in world.entities.iter() {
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
