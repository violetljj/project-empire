use super::*;
use empire_contracts::generated::{
    AIDifficulty, CivAIProfile, CivAIProfileEcoPriorityWeights, CivilizationDef,
    ImperialDoctrineDef, ResourceBundle, StartingResourcesMode, TechDef,
};
use serde::Deserialize;
use std::collections::{BTreeMap, BTreeSet};
use std::sync::OnceLock;

mod autonomous;
mod geometry;
mod opening;
mod tactics;

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Fixtures {
    definitions: Vec<EntityDef>,
    techs: Vec<TechDef>,
    doctrines: Vec<ImperialDoctrineDef>,
    profiles: Vec<ProfileCase>,
    scores: Vec<ScoreCase>,
    attacks: Vec<AttackCase>,
    rosters: Vec<RosterCase>,
    priorities: Vec<PriorityCase>,
    openings: Vec<OpeningCase>,
    rules: Vec<RulesCase>,
    thresholds: Vec<ThresholdCase>,
}

fn fixtures() -> &'static Fixtures {
    static FIXTURES: OnceLock<Fixtures> = OnceLock::new();
    FIXTURES.get_or_init(|| {
        serde_json::from_str(include_str!("../fixtures/pure.json")).expect("TS AI reference")
    })
}

// Legacy TS golden outputs include the tier's original numerical inputs. Keep
// testing those algorithms with those inputs, and pin the live Rust profiles below.
pub(super) fn ts_fixture_rules(level: AIDifficulty) -> DifficultyRules {
    if level == AIDifficulty::Standard {
        return difficulty_rules(level);
    }
    fixtures()
        .rules
        .iter()
        .find(|case| case.difficulty == level)
        .expect("every difficulty is in the TS fixture")
        .rules
}

impl Fixtures {
    fn definitions_by_id(&self) -> BTreeMap<&str, &EntityDef> {
        self.definitions
            .iter()
            .map(|d| (d.id.as_str(), d))
            .collect()
    }
}

#[derive(Deserialize)]
struct ProfileCase {
    civ: CivilizationDef,
    expected: CivAIProfile,
}

