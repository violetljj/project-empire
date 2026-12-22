use std::{io, sync::Arc};

use empire_contracts::generated::{DesktopEntityActivity, ReplayDocument, SimCommand, SimEvent};

use super::{
    clock::SimSpeed,
    runner::{EntityView, SimRunner, WorldView},
    runtime::HostRuntime,
};

const MAP_SIZE_TILES: i32 = 128;
const MILLI_TILE: i32 = 1_000;
const MODEL_IDS: [&str; 3] = ["villager", "spearman", "scout_cavalry"];
const REPLACEMENT_PERIOD: u32 = 80;

/// Starts the synthetic session used by the desktop capacity benchmark.
pub fn spawn(units: usize, speed: SimSpeed, paused: bool) -> io::Result<HostRuntime> {
    let runner = FakeSim::new(units);
    let replay = runner.replay_header();
    HostRuntime::spawn(runner, replay, speed, paused)
}

struct FakeUnit {
    slot: usize,
    view: EntityView,
    destination: Option<[i32; 2]>,
}

impl FakeUnit {
    fn new(slot: usize, id: u32, tick: u32) -> Self {
        let [x, y] = Self::patrol_point(slot, tick);
        Self {
            slot,
            view: EntityView {
                id,
                owner_id: 1 + (slot % 2) as i32,
                model_index: (slot % MODEL_IDS.len()) as u32,
                x,
                y,
                radius_milli: 275,
                ..EntityView::default()
            },
            destination: None,
        }
    }

    fn patrol_point(slot: usize, tick: u32) -> [i32; 2] {
        let cycle = (tick % 80 + (slot % 80) as u32) % 80;
        let offset = (cycle.min(80 - cycle) as i32 - 20) * 24;
        [
            2_500 + (slot % 100) as i32 * 1_230 + offset,
            2_500 + (slot / 100) as i32 * 1_230,
        ]
    }

    fn advance(&mut self, tick: u32) {
        let [dx, dy] = if let Some([x, y]) = self.destination {
            [
                (x - self.view.x).clamp(-50, 50),
                (y - self.view.y).clamp(-50, 50),
            ]
        } else {
            let [x, y] = Self::patrol_point(self.slot, tick);
            [x - self.view.x, y - self.view.y]
        };
        self.view.x += dx;
        self.view.y += dy;
        self.view.activity = if dx == 0 && dy == 0 {
            DesktopEntityActivity::Idle
        } else {
            DesktopEntityActivity::Move
        };
        self.view.facing_milli_deg = match (dx.signum(), dy.signum()) {
            (1, 0) => 0,
            (1, 1) => 45_000,
            (0, 1) => 90_000,
            (-1, 1) => 135_000,
            (-1, 0) => 180_000,
            (-1, -1) => 225_000,
            (0, -1) => 270_000,
            (1, -1) => 315_000,
            _ => self.view.facing_milli_deg,
        };
    }
}

pub(super) struct FakeSim {
    units: Vec<FakeUnit>,
    model_ids: Arc<[String]>,
    tick: u32,
    next_entity: u32,
    events: Vec<SimEvent>,
}

impl FakeSim {
    pub(super) fn new(units: usize) -> Self {
        let count = units.clamp(10, 10_000);
        Self {
            units: (0..count)
                .map(|slot| FakeUnit::new(slot, slot as u32 + 1, 0))
                .collect(),
            model_ids: MODEL_IDS.map(str::to_owned).into(),
            tick: 0,
            next_entity: count as u32 + 1,
            events: Vec::with_capacity(2),
        }
    }

    pub(super) fn replay_header(&self) -> ReplayDocument {
        ReplayDocument {
            ruleset: None,
            format_version: 1,
            simulation_version: Some("desktop-fake-1".into()),
            seed: 0,
            pack_ids: Vec::new(),
            map_template_id: "desktop-fake-grid".into(),
            map_size_tiles: MAP_SIZE_TILES,
            players: Vec::new(),
            command_log: Vec::new(),
            checksums: Vec::new(),
            victory_mode: None,
            max_population_cap: None,
            diplomacy_locked: None,
            starting_age: None,
            starting_resources_mode: None,
            reveal_mode: None,
            treaty_minutes: None,
            seasons_enabled: None,
            spawn_layout: None,
            final_tick: Some(0),
        }
    }

