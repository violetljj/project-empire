//! Rapid counter-unit checks. Real desktop commands and replays on a small
//! open field; never combine a contact receipt with a full league's wins.
use super::{ContentRegistry, Flags, MapDocument, Path, game, number, report};
use empire_contracts::generated::{
    AgeId, EntityKind, MapEntityPlacement, PlayerStartSlot, ReplayPlayer, RevealMode, RulesetId,
    SimCommand, SimEvent, TerrainType, Vec2i,
};
use empire_sim::engine::{Engine, MatchConfig};
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use std::{fs, sync::Arc, thread, time::Instant};

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Line {
    civ: String,
    unit: String,
    count: i32,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Case {
    age: AgeId,
    sides: [Line; 2],
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Suite {
    gaps: Vec<i32>,
    cases: Vec<Case>,
}

struct Clash<'a> {
    case: usize,
    age: AgeId,
    gap: i32,
    reversed: bool,
    sides: [&'a Line; 2],
}

impl Suite {
    fn jobs(&self, registry: &ContentRegistry) -> Result<Vec<Clash<'_>>, String> {
        if self.cases.is_empty()
            || self.gaps.is_empty()
            || self.gaps.iter().any(|n| !(1..=26).contains(n))
        {
            return Err("encounters need cases and starting gaps of 1..26 tiles".into());
        }
        let civs = registry
            .table("civilizations")
            .ok_or("missing civilization roster")?;
        let mut jobs = Vec::new();
        for (index, scenario) in self.cases.iter().enumerate() {
            for side in &scenario.sides {
                if !(1..=48).contains(&side.count) || !civs.iter().any(|row| row["id"] == side.civ)
                {
                    return Err(format!(
                        "case {index}: expected a known civilization and 1..48 units per line"
                    ));
                }
            }
            for &gap in &self.gaps {
                for reversed in [false, true] {
                    let mut sides = scenario.sides.each_ref();
                    if reversed {
                        sides.reverse();
                    }
                    jobs.push(Clash {
                        case: index,
                        age: scenario.age,
                        gap,
                        reversed,
                        sides,
                    });
                }
            }
        }
        Ok(jobs)
    }
}

impl Clash<'_> {
    fn config(&self, seed: i64) -> MatchConfig {
        let mut placements = Vec::new();
        let mut players = Vec::new();
        for (index, line) in self.sides.iter().enumerate() {
            let player_id = index as i32;
            for offset in 0..line.count {
                placements.push(MapEntityPlacement {
                    def_id: line.unit.clone(),
                    owner_id: player_id,
                    tile_x: 30 + player_id * self.gap,
                    tile_y: 32 + offset - line.count / 2,
                    facing_milli_deg: player_id * 180000,
                    footprint_tiles_x: None,
                    footprint_tiles_y: None,
                });
            }
            players.push(ReplayPlayer {
                player_id,
                team: player_id + 1,
                color_index: player_id,
                civ_id: line.civ.clone(),
                name: format!("Seat{player_id}"),
                is_ai: false,
                ai_difficulty: None,
            });
        }
        let map = MapDocument {
            format_version: 1,
            id: "contact-test".into(),
            name: "contact-test".into(),
            template_id: "open_plains".into(),
            seed,
            width: 64,
            height: 64,
            terrain: vec![TerrainType::Grass; 4096],
            elevation: vec![0; 4096],
            placements,
            player_starts: (0..2)
                .map(|i| PlayerStartSlot {
                    player_index: i,
                    tile_x: 7 + i * 49,
                    tile_y: 7 + i * 49,
                })
                .collect(),
            triggers: Vec::new(),
            bridges: None,
            territory: None,
        };
        MatchConfig {
            ruleset: Some(RulesetId::DesktopV1),
            seed,
            map,
            players,
            max_population_cap: None,
            victory_mode: None,
            diplomacy_locked: None,
            starting_age: Some(self.age),
            starting_resources_mode: None,
            reveal_mode: Some(RevealMode::Visible),
            treaty_minutes: None,
            seasons_enabled: None,
            retain_history: Some(true),
        }
    }

    fn play(
        &self,
        registry: &Arc<ContentRegistry>,
        seed: i64,
        ticks: u32,
    ) -> Result<Value, String> {
        let config = self.config(seed);
        let mut engine =
            Engine::new_live(Arc::clone(registry), config.clone()).map_err(|e| e.to_string())?;
        let mut groups = [Vec::new(), Vec::new()];
        let mut orders = Vec::new();
        let mut hp = [0i64; 2];
        for (i, side) in self.sides.iter().enumerate() {
            // Setup instantiates our all-unit placements in list order, before
            // either player's normal starting kit. Never order the home scout
            // or include its health just because it has the same unit ID.
            for e in engine
                .world()
                .entities
                .owned()
                .take(config.map.placements.len())
                .filter(|e| e.owner_id == i as i32 && e.def_id == side.unit)
            {
                let def = engine.world().get_def_for_entity(e);
                if def.kind != EntityKind::Unit || def.combat.is_none() || def.locomotion.is_none()
                {
                    return Err(format!("{} is not a mobile combat unit", side.unit));
                }
                hp[i] += i64::from(e.hp);
                groups[i].push(e.id);
            }
            if groups[i].len() != side.count as usize {
                return Err(format!(
                    "case {}: expected {} {}",
                    self.case, side.count, side.unit
                ));
            }
            orders.push(SimCommand::AttackMove {
                player_id: i as i32,
                entity_ids: groups[i].clone(),
                target: Vec2i {
                    x: (30 + (1 - i as i32) * self.gap) * 1000 + 500,
                    y: 32500,
                },
                queued: None,
                formation: None,
                line_end: None,
                facing_milli_deg: None,
            });
        }
        engine.step(&orders);
        while engine.world().tick < ticks
            && engine.world().game_over.is_none()
            && !engine.world().all_players_defeated
        {
            engine.step(&[]);
        }
        let world = engine.world();
        if let Some(event) = world
            .events
            .iter()
            .find(|event| matches!(event, SimEvent::CommandRejected { .. }))
        {
            return Err(format!("case {}: {event:?}", self.case));
        }
        let mut alive = [0; 2];
        let mut remaining = [0i64; 2];
        for (index, group) in groups.iter().enumerate() {
            for unit in group
                .iter()
                .filter_map(|&id| world.entities.get(id))
                .filter(|u| u.hp > 0)
            {
                alive[index] += 1;
                remaining[index] += i64::from(unit.hp);
            }
        }
        let tick = world.tick;
        let hash = engine.state_hash();
        let tape = engine.export_replay().map_err(|e| e.to_string())?;
        drop(engine);
        let replay = game::verify_replay(Arc::clone(registry), config, &tape, tick, hash)?;
        Ok(
            json!({"case":self.case,"age":self.age,"gap":self.gap,"reversed":self.reversed,
            "sides":self.sides,"ticks":tick,"startHp":hp,"endHp":remaining,"alive":alive,
            "stateHash":hash,"replayCheck":replay}),
        )
    }
}

