use super::*;
use crate::ai::{
    AiCatalog, BudgetObservation, OrderHistory, ResourceMemory, ScoutMemory, SightGrid,
    difficulty_rules, observe_sight,
};
use crate::content::ContentRegistry;
use crate::engine::{Engine, MatchConfig};
use empire_contracts::generated::{
    AIDifficulty, MapDocument, MapEntityPlacement, ReplayPlayer, RevealMode, TerrainType,
};
use serde::Deserialize;
use serde_json::Value;
use std::sync::Arc;

#[derive(Deserialize)]
struct Fixture {
    registry: Value,
    config: FixtureConfig,
    id: BTreeMap<String, u32>,
    cases: Vec<Case>,
}

#[derive(Deserialize)]
struct FixtureConfig {
    width: i32,
    height: i32,
    seed: i64,
    players: Vec<ReplayPlayer>,
    placements: Vec<MapEntityPlacement>,
}

#[derive(Deserialize)]
struct Case {
    name: String,
    order: CampaignDirective,
    explicit: Option<bool>,
    #[serde(default)]
    screen: Vec<String>,
    raid: Option<Raid>,
    breach: Option<String>,
    turns: Vec<Turn>,
}

#[derive(Deserialize)]
struct Raid {
    members: Vec<String>,
    target: String,
    rally: Vec2i,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Turn {
    tick: u32,
    army_count: Option<usize>,
    #[serde(default)]
    hidden: Vec<String>,
    #[serde(default)]
    passengers: Vec<String>,
    #[serde(default)]
    enemies: Vec<String>,
    #[serde(default)]
    busy: Vec<String>,
    #[serde(default)]
    edits: BTreeMap<String, Edit>,
    #[serde(default)]
    handoff: bool,
    #[serde(default)]
    return_raid: bool,
    kind: Option<CampaignDirectiveKind>,
    expected: Vec<SimCommand>,
    held: Vec<u32>,
    raid_returning: Option<bool>,
    returning_members: Option<BTreeSet<u32>>,
}

#[derive(Deserialize)]
struct Edit {
    x: Option<i32>,
    y: Option<i32>,
    hp: Option<i32>,
    action: Option<EntityActionState>,
}

impl Edit {
    fn apply(&self, unit: &mut Unit) {
        unit.x = self.x.unwrap_or(unit.x);
        unit.y = self.y.unwrap_or(unit.y);
        unit.hp = self.hp.unwrap_or(unit.hp);
        unit.action = self.action.unwrap_or(unit.action);
    }
}

#[test]
fn ts_campaign_orders_on_filtered_views() {
    let fixture: Fixture =
        serde_json::from_str(include_str!("campaign.json")).expect("TS campaign fixture");
    let config = fixture.config;
    let (width, height, seed) = (config.width, config.height, config.seed);
    let registry =
        ContentRegistry::from_json(&serde_json::to_vec(&fixture.registry).expect("registry JSON"))
            .expect("campaign fixture content");
    let catalog = AiCatalog::from_registry(&registry).expect("entity catalogue");
    let map = MapDocument {
        format_version: 1,
        id: "ai-campaign-fixture".to_owned(),
        name: "AI campaign".to_owned(),
        template_id: "open_plains".to_owned(),
        seed,
        width,
        height,
        elevation: vec![0; (width * height) as usize],
        terrain: vec![TerrainType::Grass; (width * height) as usize],
        player_starts: Vec::new(),
        placements: config.placements,
        bridges: None,
        territory: None,
        triggers: Vec::new(),
    };
    let engine = Engine::new(
        Arc::new(registry),
        MatchConfig {
            ruleset: None,
            seed,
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
    .expect("campaign fixture engine");
    let base = engine.player_view(0).expect("seat zero");
    let labels: BTreeMap<_, _> = fixture
        .id
        .iter()
        .map(|(label, &id)| (id, label.as_str()))
        .collect();
    let to_ids = |names: &[String]| {
        names
            .iter()
            .map(|name| fixture.id[name])
            .collect::<Vec<_>>()
    };
    let rules = difficulty_rules(AIDifficulty::Hard);
    let defs = &catalog.entities;
    for case in fixture.cases {
        let mut commander = CampaignCommander::default();
        let mut memory = ScoutMemory::new(width, height);
        let mut resource_memory = ResourceMemory::default();
        let mut sight = SightGrid::default();
        let mut history = OrderHistory::default();
        let mut directive = FieldDirective::from(case.order);
        directive.winter_raid = case.raid.map(|raid| WinterRaid {
            members: to_ids(&raid.members).into_iter().collect(),
            target_id: fixture.id[&raid.target],
            rally: raid.rally,
            returning: false,
            return_deadline: None,
        });
        directive.breach_target = case.breach.as_ref().map(|name| {
            let mut target = base
                .visible_enemies
                .iter()
                .find(|u| u.id == fixture.id[name])
                .expect("breach fixture target")
                .clone();
            target.hp = 1;
            target
        });
        let screen_ids = to_ids(&case.screen);
        for turn in case.turns {
            let label = format!("{} at tick {}", case.name, turn.tick);
            let mut view = base.clone();
            view.tick = turn.tick;
            view.campaign_army_count = turn.army_count;
            view.own_passengers = to_ids(&turn.passengers).into_iter().collect();
            let hidden = to_ids(&turn.hidden);
            let enemies = to_ids(&turn.enemies);
            view.own_entities.retain(|u| !hidden.contains(&u.id));
            view.visible_enemies.retain(|u| enemies.contains(&u.id));
            for unit in view
                .own_entities
                .iter_mut()
                .chain(&mut view.visible_enemies)
            {
                if let Some(edit) = labels
                    .get(&unit.id)
                    .and_then(|label| turn.edits.get(*label))
                {
                    edit.apply(unit);
                }
            }
            observe_sight(&mut sight, &view);
            let resources = resource_memory.observe(&view, &sight, turn.handoff);
            memory.observe(&view, &sight, defs);
            let frame =
                TacticalFrame::new(&view, defs, resources, memory.fortifications(), None, rules);
            let mut budget = OrderBudget::new(
                BudgetObservation {
                    tick: turn.tick as i32,
                    resources: &view.resources,
                    victory_countdown: false,
                    enemy_contact: view.visible_enemies.iter().any(|u| u.owner_id >= 0),
                },
                rules,
                &mut history,
            );
            budget.hold(&to_ids(&turn.busy));
            if turn.return_raid {
                directive
                    .winter_raid
                    .as_mut()
                    .expect("winter raid")
                    .returning = true;
            }
            if let Some(kind) = turn.kind {
                directive.order.kind = kind;
            }
            commander.run(
                &frame,
                &mut budget,
                &mut directive,
                CampaignCommandInput {
                    explicit: case.explicit.unwrap_or(true),
                    screen_ids: &screen_ids,
                },
            );
            assert_eq!(budget.commands(), turn.expected, "commands for {label}");
            let held: Vec<_> = frame
                .army
                .iter()
                .filter(|u| !budget.available(u.id))
                .map(|u| u.id)
                .collect();
            assert_eq!(held, turn.held, "held units for {label}");
            assert_eq!(
                directive.returning_members, turn.returning_members,
                "returning roster for {label}"
            );
            let raid_returning = directive.winter_raid.as_ref().map(|raid| raid.returning);
            assert_eq!(
                raid_returning, turn.raid_returning,
                "winter withdrawal for {label}"
            );
        }
    }
}
