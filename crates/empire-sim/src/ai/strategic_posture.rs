use super::battlefield::{distance_sq, square};
use super::resource_priorities::resource_parts;
use super::scout_memory::position;
use super::{Posture, ScoutMemory, TacticalFrame, age_rank, has_tag};
use crate::engine::VisibleEntityView as Unit;
use empire_contracts::generated::{
    AgeBranchDefFocus, AgeDef, AgeId, CivAIProfileAgeUpFocusCastle, CivAIProfileAgeUpFocusFeudal,
    CivAIProfileAgeUpFocusImperial, CivilizationDefAiPreferredStrategy,
    EntityActionState as Action, EntityKind, ResourceBundle,
};
use std::cmp::Reverse;
use std::collections::BTreeSet;

pub enum Opening {
    Balanced,
    Preferred(CivilizationDefAiPreferredStrategy),
}

pub fn home_incursion<'a>(frame: &TacticalFrame<'a>) -> Option<&'a Unit> {
    let home = frame.home?;
    let mut raiders: Vec<_> = frame
        .enemies
        .near(&position(home), 9000)
        .into_iter()
        .copied()
        .filter(|enemy| {
            frame.enemy_definition(enemy).is_some_and(|d| {
                d.kind == EntityKind::Unit && d.combat.is_some() && d.gatherer.is_none()
            }) && distance_sq(home, enemy) < square(9000)
        })
        .collect();
    raiders.sort_by_key(|unit| unit.id);
    let &first = raiders.first()?;
    if raiders.len() >= 2
        || first.action == Action::Attacking
        || frame
            .workers
            .iter()
            .any(|w| w.hp < w.max_hp && distance_sq(w, first) < square(4000))
    {
        Some(first)
    } else {
        None
    }
}

#[derive(Default, Clone, serde::Deserialize, serde::Serialize)]
pub struct PostureDirector {
    current: Option<Posture>,
    previous_force: usize,
    rebuilding_until: Option<u32>,
    #[serde(default)]
    pub(super) observed_victory_clock: bool,
}

impl PostureDirector {
    pub fn evaluate(
        &mut self,
        frame: &TacticalFrame<'_>,
        memory: &ScoutMemory,
        opening: Opening,
        home_threat: bool,
    ) -> Posture {
        let view = frame.view;
        self.observed_victory_clock |= view.victory_countdown.is_some();
        let age = age_rank(view.age);
        let army = frame.army.len() as i64;
        let workers = frame.workers.len() as i64;
        let boom_opening = match opening {
            Opening::Balanced => 4 * workers < 3 * i64::from(frame.rules.target_workers),
            Opening::Preferred(strategy) => strategy == CivilizationDefAiPreferredStrategy::BoomEco,
        };
        if home_threat {
            self.current = Some(Posture::Defend);
            return Posture::Defend;
        }
        if frame.rules.micro_depth == 0 {
            return if boom_opening {
                Posture::Boom
            } else {
                Posture::Pressure
            };
        }
        if self.previous_force >= 4 && frame.army.len() * 3 <= self.previous_force * 2 {
            self.rebuilding_until = Some(view.tick + 240);
        }
        self.previous_force = frame.army.len();
        let mut enemy_age = 0;
        let mut hostile = 0;
        let mut fort = false;
        let mut exposed_workers = 0;
        for contact in memory.campaign_contacts().filter(|c| !c.vacated) {
            let e = &contact.entity;
            let Some(def) = frame.enemy_definition(e) else {
                continue;
            };
            if view.tick - contact.last_seen_tick >= 600 && def.kind != EntityKind::Building {
                continue;
            }
            enemy_age = enemy_age.max(age_rank(def.age));
            if def.kind == EntityKind::Unit && def.combat.is_some() && def.gatherer.is_none() {
                hostile += 1;
            }
            if def.kind == EntityKind::Building
                && (def.combat.is_some() || has_tag(def, "wall") || has_tag(def, "wonder"))
            {
                fort = true;
            }
            if def.gatherer.is_some() || has_tag(def, "trade") {
                let point = position(e);
                if frame.safe_leg(&point, &point) {
                    exposed_workers += 1;
                }
            }
        }
        let mounted = frame
            .army
            .iter()
            .filter(|u| frame.definition(u).is_some_and(|d| has_tag(d, "cavalry")))
            .count() as i64;
        let objective = age >= 2
            && frame
                .resources
                .sacred()
                .chain(&view.visible_objectives)
                .any(|e| {
                    frame
                        .enemy_definition(e)
                        .is_some_and(|d| has_tag(d, "relic") || has_tag(d, "sacred_site"))
                        && frame
                            .home
                            .is_none_or(|home| frame.safe_leg(&position(home), &position(e)))
                });
        let explored = view.fog.iter().filter(|&&tile| tile > 0).count();
        let rebuilding = self.rebuilding_until.is_some_and(|until| view.tick < until);
        let mut pressure = (if boom_opening { 28 } else { 44 })
            + 14.min(army)
            + if hostile > 0 && army > hostile { 18 } else { 0 };
        let mut boom = (if boom_opening { 53 } else { 30 })
            + if enemy_age > age && hostile == 0 {
                22
            } else {
                0
            }
            + if rebuilding { 25 } else { 0 }
            + if workers < 5 && explored * 5 >= view.fog.len() * 2 {
                17
            } else {
                0
            };
        let defend = if hostile >= 3 && hostile > army {
            59 + 24.min(hostile - army)
        } else {
            0
        };
        let mut raid = if exposed_workers > 0 && mounted >= 2 {
            72 + 12.min(mounted + exposed_workers)
        } else {
            0
        };
        let mut siege = if fort && age >= 2 {
            82 + 8.min(army)
        } else {
            0
        };
        let mut sacred = if objective {
            78 + if army < i64::from(frame.rules.attack_size) {
                9
            } else {
                0
            }
        } else {
            0
        };
        if let Some(profile) = frame.profile {
            if hostile >= 3 && hostile * 2 > army * 3 {
                self.current = Some(Posture::Defend);
                return Posture::Defend;
            }
            pressure += i64::from((profile.aggression - 50) / 4);
            boom += i64::from((profile.boom_bias - 50) / 4);
            if raid > 0 {
                raid += i64::from((profile.raid_harass_weight - 40) / 3);
            }
            if sacred > 0 && profile.preferred_unit_tags.iter().any(|t| t == "monk") {
                sacred += 17;
            }
            if siege > 0
                && frame
                    .army
                    .iter()
                    .any(|u| frame.definition(u).is_some_and(|d| has_tag(d, "siege")))
            {
                siege += 12;
            }
        }
        let mut best = (Posture::Pressure, -1);
        for (posture, value) in [
            (Posture::Pressure, pressure),
            (Posture::Boom, boom),
            (Posture::Defend, defend),
            (Posture::Raid, raid),
            (Posture::Siege, siege),
            (Posture::Sacred, sacred),
        ] {
            let score = value
                + if value > 0 && Some(posture) == self.current {
                    6
                } else {
                    0
                };
            if score > best.1 {
                best = (posture, score);
            }
        }
        self.current = Some(best.0);
        best.0
    }
}