pub(super) fn run(flags: &Flags, path: &str, out: &Path, workers: usize) -> Result<(), String> {
    let start = Instant::now();
    let allowed = [
        "--desktop",
        "--encounters",
        "--trial-pack",
        "--workers",
        "--max-ticks",
        "--seed",
        "--out",
    ];
    if !flags.contains_key("--desktop") || flags.keys().any(|k| !allowed.contains(&k.as_str())) {
        return Err(format!(
            "use --desktop --encounters FILE separately from a league. Options: {}",
            allowed.join(", ")
        ));
    }
    let ticks = number(flags, "--max-ticks", 500u32)?;
    if ticks == 0 {
        return Err("--max-ticks must be positive".into());
    }
    let seed = i64::from(number(flags, "--seed", 241i32)?);
    let pack = flags
        .get("--trial-pack")
        .map(|file| crate::trial::read(Path::new(file)))
        .transpose()?;
    let registry = game::registry_for_trial(pack.as_ref())?;
    let trial_digest = pack
        .as_ref()
        .map(|data| {
            let bytes = serde_json::to_vec(data).map_err(|e| e.to_string())?;
            crate::checkpoint::input_digest(bytes.as_slice())
        })
        .transpose()?;
    let suite: Suite = serde_json::from_slice(&fs::read(path).map_err(|e| format!("{path}: {e}"))?)
        .map_err(|e| format!("{path}: {e}"))?;
    let jobs = suite.jobs(&registry)?;
    let workers = workers.min(jobs.len()).min(8);
    let output = out.join("encounters.json");
    if output.try_exists().map_err(|e| e.to_string())? {
        return Err("encounters.json already exists; choose a new --out".into());
    }
    let mut rows = thread::scope(|scope| {
        let mut handles = Vec::new();
        for offset in 0..workers {
            let (jobs, registry) = (&jobs, &registry);
            handles.push(scope.spawn(move || {
                empire_sim::batch::single_threaded(|| {
                    let mut rows = Vec::new();
                    for (i, job) in jobs.iter().enumerate().skip(offset).step_by(workers) {
                        rows.push((i, job.play(registry, seed, ticks)?));
                    }
                    Ok::<_, String>(rows)
                })
            }));
        }
        let mut rows = Vec::with_capacity(jobs.len());
        for handle in handles {
            rows.extend(handle.join().map_err(|_| "encounter worker panicked")??);
        }
        Ok::<_, String>(rows)
    })?;
    rows.sort_unstable_by_key(|(index, _)| *index);
    let results: Vec<_> = rows.into_iter().map(|(_, r)| r).collect();
    let elapsed = start.elapsed().as_secs_f64();
    report::write_json(
        &output,
        &json!({"mode":"desktop_encounters","workers":workers,"runner":super::runner(),
          "trialPackDigest":trial_digest,
        "seed":seed,"maxTicks":ticks,"elapsedSeconds":elapsed,"results":results}),
        true,
    )?;
    println!(
        "{} replay-verified encounters in {elapsed:.3}s (fixed orders, not league games); {}",
        results.len(),
        output.display()
    );
    Ok(())
}
