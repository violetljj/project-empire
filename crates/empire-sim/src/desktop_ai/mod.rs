//! Desktop seat decisions from the same fog-filtered observations as the local player.

pub(crate) mod coordinator;
pub(crate) mod delegation;
mod difficulty;
pub mod diplomacy;
pub mod economy;
pub mod military;
mod profiles;
mod site_traffic;

pub(crate) use military::recruitment::Recruit;

use empire_contracts::generated::{DesktopDelegation, RulesetId};

use crate::engine::{PlayerView, World};

impl World {
    pub fn desktop_delegation(&self, owner: i32) -> Option<DesktopDelegation> {
        if self.config.ruleset != Some(RulesetId::DesktopV1) {
            return None;
        }
        let player = self.players.get(&owner)?;
        Some(self.delegation.view(owner, player.is_ai))
    }

    /// Add the local city observations required by the desktop controllers.
    pub fn desktop_player_view(&self, owner: i32) -> Option<PlayerView> {
        let mut view = self.player_view(owner)?;
        view.desktop_city = economy::observe(self, &view);
        Some(view)
    }
}
