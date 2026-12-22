//! Optional, map-authored two-beat objectives. Ordinary maps have neither
//! this action nor any of its mutable state, and write no additional hash bytes.
use super::{EngineError, MapDocument, Region, StateHasher, Territory, World};
use empire_contracts::generated::{SIM_TPS, TriggerDefEvent};
use serde::{Deserialize, Serialize};

#[derive(Debug, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct Goal {
    title: String,
    instruction: String,
    flags: Vec<String>,
    seconds: u32,
    #[serde(default)]
    route: bool,
}

#[derive(Debug, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct Script {
    chapter: String,
    seat: i32,
    limit_seconds: u32,
    opening: Goal,
    second: Goal,
    #[serde(default)]
    road_first: Option<Goal>,
    #[serde(default)]
    market: Option<Marker>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Marker {
    name: String,
    x: i32,
    y: i32,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
enum Path {
    #[default]
    Opening,
    Banner,
    Road,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Deserialize, Serialize)]
pub(super) struct Progress {
    path: Path,
    changed: u32,
    held: u32,
}

pub(super) struct Trial {
    script: Script,
    digest: u32,
    progress: Progress,
}

/// Report only the local objective and publicly announced waypoints, not
/// enemy movements, garrisons, intent, ownership memory or invisible losses.
#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct TrialReading {
    pub id: String,
    pub chapter: String,
    pub title: String,
    instruction: String,
    path: Path,
    pub changed: u32,
    deadline: u32,
    pub held: u32,
    /// Friendly contact on an opening flag. Never inferred from hidden enemies.
    pub hold_cue: bool,
    // Local eligibility for the contextual button, not part of the map,
    // save, replay, or public HUD message.
    #[serde(skip)]
    friendly_on_flag: Vec<u32>,
    pub braced: usize,
    target: u32,
    road_choice: bool,
    needs_route: bool,
    protected: bool,
    stations: Vec<Station>,
    market: Option<Marker>,
    alternative: Option<(u32, u32)>,
}
impl TrialReading {
    /// The order must actually reach someone contesting this objective.
    /// Selecting another force must leave its stance controls independent.
    pub fn can_offer_hold(&self, recipients: &[u32]) -> bool {
        self.hold_cue
            && self.stations.iter().any(|s| !s.optional && !s.stationed)
            && recipients
                .iter()
                .any(|id| self.friendly_on_flag.contains(id))
    }
}

#[derive(Clone, Debug, Serialize)]
struct Station {
    name: String,
    x: i32,
    y: i32,
    stationed: bool,
    optional: bool,
}

impl Trial {
    pub(super) fn read(map: &MapDocument, regions: &[Region]) -> Result<Option<Self>, EngineError> {
        let mut actions = map
            .triggers
            .iter()
            .filter(|t| t.enabled && t.event == TriggerDefEvent::OnTick && t.conditions.is_empty())
            .flat_map(|t| &t.actions)
            .filter(|a| a.kind == "field_challenge");
        let Some(action) = actions.next() else {
            return Ok(None);
        };
        let bytes = serde_json::to_vec(&action.params)?;
        let script: Script = serde_json::from_slice(&bytes)?;
        let valid = |g: &Goal| {
            (1..script.limit_seconds).contains(&g.seconds)
                && !g.title.trim().is_empty()
                && !g.instruction.trim().is_empty()
                && (g.route || !g.flags.is_empty())
                && g.flags.iter().enumerate().all(|(i, id)| {
                    !g.flags[..i].contains(id) && regions.iter().any(|r| r.id == *id)
                })
        };
        if actions.next().is_some()
            || script.chapter.trim().is_empty()
            || map.player_starts.len() != 2
            || !(1..=3600).contains(&script.limit_seconds)
            || !valid(&script.opening)
            || !valid(&script.second)
            || script.road_first.as_ref().is_some_and(|g| {
                !valid(g)
                    || !g.route
                    || !script.second.route
                    || script.opening.route
                    || script.market.is_none()
            })
            || script.market.as_ref().is_some_and(|p| {
                !(0..map.width).contains(&p.x)
                    || !(0..map.height).contains(&p.y)
                    || p.name.trim().is_empty()
            })
            || script.opening.seconds + script.second.seconds > script.limit_seconds
        {
            return Err(EngineError("挑战的起点、时限或目标旗位无效".into()));
        }
        let mut digest = StateHasher::default();
        for byte in bytes {
            digest.write_byte(byte);
        }
        Ok(Some(Self {
            script,
            digest: digest.digest(),
            progress: Progress::default(),
        }))
    }

