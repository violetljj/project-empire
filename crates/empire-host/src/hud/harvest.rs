//! Local, non-authoritative harvest readout. Sample deliveries on the simulation
//! clock, never wallet deltas or the renderer's (possibly skipped) frames.
use std::collections::{BTreeMap, VecDeque};

use empire_contracts::generated::{
    EntityActionState as Action, ResourceBundle, ResourceType, SIM_TICK_MS,
};
use empire_sim::engine::{PlayerView, VisibleEntityView, World};
use serde::{Deserialize, Serialize};
use serde_json::Value;

use crate::runner::WorldView;

const WINDOW_TICKS: usize = (60_000 / SIM_TICK_MS) as usize;

#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Harvest {
    /// As on the scoreboard: goods unloaded before tribute, not net stock change.
    #[serde(skip_serializing_if = "Option::is_none")]
    last_minute: Option<ResourceBundle>,
    observed_ms: u32,
    /// Assigned posts include workers on delivery and temporarily reserved posts.
    workers: ResourceBundle,
}

/// One runner owns one seat. A load/restart creates a fresh baseline, even when
/// resuming an old match at the same tick. No HUD history enters a save or replay.
pub(crate) struct HarvestWindow {
    viewer: i32,
    samples: VecDeque<(u32, ResourceBundle)>,
    workplaces: BTreeMap<String, ResourceType>,
}

impl HarvestWindow {
    pub(crate) fn new(world: &World, viewer: i32) -> Self {
        Self {
            viewer,
            // Both boundaries: at tick 1200 we still need the tick-0 total.
            samples: VecDeque::with_capacity(WINDOW_TICKS + 1),
            workplaces: if world.residents.is_some() {
                workplace_types(world)
            } else {
                BTreeMap::new()
            },
        }
    }

    pub(crate) fn observe(&mut self, world: &World) {
        let Some(seat) = world
            .analytics
            .as_ref()
            .and_then(|t| t.seat_totals(self.viewer))
        else {
            self.samples.clear();
            return;
        };
        self.record(world.tick, &seat.resources_collected);
    }

    fn record(&mut self, tick: u32, total: &ResourceBundle) {
        if let Some((previous, _)) = self.samples.back() {
            if *previous == tick {
                self.samples.pop_back();
            } else if previous.checked_add(1) != Some(tick) {
                self.samples.clear();
            }
        }
        if self.samples.len() > WINDOW_TICKS {
            self.samples.pop_front();
        }
        self.samples.push_back((tick, total.clone()));
    }

    fn interval(&self) -> Option<(u32, ResourceBundle)> {
        let (start, before) = self.samples.front()?;
        let (end, now) = self.samples.back()?;
        Some((
            (end - start) * SIM_TICK_MS,
            ResourceBundle {
                food: now.food - before.food,
                wood: now.wood - before.wood,
                gold: now.gold - before.gold,
                stone: now.stone - before.stone,
            },
        ))
    }

    pub(crate) fn project(&self, frame: &WorldView) -> Option<Harvest> {
        let view = frame
            .player_view
            .as_deref()
            .filter(|v| v.player_id == self.viewer)?;
        let (observed_ms, last_minute) = self.interval().unzip();
        let mut workers = ResourceBundle {
            food: 0,
            wood: 0,
            gold: 0,
            stone: 0,
        };
        for actor in &view.own_entities {
            if actor.hp <= 0 || actor.action == Action::Dead || actor.owner_id != view.player_id {
                continue;
            }
            let (kind, count) = if let Some(&kind) = self.workplaces.get(&actor.def_id)
                && let Some(staff) = frame
                    .city_entities
                    .get(&actor.id)
                    .and_then(|site| site.workers.as_ref())
            {
                (kind, staff.assigned)
            } else if frame.resident_def_id.as_deref() != Some(actor.def_id.as_str())
                && let Some(kind) = gathering(view, actor)
            {
                (kind, 1)
            } else {
                continue;
            };
            match kind {
                ResourceType::Food => workers.food += count,
                ResourceType::Wood => workers.wood += count,
                ResourceType::Gold => workers.gold += count,
                ResourceType::Stone => workers.stone += count,
            }
        }
        Some(Harvest {
            last_minute,
            observed_ms: observed_ms.unwrap_or_default(),
            workers,
        })
    }
}