#[test]
fn ts_doctrine_profiles() {
    let fixture = fixtures();
    for case in &fixture.profiles {
        let catalog = DoctrineCatalog {
            entities: &fixture.definitions,
            techs: &fixture.techs,
            doctrines: &fixture.doctrines,
        };
        assert_eq!(
            resolve_civ_doctrine(&case.civ, catalog),
            case.expected,
            "civilization {} with authored profile {}",
            case.civ.id,
            case.civ.ai_profile.is_some()
        );
    }
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct AttackCase {
    id: String,
    breaks_buildings: bool,
    structure_priority: i32,
    outcomes: Vec<(String, i64)>,
    ally_bonuses: Vec<(Option<[i32; 4]>, i64)>,
}

#[test]
fn ts_burst_damage_and_support_scores() {
    let fixture = fixtures();
    let definitions = fixture.definitions_by_id();
    for case in &fixture.attacks {
        let attacker = definitions[case.id.as_str()];
        assert_eq!(
            breaks_buildings(Some(attacker)),
            case.breaks_buildings,
            "{}",
            case.id
        );
        assert_eq!(
            structure_priority(Some(attacker)),
            case.structure_priority,
            "{}",
            case.id
        );
        for (target, expected) in &case.outcomes {
            assert_eq!(
                effective_burst(attacker, definitions[target.as_str()]),
                *expected,
                "{} against {target}",
                case.id
            );
        }
        for &(arms, expected) in &case.ally_bonuses {
            assert_eq!(
                ally_cover_bonus(arms, attacker),
                expected,
                "{} with {arms:?}",
                case.id
            );
        }
    }
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct RosterCase {
    age: AgeId,
    unique_unit: String,
    disabled: BTreeSet<String>,
    expected: Vec<(String, Vec<String>)>,
}

#[test]
fn ts_trainable_rosters() {
    let fixture = fixtures();
    let definitions = fixture.definitions_by_id();
    for case in &fixture.rosters {
        let disabled = case.disabled.iter().map(String::as_str).collect();
        for (building, expected) in &case.expected {
            let roster = trained_units(
                definitions[building.as_str()],
                case.age,
                Some(&case.unique_unit),
                &disabled,
                &definitions,
            );
            assert_eq!(
                roster.iter().map(|d| &d.id).collect::<Vec<_>>(),
                expected.iter().collect::<Vec<_>>(),
                "{} in {:?} with {}",
                building,
                case.age,
                case.unique_unit
            );
        }
    }
}

#[derive(Deserialize)]
struct ScoreCase {
    input: ScoreInput,
    expected: ScoreOutput,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct ScoreInput {
    civ: String,
    difficulty: AIDifficulty,
    age: AgeId,
    posture: Posture,
    siege_goal: i32,
    fortified: bool,
    enemy_siege: bool,
    crisis: bool,
    funds: ResourceBundle,
    profile: Option<CivAIProfile>,
    fallback_tags: Vec<String>,
    own_def_ids: Vec<String>,
    army: Vec<String>,
    contacts: Vec<String>,
    buildings: Vec<String>,
    disabled: Vec<String>,
    unique_unit: String,
    unique_units: Vec<String>,
    unique_buildings: Vec<String>,
    has_logger: bool,
    worker_count: usize,
    population_cap: i32,
    ally_arms: Option<[i32; 4]>,
    replacements: Vec<EntityDef>,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct ScoreOutput {
    producers: Vec<(String, i64)>,
    scores: Vec<(String, i64)>,
    counter_units: BTreeSet<String>,
    vulnerable_units: BTreeSet<String>,
    preferred_yard: Option<String>,
}

#[test]
fn ts_military_rankings_with_army_composition_and_reserves() {
    let fixture = fixtures();
    let definitions = fixture.definitions_by_id();
    for ScoreCase { input, expected } in &fixture.scores {
        let mut effective = definitions.clone();
        effective.extend(input.replacements.iter().map(|d| (d.id.as_str(), d)));
        let army: Vec<_> = input.army.iter().map(|id| effective[id.as_str()]).collect();
        let contacts: Vec<_> = input
            .contacts
            .iter()
            .map(|id| definitions[id.as_str()])
            .collect();
        let buildings: Vec<_> = input
            .buildings
            .iter()
            .map(|id| effective[id.as_str()])
            .collect();
        let own_def_ids = input.own_def_ids.iter().map(String::as_str).collect();
        let disabled = input.disabled.iter().map(String::as_str).collect();
        let unique_units = input.unique_units.iter().map(String::as_str).collect();
        let unique_buildings = input.unique_buildings.iter().map(String::as_str).collect();
        let actual = rank_military(&MilitaryRankInput {
            rules: ts_fixture_rules(input.difficulty),
            age: input.age,
            population_cap: input.population_cap,
            funds: &input.funds,
            profile: input.profile.as_ref(),
            fallback_tags: &input.fallback_tags,
            posture: input.posture,
            siege_goal: input.siege_goal,
            fortified: input.fortified,
            enemy_siege: input.enemy_siege,
            crisis: input.crisis,
            worker_count: input.worker_count,
            has_logger: input.has_logger,
            army: &army,
            contacts: &contacts,
            buildings: &buildings,
            own_def_ids: &own_def_ids,
            definitions: &effective,
            base_definitions: &definitions,
            disabled: &disabled,
            unique_unit: Some(&input.unique_unit),
            unique_units: &unique_units,
            unique_buildings: &unique_buildings,
            ally_arms: input.ally_arms,
        });
        let label = format!(
            "{} {:?} {:?} {:?}",
            input.civ, input.difficulty, input.age, input.posture
        );
        assert_eq!(
            actual.ordered_scores().collect::<Vec<_>>(),
            expected
                .scores
                .iter()
                .map(|(id, v)| (id.as_str(), *v))
                .collect::<Vec<_>>(),
            "unit scores {label}"
        );
        assert_eq!(
            actual
                .producers
                .iter()
                .map(|p| (p.definition.id.as_str(), p.value))
                .collect::<Vec<_>>(),
            expected
                .producers
                .iter()
                .map(|(id, v)| (id.as_str(), *v))
                .collect::<Vec<_>>(),
            "producers {label}"
        );
        assert_eq!(
            actual.counter_units,
            expected.counter_units.iter().map(String::as_str).collect(),
            "counters {label}"
        );
        assert_eq!(
            actual.vulnerable_units,
            expected
                .vulnerable_units
                .iter()
                .map(String::as_str)
                .collect(),
            "vulnerabilities {label}"
        );
        assert_eq!(
            actual.preferred_yard.map(|d| d.id.as_str()),
            expected.preferred_yard.as_deref(),
            "yard {label}"
        );
    }
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct PriorityCase {
    age: AgeId,
    worker_count: usize,
    opening: ResourceBundle,
    stock: ResourceBundle,
    weights: Option<CivAIProfileEcoPriorityWeights>,
    goals: Vec<GoalInput>,
    expected: DemandOutput,
}

#[derive(Deserialize)]
struct GoalInput {
    cost: Option<ResourceBundle>,
    copies: Option<i32>,
    priority: i32,
    investment: Option<bool>,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct DemandOutput {
    #[serde(flatten)]
    weights: ResourceBundle,
    ore_shortfall: Option<OreOutput>,
}

#[derive(Deserialize)]
struct OreOutput {
    gold: i64,
    stone: i64,
}

#[test]
fn ts_spending_goals_and_resource_priorities() {
    for case in &fixtures().priorities {
        let mut goals: Vec<_> = case
            .goals
            .iter()
            .map(|g| SpendingGoal {
                cost: g.cost.as_ref(),
                copies: g.copies.unwrap_or(1),
                priority: g.priority,
                investment: g.investment.unwrap_or_default(),
            })
            .collect();
        let actual = resource_priorities(
            case.age,
            case.worker_count,
            &case.stock,
            &case.opening,
            case.weights.as_ref(),
            &mut goals,
        );
        let expected = GatherDemand {
            weights: case.expected.weights.clone(),
            ore_shortfall: case.expected.ore_shortfall.as_ref().map(|o| OreShortfall {
                gold: o.gold,
                stone: o.stone,
            }),
        };
        assert_eq!(
            actual, expected,
            "age {:?} workers {}",
            case.age, case.worker_count
        );
    }
}

#[derive(Deserialize)]
struct OpeningCase {
    view: OpeningInput,
    expected: bool,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct OpeningInput {
    tick: i32,
    age: AgeId,
    starting_age: Option<AgeId>,
    starting_resources_mode: Option<StartingResourcesMode>,
    resources: ResourceBundle,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct RulesCase {
    difficulty: AIDifficulty,
    rules: DifficultyRules,
    ticks: Vec<(i32, i32)>,
    combat_interval: i32,
    advance_interval: i32,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct ThresholdCase {
    difficulty: AIDifficulty,
    age: AgeId,
    population_cap: i32,
    worker_goal: i32,
    assault_sizes: Vec<i32>,
}

#[test]
fn native_skirmish_difficulty_profiles() {
    for case in &fixtures().rules {
        let expected = match case.difficulty {
            // Native skirmish tunes non-standard tiers; retain all other legacy values.
            AIDifficulty::Casual => DifficultyRules {
                target_workers: 12,
                ..case.rules
            },
            AIDifficulty::Hard => DifficultyRules {
                cadence: 12,
                apm: 180,
                burst: 13,
                micro_depth: 1,
                attack_size: 2,
                target_workers: 18,
                ..case.rules
            },
            AIDifficulty::Grandmaster => DifficultyRules {
                cadence: 8,
                apm: 230,
                burst: 16,
                micro_depth: 1,
                attack_size: 1,
                target_workers: 18,
                camp_distance: 13000,
                ..case.rules
            },
            AIDifficulty::Standard => case.rules,
        };
        assert_eq!(difficulty_rules(case.difficulty), expected);
    }
}

#[test]
fn ts_cadence_opening_and_force_thresholds() {
    let fixture = fixtures();
    for case in &fixture.rules {
        let rules = ts_fixture_rules(case.difficulty);
        for &(player, phase) in &case.ticks {
            assert_eq!(cadence_phase(player, rules), phase);
        }
        assert_eq!(combat_interval(rules), case.combat_interval);
        assert_eq!(advance_interval(rules), case.advance_interval);
    }
    for case in &fixture.openings {
        let v = &case.view;
        assert_eq!(
            accelerated_opening(
                v.tick,
                v.starting_resources_mode,
                v.starting_age,
                v.age,
                &v.resources
            ),
            case.expected
        );
    }
    for case in &fixture.thresholds {
        assert_eq!(
            booming_worker_goal(
                ts_fixture_rules(case.difficulty),
                case.age,
                case.population_cap,
                3
            ),
            case.worker_goal
        );
        for (profile, &expected) in fixture.profiles.iter().zip(&case.assault_sizes) {
            assert_eq!(assault_size(case.age, Some(&profile.expected)), expected);
        }
    }
}
