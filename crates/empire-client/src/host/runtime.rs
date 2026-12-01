use std::ops::Deref;

use bevy::prelude::Resource;

/// The simulation session resource shared by Bevy systems.
#[derive(Resource)]
pub struct HostRuntime(empire_host::runtime::HostRuntime);

impl From<empire_host::runtime::HostRuntime> for HostRuntime {
    fn from(runtime: empire_host::runtime::HostRuntime) -> Self {
        Self(runtime)
    }
}

impl Deref for HostRuntime {
    type Target = empire_host::runtime::HostRuntime;

    fn deref(&self) -> &Self::Target {
        &self.0
    }
}
