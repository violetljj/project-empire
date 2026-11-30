use super::geography::{capital, trade_hub};
use crate::ai::battlefield::{distance_sq, distance_to_point, square};
use crate::ai::scout_memory::position;
use crate::ai::{TacticalFrame, has_tag};
use crate::engine::VisibleEntityView as Unit;
use empire_contracts::generated::{BuildingAuraDef, EntityDef, EntityKind, ResourceType, Vec2i};
use std::collections::{BTreeMap, BTreeSet};

const FARM: usize = 0;
const FARM_GOLD: usize = 1;
const YARD: usize = 2;
const MINE: usize = 3;

struct Zone<'a> {
    source: &'a Unit,
    reach: i128,
    effects: [i32; 4],
}

impl Zone<'_> {
    fn strongest(zones: &[Self], point: &Vec2i, effect: usize) -> i32 {
        zones
            .iter()
            .filter(|zone| distance_to_point(zone.source, point) <= zone.reach)
            .map(|zone| zone.effects[effect])
            .max()
            .unwrap_or(0)
            .max(0)
    }
}

fn bonuses(aura: &BuildingAuraDef, scale: i32) -> [i32; 4] {
    [
        aura.farm_bonus_pct,
        aura.farm_gold_per_deposit,
        aura.military_train_pct,
        aura.mining_gather_pct,
    ]
    .map(|bonus| bonus.unwrap_or(0) * scale / 100)
}

fn zones<'a>(frame: &TacticalFrame<'a>, plan: &EntityDef) -> Vec<Zone<'a>> {
    let mut copies = BTreeMap::new();
    for unit in frame.own.items() {
        if unit.is_complete
            && frame
                .definition(unit)
                .and_then(|def| def.building_aura.as_ref())
                .is_some_and(|aura| aura.network_scale_per_copy_pct.unwrap_or(0) != 0)
        {
            *copies.entry(unit.def_id.as_str()).or_insert(0) += 1;
        }
    }
    if plan
        .building_aura
        .as_ref()
        .is_some_and(|aura| aura.network_scale_per_copy_pct.unwrap_or(0) != 0)
    {
        *copies.entry(plan.id.as_str()).or_insert(0) += 1;
    }
    frame
        .own
        .items()
        .iter()
        .copied()
        .filter(|unit| unit.is_complete)
        .filter_map(|source| {
            let def = frame
                .definition(source)
                .filter(|def| def.kind == EntityKind::Building)?;
            let (reach, effects) = if let Some(aura) = &def.building_aura {
                let copies = copies.get(def.id.as_str()).copied().unwrap_or(1i32).min(5);
                let scale = 100 + (copies - 1) * aura.network_scale_per_copy_pct.unwrap_or(0);
                (square(aura.radius_tiles * 1000), bonuses(aura, scale))
            } else {
                (
                    square(4500),
                    [
                        15 * i32::from(accepts_food(def)),
                        0,
                        20 * i32::from(has_tag(def, "tech")),
                        0,
                    ],
                )
            };
            effects.iter().any(|&amount| amount != 0).then_some(Zone {
                source,
                reach,
                effects,
            })
        })
        .collect()
}

pub(super) fn accepts_food(def: &EntityDef) -> bool {
    def.drop_off_resources
        .as_ref()
        .is_some_and(|resources| resources.contains(&ResourceType::Food))
}

fn farm(def: &EntityDef) -> bool {
    def.resource_node
        .as_ref()
        .is_some_and(|node| node.is_farm)
}

fn yard(def: &EntityDef) -> bool {
    has_tag(def, "military")
        && def
            .production
            .as_ref()
            .is_some_and(|line| !line.trainable_ids.is_empty())
}

struct GoldCenter<'a> {
    source: &'a Unit,
    reach: i128,
    marginal_gold: i32,
}

pub(super) struct District<'a> {
    pub anchors: Vec<&'a Unit>,
    emitters: Vec<Zone<'a>>,
    effects: [bool; 3],
    pools: Vec<(&'a Unit, i32)>,
    markets: Vec<&'a Unit>,
    mills: Vec<&'a Unit>,
    gold: Vec<GoldCenter<'a>>,
    buildings: Vec<&'a Unit>,
    siblings: Vec<&'a Unit>,
    reach: i128,
    distinct_gold: i32,
}

