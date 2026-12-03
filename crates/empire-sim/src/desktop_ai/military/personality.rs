use serde::{Deserialize, Serialize};

/// Per-seat preferences on a 0–1000 scale.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Personality {
    pub aggression_permille: u16,
    pub retreat_threshold_permille: u16,
    pub guard_fraction_permille: u16,
}

impl Default for Personality {
    fn default() -> Self {
        Self {
            aggression_permille: 650,
            retreat_threshold_permille: 1000,
            guard_fraction_permille: 250,
        }
    }
}