    fn apply_orders(&mut self, commands: &[SimCommand]) {
        let upper = MAP_SIZE_TILES * MILLI_TILE - 1;
        for command in commands {
            let (player, entity_ids, destination) = match command {
                SimCommand::Move {
                    player_id,
                    entity_ids,
                    target,
                    ..
                }
                | SimCommand::AttackMove {
                    player_id,
                    entity_ids,
                    target,
                    ..
                } => (
                    *player_id,
                    entity_ids,
                    Some([target.x.clamp(0, upper), target.y.clamp(0, upper)]),
                ),
                SimCommand::Stop {
                    player_id,
                    entity_ids,
                    ..
                } => (*player_id, entity_ids, None),
                _ => continue,
            };
            for id in entity_ids {
                if let Ok(index) = self.units.binary_search_by_key(id, |unit| unit.view.id)
                    && self.units[index].view.owner_id == player
                {
                    let unit = &mut self.units[index];
                    unit.destination = destination.or(Some([unit.view.x, unit.view.y]));
                }
            }
        }
    }

    fn replace_unit(&mut self) {
        let index = (self.tick / REPLACEMENT_PERIOD) as usize % self.units.len();
        let removed = self.units.remove(index);
        self.events.push(SimEvent::EntityDied {
            tick: self.tick - 1,
            entity_id: removed.view.id,
            def_id: self.model_ids[removed.view.model_index as usize].clone(),
            owner_id: removed.view.owner_id,
            x: removed.view.x,
            y: removed.view.y,
        });

        let spawned = FakeUnit::new(removed.slot, self.next_entity, self.tick);
        self.events.push(SimEvent::EntitySpawned {
            tick: self.tick - 1,
            entity_id: spawned.view.id,
            def_id: self.model_ids[spawned.view.model_index as usize].clone(),
            owner_id: spawned.view.owner_id,
            x: spawned.view.x,
            y: spawned.view.y,
        });
        self.next_entity += 1;
        self.units.push(spawned);
    }
}

impl SimRunner for FakeSim {
    fn tick(&mut self, commands: &[SimCommand]) {
        self.apply_orders(commands);
        self.tick += 1;
        for unit in &mut self.units {
            unit.advance(self.tick);
        }
        if self.tick.is_multiple_of(REPLACEMENT_PERIOD) {
            self.replace_unit();
        }
    }

    fn write_view(&self, out: &mut WorldView) {
        out.map_width_tiles = MAP_SIZE_TILES as u32;
        out.map_height_tiles = MAP_SIZE_TILES as u32;
        out.model_ids = Arc::clone(&self.model_ids);
        out.entities.clear();
        out.entities.extend(self.units.iter().map(|unit| unit.view));
        if !out.remembered.is_empty() {
            out.remembered = Arc::default();
        }
        out.city_entities.clear();
        out.observed_names.clear();
        out.city_player = None;
        out.regions = None;
        out.hegemony_progress = None;
        out.hegemony_targets = None;
        out.region_blockers.clear();
        out.reinforcement_costs.clear();
        out.reinforcement_hints.clear();
        out.flag_guards.clear();
        out.flag_guard_ids.clear();
        out.routes.clear();
        out.regiment_rules = None;
    }

    fn take_events(&mut self, out: &mut Vec<SimEvent>) {
        out.append(&mut self.events);
    }

    fn state_hash(&self) -> u32 {
        let mut hash = 2_166_136_261_u32;
        let mut write = |value: u32| {
            for byte in value.to_le_bytes() {
                hash = (hash ^ u32::from(byte)).wrapping_mul(16_777_619);
            }
        };
        write(self.tick);
        write(self.next_entity);
        for unit in &self.units {
            write(unit.view.id);
            write(unit.view.x as u32);
            write(unit.view.y as u32);
            write(unit.view.facing_milli_deg as u32);
            if let Some([x, y]) = unit.destination {
                write(x as u32);
                write(y as u32);
            } else {
                write(u32::MAX);
                write(u32::MAX);
            }
        }
        hash
    }
}
