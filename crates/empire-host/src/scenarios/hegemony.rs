//! Small fixed order tapes for the two desktop hegemony victories and their interruptions.
use std::{io, sync::Arc};

use empire_contracts::generated::{
    CombatStance, MapDocument, MapRegion, MapTerritory, PlayerStartSlot, RegionValue,
    RegionValueKind, ReplayPlayer, RulesetId, SimCommand, SimCommandProposeTermsKind,
    StartingResourcesMode, TerrainType, Vec2i, VictoryMode,
};
use empire_sim::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig},
};

use super::Home;
use crate::EngineRunner;

#[cfg(test)]
mod tests;

const LOSS_TICK: u32 = 50;
const SEED: i64 = 256;

#[derive(Clone, Copy, PartialEq)]
enum Route {
    Economy,
    Diplomacy,
}

#[derive(Clone, Copy)]
pub(super) struct Scene {
    route: Route,
    loss: bool,
}

impl Scene {
    pub(super) fn named(name: &str) -> Option<Self> {
        let route = match name.strip_suffix("_loss").unwrap_or(name) {
            "hegemony_economy" => Route::Economy,
            "hegemony_diplomacy" => Route::Diplomacy,
            _ => return None,
        };
        Some(Self {
            route,
            loss: name.ends_with("_loss"),
        })
    }

    pub(super) fn showcase(self, registry: &[u8]) -> io::Result<EngineRunner> {
        let registry = ContentRegistry::from_json(registry).map_err(io::Error::other)?;
        self.runner(Arc::new(registry), VictoryMode::Standard)
    }

    fn runner(self, registry: Arc<ContentRegistry>, mode: VictoryMode) -> io::Result<EngineRunner> {
        let civ = registry
            .table("civilizations")
            .and_then(|rows| rows.first())
            .and_then(|row| row["id"].as_str())
            .ok_or_else(|| io::Error::other("hegemony scene needs a playable civilization"))?;
        let players = [("西市", 1), ("东关", 2), ("南城", 3), ("西市盟友", 1)]
            .into_iter()
            .enumerate()
            .map(|(id, (name, team))| ReplayPlayer {
                player_id: id as i32,
                name: name.into(),
                team,
                civ_id: civ.into(),
                color_index: id as i32,
                is_ai: false,
                ai_difficulty: None,
            })
            .collect();
        let config = MatchConfig {
            ruleset: Some(RulesetId::DesktopV1),
            seed: SEED,
            map: field(self.route),
            players,
            victory_mode: Some(mode),
            retain_history: Some(true),
            starting_resources_mode: Some(StartingResourcesMode::Deathmatch),
            max_population_cap: None,
            diplomacy_locked: None,
            starting_age: None,
            reveal_mode: None,
            treaty_minutes: None,
            seasons_enabled: None,
        };
        let engine = Engine::new_live(registry, config).map_err(io::Error::other)?;
        let world = engine.world();
        let guard = world
            .entities
            .iter()
            .find(|e| e.def_id == "spearman" && e.x / 1000 == 17)
            .ok_or_else(|| io::Error::other("missing guard at the neutral market"))?
            .id;
        let mut orders = vec![(
            0,
            SimCommand::SetStance {
                player_id: 0,
                queued: None,
                entity_ids: vec![guard],
                stance: CombatStance::StandGround,
            },
        )];
        match self.route {
            Route::Economy => {
                let find = |def: &str| {
                    world
                        .entities
                        .iter()
                        .find(|e| e.def_id == def)
                        .map(|e| e.id)
                        .ok_or_else(|| io::Error::other(format!("missing {def} in trade scene")))
                };
                orders.push((
                    6,
                    SimCommand::Trade {
                        player_id: 0,
                        queued: None,
                        entity_ids: vec![find("trade_cart")?],
                        target_market_id: find("neutral_market")? as i32,
                    },
                ));
                if self.loss {
                    orders.push((
                        LOSS_TICK,
                        SimCommand::Move {
                            player_id: 0,
                            queued: None,
                            entity_ids: vec![guard],
                            target: Vec2i { x: 13500, y: 19500 },
                            formation: None,
                            line_end: None,
                            facing_milli_deg: None,
                        },
                    ));
                }
            }
            Route::Diplomacy => {
                // Occupying the market gives the western seat 2/5. Swearing fealty adds the east's 1/5.
                orders.extend(terms(8, 1, 0, SimCommandProposeTermsKind::Vassalage, 1));
                if self.loss {
                    // Capitulation transfers the vassal's home to the rival, taking the realm back to 2/5.
                    orders.extend(terms(
                        LOSS_TICK,
                        1,
                        2,
                        SimCommandProposeTermsKind::Surrender,
                        2,
                    ));
                }
            }
        }
        let mut runner = EngineRunner::new(engine, 0);
        for (tick, cmd) in orders {
            runner.schedule_commands(tick, vec![cmd]);
        }
        Ok(runner)
    }
}

