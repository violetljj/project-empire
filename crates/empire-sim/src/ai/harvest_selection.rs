use super::{
    BlockedJob, HarvestSafety, HarvestSource, SpatialBuckets, Worker, distance_sq, position,
    resource_index, square,
};
use crate::ai::{approach_distance, harvest_cycle};
use crate::math::dist_sq_big_int;
use empire_contracts::generated::{EntityDef, ResourceType};
use std::collections::BTreeMap;

pub(super) struct Loads<'source, 'view> {
    patches: &'source SpatialBuckets<&'source HarvestSource<'view>>,
    by_id: &'source BTreeMap<u32, &'source HarvestSource<'view>>,
    collect_crowding: bool,
    occupied: BTreeMap<u32, i32>,
    crowded: BTreeMap<u32, i32>,
}

impl<'source, 'view> Loads<'source, 'view> {
    pub fn new(
        patches: &'source SpatialBuckets<&'source HarvestSource<'view>>,
        by_id: &'source BTreeMap<u32, &'source HarvestSource<'view>>,
        collect_crowding: bool,
    ) -> Self {
        Self {
            patches,
            by_id,
            collect_crowding,
            occupied: BTreeMap::new(),
            crowded: BTreeMap::new(),
        }
    }

    pub fn load(&self, node: u32) -> i32 {
        self.occupied.get(&node).copied().unwrap_or(0)
    }

    pub fn change(&mut self, id: u32, delta: i32) {
        *self.occupied.entry(id).or_default() += delta;
        if !self.collect_crowding {
            return;
        }
        let Some(&patch) = self.by_id.get(&id) else {
            return;
        };
        self.patches.any(&position(patch.node), 1200, |&nearby| {
            if nearby.node.id != id
                && nearby.circular
                && distance_sq(patch.node, nearby.node) < square(1200)
            {
                *self.crowded.entry(nearby.node.id).or_default() += delta;
            }
            false
        });
    }
}

pub(super) struct Selection<'source, 'view> {
    pub by_kind: [Vec<&'source HarvestSource<'view>>; 4],
    indexes: [Option<SpatialBuckets<&'source HarvestSource<'view>>>; 4],
    detailed: bool,
    cycles: BTreeMap<String, CycleCosts>,
    min_haul: [i128; 4],
}

struct CycleCosts {
    by_node: BTreeMap<u32, i64>,
    min: [i64; 4],
}

pub(super) struct Choice<'a, 'source, 'view> {
    pub worker: &'a Worker,
    pub definition: &'a EntityDef,
    pub needs: [(ResourceType, i64); 4],
    pub claimed: Option<u32>,
    pub blocked: Option<&'a BlockedJob>,
    pub loads: &'a Loads<'source, 'view>,
    pub safety: &'a HarvestSafety,
}

struct RatedSource<'source, 'view> {
    source: &'source HarvestSource<'view>,
    need: i64,
    travel: i128,
}

impl<'source, 'view> Selection<'source, 'view> {
    pub fn new(sources: &'source [HarvestSource<'view>], detailed: bool) -> Self {
        let mut by_kind: [Vec<_>; 4] = Default::default();
        let mut min_haul = [i128::MAX; 4];
        for source in sources {
            let kind = resource_index(source.kind);
            by_kind[kind].push(source);
            min_haul[kind] = min_haul[kind].min(source.haul_squared);
        }
        Self {
            by_kind,
            indexes: Default::default(),
            detailed,
            cycles: BTreeMap::new(),
            min_haul,
        }
    }

    pub fn best(
        &mut self,
        choice: Choice<'_, 'source, 'view>,
        safe: impl Fn(&Worker, &Worker) -> bool,
    ) -> Option<&'source HarvestSource<'view>> {
        let here = position(choice.worker);
        let costs = self.detailed.then(|| {
            self.cycles
                .entry(choice.definition.id.clone())
                .or_insert_with(|| {
                    let mut min = [i64::MAX; 4];
                    let mut by_node = BTreeMap::new();
                    for (kind, sources) in self.by_kind.iter().enumerate() {
                        for &source in sources {
                            let cycle =
                                harvest_cycle(choice.definition, source).unwrap_or(i64::MAX / 4096);
                            min[kind] = min[kind].min(cycle);
                            by_node.insert(source.node.id, cycle);
                        }
                    }
                    CycleCosts { by_node, min }
                })
        });
        let mut best = None;
        for (kind, need) in choice.needs {
            if need <= 0
                || best
                    .as_ref()
                    .is_some_and(|best: &RatedSource<'_, '_>| need < best.need)
            {
                break;
            }
            let index = resource_index(kind);
            let trips = if kind == ResourceType::Wood { 3 } else { 1 };
            let consider =
                |source: &'source HarvestSource<'view>,
                 best: &mut Option<RatedSource<'source, 'view>>| {
                    let node = source.node;
                    let load =
                        choice.loads.load(node.id) - i32::from(choice.claimed == Some(node.id));
                    if load >= source.capacity
                        || choice.blocked.is_some_and(|block| {
                            dist_sq_big_int(node.x, node.y, block.point.x, block.point.y)
                                < square(900)
                        })
                    {
                        return;
                    }
                    let travel = if let Some(costs) = &costs {
                        let crowd = choice.loads.crowded.get(&node.id).copied().unwrap_or(0);
                        i128::from(costs.by_node[&node.id])
                            + 1900 * (i128::from(load) + i128::from(crowd))
                            + i128::from(approach_distance(&here, &position(node)) / trips)
                    } else {
                        distance_sq(choice.worker, node)
                            + source.haul_squared
                            + 7_000_000 * i128::from(load)
                    };
                    if best.as_ref().is_some_and(|best| {
                        need == best.need && (travel, node.id) >= (best.travel, best.source.node.id)
                    }) || !safe(choice.worker, node)
                        || source.rate_pct > 100 && choice.safety.exposed(node, choice.worker, 0)
                    {
                        return;
                    }
                    *best = Some(RatedSource {
                        source,
                        need,
                        travel,
                    });
                };
            let sources = &self.by_kind[index];
            if sources.len() <= 24 {
                for &source in sources {
                    consider(source, &mut best);
                }
                continue;
            }
            let buckets = self.indexes[index].get_or_insert_with(|| {
                SpatialBuckets::new(sources.clone(), |s| (s.node.x, s.node.y))
            });
            for &source in buckets.near(&here, 8000) {
                consider(source, &mut best);
            }
            let cutoff = best
                .as_ref()
                .filter(|best| best.need == need)
                .map_or(i128::MAX, |best| {
                    if let Some(costs) = &costs {
                        2 * (best.travel + 1 - i128::from(costs.min[index])).max(0)
                            * i128::from(trips)
                    } else {
                        let squared = (best.travel - self.min_haul[index]).max(0);
                        let floor = squared.isqrt();
                        floor + i128::from(floor * floor != squared)
                    }
                });
            if cutoff <= 8000 {
                continue;
            }
            if cutoff < 32_000 {
                for &source in buckets.near(&here, cutoff as i32) {
                    if distance_sq(choice.worker, source.node) > square(8000) {
                        consider(source, &mut best);
                    }
                }
            } else {
                for &source in sources {
                    if distance_sq(choice.worker, source.node) > square(8000) {
                        consider(source, &mut best);
                    }
                }
            }
        }
        best.map(|best| best.source)
    }
}