impl<'a> District<'a> {
    pub fn new(frame: &TacticalFrame<'a>, plan: &EntityDef) -> Self {
        let emitters = zones(frame, plan);
        let aura = plan.building_aura.as_ref();
        let food_drop = !capital(plan) && accepts_food(plan);
        let current_farm = farm(plan);
        let current_yard = yard(plan);
        let buildings: Vec<_> = frame
            .own
            .items()
            .iter()
            .copied()
            .filter(|unit| {
                frame
                    .definition(unit)
                    .is_some_and(|def| def.kind == EntityKind::Building)
            })
            .collect();
        let count = buildings
            .iter()
            .filter(|u| u.is_complete && u.def_id == plan.id)
            .count();
        let scale = 100
            + count.min(4) as i32
                * aura
                    .and_then(|aura| aura.network_scale_per_copy_pct)
                    .unwrap_or(0);
        let amounts = aura.map_or(
            [
                15 * i32::from(food_drop),
                0,
                20 * i32::from(has_tag(plan, "tech")),
                0,
            ],
            |aura| bonuses(aura, scale),
        );
        let mut pools = Vec::new();
        for entity in buildings.iter().copied().chain(frame.resources.reports()) {
            let Some(other) = frame.definition(entity) else {
                continue;
            };
            let gain = |effect| {
                (amounts[effect] - Zone::strongest(&emitters, &position(entity), effect)).max(0)
            };
            let mut value = 0;
            if entity.owner_id == frame.view.player_id {
                if farm(other) {
                    value += gain(FARM) + 5 * gain(FARM_GOLD);
                }
                if other.kind == EntityKind::Building {
                    if yard(other) {
                        value += 2 * gain(YARD);
                    }
                    if let Some(aura) = aura {
                        value += 8
                            * i32::from(has_tag(other, "house"))
                            * aura.gold_per_nearby_house.unwrap_or(0);
                        value += i32::from(!entity.is_complete) * aura.build_speed_pct.unwrap_or(0);
                        value += i32::from(entity.hp < entity.max_hp)
                            * aura.building_heal_per_interval.unwrap_or(0);
                    }
                }
            }
            if other.resource_node.as_ref().is_some_and(|r| {
                matches!(r.resource_type, ResourceType::Gold | ResourceType::Stone)
            }) && entity.resource_remaining.unwrap_or(0) > 0
            {
                value += gain(MINE);
            }
            if value > 0 {
                pools.push((entity, value));
            }
        }
        pools.sort_by_key(|(unit, gain)| (-*gain, unit.id));
        let markets: Vec<_> = buildings
            .iter()
            .copied()
            .filter(|unit| {
                has_tag(plan, "market")
                    && frame.definition(unit).is_some_and(|def| {
                        has_tag(def, "market") && (trade_hub(plan) || trade_hub(def))
                    })
            })
            .collect();
        let mills = buildings
            .iter()
            .copied()
            .filter(|unit| {
                current_farm
                    && unit.is_complete
                    && frame.definition(unit).is_some_and(|def| {
                        def.drop_off_resources.as_deref() == Some(&[ResourceType::Food])
                    })
            })
            .collect();
        let gold: Vec<_> = buildings
            .iter()
            .copied()
            .filter_map(|source| {
                let other = frame.definition(source)?.building_aura.as_ref()?;
                let houses =
                    i32::from(has_tag(plan, "house")) * other.gold_per_nearby_house.unwrap_or(0);
                let different = other.gold_per_nearby_distinct_building.unwrap_or(0);
                if houses == 0 && different == 0 {
                    return None;
                }
                let reach = square(other.radius_tiles * 1000);
                let known = buildings
                    .iter()
                    .any(|unit| unit.def_id == plan.id && distance_sq(unit, source) <= reach);
                Some(GoldCenter {
                    source,
                    reach,
                    marginal_gold: 8 * (houses + i32::from(!known) * different),
                })
            })
            .collect();
        let active = [current_farm, current_farm, current_yard];
        let mut anchors: Vec<&Unit> = Vec::new();
        let related = emitters
            .iter()
            .filter(|zone| {
                active
                    .iter()
                    .zip(zone.effects)
                    .any(|(&applies, amount)| applies && amount != 0)
            })
            .map(|zone| zone.source);
        for unit in related
            .chain(pools.iter().map(|(u, _)| *u))
            .chain(gold.iter().map(|g| g.source))
            .chain(markets.iter().copied())
        {
            if anchors.len() < 6
                && anchors
                    .iter()
                    .all(|other| distance_sq(other, unit) >= square(8000))
            {
                anchors.push(unit);
            }
        }
        let siblings = if frame.profile.is_some()
            && aura.is_some_and(|aura| {
                aura.network_scale_per_copy_pct.unwrap_or(0) != 0
                    || aura.spawn_max_nearby.unwrap_or(0) != 0
            }) {
            buildings
                .iter()
                .copied()
                .filter(|unit| unit.def_id == plan.id)
                .collect()
        } else {
            Vec::new()
        };
        Self {
            anchors,
            emitters,
            effects: active,
            pools,
            markets,
            mills,
            gold,
            buildings,
            siblings,
            reach: aura.map_or(square(4500), |aura| square(aura.radius_tiles * 1000)),
            distinct_gold: aura
                .and_then(|aura| aura.gold_per_nearby_distinct_building)
                .unwrap_or(0),
        }
    }

