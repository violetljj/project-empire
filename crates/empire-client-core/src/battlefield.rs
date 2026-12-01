use std::ops::Deref;

use bevy::prelude::Resource;

/// Terrain and opening placement data published to Bevy at startup.
#[derive(Resource)]
pub struct BattlefieldMap(empire_host::battlefield::BattlefieldMap);

impl From<empire_host::battlefield::BattlefieldMap> for BattlefieldMap {
    fn from(map: empire_host::battlefield::BattlefieldMap) -> Self {
        Self(map)
    }
}

impl Deref for BattlefieldMap {
    type Target = empire_host::battlefield::BattlefieldMap;

    fn deref(&self) -> &Self::Target {
        &self.0
    }
}
