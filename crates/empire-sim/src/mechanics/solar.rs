use empire_contracts::generated::{DesktopHudSolarPhase, SolarCycleMechanic};

use super::rules;
use crate::engine::World;

fn phase(rule: &SolarCycleMechanic, tick: u32) -> (usize, i32) {
    let period: u64 = rule
        .phases
        .iter()
        .map(|phase| phase.duration_ticks as u64)
        .sum();
    let mut elapsed = u64::from(tick) % period;
    for (index, phase) in rule.phases.iter().enumerate() {
        if elapsed < phase.duration_ticks as u64 {
            return (index, phase.duration_ticks - elapsed as i32);
        }
        elapsed -= phase.duration_ticks as u64;
    }
    unreachable!("validated nonempty cycle of positive durations")
}

pub(super) fn duration(world: &World, owner: i32, base: i32) -> u32 {
    let factor = rules(world, owner)
        .and_then(|r| r.mechanics.solar_cycle.as_ref())
        .map_or(10_000, |r| {
            r.phases[phase(r, world.tick).0].tribute_duration_bps
        });
    (u64::from(base as u32) * u64::from(factor as u32))
        .div_ceil(10_000)
        .clamp(1, u64::from(u32::MAX)) as u32
}

pub(super) fn hud(world: &World, owner: i32) -> Option<DesktopHudSolarPhase> {
    let cycle = rules(world, owner)?.mechanics.solar_cycle.as_ref()?;
    let (index, remaining_ticks) = phase(cycle, world.tick);
    Some(DesktopHudSolarPhase {
        id: cycle.phases[index].id.clone(),
        remaining_ticks,
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn sunrise_and_noon_roll_over_on_exact_simulation_ticks() {
        let cycle: SolarCycleMechanic = serde_json::from_value(serde_json::json!({"phases":[
            {"id":"dawn","durationTicks":10,"tributeDurationBps":10000},
            {"id":"noon","durationTicks":6,"tributeDurationBps":5000}
        ]}))
        .unwrap();
        assert_eq!(phase(&cycle, 9), (0, 1));
        assert_eq!(phase(&cycle, 10), (1, 6));
        assert_eq!(phase(&cycle, 32), (0, 10));
    }
}
