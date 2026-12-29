//! Recreate a standard solo setup, never a save slot, AI observer, LAN seat
//! or exhibition. Preserve actually rolled civilizations, not the random tokens.
use super::{SkeletonMatch, opening_with_ruleset, skirmish_ruleset, spawn_local};
use crate::{SimSpeed, battlefield::BattlefieldMap, runtime::HostRuntime};
use empire_contracts::generated::{AIDifficulty, ReplayPlayerAiDifficulty as Level};
use empire_sim::desktop_ai::Persona;
use empire_sim::engine::MatchConfig;
use std::{env, io};

#[derive(Clone, Debug, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub struct Rematch {
    pub settings: SkeletonMatch,
    pub reversed: bool,
}

impl Rematch {
    pub(crate) fn from_engine(engine: &empire_sim::engine::Engine, viewer: i32) -> Option<Self> {
        let mut plan = Self::from_game(&engine.world().config, viewer)?;
        let custom = engine.desktop_ai_personas();
        if !custom.is_empty() {
            let mut roles = vec![Persona::Native; plan.settings.difficulties.len()];
            for (seat, role) in custom {
                *roles.get_mut(usize::try_from(seat).ok()?.checked_sub(1)?)? = role;
            }
            plan.settings.personas = roles;
        }
        Some(plan)
    }

    pub(crate) fn from_game(config: &MatchConfig, viewer: i32) -> Option<Self> {
        let players = &config.players;
        let seats = i32::try_from(players.len()).ok()?;
        if viewer != 0
            || seats < 2
            || !players.len().is_multiple_of(2)
            || config.map.player_starts.len() != players.len()
            || players
                .iter()
                .enumerate()
                .any(|(i, p)| p.player_id != i as i32 || p.is_ai != (i != 0))
        {
            return None;
        }
        let skeleton = config.map.template_id.clone();
        let prefix = format!("skeleton_{skeleton}_{seats}_{}_", config.seed);
        let suffix = config.map.id.strip_prefix(&prefix)?;
        let reversed = suffix.ends_with("_reversed");
        let competitive = match suffix.strip_suffix("_reversed").unwrap_or(suffix) {
            "competitive" => true,
            "open" => false,
            _ => return None,
        };
        let difficulties = players
            .iter()
            .skip(1)
            .map(|p| match p.ai_difficulty {
                Some(Level::Casual) => AIDifficulty::Casual,
                Some(Level::Hard) => AIDifficulty::Hard,
                Some(Level::Grandmaster) => AIDifficulty::Grandmaster,
                _ => AIDifficulty::Standard,
            })
            .collect();
        Some(Self {
            settings: SkeletonMatch {
                skeleton,
                seed: config.seed,
                seats,
                competitive,
                civs: players.iter().map(|p| Some(p.civ_id.clone())).collect(),
                difficulties,
                personas: Vec::new(),
            },
            reversed,
        })
    }

    pub(crate) fn next(&self, mode: &str) -> Option<Self> {
        let mut result = self.clone();
        match mode {
            "again" => {}
            "swap" => result.reversed = !result.reversed,
            "reroll" => result.settings.seed = self.settings.seed.rem_euclid(999_999) + 1,
            _ => return None,
        }
        Some(result)
    }
}

pub(super) fn change_sides(config: &mut MatchConfig) -> io::Result<()> {
    let seats = config.players.len();
    let map = &mut config.map;
    if seats < 2 || !seats.is_multiple_of(2) || map.player_starts.len() != seats {
        return Err(super::invalid("此地图不支持换边"));
    }
    // Opening territory uses the start vector index. Move both spawn positions
    // and owned placements, leaving neutral sites and blocker indices intact.
    map.player_starts.rotate_left(seats / 2);
    for (index, start) in map.player_starts.iter_mut().enumerate() {
        start.player_index = index as i32;
    }
    for e in &mut map.placements {
        if (0..seats as i32).contains(&e.owner_id) {
            e.owner_id = (e.owner_id + seats as i32 / 2) % seats as i32;
        }
    }
    map.id.push_str("_reversed");
    Ok(())
}

