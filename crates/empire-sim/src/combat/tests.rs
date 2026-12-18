use serde::Deserialize;

use super::{damage, siege};

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct DamageCase {
    attack: damage::Damage,
    armor: damage::Damage,
    source: i32,
    target: i32,
    melee: i32,
    pierce: i32,
    crew: i32,
    rank: i32,
    buff: i32,
    hp: i32,
    result: ExpectedDamage,
    attack_result: damage::Damage,
    hp_result: i32,
}

#[derive(Deserialize)]
struct ExpectedDamage {
    amount: i32,
    bonus: i32,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct SiegeCase {
    tick: u32,
    wants_move: bool,
    fires: bool,
    ready: bool,
    held: bool,
    state: Option<String>,
    transition: Option<i32>,
}

#[derive(Deserialize)]
struct Fixtures {
    damage: Vec<DamageCase>,
    siege: Vec<SiegeCase>,
}

fn fixtures() -> Fixtures {
    serde_json::from_str(include_str!("fixtures/pure.json")).expect("TS combat fixture validates")
}

#[test]
fn armor_buff_and_veterancy_match_typescript() {
    for (index, case) in fixtures().damage.into_iter().enumerate() {
        let hit = damage::armor_class_damage(
            &case.attack,
            Some(&case.armor),
            case.source,
            case.target,
            case.melee,
            case.pierce,
            case.crew,
        );
        assert_eq!(
            (hit.amount, hit.bonus),
            (case.result.amount, case.result.bonus),
            "damage case {index}"
        );
        assert_eq!(
            *damage::attack_damage(&case.attack, case.rank, case.buff),
            case.attack_result,
            "buff case {index}"
        );
        assert_eq!(
            damage::veteran_hit_points(case.hp, case.rank),
            case.hp_result,
            "veteran case {index}"
        );
    }
}

#[test]
fn packing_and_unpacking_match_typescript() {
    let mut state = None;
    let mut transition = None;
    for case in fixtures().siege {
        let ready = case.fires && siege::ready(&mut state, &mut transition, case.tick);
        let held =
            state.is_some() && siege::hold(&mut state, &mut transition, case.tick, case.wants_move);
        assert_eq!(
            (ready, held, &state, transition),
            (case.ready, case.held, &case.state, case.transition),
            "tick {}",
            case.tick
        );
    }
}

/// First exchange, indexed by seat (not actor ID). None uses the original ruleset;
/// Some selects desktop with or without the cohesion doctrine.
fn duel(cohesion: Option<bool>, reverse: bool, facing: [i32; 2]) -> [i32; 2] {
    use crate::{
        content::ContentRegistry,
        engine::{Engine, MatchConfig},
        math::atan2_milli_deg,
    };
    use empire_contracts::generated::{MapEntityPlacement, RulesetId};
    use serde_json::{Value, json};
    use std::sync::Arc;

    let mut fixture: Value =
        serde_json::from_str(include_str!("../economy/fixtures/settlement.json")).unwrap();
    let mut cfg: MatchConfig = serde_json::from_value(fixture["config"].take()).unwrap();
    cfg.ruleset = cohesion.map(|_| RulesetId::DesktopV1);
    let mut enemy = cfg.players[0].clone();
    enemy.player_id = 1;
    enemy.team = 1;
    cfg.players.push(enemy);
    cfg.map.player_starts.clear();
    cfg.map.placements = (if reverse { [1, 0] } else { [0, 1] })
        .into_iter()
        .map(|seat| MapEntityPlacement {
            def_id: "knight".into(),
            owner_id: seat,
            tile_x: 10 + seat,
            tile_y: 10,
            facing_milli_deg: facing[seat as usize],
            footprint_tiles_x: None,
            footprint_tiles_y: None,
        })
        .collect();
    let catalog: Value = serde_json::from_str(include_str!("../ai/fixtures/pure.json")).unwrap();
    let reg = &mut fixture["registry"];
    let defs = reg["entities"].as_array_mut().unwrap();
    let catalog = catalog["definitions"].as_array().unwrap();
    for id in ["militia", "lumber_camp", "mining_camp", "knight"] {
        let mut def = catalog.iter().find(|d| d["id"] == id).unwrap().clone();
        if id == "knight" {
            def["combat"]["weapons"][0]["maxRangeMilli"] = json!(1000);
        }
        defs.push(def);
    }
    if cohesion == Some(false) {
        let pack: Value = serde_json::from_str(include_str!(
            "../../../../packages/data/src/packs/desktop/content.json"
        ))
        .unwrap();
        let mut doctrine = pack["triggers"]
            .as_array()
            .unwrap()
            .iter()
            .filter_map(|t| t["actions"].as_array())
            .flatten()
            .find(|a| a["type"] == "regiment_doctrine")
            .unwrap()
            .clone();
        doctrine["params"]
            .as_object_mut()
            .unwrap()
            .remove("cohesion");
        reg["triggers"] = json!([{"event": "onTick", "actions": [doctrine]}]);
    }
    let registry = ContentRegistry::from_json(&serde_json::to_vec(reg).unwrap()).unwrap();
    let mut engine = Engine::new(Arc::new(registry), cfg).unwrap();
    let world = engine.world_mut();
    assert_eq!(
        crate::regiments::cohesion::enabled(world),
        cohesion == Some(true)
    );
    assert_eq!(
        world.entities.iter().next().unwrap().owner_id,
        i32::from(reverse)
    );
    super::CombatSystem::default().step(world);
    let mut losses = [0; 2];
    for unit in world.entities.iter() {
        losses[unit.owner_id as usize] = unit.max_hp - unit.hp;
        let dx = if unit.owner_id == 0 { 1000 } else { -1000 };
        assert_eq!(unit.facing_milli_deg, atan2_milli_deg(0, dx));
    }
    losses
}

#[test]
fn cohesion_melee_uses_entry_facing_in_both_actor_orders() {
    // Box armor leaves 7 frontal damage, 8 on a flank and 9 from behind.
    for reverse in [false, true] {
        assert_eq!(duel(Some(true), reverse, [90_000; 2]), [8, 8]);
        assert_eq!(duel(Some(true), reverse, [0; 2]), [7, 9]);
        assert_eq!(duel(Some(true), reverse, [180_000; 2]), [9, 7]);
    }
}

#[test]
fn legacy_melee_keeps_ordered_turns_without_cohesion() {
    for (rules, expected) in [(None, [8, 9]), (Some(false), [7, 8])] {
        assert_eq!(duel(rules, false, [90_000; 2]), expected);
        assert_eq!(duel(rules, true, [90_000; 2]), [expected[1], expected[0]]);
    }
}
