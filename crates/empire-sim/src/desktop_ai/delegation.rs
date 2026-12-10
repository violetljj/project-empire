use std::collections::BTreeMap;

use empire_contracts::generated::{DesktopDelegation, SimCommandSetDelegationModule as Module};
use serde::{Deserialize, Serialize};

use crate::math::StateHasher;

use super::{difficulty::Profile, diplomacy, economy, military};

const MODULES: [Module; 3] = [Module::Economy, Module::Military, Module::Diplomacy];
const ALL: u8 = 0b111;

#[derive(Clone, Copy, Debug, Deserialize, Serialize)]
struct Change {
    at: u32,
    enabled: bool,
}

/// A replay applies the same toggles even when it uses recorded AI orders.
#[derive(Clone, Debug, Default, Deserialize, Serialize)]
pub(crate) struct Delegation {
    active: BTreeMap<i32, u8>,
    pending: BTreeMap<i32, [Option<Change>; 3]>,
}

fn index(module: Module) -> usize {
    match module {
        Module::Economy => 0,
        Module::Military => 1,
        Module::Diplomacy => 2,
    }
}

fn default_mask(configured_ai: bool) -> u8 {
    if configured_ai { ALL } else { 0 }
}

fn beat(module: Module, tick: u32, seat: i32) -> bool {
    match module {
        Module::Economy => economy::decision_beat(tick, seat),
        Module::Military => military::decision_beat(tick, seat),
        Module::Diplomacy => diplomacy::decision_beat(tick, seat),
    }
}

impl Delegation {
    fn mask(&self, seat: i32, configured_ai: bool) -> u8 {
        self.active
            .get(&seat)
            .copied()
            .unwrap_or_else(|| default_mask(configured_ai))
    }

    pub(crate) fn view(&self, seat: i32, configured_ai: bool) -> DesktopDelegation {
        let mask = self.mask(seat, configured_ai);
        DesktopDelegation {
            economy: mask & 1 != 0,
            military: mask & 2 != 0,
            diplomacy: mask & 4 != 0,
        }
    }

    pub(super) fn ready(
        &self,
        tick: u32,
        seat: i32,
        configured_ai: bool,
        profile: Profile,
    ) -> DesktopDelegation {
        let active = self.view(seat, configured_ai);
        DesktopDelegation {
            economy: active.economy && economy::decision_beat_at(tick, seat, profile.economy_ticks),
            military: active.military
                && military::decision_beat_at(tick, seat, profile.military_ticks),
            diplomacy: active.diplomacy
                && diplomacy::decision_beat_at(tick, seat, profile.diplomacy_ticks),
        }
    }

    pub(crate) fn request(&mut self, tick: u32, seat: i32, module: Module, enabled: bool) {
        let Some(at) = (tick.saturating_add(1)..=tick.saturating_add(diplomacy::DECISION_TICKS))
            .find(|&at| beat(module, at, seat))
        else {
            return;
        };
        self.pending.entry(seat).or_default()[index(module)] = Some(Change { at, enabled });
    }

    /// Return the seats whose standing military orders must be handed back this tick.
    pub(crate) fn apply(
        &mut self,
        tick: u32,
        configured: impl Fn(i32) -> Option<bool>,
    ) -> Vec<i32> {
        let mut returned = Vec::new();
        self.pending.retain(|&seat, pending| {
            let Some(configured_ai) = configured(seat) else {
                return false;
            };
            let default = default_mask(configured_ai);
            let old = self.active.get(&seat).copied().unwrap_or(default);
            let mut mask = old;
            for (module, change) in MODULES.into_iter().zip(pending.iter_mut()) {
                if let Some(due) = change.take_if(|change| tick >= change.at) {
                    let flag = 1 << index(module);
                    if due.enabled {
                        mask |= flag
                    } else {
                        mask &= !flag
                    }
                }
            }
            if mask == default {
                self.active.remove(&seat);
            } else {
                self.active.insert(seat, mask);
            }
            let military = 1 << index(Module::Military);
            if old & military != 0 && mask & military == 0 {
                returned.push(seat);
            }
            pending.iter().any(Option::is_some)
        });
        returned
    }

    pub(crate) fn write_hash(&self, hash: &mut StateHasher) {
        if self.active.is_empty() && self.pending.is_empty() {
            return;
        }
        hash.write_string("delegation");
        hash.write_int(self.active.len() as i32);
        for (&seat, &mask) in &self.active {
            hash.write_int(seat);
            hash.write_byte(mask);
        }
        hash.write_int(self.pending.len() as i32);
        for (&seat, changes) in &self.pending {
            hash.write_int(seat);
            for change in changes {
                hash.write_byte(u8::from(change.is_some()));
                if let Some(change) = change {
                    hash.write_int(change.at as i32);
                    hash.write_byte(u8::from(change.enabled));
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn digest(state: &Delegation) -> u32 {
        let mut hash = StateHasher::default();
        state.write_hash(&mut hash);
        hash.digest()
    }

    #[test]
    fn toggle_uses_the_next_module_beat_and_survives_serialization() -> Result<(), serde_json::Error>
    {
        let mut state = Delegation::default();
        state.request(0, 0, Module::Military, true);
        state.request(0, 0, Module::Diplomacy, true);
        assert!(!state.view(0, false).military);
        assert!(state.apply(3, |_| Some(false)).is_empty());
        assert!(state.view(0, false).diplomacy);
        assert!(state.apply(8, |_| Some(false)).is_empty());
        assert!(state.view(0, false).military);
        state.request(8, 0, Module::Military, false);
        let mut restored: Delegation = serde_json::from_slice(&serde_json::to_vec(&state)?)?;
        assert_eq!(digest(&restored), digest(&state));
        assert!(restored.apply(15, |_| Some(false)).is_empty());
        assert_eq!(restored.apply(16, |_| Some(false)), [0]);
        assert!(!restored.view(0, false).military);
        assert!(restored.view(0, false).diplomacy);
        Ok(())
    }

    #[test]
    fn hashes_only_pending_and_effective_overrides() {
        let mut state = Delegation::default();
        let baseline = StateHasher::default().digest();
        assert_eq!(digest(&state), baseline);
        assert!(state.view(1, true).economy);
        state.request(20, 1, Module::Economy, false);
        assert_ne!(digest(&state), baseline);
        assert!(state.apply(20, |_| Some(true)).is_empty());
        assert!(state.view(1, true).economy);
        assert!(state.apply(44, |_| Some(true)).is_empty());
        assert!(!state.view(1, true).economy);
        assert_ne!(digest(&state), baseline);
        state.request(44, 1, Module::Economy, true);
        assert!(state.apply(68, |_| Some(true)).is_empty());
        assert!(state.view(1, true).economy);
        assert_eq!(digest(&state), baseline);
    }
}