fn terms(
    tick: u32,
    subject: i32,
    other: i32,
    kind: SimCommandProposeTermsKind,
    id: i32,
) -> [(u32, SimCommand); 2] {
    [
        (
            tick,
            SimCommand::ProposeTerms {
                player_id: subject,
                target_player_id: other,
                kind,
                subject_id: subject,
                queued: None,
            },
        ),
        (
            tick + 1,
            SimCommand::RespondTerms {
                player_id: other,
                offer_id: id,
                accept: true,
                queued: None,
            },
        ),
    ]
}

fn field(route: Route) -> MapDocument {
    const SIZE: i32 = 40;
    let centers = [
        ("west", "西市", 11, 14),
        ("east", "东关", 29, 14),
        ("south", "南城", 29, 29),
        ("ally", "西南城", 11, 29),
        ("crossing", "中立商埠", 17, 14),
    ];
    let regions = centers.map(|(id, name, x, y)| MapRegion {
        id: id.into(),
        name: name.into(),
        capture_tile: Vec2i { x, y },
        values: vec![RegionValue {
            kind: RegionValueKind::TradeChokepoint,
            tile: Vec2i { x, y },
        }],
        blockers: None,
    });
    let grid = (0..SIZE)
        .flat_map(|y| {
            (0..SIZE).map(move |x| match (x, y) {
                (0..15, 0..20) => 0,
                (15..26, 0..20) => 4,
                (_, 0..20) => 1,
                (0..20, _) => 3,
                _ => 2,
            })
        })
        .collect();
    let (id, name) = match route {
        Route::Economy => ("hegemony_economy", "护商称霸"),
        Route::Diplomacy => ("hegemony_diplomacy", "诸侯来附"),
    };
    let mut map = MapDocument {
        format_version: 1,
        id: id.into(),
        template_id: "hegemony_review".into(),
        name: name.into(),
        seed: SEED,
        width: SIZE,
        height: SIZE,
        elevation: vec![0; (SIZE * SIZE) as usize],
        terrain: vec![TerrainType::Grass; (SIZE * SIZE) as usize],
        placements: Vec::new(),
        player_starts: [(6, 6), (34, 6), (34, 31), (6, 31)]
            .into_iter()
            .enumerate()
            .map(|(id, (x, y))| PlayerStartSlot {
                player_index: id as i32,
                tile_x: x,
                tile_y: y,
            })
            .collect(),
        territory: Some(MapTerritory {
            regions: regions.into(),
            tile_region_indices: grid,
        }),
        bridges: None,
        triggers: Vec::new(),
    };
    let origin = Home { x: 0, y: 0 };
    origin.place(&mut map, "spearman", 0, 17, 14);
    if route == Route::Economy {
        origin.place(&mut map, "spearman", 0, 11, 14);
        origin.place(&mut map, "market", 0, 7, 11);
        origin.place(&mut map, "neutral_market", -1, 18, 11);
        origin.place(&mut map, "trade_cart", 0, 16, 11);
    }
    map
}
