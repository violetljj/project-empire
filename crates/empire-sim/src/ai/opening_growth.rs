use super::{OpeningCatalog, OpeningForecast, Strategy, Unit, center};
use crate::ai::{Posture, ScoutMemory, TacticalFrame, accelerated_opening, choose_branch, has_tag};
use empire_contracts::generated::AgeId;

pub(super) struct Growth<'a> {
    pub worker_goal: i32,
    pub age_workers: usize,
    pub army_goal: usize,
    pub age_ready: bool,
    pub assault: bool,
    pub banking: bool,
    pub opening_branch: Option<&'a str>,
}

pub(super) fn workforce<'a>(
    frame: &TacticalFrame<'a>,
    memory: &ScoutMemory,
    options: &OpeningCatalog<'a>,
    sites: &[&Unit],
    forecast: &OpeningForecast<'a, '_>,
    threat: Option<&Unit>,
    posture: Posture,
) -> Growth<'a> {
    let age = forecast.age;
    let advancing = forecast.advancing;
    let preferred = options
        .nation
        .filter(|_| frame.rules.micro_depth >= 2)
        .map(|n| n.civilization.ai_preferred_strategy);
    let (_, charter_workers, opening_weights, _) = super::preferences(preferred);
    let treaty = crate::ai::treaty::treaty_active(frame.view);
    let view = frame.view;
    let rules = frame.rules;
    let OpeningCatalog {
        disabled,
        definitions,
        ..
    } = options;
    let completed = sites
        .iter()
        .filter(|e| e.is_complete && frame.definition(e).is_some_and(|d| d.age == view.age))
        .count();
    let age_ready = age.is_none_or(|a| completed >= a.required_previous_age_buildings as usize)
        || view.age == AgeId::Castle
            && sites.iter().any(|e| {
                e.is_complete
                    && frame
                        .definition(e)
                        .is_some_and(|d| d.age == view.age && has_tag(d, "castle"))
            });
    let dark = view.age == AgeId::Dark;
    let has_two_centers = sites
        .iter()
        .filter(|e| e.is_complete && center(frame.definition(e)))
        .take(2)
        .count()
        == 2;
    let rank = crate::ai::age_rank(view.age);
    let mut worker_goal = if age.is_some() {
        rules
            .target_workers
            .min((charter_workers + (rules.target_workers - 24) / 2).max(6) + 6 * rank)
    } else {
        rules.target_workers
    } + 6 * i32::from(has_two_centers)
        + 2 * i32::from(posture == Posture::Boom && rank > 0);
    if rules.micro_depth > 0 && !dark {
        worker_goal = rules.target_workers + 4 * rank + 8 * i32::from(has_two_centers);
    }
    if treaty {
        worker_goal += if rules.micro_depth > 0 { 10 } else { 4 };
    }
    worker_goal =
        crate::ai::military::booming_worker_goal(rules, view.age, view.population_cap, worker_goal);
    let opening_branch = if dark && rules.micro_depth > 0 && threat.is_none() {
        choose_branch(frame, posture, age, &opening_weights, disabled)
    } else {
        None
    };
    let grant = age
        .and_then(|a| {
            a.branches
                .iter()
                .find(|b| Some(b.id.as_str()) == opening_branch)
        })
        .map_or(0, |b| {
            b.grant_units
                .iter()
                .filter(|g| {
                    let id = if disabled.contains(g.def_id.as_str()) {
                        b.fallback_unit_def_id.as_deref().unwrap_or("")
                    } else {
                        &g.def_id
                    };
                    definitions.get(id).is_some_and(|d| d.gatherer.is_some())
                })
                .map(|u| u.count)
                .sum()
        });
    let rapid = accelerated_opening(
        view.tick as i32,
        view.starting_resources_mode,
        view.starting_age,
        view.age,
        &view.resources,
    );
    let age_workers = worker_goal.min(if rapid && rank >= 2 {
        4
    } else {
        (charter_workers - grant).max(6) + 4 * rank
    }) as usize;
    let army = frame.army.len();
    let workers = frame.workers.len();
    let mut army_goal = if age.is_some() {
        2.max(rules.attack_size)
            + 1
            + 4 * rank
            + match posture {
                Posture::Defend => 4,
                Posture::Raid => 3,
                _ => 0,
            }
    } else {
        rules.target_workers * 2
    } as usize;
    if rules.micro_depth > 0 && !dark {
        army_goal = army_goal.max(if rank == 1 {
            8 + workers / 5
        } else {
            18 + 6 * rank as usize + workers / 4
        });
    }
    if advancing && rules.micro_depth > 0 {
        worker_goal = worker_goal.max(rules.target_workers);
    }
    if rapid
        || treaty && !dark
        || rules.micro_depth > 0
            && (view.age == AgeId::Imperial
                || advancing && age.is_some_and(|a| a.id == AgeId::Imperial))
    {
        army_goal = army_goal.max((view.population_cap - workers as i32).max(0) as usize);
    }
    let assault = threat.is_some_and(|e| {
        frame
            .enemies
            .items()
            .iter()
            .filter(|f| {
                frame
                    .definition(f)
                    .is_some_and(|d| d.combat.is_some() && d.gatherer.is_none())
                    && crate::ai::battlefield::distance_sq(e, f)
                        < crate::ai::battlefield::square(8000)
            })
            .count()
            >= 3.max(army + 2)
    });
    let transition = rules.micro_depth > 0 && age.is_some() && age_ready && !advancing;
    if dark && transition && workers >= age_workers {
        let landmark = rules.micro_depth >= 2
            && age.is_some_and(|a| a.branches.iter().any(|b| b.landmark_building_id.is_some()));
        worker_goal = (age_workers + usize::from(landmark)) as i32;
    }
    let banking = dark && transition && !assault && !rapid;
    if dark && banking {
        let rush = matches!(
            preferred,
            Some(Strategy::FeudalScoutRush | Strategy::ArcherPush)
        );
        let exposed = rush
            && memory.contacts().any(|s| {
                !s.vacated
                    && view.tick - s.last_seen_tick < 300
                    && frame
                        .definition(&s.entity)
                        .is_some_and(|d| d.gatherer.is_some())
                    && frame.safe_leg(
                        &crate::ai::scout_memory::position(&s.entity),
                        &crate::ai::scout_memory::position(&s.entity),
                    )
            });
        army_goal = if exposed { 2 } else { army };
    }
    Growth {
        worker_goal,
        age_workers,
        army_goal,
        age_ready,
        assault,
        banking,
        opening_branch,
    }
}