    fn goal(&self) -> &Goal {
        match self.progress.path {
            Path::Opening => &self.script.opening,
            Path::Banner => &self.script.second,
            Path::Road => self
                .script
                .road_first
                .as_ref()
                .unwrap_or(&self.script.second),
        }
    }

    pub(super) fn progress(&self) -> Progress {
        self.progress
    }
    pub(super) fn restore(&mut self, state: Progress, tick: u32) -> Result<(), EngineError> {
        let previous = self.progress;
        self.progress = state;
        if (state.path == Path::Road && self.script.road_first.is_none())
            || ((state.path == Path::Opening) != (state.changed == 0))
            // Rule phases run before the end-of-step increment; a staffed
            // opening from tick zero can finish at duration minus one.
            || (state.path == Path::Banner
                && state.changed.saturating_add(1) < self.script.opening.seconds * SIM_TPS)
            || state.changed > tick
            || state.held > tick.saturating_sub(state.changed)
            || state.held > self.goal().seconds * SIM_TPS
            || state.changed > self.script.limit_seconds * SIM_TPS
        {
            self.progress = previous;
            return Err(EngineError("存档中的挑战进度与地图不符".into()));
        }
        Ok(())
    }
    pub(super) fn validate_seats(&self, world: &World) -> Result<(), EngineError> {
        if world.players.len() != 2
            || !world.players.contains_key(&self.script.seat)
            || world
                .players
                .values()
                .all(|p| p.team == world.players[&self.script.seat].team)
        {
            return Err(EngineError("短局挑战需要两支敌对队伍".into()));
        }
        Ok(())
    }
    pub(super) fn hash(&self, hash: &mut StateHasher) {
        hash.write_string("field_challenge");
        hash.write_int(self.digest as i32);
        hash.write_byte(match self.progress.path {
            Path::Opening => 0,
            Path::Banner => 1,
            Path::Road => 2,
        });
        hash.write_int(self.progress.changed as i32);
        hash.write_int(self.progress.held as i32);
    }
    fn stationed(&self, world: &World, region: &Region) -> bool {
        region.guarding_realm(world) == Some(self.script.seat)
    }
    fn observe(&mut self, tick: u32, stationed: bool, guarded: bool) -> Option<bool> {
        let target = self.goal().seconds * SIM_TPS;
        let road_first =
            self.progress.path == Path::Opening && self.script.road_first.is_some() && guarded;
        // Count actual staffed seconds for a route: a stalled cart earns no
        // time but doesn't erase previous trips. Forts require a continuous watch.
        if stationed && (!self.goal().route || guarded) {
            self.progress.held += 1;
        } else if !self.goal().route {
            self.progress.held = 0;
        }
        if self.progress.held >= target || road_first {
            if self.progress.path != Path::Opening {
                return Some(true);
            }
            self.progress = Progress {
                path: if road_first { Path::Road } else { Path::Banner },
                changed: tick,
                held: 0,
            };
        }
        (tick >= self.script.limit_seconds * SIM_TPS).then_some(false)
    }
}

impl Territory {
    pub(super) fn judge_trial(&mut self, world: &mut World) {
        let Some(trial) = self.trial.as_deref_mut() else {
            return;
        };
        let seat = trial.script.seat;
        if world.game_over.is_some() || world.players[&seat].defeated {
            return;
        }
        let stationed = trial.goal().flags.iter().all(|name| {
            self.regions
                .iter()
                .any(|r| r.id == *name && trial.stationed(world, r))
        });
        let guarded = self.hegemony.has_working_route(seat)
            && (trial.progress.path != Path::Opening
                || trial.script.road_first.as_ref().is_none_or(|goal| {
                    goal.flags.iter().all(|name| {
                        self.regions
                            .iter()
                            .any(|r| r.id == *name && trial.stationed(world, r))
                    })
                }));
        if let Some(complete) = trial.observe(world.tick, stationed, guarded) {
            let Some(winner) = world
                .players
                .values()
                .find(|p| (p.player_id == seat) == complete && !p.defeated)
            else {
                return;
            };
            super::super::victory::finish(
                world,
                winner.team,
                if complete {
                    "challenge"
                } else {
                    "challenge_timeout"
                },
            );
        }
    }
}

