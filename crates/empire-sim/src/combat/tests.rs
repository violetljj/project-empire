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
