use std::sync::Arc;

use empire_contracts::generated::{RulesetId, TickCommandBundle};
use empire_sim::engine::Engine;

use crate::{
    blackwood::TEST_REGISTRY,
    skeleton_match::{PACKAGED_CATALOG, SkeletonMatch, opening_with_ruleset},
};

// Public stateHash at the opening, at 100-tick boundaries and after the last order settles.
// Recorded on the threshold-only build (428‰). Later civilization rules must leave this tape alone.
const CHECKPOINTS: [(u32, u32); 14] = [
    (0, 0xd26d5102),
    (100, 0x9610f6e1),
    (200, 0x7f5dbb42),
    (300, 0x2a11e214),
    (400, 0xbc211fb1),
    (500, 0xeb905b27),
    (600, 0x358769a0),
    (700, 0x735df2e8),
    (800, 0x2fa6466a),
    (900, 0x696952b1),
    (1000, 0x34fdc422),
    (1100, 0x0a0a2d44),
    (1200, 0xa894afd7),
    (1240, 0x2a16648c),
];

#[test]
#[ignore = "1,240-tick native Blackwood fixed-order regression"]
fn desktop_blackwood_fixed_orders_at_three_of_seven() {
    let (registry, mut config) = opening_with_ruleset(
        TEST_REGISTRY,
        PACKAGED_CATALOG,
        &SkeletonMatch::default(),
        Some(RulesetId::DesktopV1),
    )
    .unwrap();
    config.retain_history = Some(true);
    // Reproduce the recorded AI orders, not decisions from the current AI.
    let mut engine = Engine::new(Arc::new(registry), config).unwrap();
    engine.install_gameplay_systems();
    let tape: Vec<TickCommandBundle> =
        serde_json::from_str(include_str!("blackwood-command-tape.json")).unwrap();
    let mut orders = tape.iter().peekable();
    for (boundary, expected) in CHECKPOINTS {
        while engine.world().tick < boundary {
            let batch = orders.next_if(|batch| batch.tick == engine.world().tick);
            engine.step(batch.map_or(&[], |batch| batch.commands.as_slice()));
        }
        assert_eq!(
            engine.state_hash(),
            expected,
            "Blackwood divergence at tick {boundary}"
        );
    }
    assert!(orders.next().is_none());
}