/// Non-residents: follow the assigned resource, or the carried goods on the
/// return leg. Never resolve a missing target against the unfiltered world.
fn gathering(view: &PlayerView, worker: &VisibleEntityView) -> Option<ResourceType> {
    if !matches!(
        worker.action,
        Action::Gathering | Action::Returning | Action::Moving
    ) || !view
        .resolved_defs
        .get(&worker.def_id)?
        .tags
        .iter()
        .any(|tag| tag == "villager")
    {
        return None;
    }
    if worker.action == Action::Returning {
        return worker.carry_type.filter(|_| worker.carry_amount > 0);
    }
    let id = worker.gather_target_id?;
    let target = [
        &view.discovered_resources,
        &view.own_entities,
        &view.neutral_entities,
        &view.visible_enemies,
        &view.allied_entities,
    ]
    .into_iter()
    .find_map(|actors| {
        actors
            .binary_search_by_key(&id, |entity| entity.id)
            .ok()
            .map(|i| &actors[i])
    })?;
    Some(
        view.resolved_defs
            .get(&target.def_id)?
            .resource_node
            .as_ref()?
            .resource_type,
    )
}

/// Same declared recipes and override precedence as ResidentRules. The frozen
/// base registry omits desktop triggers, so fall back to the desktop content
/// pack once at session creation. No per-frame JSON or building-ID switches.
fn workplace_types(world: &World) -> BTreeMap<String, ResourceType> {
    fn recipes(triggers: &[Value]) -> Option<&serde_json::Map<String, Value>> {
        triggers
            .iter()
            .rev()
            .filter(|row| row["event"] == "onTick" && row["enabled"] != false)
            .filter_map(|row| row["actions"].as_array())
            .flatten()
            .find(|action| action["type"] == "resident_economy")?["params"]["workplaces"]
            .as_object()
    }
    #[derive(Deserialize)]
    struct Pack {
        triggers: Vec<Value>,
    }
    let pack;
    let rows = if let Some(rows) = world.registry.table("triggers").and_then(recipes) {
        rows
    } else {
        pack = serde_json::from_slice::<Pack>(include_bytes!(
            "../../../../packages/data/src/packs/desktop/content.json"
        ))
        .expect("bundled desktop rules already validated by the engine");
        recipes(&pack.triggers).expect("desktop resident economy")
    };
    rows.iter()
        .filter_map(|(id, rule)| {
            ResourceType::deserialize(&rule["resource"])
                .ok()
                .map(|kind| (id.clone(), kind))
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{EngineRunner, blackwood, hud::HudState, runner::SimRunner};
    use empire_contracts::generated::{RulesetId, WorkPriority, WorkersView};
    use empire_sim::engine::{Engine, Phase, TickSystem};
    use std::sync::Arc;

    #[test]
    fn exact_window_expires_deliveries_and_never_extrapolates_after_a_load() {
        let mut history = HarvestWindow {
            viewer: 0,
            samples: VecDeque::with_capacity(WINDOW_TICKS + 1),
            workplaces: BTreeMap::new(),
        };
        let mut stock = ResourceBundle {
            food: 500,
            wood: 600,
            gold: 700,
            stone: 800,
        };
        let start = 29_000;
        history.record(start, &stock);
        stock.wood += 11;
        history.record(start + 1, &stock);
        history.record(start + 1, &stock);
        let (elapsed, delta) = history.interval().unwrap();
        assert_eq!((elapsed, delta.wood, delta.gold), (SIM_TICK_MS, 11, 0));
        let end = start + WINDOW_TICKS as u32;
        for t in start + 2..=end {
            history.record(t, &stock);
        }
        let (elapsed, delta) = history.interval().unwrap();
        assert_eq!((elapsed, delta.wood), (60_000, 11));
        stock.stone += 7;
        history.record(end + 1, &stock);
        let (elapsed, delta) = history.interval().unwrap();
        assert_eq!((elapsed, delta.wood, delta.stone), (60_000, 0, 7));
        history.record(start, &stock);
        assert_eq!(history.interval().unwrap().0, 0);
    }

    #[test]
    fn wire_reads_only_our_deposits_not_wallet_changes_or_render_frequency() {
        struct Delivery;
        impl TickSystem for Delivery {
            fn run(&mut self, phase: Phase, world: &mut World) {
                if phase == Phase::Economy {
                    let wallet = &mut world.players.get_mut(&0).unwrap().resources;
                    wallet.stone += 100;
                    wallet.gold -= 20;
                    let ledger = world.analytics.as_mut().unwrap();
                    ledger.record_deposit(0, ResourceType::Food, 7);
                    ledger.record_deposit(1, ResourceType::Wood, 99);
                }
            }
        }

        let (registry, config) = blackwood::opening(blackwood::TEST_REGISTRY).unwrap();
        let mut engine = Engine::new(Arc::new(registry), config).unwrap();
        engine
            .world_mut()
            .analytics
            .as_mut()
            .unwrap()
            .record_deposit(0, ResourceType::Gold, 80);
        engine.add_system(Delivery);
        let mut runner = EngineRunner::new(engine, 0);
        runner.tick(&[]);
        runner.tick(&[]);
        let mut frame = WorldView {
            tick: runner.engine().world().tick,
            paused: true,
            ..WorldView::default()
        };
        for _ in 0..2 {
            runner.write_view(&mut frame);
            let hud = HudState::for_frame(&frame, &[], None).unwrap();
            let wire: Value = serde_json::from_str(&hud.wire()).unwrap();
            assert_eq!(wire["harvest"]["observedMs"], 2 * SIM_TICK_MS);
            assert_eq!(
                wire["harvest"]["lastMinute"],
                serde_json::json!({"food":14, "wood":0, "gold":0, "stone":0})
            );
        }
    }

    #[test]
    fn assigned_residents_are_not_counted_again_on_delivery() {
        let (registry, mut config) = blackwood::opening(blackwood::TEST_REGISTRY).unwrap();
        config.ruleset = Some(RulesetId::DesktopV1);
        config.retain_history = Some(false);
        let engine = Engine::new(Arc::new(registry), config).unwrap();
        let mut projection = HarvestWindow::new(engine.world(), 0);
        projection.observe(engine.world());
        let mut frame = WorldView {
            player_view: engine.player_view(0).map(Arc::new),
            resident_def_id: Some(Arc::from("villager")),
            ..WorldView::default()
        };
        let view = Arc::make_mut(frame.player_view.as_mut().unwrap());
        let camp = view
            .own_entities
            .iter_mut()
            .find(|e| e.def_id == "town_center")
            .unwrap();
        camp.def_id = "lumber_camp".into();
        frame.city_entities.entry(camp.id).or_default().workers = Some(WorkersView {
            assigned: 2,
            slots: 3,
            priority: WorkPriority::Normal,
        });
        let mut people = view
            .own_entities
            .iter_mut()
            .filter(|e| e.def_id == "villager");
        let hauling = people.next().unwrap();
        hauling.action = Action::Returning;
        hauling.carry_type = Some(ResourceType::Wood);
        hauling.carry_amount = 8;
        let hidden = people.next().unwrap();
        hidden.action = Action::Gathering;
        hidden.gather_target_id = Some(u32::MAX);
        let harvest = projection.project(&frame).unwrap();
        assert_eq!(harvest.workers.wood, 2);
        assert!(harvest.last_minute.is_none());

        frame.resident_def_id = None;
        frame.city_entities.clear();
        assert_eq!(projection.project(&frame).unwrap().workers.wood, 1);
        frame.player_view = engine.player_view(1).map(Arc::new);
        assert!(projection.project(&frame).is_none());
    }
}
