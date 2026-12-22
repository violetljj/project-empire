use std::{
    collections::VecDeque,
    ops::Deref,
    sync::{
        Mutex, PoisonError,
        atomic::{AtomicU64, Ordering},
    },
};

use bevy::prelude::Resource;
use empire_contracts::generated::SimCommand;
use empire_host::runtime::HostStopped;

use crate::order_echo::{ORDER_ECHO_LIMIT, OrderEchoMode, PendingOrderEcho};

mod submission;
use submission::Submitted;

#[derive(Default)]
struct InputNotes {
    echoes: VecDeque<PendingOrderEcho>,
    submitted: Option<Submitted>,
}

/// The simulation session resource shared by Bevy systems.
#[derive(Resource)]
pub struct HostRuntime {
    runtime: empire_host::runtime::HostRuntime,
    instance_id: u64,
    notes: Mutex<InputNotes>,
}

impl From<empire_host::runtime::HostRuntime> for HostRuntime {
    fn from(runtime: empire_host::runtime::HostRuntime) -> Self {
        static NEXT_INSTANCE: AtomicU64 = AtomicU64::new(1);
        Self {
            runtime,
            instance_id: NEXT_INSTANCE.fetch_add(1, Ordering::Relaxed),
            notes: Mutex::default(),
        }
    }
}

impl HostRuntime {
    /// Process-local presentation identity. A replacement host starts a new
    /// session even at the same tick, seat and map; a quick-load does not.
    /// Pair with the generation from `sample_with_generation` for branches.
    pub fn instance_id(&self) -> u64 {
        self.instance_id
    }

    /// Submit from the local UI, including commands issued directly by the HUD.
    pub fn submit(&self, command: SimCommand) -> Result<(), HostStopped> {
        self.submit_with_echo(command, OrderEchoMode::Command)
    }

    pub fn submit_with_echo(
        &self,
        command: SimCommand,
        mode: OrderEchoMode,
    ) -> Result<(), HostStopped> {
        let echo = PendingOrderEcho::from_command(&command, &self.runtime, mode);
        let submitted = self.runtime.lan_revision().is_none().then(|| {
            let (generation, view) = self.runtime.sample_with_generation();
            Submitted::new(generation, view.current.tick, &command)
        });
        let mut pending = self.notes.lock().unwrap_or_else(PoisonError::into_inner);
        self.runtime.submit(command)?;
        pending.submitted = submitted;
        if let Some(echo) = echo {
            if pending.echoes.len() == ORDER_ECHO_LIMIT {
                pending.echoes.pop_front();
            }
            pending.echoes.push_back(echo);
        }
        Ok(())
    }

    pub(crate) fn take_order_echoes(&self) -> VecDeque<PendingOrderEcho> {
        let mut pending = self.notes.lock().unwrap_or_else(PoisonError::into_inner);
        std::mem::take(&mut pending.echoes)
    }

    /// Last offline submission, with the tick visible when sent (not its
    /// simulation turn). Suppress reports from before a load or replay.
    pub fn recent_submission(&self, generation: u64) -> Option<(u32, &'static str)> {
        self.notes
            .lock()
            .unwrap_or_else(PoisonError::into_inner)
            .submitted
            .and_then(|s| s.for_view(generation))
    }
}

impl Deref for HostRuntime {
    type Target = empire_host::runtime::HostRuntime;

    fn deref(&self) -> &Self::Target {
        &self.runtime
    }
}
