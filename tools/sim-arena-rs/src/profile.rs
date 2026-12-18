//! Wall-clock observations are separate from simulation, journals and result hashes.
use crate::report::{GameResult, write_json};
use empire_sim::engine::{Engine, Phase, TickStage};
use serde_json::{Value, json};
use std::{path::Path, time::Instant};

#[derive(Default, Clone)]
struct Cost {
    label: Option<TickStage>,
    ns: u64,
    calls: u32,
    worst_ns: u64,
    worst_tick: u32,
}

fn slot(stage: TickStage) -> usize {
    match stage {
        TickStage::Ai => 0,
        TickStage::Commands => 1,
        TickStage::Finish => 2,
        TickStage::Rules(p) => 3 + p as usize,
        TickStage::Navigation(p) => 4 + Phase::Terms as usize + p as usize,
    }
}

#[derive(Default)]
pub(crate) struct Timings {
    stages: Vec<Cost>,
    windows: Vec<Value>,
    window_ns: u64,
    slowest: (u64, u32),
}

impl Timings {
    pub fn step(
        &mut self,
        engine: &mut Engine,
        orders: &[empire_contracts::generated::SimCommand],
    ) {
        let tick = engine.world().tick;
        let start = Instant::now();
        let mut previous = None;
        let mut last = start;
        let mut mark = |next| {
            let now = Instant::now();
            if let Some(stage) = previous {
                let index = slot(stage);
                if self.stages.len() <= index {
                    self.stages.resize(index + 1, Cost::default());
                }
                let cost = &mut self.stages[index];
                let ns = (now - last).as_nanos() as u64;
                cost.label = Some(stage);
                cost.ns += ns;
                cost.calls += 1;
                if ns > cost.worst_ns {
                    cost.worst_ns = ns;
                    cost.worst_tick = tick;
                }
            }
            last = now;
            previous = next;
        };
        engine.step_with_phase_observer(orders, |stage| mark(Some(stage)));
        mark(None);
        let elapsed = (last - start).as_nanos() as u64;
        self.window_ns += elapsed;
        if elapsed > self.slowest.0 {
            self.slowest = (elapsed, tick);
        }
        if (tick + 1).is_multiple_of(1200) {
            self.window(tick + 1);
        }
    }

    fn window(&mut self, end: u32) {
        self.windows.push(json!({
            "endExclusive": end, "engineNs": self.window_ns,
            "worstTick": self.slowest.1, "worstNs": self.slowest.0
        }));
        self.slowest = (0, 0);
        self.window_ns = 0;
    }

    pub fn report(mut self, ticks: u32) -> (u64, Vec<Value>, Vec<Value>) {
        if !ticks.is_multiple_of(1200) {
            self.window(ticks);
        }
        self.stages.sort_by_key(|cost| std::cmp::Reverse(cost.ns));
        let total: u64 = self.stages.iter().map(|s| s.ns).sum();
        let stages = self
            .stages
            .iter()
            .filter_map(|s| {
                let label = s.label?;
                Some(json!({
                    "stage": format!("{label:?}"), "calls": s.calls, "ns": s.ns,
                    "percent": (10000.0 * s.ns as f64 / total.max(1) as f64).round() / 100.0,
                    "worstNs": s.worst_ns, "worstTick": s.worst_tick
                }))
            })
            .collect::<Vec<_>>();
        (total, stages, self.windows)
    }
}

pub(crate) struct Profile<'a> {
    out: &'a Path,
    start: Instant,
    live: Option<Instant>,
    timings: Timings,
}

impl<'a> Profile<'a> {
    pub fn new(out: &'a Path) -> Self {
        Self {
            out,
            start: Instant::now(),
            live: None,
            timings: Timings::default(),
        }
    }

    pub fn step(&mut self, engine: &mut Engine) {
        self.timings.step(engine, &[]);
    }

    pub fn end_live(&mut self) {
        self.live = Some(Instant::now());
    }

    pub fn finish(self, game: &GameResult) -> Result<(), String> {
        let live = self.live.ok_or("profile missing live boundary")?;
        let tail = live.elapsed();
        let (total, stages, windows) = self.timings.report(game.ticks);
        let path = self.out.join(format!("phase-{}.json", game.index));
        write_json(
            &path,
            &json!({
                "index":game.index, "ticks":game.ticks, "seed":game.seed, "stateHash":game.state_hash,
                "liveNs":(live-self.start).as_nanos(), "engineNs":total, "replayAndReportNs":tail.as_nanos(),
                "verified": game.replay_check.is_some(), "stages": stages, "windows":windows
            }),
            true,
        )?;
        let hot = stages
            .iter()
            .take(4)
            .map(|s| format!("{} {}%", s["stage"], s["percent"]))
            .collect::<Vec<_>>()
            .join(" · ");
        eprintln!("fixture {} live engine: {hot}", game.index);
        Ok(())
    }
}
