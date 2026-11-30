use std::{collections::BTreeMap, fs, path::Path, sync::Arc};

use empire_contracts::generated::{ResourceType, SimCommand, SimEvent};
use serde::Deserialize;
use serde_json::{Value, json};

use crate::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig, World},
};

use super::{RulesSystem, credit_harvest, note_war_contact};

#[derive(Deserialize)]
#[serde(tag = "type", rename_all = "camelCase")]
enum Operation {
    Harvest {
        tick: u32,
        seat: i32,
        resource: ResourceType,
        amount: i32,
    },
    Prestige {
        tick: u32,
        seat: i32,
        amount: i32,
    },
    Weariness {
        tick: u32,
        seat: i32,
        amount: i32,
    },
    WarContact {
        tick: u32,
        seat: i32,
        other: i32,
    },
}

impl Operation {
    fn apply(&self, world: &mut World) {
        match *self {
            Self::Harvest {
                tick,
                seat,
                resource,
                amount,
            } if tick == world.tick => credit_harvest(world, seat, resource, amount),
            Self::Prestige { tick, seat, amount } if tick == world.tick => {
                world.players.get_mut(&seat).unwrap().prestige = amount
            }
            Self::Weariness { tick, seat, amount } if tick == world.tick => {
                world.players.get_mut(&seat).unwrap().war_weariness = amount
            }
            Self::WarContact { tick, seat, other } if tick == world.tick => {
                note_war_contact(world, seat, other)
            }
            _ => {}
        }
    }
}

#[derive(Deserialize)]
struct Fixture {
    name: String,
    config: MatchConfig,
    ticks: u32,
    commands: Vec<(u32, Vec<SimCommand>)>,
    operations: Vec<Operation>,
    events: Vec<SimEvent>,
    expected: Value,
}

fn capture(world: &World) -> Value {
    let players: Vec<_> = world
        .players
        .values()
        .map(|p| {
            json!({
                "id": p.player_id,
                "resources": p.resources,
                "defeated": p.defeated,
                "prestige": p.prestige,
                "weariness": p.war_weariness,
                "overlord": p.overlord_id,
                "stances": p.diplomacy.iter().collect::<Vec<_>>(),
                "truces": p.truces.iter().collect::<Vec<_>>(),
                "edict": p.active_edict_id,
                "edictTicks": p.active_edict_ticks,
                "edictCooldown": p.edict_cooldown_ticks,
            })
        })
        .collect();
    json!({
        "players": players,
        "countdown": world.victory_countdown,
        "result": world.game_over,
        "offers": world.terms_offers.values().collect::<Vec<_>>(),
        "allDefeated": world.all_players_defeated,
        "treaty": world.treaty_remaining_ticks,
    })
}

fn rule_event(event: &SimEvent) -> bool {
    matches!(
        event,
        SimEvent::DiplomacyChanged { .. }
            | SimEvent::TributeSent { .. }
            | SimEvent::MapFlare { .. }
            | SimEvent::TermsOffered { .. }
            | SimEvent::TermsResolved { .. }
            | SimEvent::VassalRebelled { .. }
            | SimEvent::PlayerDefeated { .. }
            | SimEvent::GameOver { .. }
            | SimEvent::VictoryCountdownStarted { .. }
            | SimEvent::SacredSiteCaptured { .. }
            | SimEvent::CivBonusTriggered { .. }
            | SimEvent::AbilityActivated { .. }
            | SimEvent::EdictEnacted { .. }
            | SimEvent::TreatyEnded { .. }
    )
}

#[test]
#[ignore = "generate the frozen-TS traces with tools/sim-parity/rules.mjs"]
fn isolated_rules_match_typescript() {
    let out = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../tools/sim-parity/out");
    let registry = Arc::new(
        ContentRegistry::from_json(&fs::read(out.join("registry.json")).unwrap()).unwrap(),
    );
    let fixtures: Vec<Fixture> =
        serde_json::from_slice(&fs::read(out.join("rules.json")).unwrap()).unwrap();
    assert!(!fixtures.is_empty());
    for fixture in fixtures {
        let mut engine =
            Engine::new(Arc::clone(&registry), fixture.config).expect("TS match configuration");
        engine.add_system(RulesSystem);
        engine.world_mut().events.clear();
        let commands: BTreeMap<_, _> = fixture.commands.into_iter().collect();
        let mut events = Vec::new();
        for tick in 0..fixture.ticks {
            for operation in &fixture.operations {
                operation.apply(engine.world_mut());
            }
            engine.step(commands.get(&tick).map_or(&[], Vec::as_slice));
            events.extend(engine.world_mut().events.drain(..).filter(rule_event));
        }
        assert_eq!(events, fixture.events, "{} rule events", fixture.name);
        assert_eq!(
            capture(engine.world()),
            fixture.expected,
            "{} final state",
            fixture.name
        );
    }
}
