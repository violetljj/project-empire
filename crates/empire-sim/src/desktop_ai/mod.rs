//! Desktop seat decisions from the same fog-filtered observations as the local player.

pub mod diplomacy;
pub mod economy;
pub mod military;

use crate::engine::{PlayerView, World};

impl World {
    /// Add the local city observations required by the desktop controllers.
    pub fn desktop_player_view(&self, owner: i32) -> Option<PlayerView> {
        let mut view = self.player_view(owner)?;
        view.desktop_city = economy::observe(self, &view);
        Some(view)
    }
}