    pub fn value(&self, frame: &TacticalFrame<'_>, point: &Vec2i) -> i32 {
        let mut value = self
            .effects
            .into_iter()
            .zip([1, 5, 1])
            .enumerate()
            .filter(|(_, (enabled, _))| *enabled)
            .map(|(effect, (_, weight))| weight * Zone::strongest(&self.emitters, point, effect))
            .sum::<i32>();
        value += 3 * i32::from(
            self.mills
                .iter()
                .any(|mill| distance_to_point(mill, point) <= square(4500)),
        );
        value += self
            .pools
            .iter()
            .filter(|(u, _)| distance_to_point(u, point) <= self.reach)
            .map(|(_, gain)| gain)
            .sum::<i32>();
        value += self
            .gold
            .iter()
            .filter(|g| distance_to_point(g.source, point) <= g.reach)
            .map(|g| g.marginal_gold)
            .sum::<i32>();
        if self.distinct_gold != 0 {
            let unique: BTreeSet<_> = self
                .buildings
                .iter()
                .filter(|u| distance_to_point(u, point) <= self.reach)
                .map(|u| u.def_id.as_str())
                .collect();
            value += 8 * 10.min(unique.len() as i32 * self.distinct_gold);
        }
        if let Some(separation) = self
            .siblings
            .iter()
            .map(|s| distance_to_point(s, point))
            .min()
        {
            let cap = self.reach * 2;
            value += (24 * cap.min(separation) / cap.max(1)) as i32;
        }
        value
            + self
                .markets
                .iter()
                .filter(|market| frame.safe_leg(point, &position(market)))
                .map(|m| (distance_to_point(m, point) / 2_000_000).min(90) as i32)
                .max()
                .unwrap_or(0)
    }
}

pub(super) struct CivicDistrict<'a> {
    pub centers: Vec<&'a Unit>,
    pub weight: i32,
}

impl<'a> CivicDistrict<'a> {
    pub fn new(frame: &TacticalFrame<'a>, def: &EntityDef) -> Option<Self> {
        let points = def.prosperity_points.filter(|&points| points != 0)?;
        if frame.rules.micro_depth == 0 {
            return None;
        }
        let centers = frame
            .own
            .items()
            .iter()
            .copied()
            .filter(|unit| {
                unit.is_complete
                    && frame
                        .definition(unit)
                        .is_some_and(|def| has_tag(def, "town_center"))
            })
            .collect();
        let mut district = Self { centers, weight: 0 };
        let copies = frame
            .own
            .items()
            .iter()
            .filter(|unit| unit.def_id == def.id && district.contains(&position(unit)))
            .count() as i32;
        let local = |n: i32| {
            if has_tag(def, "house") {
                8.min(4.min(n) * points)
            } else {
                2.min(n) * points
            }
        };
        let gain = local(copies + 1) - local(copies);
        if gain != 0 {
            district.weight = 4 * gain + 12 * i32::from(copies == 0);
        }
        Some(district)
    }

    pub fn contains(&self, point: &Vec2i) -> bool {
        self.centers
            .iter()
            .any(|center| distance_to_point(center, point) <= square(9000))
    }
}