pub fn spawn_reversed(
    registry: &[u8],
    catalog: &[u8],
    settings: &SkeletonMatch,
    speed: SimSpeed,
    paused: bool,
) -> io::Result<(HostRuntime, BattlefieldMap)> {
    let rules = skirmish_ruleset(env::var("EMPIRE_RULESET").as_deref())?;
    let (registry, mut config) = opening_with_ruleset(registry, catalog, settings, Some(rules))?;
    change_sides(&mut config)?;
    spawn_local(registry, config, settings, speed, paused)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{blackwood::TEST_REGISTRY, skeleton_match::PACKAGED_CATALOG};

    #[test]
    fn local_ai_style_survives_a_save_and_all_restarts_without_becoming_a_team_buff() {
        let roles = vec![Persona::Native, Persona::Merchant, Persona::Sentinel];
        let settings = SkeletonMatch {
            seats: 4,
            personas: roles.clone(),
            difficulties: vec![
                AIDifficulty::Casual,
                AIDifficulty::Hard,
                AIDifficulty::Standard,
            ],
            ..SkeletonMatch::default()
        };
        let (registry, mut cfg) = opening_with_ruleset(
            TEST_REGISTRY,
            PACKAGED_CATALOG,
            &settings,
            Some(empire_contracts::generated::RulesetId::DesktopV1),
        )
        .unwrap();
        cfg.retain_history = Some(true);
        let registry = std::sync::Arc::new(registry);
        let mut engine = empire_sim::engine::Engine::new_live(registry.clone(), cfg).unwrap();
        let before = engine.state_hash();
        engine
            .set_desktop_ai_personas(&[(2, Persona::Merchant), (3, Persona::Sentinel)])
            .unwrap();
        assert_eq!(engine.state_hash(), before);
        engine.step(&[]);
        let copy = empire_sim::engine::Engine::from_save(registry, engine.capture_save().unwrap())
            .unwrap();
        let plan = Rematch::from_engine(&copy, 0).unwrap();
        for mode in ["again", "swap", "reroll"] {
            let next = plan.next(mode).unwrap();
            assert_eq!(next.settings.personas, roles);
            assert_eq!(next.settings.difficulties, settings.difficulties);
        }
        let mut invalid = settings;
        invalid.personas.pop();
        assert!(invalid.validate_roster_lengths().is_err());
    }

    #[test]
    fn replay_the_rolled_roster_or_move_starts_without_moving_neutral_resources() {
        for seats in [2, 4] {
            let setup = SkeletonMatch {
                seats,
                competitive: true,
                civs: vec![None; seats as usize],
                difficulties: vec![AIDifficulty::Hard; seats as usize - 1],
                ..SkeletonMatch::default()
            };
            let (_, mut config) =
                opening_with_ruleset(TEST_REGISTRY, PACKAGED_CATALOG, &setup, None).unwrap();
            let plan = Rematch::from_game(&config, 0).unwrap();
            assert!(plan.settings.civs.iter().all(Option::is_some));
            assert_eq!(plan.settings.difficulties, setup.difficulties);
            let (_, original) =
                opening_with_ruleset(TEST_REGISTRY, PACKAGED_CATALOG, &plan.settings, None)
                    .unwrap();
            assert_eq!(config.players, original.players);
            assert_eq!(plan.next("again"), Some(plan.clone()));
            assert_ne!(plan.next("reroll").unwrap().settings.seed, setup.seed);
            assert!(Rematch::from_game(&config, 1).is_none());
            change_sides(&mut config).unwrap();
            let expected = plan.next("swap").unwrap();
            assert_eq!(Rematch::from_game(&config, 0), Some(expected.clone()));
            assert_eq!(expected.next("swap"), Some(plan));
            let far = &original.map.player_starts[seats as usize / 2];
            let now = &config.map.player_starts[0];
            assert_eq!((now.tile_x, now.tile_y), (far.tile_x, far.tile_y));
            assert_eq!(original.map.terrain, config.map.terrain);
            for (a, b) in original.map.placements.iter().zip(&config.map.placements) {
                assert_eq!((a.tile_x, a.tile_y), (b.tile_x, b.tile_y));
                if a.owner_id < 0 {
                    assert_eq!(a, b);
                } else {
                    assert_eq!(b.owner_id, (a.owner_id + seats / 2) % seats);
                }
            }
        }
    }
}
