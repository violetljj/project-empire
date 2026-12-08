use super::*;
use crate::blackwood::TEST_REGISTRY;

fn env_config(vars: &[(&str, &str)]) -> io::Result<SkeletonMatch> {
    SkeletonMatch::from_values(|key| {
        Ok(vars
            .iter()
            .find(|(name, _)| *name == key)
            .map(|(_, value)| value.to_string()))
    })
}

#[test]
fn absent_choices_keep_old_picker_and_direct_launch_identical() {
    let old: SkeletonMatch = serde_json::from_str(
        r#"{"skeleton":"blackwood_pass","seed":1000,"seats":2,"competitive":false}"#,
    )
    .unwrap();
    assert_eq!(env_config(&[]).unwrap(), old);
    let (_, config) = opening(TEST_REGISTRY, PACKAGED_CATALOG, &old).unwrap();
    assert_eq!(config.players[0].civ_id, "aegis_kingdom");
    assert_eq!(config.players[0].ai_difficulty, None);
    assert_eq!(config.players[1].civ_id, "steppe_khanate");
    assert_eq!(
        config.players[1].ai_difficulty,
        Some(ReplayPlayerAiDifficulty::Standard)
    );
}

#[test]
fn direct_and_picker_choices_reach_the_same_replay_roster() {
    let direct = env_config(&[
        ("EMPIRE_MAP_SKELETON", "twin_river_crossings"),
        ("EMPIRE_MAP_SEATS", "4"),
        ("EMPIRE_MAP_SEED", "1388"),
        (
            "EMPIRE_MAP_CIVS",
            "xuanyao_dynasty, random, ironforge_guild, random",
        ),
        ("EMPIRE_AI_DIFFICULTY", "casual,hard,grandmaster"),
    ])
    .unwrap();
    let picker: SkeletonMatch = serde_json::from_value(serde_json::json!({
        "skeleton":"twin_river_crossings","seed":1388,"seats":4,"competitive":false,
        "civs":["xuanyao_dynasty",null,"ironforge_guild",null],
        "difficulties":["casual","hard","grandmaster"]
    }))
    .unwrap();
    assert_eq!(direct, picker);
    let (_, config) = opening(TEST_REGISTRY, PACKAGED_CATALOG, &direct).unwrap();
    let (_, repeated) = opening(TEST_REGISTRY, PACKAGED_CATALOG, &picker).unwrap();
    assert_eq!(config.players, repeated.players);
    assert_eq!(config.players[0].civ_id, "xuanyao_dynasty");
    assert_eq!(config.players[2].civ_id, "ironforge_guild");
    assert_eq!(
        config.players.iter().map(|p| p.team).collect::<Vec<_>>(),
        [1, 1, 2, 2]
    );
    use ReplayPlayerAiDifficulty::{Casual, Grandmaster, Hard};
    assert_eq!(
        config
            .players
            .iter()
            .map(|p| p.ai_difficulty)
            .collect::<Vec<_>>(),
        [None, Some(Casual), Some(Hard), Some(Grandmaster)]
    );
    let mut fixed = direct;
    fixed.civs[1] = Some("solaris_dominion".into());
    let (_, other) = opening(TEST_REGISTRY, PACKAGED_CATALOG, &fixed).unwrap();
    assert_eq!(config.map, other.map);
    assert_eq!(config.players[3], other.players[3]);
    fixed.civs[1] = None;
    fixed.seed += 1;
    let (_, rerolled) = opening(TEST_REGISTRY, PACKAGED_CATALOG, &fixed).unwrap();
    assert!(
        config.players[1].civ_id != rerolled.players[1].civ_id
            || config.players[3].civ_id != rerolled.players[3].civ_id
    );
}

#[test]
fn invalid_direct_choices_fail_instead_of_silently_substituting_defaults() {
    for vars in [
        [("EMPIRE_MAP_CIVS", "random")],
        [("EMPIRE_MAP_CIVS", "random,")],
        [("EMPIRE_AI_DIFFICULTY", "hard,casual")],
        [("EMPIRE_AI_DIFFICULTY", "typo")],
    ] {
        assert_eq!(
            env_config(&vars).unwrap_err().kind(),
            io::ErrorKind::InvalidInput
        );
    }
    let bad = env_config(&[("EMPIRE_MAP_CIVS", "missing_civ,random")]).unwrap();
    assert_eq!(
        opening(TEST_REGISTRY, PACKAGED_CATALOG, &bad)
            .err()
            .unwrap()
            .kind(),
        io::ErrorKind::InvalidInput
    );
}
