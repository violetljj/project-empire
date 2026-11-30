use super::battlefield::{distance_sq, movement_speed, square};
use super::resource_priorities::{ceil_quotient, resource_parts};
use super::{DifficultyRules, GatherDemand, age_rank};
use crate::engine::VisibleEntityView as Unit;
use empire_contracts::generated::{
    AgeId, EntityDef, EntityDefFootprintShape, ResourceBundle, ResourceType, Vec2i,
};

pub struct HarvestSource<'a> {
    pub node: &'a Unit,
    pub kind: ResourceType,
    pub depot_id: u32,
    pub capacity: i32,
    pub circular: bool,
    pub face_radius: i32,
    pub farm: bool,
    pub haul: i64,
    pub haul_squared: i128,
    pub productivity: i32,
    pub yield_bonus: i32,
    pub rate_pct: i32,
}

pub(super) const RESOURCE_ORDER: [ResourceType; 4] = [
    ResourceType::Food,
    ResourceType::Wood,
    ResourceType::Gold,
    ResourceType::Stone,
];

pub(super) fn resource_index(kind: ResourceType) -> usize {
    match kind {
        ResourceType::Food => 0,
        ResourceType::Wood => 1,
        ResourceType::Gold => 2,
        ResourceType::Stone => 3,
    }
}

/// Largest-remainder allocation with stable food, wood, gold, stone ties.
pub fn worker_quotas(
    workers: usize,
    demand: &GatherDemand,
    sources: &[HarvestSource<'_>],
    logger_floor: usize,
    farmer_floor: usize,
) -> ResourceBundle {
    let count = workers as i64;
    let mut capacity = [0i64; 4];
    let mut wanted = [0i64; 4];
    for source in sources {
        capacity[resource_index(source.kind)] += i64::from(source.capacity);
    }
    let mut mining = count / 2;
    if let Some(demand) = &demand.ore_shortfall {
        for (index, missing) in [(3, demand.stone), (2, demand.gold)] {
            if missing <= 0 {
                continue;
            }
            let crew = ceil_quotient(missing, 150).max(if missing >= 100 { 2 } else { 1 });
            wanted[index] = 4.min(capacity[index]).min(mining).min(crew);
            mining -= wanted[index];
        }
    }
    let remaining = count - wanted[2] - wanted[3];
    wanted[0] = capacity[0].min(remaining).min(farmer_floor as i64);
    wanted[1] = capacity[1]
        .min(remaining - wanted[0])
        .min(logger_floor as i64);
    let mut weights = resource_parts(&demand.weights);
    for i in 0..4 {
        if capacity[i] <= 0 {
            weights[i] = 0;
        }
    }
    let total: i64 = weights.iter().sum();
    if total != 0 {
        let assigned: i64 = wanted.iter().sum();
        for _ in assigned..count {
            let mut need = None;
            for i in 0..4 {
                if wanted[i] >= capacity[i] || weights[i] <= 0 {
                    continue;
                }
                let deficit = weights[i] * count - wanted[i] * total;
                if need.is_none_or(|(_, maximum)| deficit > maximum) {
                    need = Some((i, deficit));
                }
            }
            let Some((index, _)) = need else { break };
            wanted[index] += 1;
        }
    }
    let [food, wood, gold, stone] = wanted.map(|n| n as i32);
    ResourceBundle {
        food,
        wood,
        gold,
        stone,
    }
}

pub fn lumber_crew(
    rules: DifficultyRules,
    age: AgeId,
    available: usize,
    funds: &ResourceBundle,
    next_worker_price: Option<i32>,
) -> usize {
    if available < 4 {
        return 0;
    }
    if rules.micro_depth == 0 {
        return if funds.wood < 200 { available / 4 } else { 0 };
    }
    let wood = i64::from(funds.wood);
    let size = available as i64;
    if wood >= 400.max(size * 25) {
        return available / 7;
    }
    if age == AgeId::Dark {
        return (available + 1) / 3;
    }
    if age_rank(age) >= age_rank(AgeId::Castle) && wood < size * 14 {
        if available >= 28 && i64::from(funds.food) < size * 5 {
            return available / 3;
        }
        return available * 3 / 5;
    }
    if wood < 225.max(size * 12)
        && next_worker_price.is_some_and(|price| price != 0 && funds.food >= price)
    {
        return available / 2;
    }
    (available * 2 + 2) / 5
}

pub fn at_work_face(
    worker: &Unit,
    definition: &EntityDef,
    source: &HarvestSource<'_>,
    node: &EntityDef,
) -> bool {
    let footprint = &node.footprint;
    let radius = definition.footprint.radius_milli.unwrap_or(300);
    if source.farm {
        return distance_sq(worker, source.node) <= square(1100);
    }
    if footprint.shape == EntityDefFootprintShape::Circle {
        return distance_sq(worker, source.node)
            <= square(footprint.radius_milli.unwrap_or(300) + radius + 240);
    }
    let dx = (i64::from(worker.x.abs_diff(source.node.x))
        - i64::from(footprint.tiles_x.unwrap_or(1)) * 500)
        .max(0);
    let dy = (i64::from(worker.y.abs_diff(source.node.y))
        - i64::from(footprint.tiles_y.unwrap_or(1)) * 500)
        .max(0);
    i128::from(dx).pow(2) + i128::from(dy).pow(2) <= square(radius + 380)
}

pub fn approach_distance(worker: &Vec2i, node: &Vec2i) -> i64 {
    let dx = i64::from(worker.x.abs_diff(node.x));
    let dy = i64::from(worker.y.abs_diff(node.y));
    dx.max(dy) + dx.min(dy) * 2 / 5
}

pub fn harvest_cycle(worker: &EntityDef, source: &HarvestSource<'_>) -> Option<i64> {
    let gatherer = worker.gatherer.as_ref()?;
    let key = resource_key(source.kind);
    let rate = gatherer
        .gather_per_tick_milli
        .get(key)
        .copied()
        .unwrap_or(20);
    let yield_ = (100 + i64::from(source.yield_bonus))
        * i64::from(source.rate_pct)
        * i64::from(source.productivity);
    let numerator = i64::from(gatherer.carry_capacity) * 1_000_000_000;
    let denominator = i64::from(rate) * yield_;
    (denominator > 0).then(|| {
        ceil_quotient(numerator, denominator) * i64::from(movement_speed(worker)) + 2 * source.haul
    })
}

pub fn harvest_trip(
    worker: &Unit,
    definition: &EntityDef,
    source: &HarvestSource<'_>,
    load: i32,
    trips: i32,
) -> Option<i64> {
    let from = Vec2i {
        x: worker.x,
        y: worker.y,
    };
    let to = Vec2i {
        x: source.node.x,
        y: source.node.y,
    };
    let cycle = harvest_cycle(definition, source)?;
    Some(approach_distance(&from, &to) + i64::from(trips) * (cycle + i64::from(load) * 1900))
}

pub(super) fn resource_key(kind: ResourceType) -> &'static str {
    match kind {
        ResourceType::Food => "food",
        ResourceType::Wood => "wood",
        ResourceType::Gold => "gold",
        ResourceType::Stone => "stone",
    }
}
