use std::ops::Deref;

use bevy::prelude::Resource;

/// Terrain and opening placement data published to Bevy at startup.
#[derive(Resource)]
pub struct BattlefieldMap(pub(super) empire_host::battlefield::BattlefieldMap);

impl Deref for BattlefieldMap {
    type Target = empire_host::battlefield::BattlefieldMap;

    fn deref(&self) -> &Self::Target {
        &self.0
    }
}
