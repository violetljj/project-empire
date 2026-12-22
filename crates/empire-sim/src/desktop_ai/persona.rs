//! Optional single-seat planning priorities. They change neither the seat's
//! difficulty budget nor its units, technology, visibility or victory rules.
use serde::{Deserialize, Serialize};

use super::profiles::Profile;

#[derive(Clone, Copy, Debug, Default, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Persona {
    /// Use the civilization's unmodified, data-driven personality.
    #[default]
    Native,
    Merchant,
    Sentinel,
    Aggressor,
}

impl Persona {
    pub(super) fn is_native(&self) -> bool {
        *self == Self::Native
    }

    pub(super) fn temper(self, profile: &mut Profile) {
        let (attack, guard, diplomacy) = match self {
            Self::Native => return,
            Self::Merchant => (530, 330, 480),
            Self::Sentinel => (425, 520, 410),
            Self::Aggressor => (825, 150, 720),
        };
        profile.military.aggression_permille = attack;
        profile.military.guard_fraction_permille = guard;
        profile.diplomacy.aggression_permille = diplomacy;
    }
}
