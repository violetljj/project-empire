use std::{io, sync::Arc};

use empire_contracts::generated::{
    AIDifficulty, NetRoomState, NetSeatOccupant, NetSeatState, ReplayPlayerAiDifficulty, RulesetId,
};
use empire_sim::engine::Engine;

use crate::{
    EngineRunner,
    skeleton_match::{self, PACKAGED_CATALOG, SkeletonMatch},
};

pub(super) fn runner(
    registry: &[u8],
    room: &NetRoomState,
    seats: &[NetSeatState],
    viewer: i32,
) -> io::Result<EngineRunner> {
    let settings = SkeletonMatch {
        skeleton: room.config.template_id.clone(),
        seed: room.config.seed,
        seats: seats.len() as i32,
        competitive: false,
        ..SkeletonMatch::default()
    };
    let (registry, mut config) = skeleton_match::opening_with_ruleset(
        registry,
        PACKAGED_CATALOG,
        &settings,
        Some(RulesetId::DesktopV1),
    )?;
    for (opening, seat) in config.players.iter_mut().zip(seats) {
        if opening.player_id != seat.seat_index || seat.occupant == NetSeatOccupant::Open {
            return Err(io::Error::other("relay supplied an invalid opening roster"));
        }
        opening.name.clone_from(&seat.name);
        opening.civ_id.clone_from(&seat.civ_id);
        opening.team = seat.team;
        opening.is_ai = seat.occupant == NetSeatOccupant::Ai;
        opening.ai_difficulty = opening.is_ai.then_some(match seat.ai_difficulty {
            AIDifficulty::Casual => ReplayPlayerAiDifficulty::Casual,
            AIDifficulty::Standard => ReplayPlayerAiDifficulty::Standard,
            AIDifficulty::Hard => ReplayPlayerAiDifficulty::Hard,
            AIDifficulty::Grandmaster => ReplayPlayerAiDifficulty::Grandmaster,
        });
    }
    config.max_population_cap = Some(room.config.max_population_cap);
    config.victory_mode = Some(room.config.victory_mode);
    config.diplomacy_locked = Some(room.config.diplomacy_locked);
    config.starting_age = Some(room.config.starting_age);
    config.starting_resources_mode = Some(room.config.starting_resources_mode);
    config.reveal_mode = Some(room.config.reveal_mode);
    config.treaty_minutes = Some(room.config.treaty_minutes);
    config.seasons_enabled = Some(room.config.seasons_enabled);
    let engine = Engine::new_live(Arc::new(registry), config).map_err(io::Error::other)?;
    Ok(EngineRunner::new(engine, viewer))
}
