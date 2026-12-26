use super::{EngineError, EntityStore, MatchConfig, Player, World};
use crate::{
    content::ContentRegistry,
    math::SeededRng,
    nav::{LAND, NavGrid, is_bridge_prop},
};
use empire_contracts::{generated::*, map::MapEntityPlacement};
use serde_json::Value;
use std::{
    collections::{BTreeMap, BTreeSet},
    sync::Arc,
};

pub fn placement(id: &str, owner: i32, x: i32, y: i32) -> MapEntityPlacement {
    MapEntityPlacement {
        def_id: id.to_owned(),
        owner_id: owner,
        tile_x: x,
        tile_y: y,
        facing_milli_deg: 0,
        footprint_tiles_x: None,
        footprint_tiles_y: None,
    }
}
fn start_resources(
    mut base: ResourceBundle,
    mode: Option<StartingResourcesMode>,
) -> ResourceBundle {
    match mode {
        Some(StartingResourcesMode::High) => {
            base.food += 600;
            base.wood += 600;
            base.gold += 600;
            base.stone += 600;
            base
        }
        Some(StartingResourcesMode::Deathmatch) => ResourceBundle {
            food: 10000,
            wood: 10000,
            gold: 8000,
            stone: 4000,
        },
        _ => base,
    }
}
fn match_param(civ: &Value, key: &str, default: i32) -> i32 {
    civ["hooks"]
        .as_array()
        .into_iter()
        .flatten()
        .filter(|hook| hook["event"] == "onMatchStart")
        .find_map(|hook| hook["params"][key].as_i64())
        .map_or(default, |n| n as i32)
}
pub(super) fn assemble(
    registry: Arc<ContentRegistry>,
    config: MatchConfig,
) -> Result<World, EngineError> {
    let map = Arc::new(config.map.clone());
    let cells = map
        .width
        .checked_mul(map.height)
        .and_then(|n| usize::try_from(n).ok())
        .ok_or_else(|| EngineError("invalid map dimensions".into()))?;
    if map.width <= 0
        || map.height <= 0
        || map.terrain.len() != cells
        || map.elevation.len() != cells
    {
        return Err(EngineError("map grids must match map dimensions".into()));
    }
    let (registry, mechanics) = if config.ruleset == Some(RulesetId::DesktopV1) {
        crate::mechanics::load(registry, &config.players)?
    } else {
        (registry, None)
    };
    let regiments = (config.ruleset == Some(RulesetId::DesktopV1))
        .then(|| crate::regiments::Regiments::new(&registry))
        .transpose()?;
    let territory = (config.ruleset == Some(RulesetId::DesktopV1) && map.territory.is_some())
        .then(|| crate::rules::Territory::new(&map, &registry))
        .transpose()?;
    let base_defs: BTreeMap<_, _> = registry
        .gameplay_entities()?
        .into_iter()
        .map(|mut d| {
            if let Some(regiments) = &regiments {
                regiments.rules.apply_defaults(&mut d);
            }
            (d.id.clone(), d)
        })
        .collect();
    let definition_ids = base_defs
        .keys()
        .enumerate()
        .map(|(index, id)| (id.clone(), index as u32))
        .collect();
    let indexed_definitions = base_defs.values().cloned().collect();
    let fog = crate::rules::FogOfWar::new(
        map.width,
        map.height,
        config.reveal_mode.unwrap_or(RevealMode::Normal),
    );
    let mut w = World {
        delegation: Default::default(),
        mechanics,
        territory,
        regiments,
        residents: if config.ruleset == Some(RulesetId::DesktopV1) {
            Some(crate::economy::residents::Residents::new(&registry)?)
        } else {
            None
        },
        tick: 0,
        building_topology_version: 0,
        nav: NavGrid::for_ruleset(&map, config.ruleset),
        rng: SeededRng::new(config.seed as u32),
        map,
        registry,
        flags: DebugFlags {
            instant_build: false,
            reveal_mode: config.reveal_mode.unwrap_or(RevealMode::Normal),
        },
        treaty_remaining_ticks: config.treaty_minutes.unwrap_or(0) * 1200,
        season: config
            .seasons_enabled
            .unwrap_or(false)
            .then(Default::default),
        config,
        entities: EntityStore::default(),
        players: super::IdRows::default(),
        base_defs,
        definition_ids,
        indexed_definitions,
        player_definition_offsets: BTreeMap::new(),
        span_defs: BTreeMap::new(),
        winter_charts: Default::default(),
        queued_facing: None,
        events: Vec::new(),
        projectiles: Vec::new(),
        next_projectile_seq: 1,
        market_prices: MarketPrices {
            food: 100,
            wood: 100,
            stone: 130,
        },
        carried_farm_ids: BTreeMap::new(),
        tactical_callouts: BTreeMap::new(),
        last_attack_alert_tick: BTreeMap::new(),
        victory_countdown: None,
        game_over: None,
        waystation_vision_changed: false,
        next_terms_offer_id: 1,
        terms_offers: BTreeMap::new(),
        human_terms_offer_ids: BTreeSet::new(),
        treaty_receipts: BTreeMap::new(),
        recent_flares: Vec::new(),
        fog,
        analytics: None,
        active_terrain_stakes: Vec::new(),
        forest_cover: None,
        shelter_watches: BTreeMap::new(),
        influence_bonuses: BTreeMap::new(),
        unit_attack_bonuses: BTreeMap::new(),
        all_players_defeated: false,
        internal_commands: Vec::new(),
        regicide_kills: BTreeMap::new(),
        recent_tributes: Vec::new(),
    };
    let seats = w.config.players.clone();
    for s in &seats {
        let civ = w
            .table_row("civilizations", &s.civ_id)
            .ok_or_else(|| EngineError(format!("unknown civilization {}", s.civ_id)))?;
        let resources = start_resources(
            serde_json::from_value(civ["startingResources"].clone())?,
            w.config.starting_resources_mode,
        );
        let policy = w
            .table_row("economicPolicies", "agrarian")
            .map(|_| "agrarian".into());
        let mut p = Player::new(
            s,
            w.config.starting_age.unwrap_or(AgeId::Dark),
            resources,
            policy,
        );
        p.auto_shelter_villagers = w.residents.is_some();
        p.regional_war = w.territory.is_some();
        for other in &seats {
            p.diplomacy.insert(
                other.player_id,
                if other.team == s.team || s.player_id == other.player_id {
                    DiplomaticStance::Ally
                } else {
                    DiplomaticStance::Enemy
                },
            );
        }
        w.players.insert(s.player_id, p);
        w.rebuild_resolved_defs(s.player_id)?;
    }
    let mut territorial_placements = w
        .territory
        .as_ref()
        .map(|_| Vec::with_capacity(w.map.placements.len()));
    for p in &Arc::clone(&w.map).placements {
        let spawned = if is_bridge_prop(&p.def_id) && !w.base_defs.contains_key(&p.def_id) {
            w.nav.stamp_bridge(p.tile_x, p.tile_y, 1, 1, 1);
            None
        } else {
            Some(w.spawn_entity_at_tile(p, true)?)
        };
        if let Some(ids) = &mut territorial_placements {
            ids.push(spawned);
        }
    }
    for s in &seats {
        let Some(slot) = usize::try_from(s.player_id)
            .ok()
            .and_then(|i| w.map.player_starts.get(i))
            .or(w.map.player_starts.first())
        else {
            continue;
        };
        let (x, y) = (slot.tile_x, slot.tile_y);
        let yard = super::muster::Yard::opening(&w, s.player_id, (x, y));
        let (tx, ty) = yard.map_or((1.max(x - 2), 1.max(y - 2)), |yard| yard.corner());
        let tc = w.spawn_entity_at_tile(&placement("town_center", s.player_id, tx, ty), true)?;
        let rally = match yard {
            Some(yard) => yard.rally(&w, LAND, Some(s.team), true),
            None => Some(Vec2i {
                x: (x + 3) * 1000 + 500,
                y: (y + 3) * 1000 + 500,
            }),
        };
        w.entities.get_mut(tc).expect("just spawned").rally_point = rally;
        let civ = w
            .table_row("civilizations", &s.civ_id)
            .expect("civilization checked")
            .clone();
        let mut offset = 0;
        let mut deployed = BTreeSet::new();
        for stack in civ["startingUnits"].as_array().into_iter().flatten() {
            let id = stack["defId"]
                .as_str()
                .ok_or_else(|| EngineError("starting unit missing defId".into()))?;
            for _ in 0..stack["count"].as_i64().unwrap_or(0) {
                let (sx, sy) = if let Some(yard) = yard {
                    let mask = w
                        .definition(s.player_id, id)
                        .map_or(LAND, |d| d.footprint.passability_mask);
                    let tile = yard
                        .recruit(offset, |(sx, sy)| {
                            !deployed.contains(&(sx, sy))
                                && w.nav.is_walkable(sx, sy, mask, Some(s.team), None)
                        })
                        .ok_or_else(|| EngineError(format!("no starting tile for {id}")))?;
                    deployed.insert(tile);
                    tile
                } else {
                    (x + offset % 3 - 1, y + 3 + offset / 3)
                };
                w.spawn_entity_at_tile(&placement(id, s.player_id, sx, sy), true)?;
                offset += 1;
            }
        }
        w.players
            .get_mut(&s.player_id)
            .expect("validated seat")
            .market_fee_percent = Some(match_param(&civ, "marketFeePercent", 20));
        let mut sheep = match_param(&civ, "bonusSheep", 0);
        if sheep > 0
            && let Some(id) = w
                .registry
                .entities()
                .iter()
                .find(|d| {
                    w.base_defs[&d.id].tags.iter().any(|t| t == "herdable")
                        && w.base_defs[&d.id]
                            .resource_node
                            .as_ref()
                            .is_some_and(|n| n.resource_type == ResourceType::Food)
                })
                .map(|d| d.id.clone())
        {
            let center = w.entities.get(tc).expect("just spawned");
            let (cx, cy) = (center.x / 1000, center.y / 1000);
            let occupied: BTreeSet<_> = w
                .entities
                .iter()
                .map(|e| (e.x / 1000, e.y / 1000))
                .collect();
            'rings: for r in 1..=w.map.width.max(w.map.height) {
                for dy in -r..=r {
                    for dx in -r..=r {
                        let (sx, sy) = yard.map_or((cx + dx, cy + dy), |yard| yard.at(dx, dy));
                        if dx.abs().max(dy.abs()) == r
                            && !occupied.contains(&(sx, sy))
                            && w.nav.is_walkable(sx, sy, LAND, Some(s.team), None)
                        {
                            w.spawn_entity_at_tile(&placement(&id, s.player_id, sx, sy), true)?;
                            sheep -= 1;
                            if sheep == 0 {
                                break 'rings;
                            }
                        }
                    }
                }
            }
        }
    }
    super::kits::apply(&mut w)?;
    crate::regiments::register_opening(&mut w);
    w.recompute_populations();
    crate::combat::initialize_forest_concealment(&mut w);
    w.update_fog();
    if let Some(placements) = territorial_placements {
        crate::rules::Territory::start(&mut w, placements)?;
    }
    if w.config.retain_history != Some(false) {
        w.analytics = Some(super::MatchTracker::new(&w));
    }
    Ok(w)
}