impl World {
    /// The local journal uses changes in credited time, not its own rule
    /// for whether a cart, owner or soldier counts. No enemy visibility.
    pub fn trial_watch(&self, viewer: i32) -> Option<(u32, u32, bool)> {
        let t = self.territory.as_ref()?.trial.as_deref()?;
        (t.script.seat == viewer).then_some((t.progress.changed, t.progress.held, t.goal().route))
    }

    pub fn trial_missing_post(&self, viewer: i32) -> Option<(&str, [i32; 2])> {
        let land = self.territory.as_ref()?;
        let t = land.trial.as_deref()?;
        if t.script.seat != viewer {
            return None;
        }
        let map = self.map.territory.as_ref()?;
        t.goal().flags.iter().find_map(|id| {
            let index = land
                .regions
                .iter()
                .position(|r| r.id == *id && !t.stationed(self, r))?;
            let r = map.regions.get(index)?;
            Some((
                r.name.as_str(),
                [r.capture_tile.x * 1000 + 500, r.capture_tile.y * 1000 + 500],
            ))
        })
    }

    pub fn trial_transition(&self, viewer: i32) -> Option<&str> {
        let trial = self.territory.as_ref()?.trial.as_ref()?;
        (trial.script.seat == viewer
            && trial.progress.path != Path::Opening
            && trial.progress.changed + 1 == self.tick)
            .then(|| trial.goal().title.as_str())
    }

    pub fn trial_reading(&self, viewer: i32) -> Option<TrialReading> {
        let land = self.territory.as_ref()?;
        let trial = land.trial.as_deref()?;
        if viewer != trial.script.seat {
            return None;
        }
        let goal = trial.goal();
        let map = self.map.territory.as_ref()?;
        let alternative = trial
            .script
            .road_first
            .as_ref()
            .filter(|_| trial.progress.path == Path::Opening);
        let mut contact = false;
        let mut braced = 0;
        let mut friendly_on_flag = Vec::new();
        let stations = goal
            .flags
            .iter()
            .chain(
                alternative
                    .into_iter()
                    .flat_map(|g| g.flags.iter())
                    .filter(|id| !goal.flags.contains(id)),
            )
            .filter_map(|id| {
                let i = land.regions.iter().position(|r| r.id == *id)?;
                let flag = map.regions.get(i)?;
                // A pursuing army can abandon the circle before the flag
                // ever changes hands. Read its actual participants now,
                // not an assumed capture time or the enemy's position.
                if trial.progress.path == Path::Opening && goal.flags.contains(id) {
                    for e in land.regions[i]
                        .participants
                        .iter()
                        .filter_map(|&k| self.entities.get(k))
                        .filter(|e| e.owner_id == viewer && e.hp > 0)
                    {
                        friendly_on_flag.push(e.id);
                        contact |= e
                            .last_combat_tick
                            .is_some_and(|t| self.tick.saturating_sub(t as u32) < 3 * SIM_TPS);
                        if e.stance == empire_contracts::generated::CombatStance::StandGround {
                            braced += 1;
                        }
                    }
                }
                Some(Station {
                    name: flag.name.clone(),
                    x: flag.capture_tile.x,
                    y: flag.capture_tile.y,
                    stationed: trial.stationed(self, &land.regions[i]),
                    optional: !goal.flags.contains(id),
                })
            })
            .collect();
        Some(TrialReading {
            id: self.map.id.clone(),
            chapter: trial.script.chapter.clone(),
            title: goal.title.clone(),
            instruction: goal.instruction.clone(),
            path: trial.progress.path,
            changed: trial.progress.changed,
            deadline: trial.script.limit_seconds * SIM_TPS,
            held: trial.progress.held,
            hold_cue: contact && braced == 0,
            friendly_on_flag,
            braced,
            target: goal.seconds * SIM_TPS,
            stations,
            market: trial.script.market.clone(),
            alternative: trial
                .script
                .road_first
                .as_ref()
                .map(|road| (trial.script.second.seconds, road.seconds)),
            road_choice: alternative.is_some(),
            needs_route: goal.route,
            protected: land.hegemony.has_working_route(viewer),
        })
    }
}

#[cfg(test)]
mod tests;
