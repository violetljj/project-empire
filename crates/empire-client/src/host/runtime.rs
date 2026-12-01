use std::{
    collections::VecDeque,
    ops::Deref,
    sync::{Mutex, PoisonError},
};

use bevy::prelude::Resource;
use empire_contracts::generated::SimCommand;
use empire_host::runtime::HostStopped;

use crate::input::{ORDER_ECHO_LIMIT, OrderEchoMode, PendingOrderEcho};

/// The simulation session resource shared by Bevy systems.
#[derive(Resource)]
pub struct HostRuntime {
    runtime: empire_host::runtime::HostRuntime,
    pending_echoes: Mutex<VecDeque<PendingOrderEcho>>,
}

impl From<empire_host::runtime::HostRuntime> for HostRuntime {
    fn from(runtime: empire_host::runtime::HostRuntime) -> Self {
        Self {
            runtime,
            pending_echoes: Mutex::default(),
        }
    }
}

impl HostRuntime {
    /// Submit from the local UI, including commands issued directly by the HUD.
    pub fn submit(&self, command: SimCommand) -> Result<(), HostStopped> {
        self.submit_with_echo(command, OrderEchoMode::Command)
    }

    pub(crate) fn submit_with_echo(
        &self,
        command: SimCommand,
        mode: OrderEchoMode,
    ) -> Result<(), HostStopped> {
        let Some(echo) = PendingOrderEcho::from_command(&command, &self.runtime, mode) else {
            return self.runtime.submit(command);
        };
        let mut pending = self
            .pending_echoes
            .lock()
            .unwrap_or_else(PoisonError::into_inner);
        self.runtime.submit(command)?;
        if pending.len() == ORDER_ECHO_LIMIT {
            pending.pop_front();
        }
        pending.push_back(echo);
        Ok(())
    }

    pub(crate) fn take_order_echoes(&self) -> VecDeque<PendingOrderEcho> {
        std::mem::take(
            &mut *self
                .pending_echoes
                .lock()
                .unwrap_or_else(PoisonError::into_inner),
        )
    }
}

impl Deref for HostRuntime {
    type Target = empire_host::runtime::HostRuntime;

    fn deref(&self) -> &Self::Target {
        &self.runtime
    }
}