pub fn choose_branch<'a>(
    frame: &TacticalFrame<'_>,
    posture: Posture,
    next: Option<&'a AgeDef>,
    demand: &ResourceBundle,
    disabled: &BTreeSet<&str>,
) -> Option<&'a str> {
    let next = next?;
    let enemy_force: Vec<_> = frame
        .enemies
        .items()
        .iter()
        .copied()
        .filter(|e| {
            frame.enemy_definition(e).is_some_and(|d| {
                d.kind == EntityKind::Unit && d.combat.is_some() && d.gatherer.is_none()
            })
        })
        .collect();
    let pressing = frame.army.iter().any(|u| u.action == Action::Attacking);
    let secure = frame.rules.micro_depth > 0
        && posture == Posture::Pressure
        && enemy_force.len() >= 2
        && frame.army.len() >= enemy_force.len() * 2 + frame.rules.attack_size as usize
        && !pressing
        && !enemy_force.iter().any(|e| e.action == Action::Attacking);
    let preference = frame
        .profile
        .filter(|_| frame.rules.micro_depth >= 2)
        .and_then(|p| match next.id {
            AgeId::Dark => None,
            AgeId::Feudal => Some(p.age_up_focus.feudal == CivAIProfileAgeUpFocusFeudal::Economy),
            AgeId::Castle => Some(p.age_up_focus.castle == CivAIProfileAgeUpFocusCastle::Economy),
            AgeId::Imperial => {
                Some(p.age_up_focus.imperial == CivAIProfileAgeUpFocusImperial::Economy)
            }
        });
    let fighting = matches!(posture, Posture::Defend | Posture::Siege | Posture::Raid)
        || posture == Posture::Pressure && pressing;
    let growing = matches!(posture, Posture::Boom | Posture::Sacred);
    let baseline = if frame.rules.micro_depth == 1 {
        frame.workers.len() < 18 && (growing || frame.workers.len() < 12)
    } else {
        growing
    };
    let economy = !fighting && (secure || preference.unwrap_or(baseline));
    let demand = resource_parts(demand);
    next.branches
        .iter()
        .map(|branch| {
            let focus = if economy {
                AgeBranchDefFocus::Economy
            } else {
                AgeBranchDefFocus::Military
            };
            let mut score = if branch.focus == focus { 200 } else { 0 };
            for grant in &branch.grant_units {
                let id = if disabled.contains(grant.def_id.as_str()) {
                    branch.fallback_unit_def_id.as_deref().unwrap_or("")
                } else {
                    grant.def_id.as_str()
                };
                let Some(unit) = frame.view.resolved_defs.get(id) else {
                    continue;
                };
                if economy && unit.gatherer.is_some() {
                    score += i64::from(grant.count) * 20;
                }
                if !economy && unit.combat.is_some() {
                    score += i64::from(grant.count) * 14;
                }
                if posture == Posture::Siege && has_tag(unit, "siege") {
                    score += 50;
                }
            }
            score += branch.grant_resources.as_ref().map_or(0, |grant| {
                resource_parts(grant)
                    .into_iter()
                    .zip(demand)
                    .map(|(grant, demand)| grant.min(250) * demand.min(100) / 500)
                    .sum()
            });
            (branch.id.as_str(), score)
        })
        .min_by(|(a, x), (b, y)| {
            Reverse(x)
                .cmp(&Reverse(y))
                .then_with(|| a.encode_utf16().cmp(b.encode_utf16()))
        })
        .map(|(id, _)| id)
}
