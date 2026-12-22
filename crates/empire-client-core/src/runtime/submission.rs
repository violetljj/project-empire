//! Minimal local diagnostics, not part of the simulation or the save. A
//! command reaching the host queue does not mean it was executed.
use empire_contracts::generated::{CombatStance, SimCommand};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) struct Submitted {
    generation: u64,
    tick: u32,
    verb: &'static str,
}

impl Submitted {
    pub(super) fn new(generation: u64, tick: u32, command: &SimCommand) -> Self {
        Self {
            generation,
            tick,
            verb: public_verb(command),
        }
    }

    pub(super) fn for_view(self, generation: u64) -> Option<(u32, &'static str)> {
        (generation == self.generation).then_some((self.tick, self.verb))
    }
}

// Use only fixed public identifiers. No user data, targets, command
// payloads or player-supplied strings are stored. The four stances are
// distinct actions in the HUD even though they share one command type.
fn public_verb(command: &SimCommand) -> &'static str {
    match command {
        SimCommand::SetStance { stance, .. } => match stance {
            CombatStance::Aggressive => "stance/aggressive",
            CombatStance::StandGround => "stance/stand_ground",
            CombatStance::Defensive => "stance/defensive",
            CombatStance::NoAttack => "stance/no_attack",
        },
        _ => command.wire_type(),
    }
}

#[test]
fn stance_is_distinct_from_the_previous_map_click_and_invalid_after_reload() {
    let submit = Submitted::new(
        11,
        150,
        &SimCommand::SetStance {
            player_id: 7,
            entity_ids: vec![918_234],
            queued: None,
            stance: CombatStance::StandGround,
        },
    );
    assert_eq!(submit.for_view(11), Some((150, "stance/stand_ground")));
    assert_eq!(submit.for_view(12), None);
}
