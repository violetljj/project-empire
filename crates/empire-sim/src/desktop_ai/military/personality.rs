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
        crate::desktop_ai::profiles::Profiles::bundled()
            .default
            .military
    }
}
