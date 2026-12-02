use super::*;
use crate::content::ContentRegistry;
use crate::engine::{Engine, MatchConfig, VisibleEntityView};
use empire_contracts::generated::{
    AbilityDef, AgeDef, DiplomaticOffer, DiplomaticPersonality, DiplomaticStance,
    EntityActionState, MapDocument, MapEntityPlacement, ReplayPlayer, RevealMode, RoyalEdictDef,
    SimCommand, TerrainType, Vec2i, VictoryCountdown,
};
use serde_json::Value;
use std::sync::Arc;

#[path = "tactics_fixture.rs"]
mod fixtures;

use fixtures::*;

struct FixtureHarvestJobs(u32);

impl KnownHarvestJobs for FixtureHarvestJobs {
    fn job(&self, _: u32) -> Option<empire_contracts::generated::ResourceType> {
        Some(empire_contracts::generated::ResourceType::Gold)
    }
    fn node(&self, _: u32) -> Option<u32> {
        Some(self.0)
    }
}

#[test]
fn ts_tactics_and_scout_memory_on_filtered_views() {
    let fixture: TacticalFixtures = serde_json::from_str(include_str!("../fixtures/tactics.json"))
        .expect("TS tactical fixtures");
    let config = fixture.config;
    let (width, height) = (config.width, config.height);
    let cells = (width * height) as usize;
    let map = MapDocument {
        format_version: 1,
        id: "ai-tactics-fixture".to_owned(),
        name: "AI tactics".to_owned(),
        template_id: "open_plains".to_owned(),
        seed: config.seed,
        width,
        height,
        elevation: vec![0; cells],
        terrain: vec![TerrainType::Grass; cells],
        player_starts: Vec::new(),
        placements: config.placements,
        bridges: None,
        territory: None,
        triggers: Vec::new(),
    };
    let registry =
        ContentRegistry::from_json(&serde_json::to_vec(&fixture.registry).expect("fixture JSON"))
            .expect("compiled tactical fixture content");
    let catalog = AiCatalog::from_registry(&registry).expect("entity catalogue");
    let defs = &catalog.entities;
    let abilities: Vec<AbilityDef> =
        serde_json::from_value(fixture.registry["abilities"].clone()).expect("tactical abilities");
    let ages: Vec<AgeDef> =
        serde_json::from_value(fixture.registry["ages"].clone()).expect("tactical age branches");
    let edicts: Vec<RoyalEdictDef> =
        serde_json::from_value(fixture.registry["edicts"].clone()).expect("tactical edicts");
    let engine = Engine::new(
        Arc::new(registry),
        MatchConfig {
            ruleset: None,
            seed: config.seed,
            map,
            players: config.players,
            max_population_cap: None,
            victory_mode: None,
            diplomacy_locked: None,
            starting_age: None,
            starting_resources_mode: None,
            reveal_mode: Some(RevealMode::Visible),
            treaty_minutes: None,
            seasons_enabled: None,
            retain_history: None,
        },
    )
    .expect("TACTICAL fixture engine");
    let base = engine.player_view(0).expect("seat zero");
    let labels: BTreeMap<_, _> = fixture
        .id
        .iter()
        .map(|(label, &id)| (id, label.as_str()))
        .collect();
    for case in fixture.tests {
        let mut sight = SightGrid::default();
        let mut resource_memory = ResourceMemory::default();
        let mut memory = ScoutMemory::new(width, height);
        let mut micro = UnitMicro::default();
        let mut tactics = CombinedArms::default();
        let mut treaty = TreatyMuster::default();
        let mut countdown = CountdownStrategy::default();
        let mut diplomacy = DiplomacyAgent::default();
        let mut posture = PostureDirector::default();
        let mut advancement = AgeAdvancement::default();
        let mut shelter = WorkerShelter::default();
        let mut harvesting = HarvestAssignments::default();
        let mut harvest_safety = HarvestSafety::default();
        let mut economy = EconomyManager::default();
        let mut strategy = StrategicIntentPlanner::default();
        let mut base_planner = BasePlanner::default();
        let mut history = OrderHistory::default();
        let rules = difficulty_rules(case.difficulty);
        if case
            .turns
            .iter()
            .any(|turn| matches!(turn.op, TacticalAction::Scout))
        {
            micro.set_scout(Some(fixture.id["knights"]));
        }
        for turn in case.turns {
            let label = format!("{} at tick {}", case.name, turn.tick);
            let mut view = base.clone();
            view.tick = turn.tick;
            view.treaty_remaining_ticks = turn.treaty.unwrap_or(0);
            view.victory_countdown = turn.clock;
            if let Some(age) = turn.age {
                view.age = age;
            }
            if let Some(funds) = &turn.funds {
                view.resources.clone_from(funds);
            }
            if let Some(prestige) = turn.prestige {
                view.prestige = prestige;
            }
            view.active_edict_id = turn.active_edict;
            if let Some(input) = &turn.diplomacy {
                view.diplomacy_locked = input.locked;
                view.war_weariness = input.weariness;
                view.visible_attackers.clone_from(&input.attackers);
                view.incoming_offers.clone_from(&input.offers);
                view.human_offerer_ids.clone_from(&input.human);
                view.power_ratings
                    .get_mut(&view.player_id)
                    .expect("own power")
                    .total = input.power;
                for (rival, patch) in view.other_players.iter_mut().zip(&input.rivals) {
                    rival.power = patch.power;
                    rival.our_stance = patch.our_stance.unwrap_or(rival.our_stance);
                    rival.their_stance = patch.their_stance.unwrap_or(rival.their_stance);
                }
                if let Some(funds) = &input.funds {
                    view.resources.clone_from(funds);
                }
            }
            view.visible_enemies.retain(|e| {
                labels
                    .get(&e.id)
                    .is_some_and(|&label| turn.targets.iter().any(|t| t == label))
            });
            view.own_entities.retain(|e| {
                labels
                    .get(&e.id)
                    .is_none_or(|&label| !turn.hidden_own.iter().any(|hidden| hidden == label))
            });
            for entity in view
                .own_entities
                .iter_mut()
                .chain(&mut view.visible_enemies)
            {
                if let Some(edits) = labels
                    .get(&entity.id)
                    .and_then(|&label| turn.edits.get(label))
                {
                    edit_entity(entity, edits);
                }
            }
            observe_sight(&mut sight, &view);
            let resources = resource_memory.observe(&view, &sight, turn.handoff);
            memory.observe(&view, &sight, defs);
            let frame =
                TacticalFrame::new(&view, defs, resources, memory.fortifications(), None, rules);
            let scout = frame
                .army
                .iter()
                .copied()
                .find(|u| u.id == fixture.id["knights"])
                .expect("own horse");
            let mut budget = OrderBudget::new(
                BudgetObservation {
                    tick: view.tick as i32,
                    resources: &view.resources,
                    victory_countdown: view.victory_countdown.is_some(),
                    enemy_contact: view.visible_enemies.iter().any(|e| e.owner_id >= 0),
                },
                rules,
                &mut history,
            );
            let mut plan = None;
            let mut posture_plan = None;
            let mut edict = None;
            let mut advance = None;
            let mut assignments = None;
            let mut intent = None;
            let mut lot = None;
            let mut destination = None;
            match turn.op {
                TacticalAction::Focus => {
                    let id = fixture.id[turn.focus.as_deref().expect("focus label")];
                    let focus = frame
                        .enemies
                        .items()
                        .iter()
                        .find(|e| e.id == id)
                        .expect("visible mark");
                    micro.focus(&frame, &mut budget, &[scout], focus);
                }
                TacticalAction::BreakFocus => micro.break_lost_focus(&frame, &mut budget),
                TacticalAction::Skirmish => micro.skirmish(&frame, &mut budget, &frame.army),
                TacticalAction::Engage => tactics.engage(
                    &frame,
                    &mut budget,
                    &mut micro,
                    &frame.army,
                    frame.enemies.items(),
                    false,
                ),
                TacticalAction::Regroup => {
                    tactics.regroup(&frame, &mut budget, &mut micro, &frame.army)
                }
                TacticalAction::Scout => {
                    destination = micro.scout(
                        &frame,
                        &memory,
                        &mut budget,
                        scout,
                        frame.home.expect("capital"),
                    )
                }
                TacticalAction::ProtectScout => {
                    destination =
                        micro.protect_scout(&frame, &memory, &mut budget, scout, &abilities)
                }
                TacticalAction::Abilities => {
                    micro.activate_abilities(&frame, &mut budget, &abilities)
                }
                TacticalAction::Treaty => treaty.stage(&frame, &memory, &mut budget),
                TacticalAction::Countdown => {
                    if let Some(choice) = countdown.plan(&frame, &memory) {
                        plan = Some(Plan {
                            mode: match choice.mode {
                                CountdownMode::Prepare => "prepare",
                                CountdownMode::Assault => "assault",
                                CountdownMode::Hold => "hold",
                            }
                            .to_owned(),
                            target: choice.target,
                            anchor: choice.anchor.map(|e| e.id),
                            visible_target: choice.visible_target.map(|e| e.id),
                        });
                        destination = choice.search_destination;
                    }
                }
                TacticalAction::Posture => {
                    let threat = home_incursion(&frame).map(|enemy| enemy.id);
                    let stance =
                        posture.evaluate(&frame, &memory, Opening::Balanced, threat.is_some());
                    let age = ages.iter().find(|age| age.id == AgeId::Imperial);
                    let demand = ResourceBundle {
                        food: 46,
                        wood: 21,
                        gold: 64,
                        stone: 0,
                    };
                    let branch = choose_branch(&frame, stance, age, &demand, &BTreeSet::new());
                    posture_plan = Some(PosturePlan {
                        threat,
                        stance,
                        branch: branch.map(str::to_owned),
                    });
                }
                TacticalAction::Diplomacy => {
                    let input = turn.diplomacy.expect("selected diplomacy input");
                    diplomacy.run(
                        &frame,
                        &mut budget,
                        Some(input.personality),
                        input.reserve.as_ref(),
                    );
                }
                TacticalAction::Edict => {
                    edict = choose_edict(
                        &frame,
                        &budget,
                        &edicts,
                        EdictSituation {
                            posture: Posture::Siege,
                            advance: ages.iter().find(|age| age.id == AgeId::Imperial),
                            busy_yards: 2,
                            crisis: None,
                            disabled: &BTreeSet::new(),
                        },
                    )
                    .map(|edict| edict.id.as_str());
                }
                TacticalAction::AgeAdvance => {
                    advancement.observe(&view);
                    let age = ages
                        .iter()
                        .find(|age| age.id == AgeId::Feudal)
                        .expect("next age");
                    advance = advancement
                        .start(
                            &frame,
                            &mut budget,
                            AdvanceRequest {
                                age,
                                branch_id: age.branches.first().map(|branch| branch.id.as_str()),
                                town_center: frame.home.expect("capital"),
                                queue_available: true,
                                disabled: &BTreeSet::new(),
                            },
                            |_, _| None,
                        )
                        .map(|mode| match mode {
                            AdvanceMode::Landmark => "landmark",
                            AdvanceMode::Queue => "queue",
                        });
                }
                TacticalAction::Shelter => shelter.update(
                    &frame,
                    &mut budget,
                    &FixtureHarvestJobs(fixture.id["nearOre"]),
                ),
                TacticalAction::Repair => economy.repair(&frame, &mut budget, None),
                TacticalAction::BuildSite => {
                    let request = turn.build_site.as_ref().expect("foundation fixture");
                    let definition = &view.resolved_defs[&request.definition];
                    let anchor = request.anchor.as_ref().and_then(|label| {
                        frame
                            .resources
                            .reports()
                            .find(|node| node.id == fixture.id[label])
                    });
                    base_planner.build(
                        &frame,
                        &mut budget,
                        BuildRequest {
                            definition,
                            buildable: &[definition],
                            anchor,
                            inner_city: request.inner_city,
                            field_builders: None,
                            jobs: None,
                            scouted_shore: None,
                        },
                    );
                }
                TacticalAction::LandmarkSite => {
                    let request = turn.build_site.as_ref().expect("landmark fixture");
                    let definition = &view.resolved_defs[&request.definition];
                    lot = base_planner
                        .place_landmark(&frame, &budget, definition, &BTreeSet::new())
                        .map(|site| {
                            if request.accept_landmark {
                                budget.issue(
                                    SimCommand::AdvanceAge {
                                        player_id: view.player_id,
                                        queued: None,
                                        building_id: frame.home.expect("capital").id,
                                        target_age: AgeId::Feudal,
                                        branch_id: None,
                                        landmark_tile: Some(site.landmark_tile.clone()),
                                        builder_ids: Some(site.builder_ids.clone()),
                                    },
                                    None,
                                );
                            }
                            LotRow {
                                landmark_tile: site.landmark_tile,
                                builder_ids: site.builder_ids,
                            }
                        });
                }
                TacticalAction::ResumeSite => base_planner.resume(&frame, &mut budget),
                TacticalAction::Intent => {
                    let plan = strategy.decide(&frame, |p| sight.sees(p), || None, None, None);
                    intent = Some((
                        plan.intent,
                        plan.site.map(|site| site.id),
                        plan.field_kind,
                        plan.recall,
                    ));
                }
                TacticalAction::Harvest => {
                    harvest_safety.observe(&frame);
                    let inspected: Vec<SourceRow> = economy
                        .observe_sources(&frame)
                        .iter()
                        .map(|source| {
                            (
                                source.node.id,
                                source.kind,
                                source.capacity,
                                source.haul,
                                source.haul_squared as i64,
                                source.rate_pct,
                                source.face_radius,
                                source.depot_id,
                            )
                        })
                        .collect();
                    assert_eq!(
                        Some(inspected),
                        turn.inspected_sources,
                        "observed harvest sources {label}"
                    );
                    let sources = harvest_fixture_sources(&frame, &fixture.id);
                    harvesting.assign(
                        &frame,
                        &mut budget,
                        HarvestAssignmentInput {
                            demand: &GatherDemand {
                                weights: ResourceBundle {
                                    food: 40,
                                    wood: 40,
                                    gold: 18,
                                    stone: 10,
                                },
                                ore_shortfall: Some(OreShortfall {
                                    gold: 170,
                                    stone: 0,
                                }),
                            },
                            sources: &sources,
                            new_depots: &BTreeSet::new(),
                            minimum_food_crew: 1,
                            safety: &harvest_safety,
                            takeover: false,
                            campaign_screen: false,
                        },
                    );
                    assignments = Some(
                        frame
                            .workers
                            .iter()
                            .map(|worker| Assignment {
                                worker_id: worker.id,
                                job: harvesting.job(worker.id),
                                node: harvesting.node(worker.id),
                            })
                            .collect(),
                    );
                }
            }
            if let Some(destination) = destination {
                memory.record_destination(destination.sector, view.tick);
            }
            base_planner.finish_decision(budget.commands());
            assert_eq!(lot, turn.lot, "landmark site {label}");
            assert_eq!(budget.commands(), turn.expected, "commands {label}");
            assert_eq!(
                micro.scout_march().map(|(_, point)| point),
                turn.scout_goal.as_ref(),
                "scout {label}"
            );
            assert_eq!(memory.focus_enemy, turn.focus_enemy, "front {label}");
            assert_eq!(
                memory.objective.as_ref().map(|s| s.entity.id),
                turn.objective,
                "objective {label}"
            );
            assert_eq!(
                resources.reports().map(|e| e.id).collect::<Vec<_>>(),
                turn.resources,
                "resources {label}"
            );
            let contacts: Vec<_> = memory
                .contacts()
                .map(|s| Contact {
                    id: s.entity.id,
                    vacated: s.vacated,
                    last_seen: s.last_seen_tick,
                })
                .collect();
            assert_eq!(contacts, turn.contacts, "contacts {label}");
            assert_eq!(plan, turn.countdown, "countdown {label}");
            assert_eq!(posture_plan, turn.posture_plan, "posture {label}");
            assert_eq!(edict, turn.edict.as_deref(), "edict {label}");
            assert_eq!(advance, turn.advance.as_deref(), "age advance {label}");
            assert_eq!(assignments, turn.assignments, "harvest assignments {label}");
            assert_eq!(intent, turn.intent, "strategic intent {label}");
            assert_eq!(
                shelter.urgent_decision(view.tick + 1),
                turn.worker_wake,
                "worker wake {label}"
            );
            assert_eq!(
                next_countdown_decision(&view),
                turn.countdown_wake,
                "countdown wake {label}"
            );
            assert_eq!(
                next_treaty_decision(&view),
                turn.treaty_wake,
                "treaty wake {label}"
            );
        }
    }
}
